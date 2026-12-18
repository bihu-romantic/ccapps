#!/usr/bin/env python3
"""改量: 与改优先级/增删订单同一框架 — 同一张单先删再增.

DB: DELETE ops+demand → INSERT 同名 demand (新 quantity)
Params: local_deleted_demands = local_new_demands = 该单
        insert_candidates=1, type=order, L1/L2/L3
凡「改」都走删+增，不保留旧供应树补缺口。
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
OLD_QTY = 20
NEW_QTY = 40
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
        "description='local change-qty = delete+insert same order' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def delete_then_insert_same_order() -> str:
    """同一张单: 删供应+删行，再以新 quantity 插回."""
    row = psql(
        "SELECT item_id||'|'||location_id||'|'||customer_id||'|'||"
        "to_char(due at time zone 'Asia/Shanghai','YYYY-MM-DD HH24:MI:SS')||'|'||"
        "quantity::int||'|'||priority||'|'||coalesce(category,'')||'|'||"
        "coalesce(plannedquantity,0)::int||'|'||coalesce(delay::text,'') "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()
    if not row:
        raise RuntimeError(f"demand not found: {CHANGE_DEMAND}")
    item, loc, cust, due, old_qty, prio, cat, planned, delay = row.split("|", 8)
    # MO often has no demand_id/batch (only DLVR is pegged). Also drop orphan
    # producer trees for this item@location, else 改量只补缺口、旧树残留。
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
          '{CHANGE_DEMAND}',
          '{item}', '{loc}', '{cust}',
          '{due}+08', 'open', {NEW_QTY}, {prio}, '{safe_cat}',
          'change-qty via delete+insert same order', now(), false
        );
        """
    )
    after = psql(
        "SELECT name||'|qty='||quantity::int||'|prio='||priority||'|planned='||"
        "coalesce(plannedquantity,0)::int||'|ops='||"
        f"(SELECT count(*)::int FROM operationplan WHERE demand_id='{CHANGE_DEMAND}') "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()
    return (
        f"saved=item={item} old_qty={old_qty} prio={prio} planned={planned} "
        f"delay={delay} after={after}"
    )


def snapshot() -> str:
    return psql(
        "SELECT name||'|qty='||quantity::int||'|planned='||"
        "coalesce(plannedquantity,0)::int||'|due='||due::date||"
        "'|delay='||coalesce(delay::text,'') "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()


def snapshot_ops() -> str:
    return psql(
        "SELECT type||'|qty='||quantity::int||'|'||"
        "coalesce(startdate::text,'?')||'->'||coalesce(enddate::text,'?')||"
        "'|status='||status "
        "FROM operationplan "
        f"WHERE demand_id='{CHANGE_DEMAND}' ORDER BY type, startdate, quantity;"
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
        "unlocked",
        "EXIT:",
    )
    out = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            out.append(line)
    return out


def extract_engine() -> list[str]:
    logs = sorted(
        (ROOT / "logs").glob("CCAPPS_scenario9-*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    keys = (
        "CP local reschedule (",
        "CP local outcome",
    )
    for path in logs[:8]:
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [ln for ln in text.splitlines() if any(k in ln for k in keys)]
        if hits:
            return [f"engine={path.name}"] + hits[:8]
    return []


def case_ok(dem: str, hits: list[str]) -> bool:
    """Filled to NEW_QTY and CP local_ok=True (ignore incidental overload)."""
    if f"|qty={NEW_QTY}|planned={NEW_QTY}|" not in dem:
        return False
    for line in hits:
        if "CP result validation:" in line and "local_ok=True" in line:
            return True
    return False


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_order_change_qty_{stamp}.md"
    blocks = [
        f"# scenario9 change-qty = delete+insert same order @ {stamp}\n",
        f"- demand: `{CHANGE_DEMAND}` (same name)\n",
        f"- quantity: {OLD_QTY} → {NEW_QTY}\n",
        "- path: DELETE ops+demand → INSERT same demand; "
        "`local_deleted_demands`=`local_new_demands`=该单; "
        "insert_candidates=1 (凡改都走删+增)\n",
    ]
    for level in LEVELS:
        print(f"\n===== CHANGE-QTY L{level} =====", flush=True)
        restore_baseline()
        info = delete_then_insert_same_order()
        print(info, flush=True)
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
                "cp.local_new_demands": CHANGE_DEMAND,
                "cp.local_deleted_demands": CHANGE_DEMAND,
                "cp.local_pass_seed": "1",
                "cp.local_free_delivery_material": "1",
                "cp.local_skip_frozen_material": "1",
                "cp.local_insert_slack_seconds": "86400",
                "cp.local_change_rate": "0",
                "plan.lot_split": "0",
            }
        )
        log_path = OUT / f"local_test_order_change_qty_L{level}_{stamp}.log"
        t0 = time.time()
        rc = run_plan(f"change_qty_L{level}", log_path)
        elapsed = time.time() - t0
        dem = snapshot()
        ops = snapshot_ops()
        hits = extract(log_path)
        eng = extract_engine()
        passed = case_ok(dem, hits)
        print(f"exit={rc} {elapsed:.1f}s pass={passed} dem={dem}", flush=True)
        for h in hits:
            print(" ", h, flush=True)
        for h in eng[:6]:
            print(" ", h[:220], flush=True)
        blocks.append(
            f"\n## L{level} (exit={rc}, {elapsed:.1f}s, pass={passed})\n"
        )
        blocks.append(f"- log: `{log_path.name}`\n")
        blocks.append(f"- prep: `{info}`\n")
        blocks.append(f"- demand after:\n```\n{dem}\n```\n")
        blocks.append(f"- ops:\n```\n{ops or '(none)'}\n```\n")
        blocks.append("```\n" + "\n".join(hits) + "\n```\n")
        if eng:
            blocks.append("engine:\n```\n" + "\n".join(eng) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
