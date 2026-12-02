#!/usr/bin/env python3
"""E2E: ready change-qty master data → POST RescheduleAPI → poll Done."""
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
OLD_QTY = 20
NEW_QTY = 40
LEVEL = os.environ.get("LOCAL_RS_LEVEL", "auto")
POLL_TIMEOUT = int(os.environ.get("LOCAL_RS_TIMEOUT", "900"))


def env_pg() -> dict:
    return {**os.environ, "PGPASSWORD": PG["password"]}


def psql(sql: str, db: str = DBNAME) -> str:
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
        ["dropdb", "-h", PG["host"], "-U", PG["user"], "--if-exists", DBNAME],
        check=True,
        env=env_pg(),
    )
    subprocess.run(
        ["createdb", "-h", PG["host"], "-U", PG["user"], "-O", "ccapps", DBNAME],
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
            DBNAME,
            "--no-owner",
            "--role=ccapps",
            str(DUMP),
        ],
        check=True,
        env=env_pg(),
    )
    psql(
        "UPDATE common_scenario SET status='In use', "
        "description='api e2e change-qty' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def prepare_change_ready() -> str:
    """Step1: master data ready — clear old plan, demand qty=NEW_QTY, same name."""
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
          '{CHANGE_DEMAND}',
          '{item}', '{loc}', '{cust}',
          '{due}+08', 'open', {NEW_QTY}, {prio}, '{safe_cat}',
          'api e2e change-qty ready', now(), false
        );
        """
    )
    after = psql(
        "SELECT name||'|qty='||quantity::int||'|ops='||"
        f"(SELECT count(*)::int FROM operationplan WHERE demand_id='{CHANGE_DEMAND}') "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()
    return f"old_qty={old_qty} after={after}"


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


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_reschedule_api_change_e2e_{stamp}.md"
    print("=== restore baseline ===", flush=True)
    restore_baseline()
    print("=== prepare change data (ready) ===", flush=True)
    prep = prepare_change_ready()
    print(prep, flush=True)

    # Solver knobs only; trigger lists come from the API body.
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

    from django.contrib.auth import get_user_model
    from django.test import RequestFactory
    from django.utils import timezone

    from ccAPPSdb.execute.models import Task
    from ccAPPSdb.execute.views import RescheduleAPI

    # Cancel leftovers
    Task.objects.using(SCENARIO).filter(
        name="runplan", finished__isnull=True
    ).exclude(status__in=("Done", "Failed", "Canceled")).update(
        status="Canceled", finished=timezone.now(), message="e2e preempt"
    )

    body = {
        "category": "order",
        "level": LEVEL,
        "new_orders": [CHANGE_DEMAND],
        "deleted_orders": [CHANGE_DEMAND],
        "constraint": "capa,mfg_lt,po_lt",
    }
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

    print("=== POST api/reschedule/ ===", flush=True)
    t0 = time.time()
    resp = RescheduleAPI(req)
    started = json.loads(resp.content.decode("utf-8"))
    print(f"HTTP {resp.status_code}: {started}", flush=True)
    if resp.status_code != 202:
        summary.write_text(
            f"# API change e2e FAIL @ {stamp}\n\n"
            f"status={resp.status_code}\n```\n{started}\n```\n",
            encoding="utf-8",
        )
        sys.exit(1)

    taskid = started["taskid"]
    final = None
    while time.time() - t0 < POLL_TIMEOUT:
        task = Task.objects.using(SCENARIO).get(id=taskid)
        print(
            f"  poll task={taskid} status={task.status} "
            f"elapsed={time.time()-t0:.0f}s",
            flush=True,
        )
        if task.status in ("Done", "Failed", "Canceled") and task.finished:
            final = {
                "status": task.status,
                "message": task.message,
                "logfile": task.logfile,
                "submitted": str(task.submitted),
                "started": str(task.started),
                "finished": str(task.finished),
            }
            break
        time.sleep(5)
    else:
        final = {"status": "timeout", "taskid": taskid}

    elapsed = time.time() - t0
    dem = snapshot()
    ops = snapshot_ops()

    hits = []
    logfile = (final or {}).get("logfile") or ""
    engine_path = None
    for path in (
        ROOT / "logs" / Path(logfile).name if logfile else None,
        Path(logfile) if logfile else None,
    ):
        if path and path.is_file():
            engine_path = path
            break
    if engine_path is None:
        cands = sorted(
            (ROOT / "logs").glob(f"CCAPPS_{SCENARIO}-*.log"),
            key=lambda p: p.stat().st_mtime,
        )
        engine_path = cands[-1] if cands else None

    if engine_path and engine_path.is_file():
        for line in engine_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if any(
                k in line
                for k in (
                    "CP local",
                    "CP result validation",
                    "local_ok",
                    "Kept CP",
                    "Rolled back",
                    "INFEASIBLE",
                    "cascade",
                )
            ):
                hits.append(line)

    outcome_lines = [h for h in hits if "CP local outcome:" in h]
    last_outcome = outcome_lines[-1] if outcome_lines else ""
    qty_ok = f"|qty={NEW_QTY}|planned={NEW_QTY}|" in dem
    # auto may restore after failed L1 then succeed on L2/L3 — judge final outcome only
    outcome_ok = (" ok" in last_outcome) and (" unresolved" not in last_outcome)
    passed = (
        (final or {}).get("status") == "Done" and qty_ok and outcome_ok
    )

    blocks = [
        f"# API e2e change-qty reschedule @ {stamp}\n",
        f"- demand: `{CHANGE_DEMAND}`\n",
        f"- quantity: {OLD_QTY} → {NEW_QTY}\n",
        f"- level: {LEVEL}\n",
        f"- prep: `{prep}`\n",
        f"- HTTP accept: `{started}`\n",
        f"- final: `{final}`\n",
        f"- elapsed: {elapsed:.1f}s\n",
        f"- pass: **{passed}** (Done + qty filled + outcome ok, no restore)\n",
        f"- engine: `{engine_path}`\n",
        f"- last outcome: `{last_outcome}`\n",
        f"- demand after:\n```\n{dem}\n```\n",
        f"- ops:\n```\n{ops or '(none)'}\n```\n",
        "hits:\n```\n" + "\n".join(hits[-40:]) + "\n```\n",
    ]
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\npass={passed} dem={dem}", flush=True)
    print(f"ops={ops}", flush=True)
    print(f"last_outcome={last_outcome}", flush=True)
    for h in hits[-25:]:
        print(" ", h[:220], flush=True)
    print(f"Summary: {summary}", flush=True)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
