#!/usr/bin/env python3
"""scenario9: reschedule smoke for mrp/fas/cp/ga with shared constraints."""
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
POLL_TIMEOUT = 600
SOLVERS = tuple(
    s.strip()
    for s in os.environ.get("S9_SOLVERS", "mrp,fas,cp,ga").split(",")
    if s.strip()
)
CONSTRAINT = "capa,mfg_lt,po_lt"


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
    psql(
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        f"WHERE datname='{DBNAME}' AND pid <> pg_backend_pid();",
        db="postgres",
    )
    time.sleep(1)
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
        "description='four-solver constraint smoke' WHERE name='scenario9';",
        db="ccapps0",
    )


def prepare_change() -> str:
    """Bump demand qty in place; keep existing proposed plans as the hot seed."""
    row = psql(
        "SELECT quantity::int||'|'||coalesce(plannedquantity,0)::int "
        f"FROM demand WHERE name='{CHANGE_DEMAND}';"
    ).strip()
    old_qty, planned = row.split("|", 1)
    psql(
        f"UPDATE demand SET quantity={NEW_QTY}, lastmodified=now() "
        f"WHERE name='{CHANGE_DEMAND}';"
    )
    ops = psql(
        f"SELECT count(*) FROM operationplan WHERE demand_id='{CHANGE_DEMAND}';"
    ).strip()
    return f"old_qty={old_qty} planned={planned} ops={ops} -> qty={NEW_QTY}"


def dem_snap(name: str) -> str:
    return psql(
        "SELECT name||'|qty='||quantity::int||'|planned='||"
        "coalesce(plannedquantity,0)::int||'|due='||due::date "
        f"FROM demand WHERE name='{name}';"
    ).strip()


def base_params() -> None:
    set_params(
        **{
            "plan.webservice": "false",
            "cp.baseline": "fas",
            "cp.lot_split": "0",
            "plan.lot_split": "0",
            "cp.planning_mode": "throughput",
            "cp.horizon_days": "3",
            "cp.objective_method": "lexicographic",
            "cp.early_personnel_resource": "all",
            "cp.local_pass_seed": "1",
            "cp.local_free_delivery_material": "1",
            "cp.local_skip_frozen_material": "1",
            "cp.local_insert_slack_seconds": "86400",
            "ga.timeout_seconds": "70",
            "ga.stagnation_limit": "5",
        }
    )


def call_api(body: dict) -> tuple[int, dict, Path | None]:
    from django.contrib.auth import get_user_model
    from django.db import connections
    from django.test import RequestFactory
    from django.utils import timezone
    from ccAPPSdb.execute.models import Task
    from ccAPPSdb.execute.views import RescheduleAPI

    for conn in connections.all():
        conn.close()

    Task.objects.using(SCENARIO).filter(
        name="runplan", finished__isnull=True
    ).exclude(status__in=("Done", "Failed", "Canceled")).update(
        status="Canceled", finished=timezone.now(), message="four-solver preempt"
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
        return resp.status_code, started, None
    taskid = started["taskid"]
    final = None
    while time.time() - t0 < POLL_TIMEOUT:
        task = Task.objects.using(SCENARIO).get(id=taskid)
        if task.status in ("Done", "Failed", "Canceled") and task.finished:
            final = {
                "status": task.status,
                "logfile": task.logfile,
                "message": (task.message or "")[:500],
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
    return resp.status_code, {**started, "final": final}, engine


def scan_log(path: Path | None) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace") if path else ""
    return {
        "constraints_line": any(
            "Constraints: capa" in ln and "mfg_lt" in ln for ln in text.splitlines()
        ),
        "plan_constraints_applied": "Plan constraints applied" in text,
        "local_mrp": "Local MRP" in text or "Supply solve skipped" in text
        and "solver=mrp" in text,
        "local_fas": "Local FAS" in text or "Plan constraints applied (FAS)" in text,
        "local_ga": "Local GA" in text or "Plan constraints applied (MRP/GA)" in text,
        "local_cp": "CP local" in text or "Starting CP-SAT" in text or "run_cp" in text,
        "local_ok_true": "local_ok=True" in text or " local_ok=true" in text.lower()
        or " ok\n" in text
        or " ok (" in text,
        "outcome_lines": [
            ln
            for ln in text.splitlines()
            if "local outcome" in ln.lower()
            or "Local MRP result" in ln
            or "Local FAS result" in ln
            or "Local GA result" in ln
            or "CP local outcome" in ln
            or "Plan constraints applied" in ln
            or "matched no root" in ln
            or "local_scope_empty" in ln
            or "local reschedule" in ln.lower()
            or ln.startswith("Constraints:")
        ][-20:],
    }


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"s9_four_solver_constraints_{stamp}.md"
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

    blocks = [
        f"# scenario9 four-solver constraint smoke @ {stamp}\n",
        f"- constraint=`{CONSTRAINT}` plantype=1 (API default)\n",
        f"- case: order change-qty auto → `{CHANGE_DEMAND}` qty={NEW_QTY}\n",
    ]
    rows = []
    for solver in SOLVERS:
        print(f"\n===== solver={solver} =====", flush=True)
        restore_baseline()
        print(prepare_change(), flush=True)
        base_params()
        body = {
            "category": "order",
            "level": "auto",
            "solver": solver,
            "constraint": CONSTRAINT,
            "new_orders": [CHANGE_DEMAND],
            "deleted_orders": [CHANGE_DEMAND],
        }
        t0 = time.time()
        code, payload, engine = call_api(body)
        elapsed = time.time() - t0
        dem = dem_snap(CHANGE_DEMAND)
        scan = scan_log(engine)
        final = (payload.get("final") or {}).get("status")
        qty_ok = f"|qty={NEW_QTY}|planned={NEW_QTY}|" in dem
        done = code == 202 and final == "Done"
        # A completed task only proves that the execution path is wired. A
        # reschedule passes when the scope is non-empty, the trigger is
        # resolved, and the changed demand quantity is fully planned.
        scope_empty = any(
            "local_scope_empty" in ln for ln in scan["outcome_lines"]
        ) or any(
            "matched no root work orders" in ln for ln in scan["outcome_lines"]
        )
        passed = done and not scope_empty and qty_ok and scan["local_ok_true"]
        row = {
            "solver": solver,
            "passed": passed,
            "done": done,
            "qty_ok": qty_ok,
            "scope_empty": scope_empty,
            "elapsed": round(elapsed, 1),
            "dem": dem,
            "final": final,
            "engine": str(engine) if engine else "",
            "scan": scan,
        }
        rows.append(row)
        print(
            f"pass={passed} done={done} qty_ok={qty_ok} "
            f"scope_empty={scope_empty} {elapsed:.1f}s dem={dem}",
            flush=True,
        )
        for ln in scan["outcome_lines"]:
            print(f"  {ln}", flush=True)
        blocks.append(
            f"\n## {solver} pass={passed} ({elapsed:.1f}s)\n"
            f"- http={code} final=`{final}` qty_ok={qty_ok} "
            f"scope_empty={scope_empty}\n"
            f"- dem=`{dem}`\n"
            f"- engine=`{engine}`\n"
            f"- outcomes:\n```\n"
            + "\n".join(scan["outcome_lines"] or ["(none)"])
            + "\n```\n"
        )

    n_pass = sum(1 for r in rows if r["passed"])
    blocks.insert(1, f"\n**{n_pass}/{len(rows)} solvers passed**\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\n{n_pass}/{len(rows)} passed → {summary}", flush=True)
    sys.exit(0 if n_pass == len(rows) else 1)


if __name__ == "__main__":
    main()
