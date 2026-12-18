#!/usr/bin/env python3
"""Pure delete-order reschedule on scenario9 (no insert path).

Restore s8 baseline → delete a large scheduled H01 demand → local type=order
L1/L2/L3 with skip-supply, WITHOUT cp.local_new_demands / insert candidates.
Seeds = remaining late / window-spill work only.
"""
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

# Fully planned; occupies H01 ~25h. Deleting opens a mid-window hole.
DELETE_DEMAND = "FC_UNIN_QY_01.04.00978_SCQY2610000165_R00373"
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
        "description='local pure-delete test copy of scenario8' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def delete_order(name: str) -> dict:
    before_res = psql(
        "SELECT resource_id||'@'||op.startdate::date||' qty='||op.quantity::int "
        "FROM operationplan op "
        "JOIN operationplanresource r ON r.operationplan_id=op.reference "
        f"WHERE op.demand_id='{name}' ORDER BY 1;"
    ).strip()
    # DLVR has demand_id; MO often does not — also drop orphan producers.
    psql(
        f"""
        CREATE TEMP TABLE _del_meta ON COMMIT DROP AS
          SELECT item_id, location_id FROM demand WHERE name='{name}';
        CREATE TEMP TABLE _del_orphan_roots ON COMMIT DROP AS
          SELECT DISTINCT coalesce(op.owner_id, op.reference) AS root_ref
          FROM operationplan op
          JOIN operationplanmaterial opm
            ON opm.operationplan_id = op.reference
          JOIN _del_meta m
            ON opm.item_id = m.item_id AND opm.location_id = m.location_id
          WHERE opm.quantity > 0
            AND op.demand_id IS NULL
            AND op.status IN ('proposed', 'approved');
        DELETE FROM operationplan
        WHERE demand_id = '{name}'
           OR reference IN (SELECT root_ref FROM _del_orphan_roots)
           OR owner_id IN (SELECT root_ref FROM _del_orphan_roots);
        DELETE FROM demand WHERE name='{name}';
        """
    )
    return {"resources": before_res}


def h01_gap_and_loads() -> str:
    return psql(
        "SELECT coalesce(op.demand_id,'(none)')||'|'||op.startdate||'->'||"
        "op.enddate||'|qty='||op.quantity::int "
        "FROM operationplan op "
        "JOIN operationplanresource r ON r.operationplan_id=op.reference "
        "WHERE r.resource_id='H01' "
        "AND op.startdate < '2026-10-20' AND op.enddate > '2026-10-16 20:00' "
        "ORDER BY op.startdate LIMIT 20;"
    ).strip()


def window_alarm_completion() -> str:
    """ALARM due in 3-day window: delivery end vs due."""
    return psql(
        """
        SELECT d.name||'|due='||d.due::date||'|dlvr_end='||
               coalesce(max(op.enddate)::text,'NONE')||'|qty='||d.quantity::int
        FROM demand d
        LEFT JOIN operationplan op ON op.demand_id=d.name AND op.type='DLVR'
        WHERE d.status IN ('open','quote')
          AND d.due >= '2026-10-16' AND d.due < '2026-10-19'
          AND d.name LIKE 'FC_ALARM%'
        GROUP BY d.name, d.due, d.quantity
        ORDER BY d.due, d.name;
        """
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
        "INFEASIBLE",
        "named demand",
        "EXIT:",
    )
    lines = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            lines.append(line)
    return lines


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_order_delete_pure_{stamp}.md"
    blocks = [
        f"# scenario9 pure delete-order (no insert) @ {stamp}\n",
        f"- delete: `{DELETE_DEMAND}`\n",
        "- params: type=order, insert_candidates off path (no local_new_demands)\n",
    ]
    for level in LEVELS:
        print(f"\n===== PURE DELETE + L{level} =====", flush=True)
        restore_baseline()
        info = delete_order(DELETE_DEMAND)
        alarms_before = window_alarm_completion()
        h01_before = h01_gap_and_loads()
        print(f"freed: {info['resources']!r}", flush=True)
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
                # Pure delete: no insert path; name the deleted demand for L1 seed.
                "cp.local_new_demands": "",
                "cp.local_deleted_demands": DELETE_DEMAND,
                "cp.local_insert_candidates": "0",
                "cp.generate_candidates": "0",
                "cp.local_pass_seed": "1",
                "cp.local_free_delivery_material": "1",
                "cp.local_skip_frozen_material": "1",
                "cp.local_insert_slack_seconds": "86400",
                "cp.local_change_rate": "0",
                "plan.lot_split": "0",
            }
        )
        log_path = OUT / f"local_test_order_delete_pure_L{level}_{stamp}.log"
        t0 = time.time()
        rc = run_plan(f"delete_pure_L{level}", log_path)
        elapsed = time.time() - t0
        alarms_after = window_alarm_completion()
        h01_after = h01_gap_and_loads()
        deleted_left = psql(
            f"SELECT count(*) FROM demand WHERE name='{DELETE_DEMAND}';"
        ).strip()
        hits = extract(log_path)
        print(f"exit={rc} {elapsed:.1f}s", flush=True)
        for h in hits:
            print(" ", h, flush=True)
        blocks.append(f"\n## L{level} (exit={rc}, {elapsed:.1f}s)\n")
        blocks.append(f"- log: `{log_path.name}`\n")
        blocks.append(f"- deleted left: {deleted_left}\n")
        blocks.append(f"- freed: `{info['resources']}`\n")
        blocks.append(f"- H01 around hole before CP:\n```\n{h01_before}\n```\n")
        blocks.append(f"- H01 around hole after CP:\n```\n{h01_after}\n```\n")
        blocks.append(f"- window ALARM before:\n```\n{alarms_before}\n```\n")
        blocks.append(f"- window ALARM after:\n```\n{alarms_after}\n```\n")
        blocks.append("```\n" + "\n".join(hits) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
