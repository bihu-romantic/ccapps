#!/usr/bin/env python3
"""Run reschedule once per trigger type on scenario9: order / material / resource."""
from __future__ import annotations

import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/c/ccapps")
OUT = ROOT / "fc_data" / "20261016"
SCENARIO = "scenario9"
DB = "ccapps9"
DUMP = Path("/tmp/ccapps8_baseline.dump")
PG = {
    "host": "127.0.0.1",
    "user": "ccapps",
    "password": "ccapps",
}
TYPES = ("order", "material", "resource")


def psql(sql: str, db: str = DB) -> None:
    subprocess.run(
        [
            "psql",
            "-h",
            PG["host"],
            "-U",
            PG["user"],
            "-d",
            db,
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql,
        ],
        check=True,
        env={**os.environ, "PGPASSWORD": PG["password"]},
    )


def set_params(**kwargs) -> None:
    for name, value in kwargs.items():
        psql(
            "INSERT INTO common_parameter (name, value, lastmodified) "
            f"VALUES ('{name}', '{value}', now()) "
            f"ON CONFLICT (name) DO UPDATE SET value='{value}', lastmodified=now();"
        )


def restore_baseline() -> None:
    subprocess.run(["dropdb", "-h", PG["host"], "-U", PG["user"], "--if-exists", DB], check=True, env={**os.environ, "PGPASSWORD": PG["password"]})
    subprocess.run(["createdb", "-h", PG["host"], "-U", PG["user"], "-O", "ccapps", DB], check=True, env={**os.environ, "PGPASSWORD": PG["password"]})
    subprocess.run(
        ["pg_restore", "-h", PG["host"], "-U", PG["user"], "-d", DB, "--no-owner", "--role=ccapps", str(DUMP)],
        check=True,
        env={**os.environ, "PGPASSWORD": PG["password"]},
    )
    psql(
        "UPDATE common_scenario SET status='In use', "
        "description='local-type test copy of scenario8' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def run_plan(label: str, log_path: Path) -> int:
    env = {
        **os.environ,
        "POSTGRES_HOST": PG["host"],
        "POSTGRES_USER": PG["user"],
        "POSTGRES_PASSWORD": PG["password"],
        "CCAPPS_WEBSERVICE": "false",
        "supply_plan_end": "2026-10-30T00:00:00",
        "LD_LIBRARY_PATH": f"{ROOT}/third_party/or-tools/lib:{ROOT}/bin:"
        + os.environ.get("LD_LIBRARY_PATH", ""),
    }
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"=== {label} {datetime.now():%F %T} ===\n")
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


def extract(log_path: Path) -> list[str]:
    keys = (
        "CP local",
        "CP local cascade",
        "CP local outcome",
        "CP local auto metrics",
        "CP local reschedule",
        "matched no root",
        "Running CP-SAT",
        "EXIT:",
    )
    lines = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            lines.append(line)
    return lines


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_types_s9_{stamp}.md"
    blocks: list[str] = [f"# scenario9 reschedule types @ {stamp}\n"]
    for typ in TYPES:
        print(f"\n===== TYPE={typ} =====", flush=True)
        restore_baseline()
        set_params(
            **{
                "cp.baseline": "fas",
                "cp.lot_split": "0",
                "cp.planning_mode": "throughput",
                "cp.window_select": "1",
                "cp.horizon_days": "3",
                "cp.objective_method": "lexicographic",
                "cp.early_personnel_resource": "all",
                "cp.local_reschedule": "1",
                "cp.local_reschedule_type": typ,
                "cp.local_reschedule_level": "auto",  # L1→L2→L3 within this type
                "cp.local_change_rate": "1",
                "plan.lot_split": "0",
            }
        )
        log_path = OUT / f"local_type_{typ}_{stamp}.log"
        t0 = time.time()
        rc = run_plan(f"local_type_{typ}", log_path)
        elapsed = time.time() - t0
        hits = extract(log_path)
        print(f"exit={rc} elapsed={elapsed:.1f}s hits={len(hits)} log={log_path}", flush=True)
        for h in hits:
            print(" ", h, flush=True)
        blocks.append(f"\n## type=`{typ}` (exit={rc}, {elapsed:.1f}s)\n")
        blocks.append(f"- log: `{log_path.name}`\n")
        blocks.append("```\n" + "\n".join(hits) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
