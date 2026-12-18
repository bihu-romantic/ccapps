#!/usr/bin/env python3
"""Scenario8: FAS / CP / CP拆单 / 二阶段拆单, all-workshop metrics."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))

# Reuse collectors (point at ccapps7 by default — override below).
import run_scenario7_fas_cp_all_ws_20261026 as s7

s7.DB = "ccapps8"
s7.SCENARIO = "scenario8"
s7.PG = {
    "host": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
    "user": "ccapps",
    "password": "ccapps",
    "dbname": "ccapps8",
}


def main() -> int:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    s7.set_params(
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
            "CP",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "0",
                "cp.lex_stages": "1",
                "cp.time_limit_seconds": "120",
                "cp.planning_mode": "throughput",
                "cp.window_select": "1",
                "cp.early_personnel_resource": "all",
                "cp.abort_on_conflict": "0",
            },
        ),
        (
            "CP拆单",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "1",
                "cp.lex_stages": "1",
                "cp.time_limit_seconds": "120",
                "cp.planning_mode": "throughput",
                "cp.window_select": "1",
                "cp.early_personnel_resource": "all",
                "cp.abort_on_conflict": "0",
            },
        ),
        (
            "二阶段拆单",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "1",
                "cp.lex_stages": "3",
                "cp.time_limit_seconds": "120",
                "cp.planning_mode": "throughput",
                "cp.window_select": "1",
                "cp.early_personnel_resource": "all",
                "cp.abort_on_conflict": "0",
            },
        ),
    ]
    metrics = []
    for label, params in runs:
        print(f"==> running {label} on scenario8", flush=True)
        s7.set_params(**params)
        log = OUT / f"s8_{label}_{stamp}.log"
        rc = s7.run_plan(label, log)
        m = s7.collect_metrics(label)
        m["exit"] = rc
        m["log"] = str(log)
        m["params"] = params
        metrics.append(m)
        slim = {
            k: v
            for k, v in m.items()
            if k not in ("by_tier", "util_days_by_workshop")
        }
        print(json.dumps(slim, ensure_ascii=False, default=str), flush=True)

    json_path = OUT / f"s8_four_alg_all_ws_{stamp}.json"
    json_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    s7.set_params(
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
    raise SystemExit(main())
