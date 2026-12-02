#!/usr/bin/env python3
"""Combined delete + insert reschedule on scenario9."""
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

DELETE_DEMAND = "FC_UNIN_QY_01.04.00978_SCQY2610000165_R00373"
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
        "description='local delete+insert test copy of scenario8' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def delete_order(name: str) -> str:
    freed = psql(
        "SELECT resource_id||'@'||op.startdate::date||' qty='||op.quantity::int "
        "FROM operationplan op "
        "JOIN operationplanresource r ON r.operationplan_id=op.reference "
        f"WHERE op.demand_id='{name}' ORDER BY 1;"
    ).strip()
    # Also drop orphan producer MOs (no demand_id) for this item@location.
    psql(
        f"""
        CREATE TEMP TABLE _di_meta ON COMMIT DROP AS
          SELECT item_id, location_id FROM demand WHERE name='{name}';
        CREATE TEMP TABLE _di_orphan_roots ON COMMIT DROP AS
          SELECT DISTINCT coalesce(op.owner_id, op.reference) AS root_ref
          FROM operationplan op
          JOIN operationplanmaterial opm
            ON opm.operationplan_id = op.reference
          JOIN _di_meta m
            ON opm.item_id = m.item_id AND opm.location_id = m.location_id
          WHERE opm.quantity > 0
            AND op.demand_id IS NULL
            AND op.status IN ('proposed', 'approved');
        DELETE FROM operationplan
        WHERE demand_id = '{name}'
           OR reference IN (SELECT root_ref FROM _di_orphan_roots)
           OR owner_id IN (SELECT root_ref FROM _di_orphan_roots);
        DELETE FROM demand WHERE name='{name}';
        """
    )
    return freed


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
          'delete+insert local CP', now(), false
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
        "coalesce(startdate::text,'?')||'->'||coalesce(enddate::text,'?') "
        "FROM operationplan "
        f"WHERE demand_id='{INSERT_DEMAND}' ORDER BY type, startdate;"
    ).strip()


def snapshot_deleted_gone() -> str:
    return psql(
        f"SELECT count(*) FROM demand WHERE name='{DELETE_DEMAND}';"
    ).strip()


def window_alarm_late_count() -> tuple[int, int]:
    rows = psql(
        """
        SELECT d.due::date||'|'||coalesce(max(op.enddate)::date::text,'NONE')
        FROM demand d
        LEFT JOIN operationplan op ON op.demand_id=d.name AND op.type='DLVR'
        WHERE d.status IN ('open','quote')
          AND d.due >= '2026-10-16' AND d.due < '2026-10-19'
          AND d.name LIKE 'FC_ALARM%'
        GROUP BY d.name, d.due
        ORDER BY 1;
        """
    ).strip().splitlines()
    ok = late = 0
    for row in rows:
        if not row:
            continue
        due, end = row.split("|", 1)
        if end == "NONE" or end > due:
            late += 1
        else:
            ok += 1
    return ok, late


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
        "unlocked",
        "EXIT:",
    )
    out = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            out.append(line)
    return out


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_order_delete_insert_{stamp}.md"
    blocks = [
        f"# scenario9 delete+insert @ {stamp}\n",
        f"- delete: `{DELETE_DEMAND}`\n",
        f"- insert: `{INSERT_DEMAND}` qty={INSERT_QTY}\n",
    ]
    for level in LEVELS:
        print(f"\n===== DELETE+INSERT L{level} =====", flush=True)
        restore_baseline()
        freed = delete_order(DELETE_DEMAND)
        insert_order()
        print(f"freed: {freed!r}", flush=True)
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
                "cp.local_deleted_demands": DELETE_DEMAND,
                "cp.local_pass_seed": "1",
                "cp.local_free_delivery_material": "1",
                "cp.local_skip_frozen_material": "1",
                "cp.local_insert_slack_seconds": "86400",
                "cp.local_change_rate": "0",
                "plan.lot_split": "0",
            }
        )
        log_path = OUT / f"local_test_order_delins_L{level}_{stamp}.log"
        t0 = time.time()
        rc = run_plan(f"delins_L{level}", log_path)
        elapsed = time.time() - t0
        dem = snapshot_insert()
        ops = snapshot_insert_ops()
        gone = snapshot_deleted_gone()
        ok, late = window_alarm_late_count()
        hits = extract(log_path)
        print(f"exit={rc} {elapsed:.1f}s insert={dem} alarm_ontime={ok} late={late}", flush=True)
        for h in hits:
            print(" ", h, flush=True)
        blocks.append(f"\n## L{level} (exit={rc}, {elapsed:.1f}s)\n")
        blocks.append(f"- log: `{log_path.name}`\n")
        blocks.append(f"- deleted remaining: {gone}\n")
        blocks.append(f"- freed: `{freed}`\n")
        blocks.append(f"- insert demand:\n```\n{dem}\n```\n")
        blocks.append(f"- insert ops:\n```\n{ops or '(none)'}\n```\n")
        blocks.append(f"- window ALARM ontime={ok} late={late}\n")
        blocks.append("```\n" + "\n".join(hits) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
