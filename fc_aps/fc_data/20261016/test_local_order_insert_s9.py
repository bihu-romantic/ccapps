#!/usr/bin/env python3
"""Insert-order reschedule on scenario9 with current L1=lock-all semantics."""
from __future__ import annotations

import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/c/ccapps")
OUT = ROOT / "fc_data" / "20261016"
SCENARIO = "scenario9"
DB = "ccapps9"
DUMP = Path("/tmp/ccapps8_baseline.dump")
PG = {"host": "127.0.0.1", "user": "ccapps", "password": "ccapps"}

INSERT_DEMAND = "TEST_LOCAL_ORDER_INSERT_20261016"
INSERT_ITEM = "01.04.00094B"
INSERT_QTY = 40
LEVELS = ("1", "2", "3")


def env_pg() -> dict:
    return {**os.environ, "PGPASSWORD": PG["password"]}


def psql(sql: str, db: str = DB) -> str:
    r = subprocess.run(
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
            "-AtF",
            "|",
            "-c",
            sql,
        ],
        check=True,
        env=env_pg(),
        capture_output=True,
        text=True,
    )
    return r.stdout


def set_params(**kwargs) -> None:
    for name, value in kwargs.items():
        safe = str(value).replace("'", "''")
        psql(
            "INSERT INTO common_parameter (name, value, lastmodified) "
            f"VALUES ('{name}', '{safe}', now()) "
            f"ON CONFLICT (name) DO UPDATE SET value='{safe}', lastmodified=now();"
        )


def restore_baseline() -> None:
    subprocess.run(
        ["dropdb", "-h", PG["host"], "-U", PG["user"], "--if-exists", DB],
        check=True,
        env=env_pg(),
    )
    subprocess.run(
        ["createdb", "-h", PG["host"], "-U", PG["user"], "-O", "ccapps", DB],
        check=True,
        env=env_pg(),
    )
    subprocess.run(
        [
            "pg_restore",
            "-h",
            PG["host"],
            "-U",
            PG["user"],
            "-d",
            DB,
            "--no-owner",
            "--role=ccapps",
            str(DUMP),
        ],
        check=True,
        env=env_pg(),
    )
    psql(
        "UPDATE common_scenario SET status='In use', "
        "description='local insert-order test copy of scenario8' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def insert_order() -> None:
    psql(
        f"""
        INSERT INTO demand (
          name, item_id, location_id, customer_id, due, status, quantity,
          priority, category, description, lastmodified, quote_enabled
        ) VALUES (
          '{INSERT_DEMAND}',
          '{INSERT_ITEM}', 'FC_FACTORY', 'FC_CUSTOMER',
          '2026-10-16 23:59:59+08', 'open', {INSERT_QTY}, 1, '预警',
          'insert into historical schedule then local CP', now(), false
        );
        """
    )


def snapshot_insert() -> str:
    return psql(
        "SELECT name||'|qty='||quantity::int||'|planned='||"
        "coalesce(plannedquantity,0)::int||'|due='||due::date||"
        "'|delay='||coalesce(delay::text,'') "
        f"FROM demand WHERE name='{INSERT_DEMAND}';"
    ).strip()


def snapshot_insert_ops() -> str:
    return psql(
        "SELECT type||'|qty='||quantity::int||'|'||"
        "coalesce(startdate::text,'?')||'->'||coalesce(enddate::text,'?')||"
        "'|status='||status "
        "FROM operationplan "
        f"WHERE demand_id='{INSERT_DEMAND}' "
        "ORDER BY type, startdate;"
    ).strip()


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
        "CP soft preflight",
        "CP local",
        "CP candidate",
        "CP result validation",
        "Running CP-SAT",
        "named demand",
        "lock-all",
        "EXIT:",
    )
    lines = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            lines.append(line)
    return lines


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_order_insert_{stamp}.md"
    blocks = [
        f"# scenario9 insert-order @ {stamp}\n",
        f"- insert: `{INSERT_DEMAND}` item=`{INSERT_ITEM}` qty={INSERT_QTY}\n",
        "- L1=lock-all; L2/L3 reschedule with insert candidates\n",
    ]
    for level in LEVELS:
        print(f"\n===== INSERT + L{level} =====", flush=True)
        restore_baseline()
        insert_order()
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
                "cp.local_reschedule_type": "order",
                "cp.local_reschedule_level": level,
                "cp.local_skip_supply": "1",
                "cp.local_insert_candidates": "1",
                "cp.local_new_demands": INSERT_DEMAND,
                "cp.local_deleted_demands": "",
                "cp.local_pass_seed": "1",
                "cp.local_free_delivery_material": "1",
                "cp.local_skip_frozen_material": "1",
                "cp.local_insert_slack_seconds": "86400",
                "cp.local_change_rate": "0",
                "plan.lot_split": "0",
            }
        )
        log_path = OUT / f"local_test_order_insert_L{level}_{stamp}.log"
        t0 = time.time()
        rc = run_plan(f"insert_L{level}", log_path)
        elapsed = time.time() - t0
        dem = snapshot_insert()
        ops = snapshot_insert_ops()
        hits = extract(log_path)
        print(f"exit={rc} {elapsed:.1f}s dem={dem}", flush=True)
        for h in hits:
            print(" ", h, flush=True)
        blocks.append(f"\n## L{level} (exit={rc}, {elapsed:.1f}s)\n")
        blocks.append(f"- log: `{log_path.name}`\n")
        blocks.append(f"- demand:\n```\n{dem}\n```\n")
        blocks.append(f"- ops:\n```\n{ops or '(none)'}\n```\n")
        blocks.append("```\n" + "\n".join(hits) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
