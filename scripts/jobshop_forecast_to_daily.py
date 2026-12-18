#!/usr/bin/env python3
"""将机加工案例预测改为日粒度：拆分月订单为工作日订单，并切换 forecast.calendar=day。"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import subprocess
import sys
from datetime import date, datetime, time
from decimal import Decimal, ROUND_FLOOR
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")

import django

django.setup()

from django.db import transaction
from django.utils import timezone
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.forecast.models import Forecast
from ccAPPSdb.input.models import Demand


def working_days(year: int, month: int) -> list[date]:
    last = calendar.monthrange(year, month)[1]
    return [
        date(year, month, day)
        for day in range(1, last + 1)
        if date(year, month, day).weekday() < 5
    ]


def split_quantity(total: Decimal, count: int) -> list[Decimal]:
    if count <= 0:
        return []
    total = Decimal(total)
    base = (total / count).to_integral_value(rounding=ROUND_FLOOR)
    # keep up to 8 decimals for remainder path when total is fractional
    if total != total.to_integral_value():
        base = (total / count).quantize(Decimal("0.00000001"), rounding=ROUND_FLOOR)
    parts = [base] * count
    parts[-1] = total - base * (count - 1)
    return parts


def expand_rows(rows: list[dict]) -> list[dict]:
    """rows: {name, fields dict with due/quantity/...}"""
    expanded = []
    for row in rows:
        fields = dict(row["fields"])
        due = fields["due"]
        if isinstance(due, str):
            due_dt = datetime.fromisoformat(due)
        else:
            due_dt = due
            if timezone.is_aware(due_dt):
                due_dt = timezone.make_naive(due_dt)
        days = working_days(due_dt.year, due_dt.month)
        qty = Decimal(str(fields["quantity"]))
        parts = split_quantity(qty, len(days))
        for index, (day, part) in enumerate(zip(days, parts), start=1):
            if part == 0:
                continue
            new_fields = dict(fields)
            new_fields["due"] = datetime.combine(day, time.min).isoformat(sep="T")
            new_fields["quantity"] = f"{part:.8f}"
            new_fields["description"] = (
                f"由月订单 {row['pk']} 按工作日拆分（{index}/{len(days)}）"
            )
            expanded.append(
                {
                    "model": "input.demand",
                    "pk": f"{row['pk']}-{day.strftime('%Y%m%d')}",
                    "fields": new_fields,
                }
            )
    return expanded


def update_seed(seed_path: Path) -> tuple[int, int]:
    data = json.loads(seed_path.read_text(encoding="utf-8"))
    demands = [row for row in data if row.get("model") == "input.demand"]
    others = [row for row in data if row.get("model") != "input.demand"]
    # already daily? detect by many dues in same month
    if len(demands) > 1000:
        print("种子需求看起来已是日级，仅更新 forecast.calendar")
        expanded = demands
    else:
        expanded = expand_rows(demands)
    for row in others:
        if row.get("model") == "common.parameter" and row.get("pk") == "forecast.calendar":
            row["fields"]["value"] = "day"
            row["fields"]["description"] = "按日汇总历史销量并生成需求预测。"
    seed_path.write_text(
        json.dumps(others + expanded, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return len(demands), len(expanded)


def expand_database(database: str) -> dict:
    existing = list(Demand.objects.using(database).all())
    # Skip if already expanded (names contain -YYYYMMDD)
    dated = sum(1 for d in existing if len(d.name) >= 9 and d.name[-9] == "-" and d.name[-8:].isdigit())
    if dated >= max(100, len(existing) // 2):
        return {"skipped": True, "demands": len(existing)}

    monthly = [
        {
            "pk": d.name,
            "fields": {
                "source": d.source,
                "owner": None,
                "description": d.description,
                "category": d.category,
                "subcategory": d.subcategory,
                "customer": d.customer_id,
                "item": d.item_id,
                "location": d.location_id,
                "due": d.due,
                "status": d.status,
                "operation": d.operation_id,
                "quantity": d.quantity,
                "priority": d.priority,
                "minshipment": d.minshipment,
                "maxlateness": d.maxlateness,
                "policy": d.policy,
                "batch": d.batch,
                "quote_enabled": d.quote_enabled,
            },
        }
        for d in existing
    ]
    expanded = expand_rows(monthly)
    with transaction.atomic(using=database):
        Demand.objects.using(database).all().delete()
        bulk = []
        for row in expanded:
            fields = row["fields"]
            due = fields["due"]
            if isinstance(due, str):
                due = datetime.fromisoformat(due)
            bulk.append(
                Demand(
                    name=row["pk"],
                    source=fields.get("source"),
                    description=fields.get("description"),
                    category=fields.get("category"),
                    subcategory=fields.get("subcategory"),
                    customer_id=fields["customer"],
                    item_id=fields["item"],
                    location_id=fields["location"],
                    due=due,
                    status=fields["status"],
                    operation_id=fields.get("operation"),
                    quantity=Decimal(str(fields["quantity"])),
                    priority=fields.get("priority") or 1,
                    minshipment=fields.get("minshipment"),
                    maxlateness=fields.get("maxlateness"),
                    policy=fields.get("policy") or "independent",
                    batch=fields.get("batch"),
                    quote_enabled=bool(fields.get("quote_enabled")),
                )
            )
        Demand.objects.using(database).bulk_create(bulk, batch_size=500)
    return {"skipped": False, "before": len(monthly), "after": len(expanded)}


def configure_daily(database: str) -> None:
    with transaction.atomic(using=database):
        Parameter.objects.using(database).update_or_create(
            name="forecast.calendar",
            defaults={
                "value": "day",
                "description": "按日汇总历史销量并生成需求预测。",
            },
        )
        Parameter.objects.using(database).update_or_create(
            name="forecast.Horizon_history",
            defaults={"value": "730", "description": "预测历史窗口为两年（按日桶）。"},
        )
        Parameter.objects.using(database).update_or_create(
            name="forecast.Horizon_future",
            defaults={"value": "365", "description": "预测未来一年的需求（按日桶）。"},
        )
        Forecast.objects.using(database).filter(method="automatic").update(
            description="基于机加工案例两年历史订单的日度预测。"
        )


def run_forecast(database: str) -> None:
    env = dict(
        os.environ,
        POSTGRES_HOST="127.0.0.1",
        DJANGO_SETTINGS_MODULE="ccAPPSdb.settings",
        LD_LIBRARY_PATH="/home/c/ccapps/bin:/home/c/.local/lib/ccapps:/home/c/ccapps/third_party/or-tools/lib"
        + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else ""),
    )
    subprocess.run(
        [
            sys.executable,
            "ccAPPSctl.py",
            "runplan",
            f"--database={database}",
            "--env=fcst",
            "--plantype=1",
            "--constraint=capa,mfg_lt,po_lt,fence",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default="scenario3")
    parser.add_argument("--skip-seed", action="store_true")
    parser.add_argument("--skip-fcst", action="store_true")
    args = parser.parse_args()

    if not args.skip_seed:
        before, after = update_seed(ROOT / "demo_data" / "jobshop" / "input.json")
        print(f"种子需求 {before} → {after}")

    stats = expand_database(args.database)
    print("数据库需求:", json.dumps(stats, ensure_ascii=False))
    configure_daily(args.database)
    print("已设置 forecast.calendar=day")

    if not args.skip_fcst:
        print("正在重算日度预测…")
        run_forecast(args.database)
        from django.db import connections

        with connections[args.database].cursor() as cursor:
            cursor.execute(
                "select count(*), count(distinct startdate), min(startdate), max(startdate) from forecastplan"
            )
            print("forecastplan:", cursor.fetchone())
            cursor.execute(
                "select value from common_parameter where name='forecast.calendar'"
            )
            print("calendar:", cursor.fetchone()[0])


if __name__ == "__main__":
    main()
