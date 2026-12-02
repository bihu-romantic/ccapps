#!/usr/bin/env python3
"""Scenario7: FAS then CP拆单, metrics over ALL PERSON_工段 (not only 4)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor

# Reuse CP-aligned lateness / tier helpers from the compare script.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_fas_cp_split_20261026 import (  # noqa: E402
    _cp_aligned_lateness,
    _tier,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DB = "ccapps7"
SCENARIO = "scenario7"
PG = {
    "host": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
    "user": "ccapps",
    "password": "ccapps",
    "dbname": DB,
}
WINDOW_START = "2026-10-16 08:00:00+08"
WINDOW_END = "2026-10-19 08:00:00+08"
PERSON_PREFIX = "PERSON_制造部"


def psql(sql: str) -> None:
    subprocess.check_call(
        [
            "psql",
            "-h",
            PG["host"],
            "-U",
            "ccapps",
            "-d",
            DB,
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql,
        ],
        env={**os.environ, "PGPASSWORD": "ccapps"},
    )


def set_params(**kwargs) -> None:
    for name, value in kwargs.items():
        safe = str(value).replace("'", "''")
        psql(
            "INSERT INTO common_parameter (name, value, lastmodified) "
            f"VALUES ('{name}', '{safe}', now()) "
            f"ON CONFLICT (name) DO UPDATE SET value='{safe}', lastmodified=now();"
        )


def run_plan(label: str, log_path: Path) -> int:
    env = {
        **os.environ,
        "POSTGRES_HOST": PG["host"],
        "POSTGRES_PASSWORD": "ccapps",
        "CCAPPS_WEBSERVICE": "false",
        "supply_plan_end": "2026-10-30T00:00:00",
        "LD_LIBRARY_PATH": f"{ROOT}/third_party/or-tools/lib:{ROOT}/bin",
        # Reinforce all-workshop earlyPersonnel even if DB param is stale.
        "CP_EARLY_PERSONNEL_RESOURCE": "all",
    }
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"=== {label} {datetime.now():%F %T} DB={DB} ===\n")
        log.flush()
        psql("TRUNCATE TABLE operationplan CASCADE;")
        psql("TRUNCATE TABLE out_resourceplan CASCADE;")
        psql("UPDATE demand SET plannedquantity=0 WHERE status IN ('open','quote');")
        proc = subprocess.run(
            [
                str(ROOT / "venv/bin/python"),
                str(ROOT / "ccAPPSctl.py"),
                "runplan",
                f"--database={SCENARIO}",
                "--constraint=capa,mfg_lt,po_lt",
                "--plantype=1",
            ],
            cwd=str(ROOT),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        log.write(f"\nEXIT:{proc.returncode}\n")
    return proc.returncode


def _util_for(cur, resource: str | None) -> dict:
    """3-day util for one PERSON resource, or all PERSON_* if resource is None."""
    if resource:
        cur.execute(
            """
            SELECT round((sum(load)/nullif(sum(available),0)*100)::numeric,1) AS util_3d,
                   round(sum(load)::numeric,1) AS load_h,
                   round(sum(available)::numeric,1) AS avail_h
            FROM out_resourceplan
            WHERE resource = %s
              AND startdate >= date_trunc('day', %s::timestamptz)
              AND startdate <  date_trunc('day', %s::timestamptz)
            """,
            (resource, WINDOW_START, WINDOW_END),
        )
    else:
        cur.execute(
            """
            SELECT round((sum(load)/nullif(sum(available),0)*100)::numeric,1) AS util_3d,
                   round(sum(load)::numeric,1) AS load_h,
                   round(sum(available)::numeric,1) AS avail_h
            FROM out_resourceplan
            WHERE resource LIKE %s
              AND startdate >= date_trunc('day', %s::timestamptz)
              AND startdate <  date_trunc('day', %s::timestamptz)
            """,
            (PERSON_PREFIX + "%", WINDOW_START, WINDOW_END),
        )
    row = cur.fetchone() or {}
    return {
        "util_3d": float(row.get("util_3d") or 0),
        "load_h": float(row.get("load_h") or 0),
        "avail_h": float(row.get("avail_h") or 0),
    }


def _util_days(cur, resource: str | None) -> list[dict]:
    if resource:
        cur.execute(
            """
            SELECT startdate::date AS d,
                   round((sum(load)/nullif(sum(available),0)*100)::numeric,1) AS util,
                   round(sum(load)::numeric,1) AS load_h,
                   round(sum(available)::numeric,1) AS avail_h
            FROM out_resourceplan
            WHERE resource = %s
              AND startdate >= date_trunc('day', %s::timestamptz)
              AND startdate <  date_trunc('day', %s::timestamptz)
            GROUP BY 1 ORDER BY 1
            """,
            (resource, WINDOW_START, WINDOW_END),
        )
    else:
        cur.execute(
            """
            SELECT startdate::date AS d,
                   round((sum(load)/nullif(sum(available),0)*100)::numeric,1) AS util,
                   round(sum(load)::numeric,1) AS load_h,
                   round(sum(available)::numeric,1) AS avail_h
            FROM out_resourceplan
            WHERE resource LIKE %s
              AND startdate >= date_trunc('day', %s::timestamptz)
              AND startdate <  date_trunc('day', %s::timestamptz)
            GROUP BY 1 ORDER BY 1
            """,
            (PERSON_PREFIX + "%", WINDOW_START, WINDOW_END),
        )
    out = []
    for r in cur.fetchall():
        row = dict(r)
        if row.get("d") is not None:
            row["d"] = str(row["d"])
        row["util"] = float(row.get("util") or 0)
        row["load_h"] = float(row.get("load_h") or 0)
        row["avail_h"] = float(row.get("avail_h") or 0)
        out.append(row)
    return out


def collect_metrics(label: str) -> dict:
    conn = psycopg2.connect(**PG)
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute(
        """
        SELECT
          count(*) FILTER (WHERE status IN ('open','quote') AND quantity > 1e-9)
            AS open_all,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
          ) AS open_n,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
              AND coalesce(plannedquantity,0) + 1e-6 >= quantity
          ) AS full_n,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
              AND coalesce(plannedquantity,0) <= 1e-6
          ) AS zero_n
        FROM demand
        """,
        (
            WINDOW_START,
            WINDOW_END,
            WINDOW_START,
            WINDOW_END,
            WINDOW_START,
            WINDOW_END,
        ),
    )
    cov = cur.fetchone()
    lateness = _cp_aligned_lateness(cur, WINDOW_START, WINDOW_END)
    by_tier: dict[str, dict] = {}
    for row in lateness.values():
        t = row["tier"]
        b = by_tier.setdefault(
            t, {"tier": t, "n": 0, "full": 0, "late_full": 0}
        )
        b["n"] += 1
        if row["full"]:
            b["full"] += 1
            if row["late_cp"]:
                b["late_full"] += 1

    cur.execute(
        "SELECT name FROM resource WHERE name LIKE %s ORDER BY 1",
        (PERSON_PREFIX + "%",),
    )
    person_names = [r["name"] for r in cur.fetchall()]
    util_by_ws = {name: _util_for(cur, name) for name in person_names}
    util_all = _util_for(cur, None)
    util_days_all = _util_days(cur, None)
    util_days_by_ws = {name: _util_days(cur, name) for name in person_names}

    cur.execute(
        """
        SELECT count(*) AS mo,
               count(*) FILTER (WHERE owner_id IS NULL) AS mo_top
        FROM operationplan WHERE type='MO'
        """
    )
    mo = cur.fetchone() or {}
    cur.execute(
        """
        WITH split AS (
          SELECT dem.name, dem.quantity, dem.due, dem.category, count(*) AS n_pieces
          FROM operationplan op
          JOIN demand dem ON dem.name = op.demand_id
          WHERE op.type = 'MO' AND op.owner_id IS NULL AND op.demand_id IS NOT NULL
          GROUP BY dem.name, dem.quantity, dem.due, dem.category
          HAVING count(*) > 1
             AND abs(sum(op.quantity) - dem.quantity) < 1e-3
        )
        SELECT count(*) AS split_demands,
               coalesce(sum(n_pieces),0) AS split_pieces,
               count(*) FILTER (
                 WHERE name LIKE 'FC_ALARM%%' OR category = '预警'
               ) AS split_alarm
        FROM split
        """
    )
    split = cur.fetchone() or {}
    conn.close()

    alarm = by_tier.get("alarm", {})
    unin = by_tier.get("unin", {})
    return {
        "label": label,
        "scenario": SCENARIO,
        "db": DB,
        "early_personnel_scope": "all",
        "due_window": f"{WINDOW_START} → {WINDOW_END}",
        "late_metric": "cp_pegged_mo_end_vs_due",
        "open_all": int(cov["open_all"] or 0),
        "open": int(cov["open_n"] or 0),
        "full": int(cov["full_n"] or 0),
        "zero": int(cov["zero_n"] or 0),
        "full_rate": round(
            100.0 * float(cov["full_n"] or 0) / max(1, float(cov["open_n"] or 1)), 1
        ),
        "alarm_n": int(alarm.get("n") or 0),
        "alarm_full": int(alarm.get("full") or 0),
        "alarm_late": int(alarm.get("late_full") or 0),
        "alarm_late_rate": round(
            100.0
            * float(alarm.get("late_full") or 0)
            / max(1, float(alarm.get("full") or alarm.get("n") or 1)),
            1,
        ),
        "unin_n": int(unin.get("n") or 0),
        "unin_full": int(unin.get("full") or 0),
        "util_resource": "PERSON_* (all workshops)",
        "util_3d": util_all["util_3d"],
        "load_h_3d": util_all["load_h"],
        "avail_h_3d": util_all["avail_h"],
        "util_days": util_days_all,
        "util_by_workshop": util_by_ws,
        "util_days_by_workshop": util_days_by_ws,
        "mo": int(mo.get("mo") or 0),
        "mo_top": int(mo.get("mo_top") or 0),
        "split_demands": int(split.get("split_demands") or 0),
        "split_pieces": int(split.get("split_pieces") or 0),
        "split_alarm": int(split.get("split_alarm") or 0),
        "by_tier": by_tier,
    }


def main() -> int:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Ensure CP objective scopes all 人员 workshops.
    set_params(
        **{
            "cp.early_personnel_resource": "all",
            "plan.lot_split": "0",
            "currentdate": "2026-10-16 08:00:00",
        }
    )
    runs = [
        (
            "FAS",
            {
                "plan.solver": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "0",
                "cp.lex_stages": "1",
                "cp.early_personnel_resource": "all",
            },
        ),
        (
            "CP不拆单",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "0",
                "cp.lex_stages": "1",
                "cp.time_limit_seconds": "300",
                # All-workshop: window-select so lots beyond 3d util window
                # stay optional (avoids immediate INFEASIBLE).
                "cp.planning_mode": "throughput",
                "cp.window_select": "1",
                "cp.early_personnel_resource": "all",
                # Soft gate: incomplete window demands / personnel-ratio noise.
                "cp.abort_on_conflict": "0",
            },
        ),
    ]
    metrics = []
    for label, params in runs:
        print(f"==> running {label} on {SCENARIO}", flush=True)
        set_params(**params)
        log = OUT / f"s7_{label}_{stamp}.log"
        rc = run_plan(label, log)
        m = collect_metrics(label)
        m["exit"] = rc
        m["log"] = str(log)
        m["params"] = params
        metrics.append(m)
        slim = {k: v for k, v in m.items() if k not in ("by_tier", "util_days_by_workshop")}
        print(json.dumps(slim, ensure_ascii=False, default=str), flush=True)

    json_path = OUT / f"s7_fas_cp_all_ws_{stamp}.json"
    json_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    set_params(
        **{
            "plan.solver": "fas",
            "cp.lot_split": "0",
            "plan.lot_split": "0",
            "cp.lex_stages": "1",
            "cp.early_personnel_resource": "all",
            "cp.abort_on_conflict": "1",
        }
    )
    print(f"JSON={json_path}", flush=True)
    return 0 if all(m.get("exit") == 0 for m in metrics) else 1


if __name__ == "__main__":
    sys.exit(main())
