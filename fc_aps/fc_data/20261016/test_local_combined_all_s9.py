#!/usr/bin/env python3
"""Smoke category=all combinations on scenario9 (L1).

Cases:
  1) order + resource
  2) material + resource
  3) order + material
  4) order + material + resource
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

CHANGE_DEMAND = "FC_ALARM_QYJG_01.04.00094B_20261016_R00212"
NEW_QTY = 40
ITEM = "04.09.00289"
PO_REF = "PO_TEST_04.09.00289"
ARRIVE_LATE = "2026-10-18 08:00:00+08"
SUPPLY_QTY = 20
WIN_START = "2026-10-16 08:00:00+08"
WIN_END = "2026-10-19 08:00:00+08"
H01_CAL = "CAL_H01_CAP_TEST"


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
        "description='category=all combined smoke' WHERE name='scenario9';",
        db="ccapps0",
    )


def apply_order_change_qty() -> str:
    row = psql(
        "SELECT item_id||'|'||location_id||'|'||customer_id||'|'||"
        "to_char(due at time zone 'Asia/Shanghai','YYYY-MM-DD HH24:MI:SS')||'|'||"
        "quantity::int||'|'||priority||'|'||coalesce(category,'') "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()
    if not row:
        raise RuntimeError(f"demand not found: {CHANGE_DEMAND}")
    item, loc, cust, due, old_qty, prio, cat = row.split("|", 6)
    psql(
        f"""
        CREATE TEMP TABLE _chg_batches ON COMMIT DROP AS
          SELECT DISTINCT batch AS b FROM operationplan
          WHERE demand_id='{CHANGE_DEMAND}'
            AND batch IS NOT NULL AND batch <> '';
        CREATE TEMP TABLE _chg_orphan_roots ON COMMIT DROP AS
          SELECT DISTINCT coalesce(op.owner_id, op.reference) AS root_ref
          FROM operationplan op
          JOIN operationplanmaterial opm
            ON opm.operationplan_id = op.reference
          WHERE opm.item_id = '{item}'
            AND opm.location_id = '{loc}'
            AND opm.quantity > 0
            AND op.demand_id IS NULL
            AND op.status IN ('proposed', 'approved');
        DELETE FROM operationplan
        WHERE demand_id = '{CHANGE_DEMAND}'
           OR batch IN (SELECT b FROM _chg_batches WHERE b IS NOT NULL)
           OR reference IN (SELECT root_ref FROM _chg_orphan_roots)
           OR owner_id IN (SELECT root_ref FROM _chg_orphan_roots);
        DELETE FROM demand WHERE name='{CHANGE_DEMAND}';
        """
    )
    safe_cat = cat.replace("'", "''")
    psql(
        f"""
        INSERT INTO demand (
          name, item_id, location_id, customer_id, due, status, quantity,
          priority, category, description, lastmodified, quote_enabled
        ) VALUES (
          '{CHANGE_DEMAND}', '{item}', '{loc}', '{cust}',
          '{due}+08', 'open', {NEW_QTY}, {prio}, '{safe_cat}',
          'combined all smoke change-qty', now(), false
        );
        """
    )
    return f"order {CHANGE_DEMAND} qty {old_qty}->{NEW_QTY}"


def apply_material_delay() -> str:
    psql(
        "UPDATE buffer SET type='default', onhand=0, lastmodified=now() "
        f"WHERE item_id='{ITEM}' AND location_id='FC_FACTORY';"
    )
    psql(
        "UPDATE operationplan SET quantity=0, lastmodified=now() "
        f"WHERE reference='{ITEM} @ FC_FACTORY' AND type='STCK';"
    )
    psql(
        """
        INSERT INTO supplier (name, description, lastmodified)
        VALUES ('TEST_SUPPLIER', 'combined smoke', now())
        ON CONFLICT (name) DO UPDATE SET lastmodified=now();
        """
    )
    exists = psql(
        "SELECT count(*)::text FROM itemsupplier "
        f"WHERE item_id='{ITEM}' AND location_id='FC_FACTORY' "
        "AND supplier_id='TEST_SUPPLIER';"
    ).strip()
    if exists == "0":
        psql(
            f"""
            INSERT INTO itemsupplier (
              item_id, supplier_id, location_id, leadtime, priority, lastmodified
            ) VALUES (
              '{ITEM}', 'TEST_SUPPLIER', 'FC_FACTORY', interval '0', 1, now()
            );
            """
        )
    psql(
        f"""
        INSERT INTO operationplan (
          reference, type, status, quantity, startdate, enddate,
          item_id, location_id, supplier_id, lastmodified
        ) VALUES (
          '{PO_REF}', 'PO', 'confirmed', {SUPPLY_QTY},
          '{ARRIVE_LATE}', '{ARRIVE_LATE}', '{ITEM}', 'FC_FACTORY',
          'TEST_SUPPLIER', now()
        )
        ON CONFLICT (reference) DO UPDATE SET
          type='PO', status='confirmed', quantity={SUPPLY_QTY},
          startdate='{ARRIVE_LATE}', enddate='{ARRIVE_LATE}',
          item_id='{ITEM}', location_id='FC_FACTORY',
          supplier_id='TEST_SUPPLIER', lastmodified=now();
        """
    )
    return f"material {ITEM} PO arrive {ARRIVE_LATE} qty={SUPPLY_QTY}"


def apply_h01_zero() -> str:
    psql(
        f"""
        INSERT INTO calendar (name, defaultvalue, lastmodified)
        VALUES ('{H01_CAL}', 1, now())
        ON CONFLICT (name) DO UPDATE
          SET defaultvalue=1, lastmodified=now();
        DELETE FROM calendarbucket WHERE calendar_id='{H01_CAL}';
        INSERT INTO calendarbucket (
          calendar_id, startdate, enddate, value, priority,
          monday,tuesday,wednesday,thursday,friday,saturday,sunday,
          starttime, endtime, lastmodified
        ) VALUES (
          '{H01_CAL}', '1971-01-01', '2030-12-31', 1, 100,
          true,true,true,true,true,true,true,
          '00:00:00', '23:59:59', now()
        );
        INSERT INTO calendarbucket (
          calendar_id, startdate, enddate, value, priority,
          monday,tuesday,wednesday,thursday,friday,saturday,sunday,
          starttime, endtime, lastmodified
        ) VALUES (
          '{H01_CAL}', '{WIN_START}', '{WIN_END}', 0, 0,
          true,true,true,true,true,true,true,
          '00:00:00', '23:59:59', now()
        );
        UPDATE resource SET maximum_calendar_id='{H01_CAL}', lastmodified=now()
        WHERE name='H01';
        """
    )
    return "resource H01 window capacity=0"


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
        # Keep historical plan as local seed (do not truncate).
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


def extract_engine() -> list[str]:
    logs = sorted(
        (ROOT / "logs").glob("CCAPPS_scenario9-*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    keys = (
        "CP local reschedule (",
        "CP local material-change",
        "CP local resource-change",
        "CP local outcome",
        "CP soft preflight",
        "CP preflight",
        "Starting CP-SAT",
        "Running CP-SAT after FAS",
        "CP result validation",
        "preflight_blocked",
    )
    for path in logs[:6]:
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [ln for ln in text.splitlines() if any(k in ln for k in keys)]
        if hits:
            return [f"engine={path.name}"] + hits[:40]
    return []


CASES = [
    {
        "id": "order_resource",
        "title": "order + resource",
        "want_order": True,
        "want_material": False,
        "want_resource": True,
        "apply": lambda: [apply_order_change_qty(), apply_h01_zero()],
    },
    {
        "id": "material_resource",
        "title": "material + resource",
        "want_order": False,
        "want_material": True,
        "want_resource": True,
        "apply": lambda: [apply_material_delay(), apply_h01_zero()],
    },
    {
        "id": "order_material",
        "title": "order + material",
        "want_order": True,
        "want_material": True,
        "want_resource": False,
        "apply": lambda: [apply_order_change_qty(), apply_material_delay()],
    },
    {
        "id": "order_material_resource",
        "title": "order + material + resource",
        "want_order": True,
        "want_material": True,
        "want_resource": True,
        "apply": lambda: [
            apply_order_change_qty(),
            apply_material_delay(),
            apply_h01_zero(),
        ],
    },
]


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report = OUT / f"local_combined_all_{stamp}.md"
    lines = [f"# category=all combined smoke @ {stamp}", ""]
    ok_all = True

    for case in CASES:
        label = case["id"]
        print(f"\n===== {case['title']} =====", flush=True)
        restore_baseline()
        infos = case["apply"]()
        for info in infos:
            print(f"  apply: {info}", flush=True)

        params = {
            "plan.solver": "cp",
            "cp.baseline": "fas",
            "cp.lot_split": "0",
            "plan.lot_split": "0",
            "cp.planning_mode": "throughput",
            "cp.window_select": "1",
            "cp.horizon_days": "3",
            "cp.objective_method": "lexicographic",
            "cp.early_personnel_resource": "all",
            "cp.preflight_model": "1",
            "cp.abort_on_conflict": "1",
            "cp.preflight_seconds": "45",
            "cp.time_limit_seconds": "60",
            "cp.local_skip_supply": "1",
            "cp.local_reschedule": "1",
            "cp.local_reschedule_type": "all",
            "cp.local_reschedule_level": "1",
            "cp.local_change_rate": "1",
            "cp.local_pass_seed": "1",
            "cp.local_free_delivery_material": "1",
            "cp.local_skip_frozen_material": "1",
            "cp.local_new_demands": CHANGE_DEMAND if case["want_order"] else "",
            "cp.local_deleted_demands": CHANGE_DEMAND if case["want_order"] else "",
            "cp.local_changed_materials": ITEM if case["want_material"] else "",
            "cp.local_changed_resources": "H01" if case["want_resource"] else "",
            "cp.local_insert_candidates": "1" if case["want_order"] else "0",
        }
        set_params(**params)

        log_path = OUT / f"local_all_{label}_{stamp}.log"
        t0 = time.time()
        rc = run_plan(label, log_path)
        elapsed = time.time() - t0
        eng = extract_engine()
        joined = "\n".join(eng)
        is_all = "type=all" in joined
        entered = "CP local reschedule (" in joined
        hard_blocked = (
            "preflight_blocked" in joined or "preflight hard blocked" in joined
        )
        # Path smoke: combined mode entered and process finished.
        path_ok = rc == 0 and is_all and entered and not hard_blocked
        ok_all = ok_all and path_ok
        print(
            f"exit={rc} {elapsed:.1f}s type_all={is_all} entered={entered} "
            f"hard_blocked={hard_blocked} ok={path_ok}",
            flush=True,
        )
        for h in eng[:20]:
            print(" ", h[:240], flush=True)

        lines += [
            f"## {case['title']}",
            f"- apply: {'; '.join(infos)}",
            f"- exit={rc} elapsed={elapsed:.1f}s ok={path_ok}",
            f"- type_all={is_all} entered={entered} hard_blocked={hard_blocked}",
            f"- log=`{log_path.name}`",
            "",
            "```",
            *eng[:30],
            "```",
            "",
        ]

    lines.append(f"**PASS**={ok_all}")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nreport: {report}", flush=True)
    print(f"PASS={ok_all}", flush=True)
    raise SystemExit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
