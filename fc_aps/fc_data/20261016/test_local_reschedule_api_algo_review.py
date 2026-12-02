#!/usr/bin/env python3
"""API-driven reschedule algorithm review on scenario9.

Cases: change-qty auto / custom(neighbors) / insert auto.
Collects engine outcomes for improvement notes.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/c/ccapps")
OUT = ROOT / "fc_data" / "20261016"
SCENARIO = "scenario9"
DBNAME = "ccapps9"
DUMP = Path("/tmp/ccapps8_baseline.dump")
PG = {"host": "127.0.0.1", "user": "ccapps", "password": "ccapps"}

CHANGE_DEMAND = "FC_ALARM_QYJG_01.04.00094B_20261016_R00212"
NEW_QTY = 40
INSERT_DEMAND = "TEST_API_INSERT_ALGO_20261030"
INSERT_ITEM = "01.04.00094B"
INSERT_QTY = 40
POLL_TIMEOUT = 600


def env_pg() -> dict:
    return {**os.environ, "PGPASSWORD": PG["password"]}


def psql(sql: str, db: str = DBNAME) -> str:
    r = subprocess.run(
        [
            "psql", "-h", PG["host"], "-U", PG["user"], "-d", db,
            "-v", "ON_ERROR_STOP=1", "-AtF", "|", "-c", sql,
        ],
        check=True, env=env_pg(), capture_output=True, text=True,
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
    # Worker/django may still hold connections briefly after Done.
    psql(
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        f"WHERE datname='{DBNAME}' AND pid <> pg_backend_pid();",
        db="postgres",
    )
    time.sleep(1)
    subprocess.run(
        ["dropdb", "-h", PG["host"], "-U", PG["user"], "--if-exists", DBNAME],
        check=True, env=env_pg(),
    )
    subprocess.run(
        ["createdb", "-h", PG["host"], "-U", PG["user"], "-O", "ccapps", DBNAME],
        check=True, env=env_pg(),
    )
    subprocess.run(
        [
            "pg_restore", "-h", PG["host"], "-U", PG["user"], "-d", DBNAME,
            "--no-owner", "--role=ccapps", str(DUMP),
        ],
        check=True, env=env_pg(),
    )
    psql(
        "UPDATE common_scenario SET status='In use', "
        "description='api algo review' WHERE name='scenario9';",
        db="ccapps0",
    )


def prepare_change() -> str:
    row = psql(
        "SELECT item_id||'|'||location_id||'|'||customer_id||'|'||"
        "to_char(due at time zone 'Asia/Shanghai','YYYY-MM-DD HH24:MI:SS')||'|'||"
        "quantity::int||'|'||priority||'|'||coalesce(category,'') "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()
    item, loc, cust, due, old_qty, prio, cat = row.split("|", 6)
    psql(
        f"""
        CREATE TEMP TABLE _chg_batches ON COMMIT DROP AS
          SELECT DISTINCT batch AS b FROM operationplan
          WHERE demand_id='{CHANGE_DEMAND}' AND batch IS NOT NULL AND batch <> '';
        CREATE TEMP TABLE _chg_orphan_roots ON COMMIT DROP AS
          SELECT DISTINCT coalesce(op.owner_id, op.reference) AS root_ref
          FROM operationplan op
          JOIN operationplanmaterial opm ON opm.operationplan_id = op.reference
          WHERE opm.item_id = '{item}' AND opm.location_id = '{loc}'
            AND opm.quantity > 0 AND op.demand_id IS NULL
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
          '{CHANGE_DEMAND}', '{item}', '{loc}', '{cust}', '{due}+08', 'open',
          {NEW_QTY}, {prio}, '{safe_cat}', 'api algo review change', now(), false
        );
        """
    )
    return f"old_qty={old_qty}"


def prepare_insert() -> None:
    psql(f"DELETE FROM operationplan WHERE demand_id='{INSERT_DEMAND}';")
    psql(f"DELETE FROM demand WHERE name='{INSERT_DEMAND}';")
    psql(
        f"""
        INSERT INTO demand (
          name, item_id, location_id, customer_id, due, status, quantity,
          priority, category, description, lastmodified, quote_enabled
        ) VALUES (
          '{INSERT_DEMAND}', '{INSERT_ITEM}', 'FC_FACTORY', 'FC_CUSTOMER',
          '2026-10-16 23:59:59+08', 'open', {INSERT_QTY}, 1, '预警',
          'api algo review insert', now(), false
        );
        """
    )


def dem_snap(name: str) -> str:
    return psql(
        "SELECT name||'|qty='||quantity::int||'|planned='||"
        "coalesce(plannedquantity,0)::int||'|due='||due::date||"
        "'|delay='||coalesce(delay::text,'') "
        f"FROM demand WHERE name='{name}';"
    ).strip()


def ops_snap(name: str) -> str:
    return psql(
        "SELECT type||'|qty='||quantity::int||'|'||"
        "coalesce(startdate::text,'?')||'->'||coalesce(enddate::text,'?')||"
        "'|status='||status FROM operationplan "
        f"WHERE demand_id='{name}' ORDER BY type, startdate;"
    ).strip()


def base_solver_params() -> None:
    set_params(
        **{
            "plan.webservice": "false",
            "cp.baseline": "fas",
            "cp.lot_split": "0",
            "cp.planning_mode": "throughput",
            "cp.window_select": "1",
            "cp.horizon_days": "3",
            "cp.objective_method": "lexicographic",
            "cp.early_personnel_resource": "all",
            "cp.local_pass_seed": "1",
            "cp.local_free_delivery_material": "1",
            "cp.local_skip_frozen_material": "1",
            "cp.local_insert_slack_seconds": "86400",
            "cp.local_change_rate": "0",
            "plan.lot_split": "0",
        }
    )


def extract_hits(path: Path) -> list[str]:
    keys = (
        "CP local custom scope",
        "CP local cascade",
        "CP local outcome",
        "CP local reschedule (",
        "CP result validation",
        "Kept CP",
        "Rolled back",
        "schedule_problems",
        "escalating",
        "level=2 adds no",
        "selected level=3",
        "soft preflight",
        "Can't create operationplan",
    )
    hits = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            hits.append(line)
    return hits


def call_api(body: dict) -> tuple[int, dict, float, Path | None]:
    from django.contrib.auth import get_user_model
    from django.db import connections
    from django.test import RequestFactory
    from django.utils import timezone
    from ccAPPSdb.execute.models import Task
    from ccAPPSdb.execute.views import RescheduleAPI

    # dropdb/terminate closes pooled connections — reopen cleanly.
    for conn in connections.all():
        conn.close()

    Task.objects.using(SCENARIO).filter(
        name="runplan", finished__isnull=True
    ).exclude(status__in=("Done", "Failed", "Canceled")).update(
        status="Canceled", finished=timezone.now(), message="algo review preempt"
    )

    user = get_user_model().objects.using("default").filter(is_superuser=True).first()
    rf = RequestFactory()
    req = rf.post(
        f"/{SCENARIO}/execute/api/reschedule/",
        data=json.dumps(body),
        content_type="application/json",
    )
    req.user = user
    req.database = SCENARIO
    req.prefix = f"/{SCENARIO}"
    t0 = time.time()
    resp = RescheduleAPI(req)
    started = json.loads(resp.content.decode("utf-8"))
    if resp.status_code != 202:
        return resp.status_code, started, time.time() - t0, None
    taskid = started["taskid"]
    final = None
    while time.time() - t0 < POLL_TIMEOUT:
        task = Task.objects.using(SCENARIO).get(id=taskid)
        if task.status in ("Done", "Failed", "Canceled") and task.finished:
            final = {
                "status": task.status,
                "logfile": task.logfile,
                "message": task.message,
            }
            break
        time.sleep(3)
    else:
        final = {"status": "timeout"}
    engine = None
    if final and final.get("logfile"):
        p = ROOT / "logs" / Path(final["logfile"]).name
        if p.is_file():
            engine = p
    return resp.status_code, {**started, "final": final}, time.time() - t0, engine


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_reschedule_api_algo_review_{stamp}.md"

    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
    os.environ["POSTGRES_HOST"] = PG["host"]
    os.environ["POSTGRES_USER"] = PG["user"]
    os.environ["POSTGRES_PASSWORD"] = PG["password"]
    os.environ["CCAPPS_WEBSERVICE"] = "false"
    os.environ["supply_plan_end"] = "2026-10-30T00:00:00"
    os.environ["LD_LIBRARY_PATH"] = (
        f"{ROOT}/third_party/or-tools/lib:{ROOT}/bin:"
        + os.environ.get("LD_LIBRARY_PATH", "")
    )
    import django

    django.setup()

    cases = [
        {
            "id": "change_auto",
            "prep": "change",
            "body": {
                "category": "order",
                "level": "auto",
                "new_orders": [CHANGE_DEMAND],
                "deleted_orders": [CHANGE_DEMAND],
            },
            "demand": CHANGE_DEMAND,
            "expect_qty": NEW_QTY,
        },
        {
            "id": "change_custom_neighbors",
            "prep": "change",
            "body": {
                "category": "order",
                "level": "custom",
                "scope_base": "1",
                "relax": ["neighbors"],
                "new_orders": [CHANGE_DEMAND],
                "deleted_orders": [CHANGE_DEMAND],
            },
            "demand": CHANGE_DEMAND,
            "expect_qty": NEW_QTY,
        },
        {
            "id": "insert_auto",
            "prep": "insert",
            "body": {
                "category": "order",
                "level": "auto",
                "new_orders": [INSERT_DEMAND],
            },
            "demand": INSERT_DEMAND,
            "expect_qty": INSERT_QTY,
        },
    ]

    blocks = [f"# API reschedule algorithm review @ {stamp}\n"]
    results = []

    for case in cases:
        print(f"\n===== {case['id']} =====", flush=True)
        restore_baseline()
        if case["prep"] == "change":
            print(prepare_change(), flush=True)
        else:
            prepare_insert()
        base_solver_params()
        code, payload, elapsed, engine = call_api(case["body"])
        dem = dem_snap(case["demand"])
        ops = ops_snap(case["demand"])
        hits = extract_hits(engine) if engine else []
        outcomes = [h for h in hits if "CP local outcome:" in h]
        last_outcome = outcomes[-1] if outcomes else ""
        validations = [h for h in hits if "CP result validation:" in h]
        last_val = validations[-1] if validations else ""
        qty = case["expect_qty"]
        qty_ok = f"|qty={qty}|planned={qty}|" in dem
        on_time = "|delay=00:00:00" in dem or dem.endswith("|delay=")
        outcome_ok = " ok" in last_outcome and " unresolved" not in last_outcome
        local_ok = "local_ok=True" in last_val
        passed = (
            code == 202
            and (payload.get("final") or {}).get("status") == "Done"
            and qty_ok
            and outcome_ok
        )
        row = {
            "id": case["id"],
            "passed": passed,
            "elapsed": round(elapsed, 1),
            "dem": dem,
            "on_time": on_time,
            "last_outcome": last_outcome,
            "last_val": last_val,
            "engine": str(engine) if engine else "",
            "hits": hits,
            "http": code,
            "trigger": payload.get("trigger"),
        }
        results.append(row)
        print(
            f"pass={passed} {elapsed:.1f}s dem={dem}\n  {last_outcome}\n  {last_val}",
            flush=True,
        )
        blocks.append(f"\n## {case['id']} pass={passed} ({elapsed:.1f}s)\n")
        blocks.append(f"- trigger: `{payload.get('trigger')}`\n")
        blocks.append(f"- final: `{(payload.get('final') or {})}`\n")
        blocks.append(f"- demand: `{dem}`\n")
        blocks.append(f"- ops:\n```\n{ops or '(none)'}\n```\n")
        blocks.append(f"- last outcome: `{last_outcome}`\n")
        blocks.append(f"- last validation: `{last_val}`\n")
        blocks.append("hits:\n```\n" + "\n".join(hits[-30:]) + "\n```\n")

    # Improvement notes from observed runs
    notes = [
        "\n## Algorithm observations / improvement candidates\n",
    ]
    change_auto = next((r for r in results if r["id"] == "change_auto"), None)
    change_custom = next((r for r in results if r["id"] == "change_custom_neighbors"), None)
    insert_auto = next((r for r in results if r["id"] == "insert_auto"), None)

    if change_auto:
        notes.append(
            f"- **change auto**: pass={change_auto['passed']}, "
            f"on_time={change_auto['on_time']}, "
            f"`{change_auto['last_outcome']}`\n"
        )
        if any("cascade" in h and "level 1" in h for h in change_auto["hits"]):
            notes.append(
                "- L1 often **unresolved (named_late)** then cascade→L2. "
                "L1 movable set is too tight for mid-window qty bump; "
                "consider seed-aware auto start (skip L1 when insert/change "
                "candidate duration cannot fit after frozen occupancy), or "
                "soft-pass L1 when incomplete=0 but named_late with expand-horizon.\n"
            )
    if change_custom:
        notes.append(
            f"- **change custom(neighbors)**: pass={change_custom['passed']}, "
            f"`{change_custom['last_outcome']}`\n"
        )
        if any("custom scope" in h for h in change_custom["hits"]):
            notes.append(
                "- custom→level mapping logged; verify it avoided useless L1 attempt "
                "(fixed custom does **not** cascade — one shot only).\n"
            )
        else:
            notes.append(
                "- custom scope log line missing — check env wiring "
                "`CP_LOCAL_SCOPE_*`.\n"
            )
    if insert_auto:
        notes.append(
            f"- **insert auto**: pass={insert_auto['passed']}, "
            f"on_time={insert_auto['on_time']}, "
            f"`{insert_auto['last_outcome']}`\n"
        )

    notes.append(
        "- Shared findings across API runs:\n"
        "  1. Import still logs `Can't create operationplan` (2×) — noisy / possible "
        "orphan refs; clean baseline or harden importer.\n"
        "  2. Soft preflight always lists incomplete UNIN fillers; diagnostic OK but "
        "can inflate perceived conflict.\n"
        "  3. `window`/`all` both map to L3 today — fine as 预留; later split "
        "`window` = unlock in-window non-seeds without full global.\n"
        "  4. Order `local_ok` ignores incidental window_late on non-named demands "
        "when namedNew non-empty — intentional, but API response could surface "
        "`window_late` for ops visibility.\n"
        "  5. Fixed `custom` has no auto-upgrade; document or add "
        "`level=custom_auto` that cascades from resolved base.\n"
        "  6. After failed fixed L1, leftover DLVR at horizon edge can remain if "
        "export runs post-restore — watch planned/delay when outcome unresolved.\n"
    )
    blocks.extend(notes)
    n_pass = sum(1 for r in results if r["passed"])
    blocks.insert(1, f"\n**{n_pass}/{len(results)} cases passed**\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\n{n_pass}/{len(results)} passed → {summary}", flush=True)
    sys.exit(0 if n_pass == len(results) else 1)


if __name__ == "__main__":
    main()
