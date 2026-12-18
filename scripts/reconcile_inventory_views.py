#!/usr/bin/env python3
"""Read-only reconciliation of daily inventory plan balances and material transactions."""

import json
import os
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
import django

django.setup()
from django.db import connections, transaction
from ccAPPSdb.safetystock.models import InventoryResult
from ccAPPSdb.safetystock.views import dashboard_data
from validate_inventory_scenarios import connect, fingerprint


def main():
    directory = ROOT / "artifacts" / f"ledger_reconciliation_{os.getpid()}"
    directory.mkdir(parents=True, mode=0o700)
    report = {"status": "passed", "scenarios": {}}
    for alias in ("scenario1", "scenario2"):
        original = connect(alias)
        before = fingerprint(original)
        with transaction.atomic(using=alias):
            with connections[alias].cursor() as cursor:
                cursor.execute("set local transaction read only")
            results = list(
                InventoryResult.objects.using(alias).select_related(
                    "buffer__item", "buffer__location"
                )
            )
            data = dashboard_data(alias, results)
        errors = []
        checked = 0
        examples = []
        for row in data["rows"]:
            events = row["events"]
            orders = row["orders"]

            def signature(flow):
                return (
                    flow["date"],
                    flow["type"],
                    flow["status"],
                    round(flow["quantity"], 8),
                )

            if Counter(map(signature, events)) != Counter(map(signature, orders)):
                errors.append(
                    {
                        "item": row["item"],
                        "location": row["location"],
                        "error": "material transaction rows differ",
                    }
                )
            running = row["onhand"]
            start = datetime.fromisoformat(row["asof"])
            for index, week in enumerate(row["balance"]):
                begin = datetime.fromisoformat(week["start"])
                end = datetime.fromisoformat(week["end"])
                movements = [
                    event
                    for event in events
                    if begin <= datetime.fromisoformat(event["date"]) < end
                ]
                incoming = sum(max(0, event["quantity"]) for event in movements)
                outgoing = sum(max(0, -event["quantity"]) for event in movements)
                demand_change=sum(event['quantity'] for event in row.get('demand_events',[]) if begin<=datetime.fromisoformat(event['date'])<end)
                expected = running + incoming - outgoing + demand_change
                actual_in = week["produced_confirmed"] + week["produced_proposed"]
                actual_out = week["consumed_confirmed"] + week["consumed_proposed"]
                checked += 1
                if any(
                    abs(a - b) > 1e-5
                    for a, b in (
                        (running, week["opening"]),
                        (expected, week["ending"]),
                        (incoming, actual_in),
                        (outgoing, actual_out),
                        (demand_change,-week.get("sales",0)-week.get("forecast",0)+week.get("coverage_credit",0)),
                    )
                ):
                    errors.append(
                        {
                            "item": row["item"],
                            "location": row["location"],
                            "week": week["start"],
                            "expected": expected,
                            "actual": week["ending"],
                        }
                    )
                if (
                    alias == "scenario2"
                    and row["item"] == "Novak racket"
                    and row["location"] == "Tennis shop Brussels"
                    and outgoing
                ):
                    examples.append(
                        {
                            "week": week["start"],
                            "opening": running,
                            "in": incoming,
                            "out": outgoing,
                            "ending": week["ending"],
                        }
                    )
                running = expected
        unchanged = fingerprint(original) == before
        original.close()
        report["scenarios"][alias] = {
            "inventory_points": len(data["rows"]),
            "daily_checks": checked,
            "mismatches": errors,
            "original_data_unchanged": unchanged,
            "examples": examples,
        }
        if errors or not unchanged:
            report["status"] = "failed"
        print(
            alias,
            "points",
            len(data["rows"]),
            "days",
            checked,
            "mismatches",
            len(errors),
            "original unchanged",
            unchanged,
            flush=True,
        )
        connections.close_all()
    path = directory / "report.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    print("REPORT", path, flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
