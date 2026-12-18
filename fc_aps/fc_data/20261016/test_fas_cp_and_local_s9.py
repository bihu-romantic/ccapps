#!/usr/bin/env python3
"""Two-path smoke on scenario9:

  1) FAS → CP (seed continue) — hard model preflight
  2) Local reschedule (H01 window=0) — soft model preflight
"""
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
PG = {"host": "127.0.0.1", "user": "ccapps", "password": "ccapps"}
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
        "description='fas→cp + local soft smoke' WHERE name='scenario9';",
        db="ccapps0",
    )


def apply_h01_zero() -> str:
    cal = H01_CAL
    psql(
        f"""
        INSERT INTO calendar (name, defaultvalue, lastmodified)
        VALUES ('{cal}', 1, now())
        ON CONFLICT (name) DO UPDATE
          SET defaultvalue=1, lastmodified=now();
        DELETE FROM calendarbucket WHERE calendar_id='{cal}';
        INSERT INTO calendarbucket (
          calendar_id, startdate, enddate, value, priority,
          monday,tuesday,wednesday,thursday,friday,saturday,sunday,
          starttime, endtime, lastmodified
        ) VALUES (
          '{cal}', '1971-01-01', '2030-12-31', 1, 100,
          true,true,true,true,true,true,true,
          '00:00:00', '23:59:59', now()
        );
        INSERT INTO calendarbucket (
          calendar_id, startdate, enddate, value, priority,
          monday,tuesday,wednesday,thursday,friday,saturday,sunday,
          starttime, endtime, lastmodified
        ) VALUES (
          '{cal}', '{WIN_START}', '{WIN_END}', 0, 0,
          true,true,true,true,true,true,true,
          '00:00:00', '23:59:59', now()
        );
        UPDATE resource SET maximum_calendar_id='{cal}', lastmodified=now()
        WHERE name='H01';
        """
    )
    return psql(
        "SELECT name||'|cal='||coalesce(maximum_calendar_id,'') "
        "FROM resource WHERE name='H01';"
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


def extract_engine() -> list[str]:
    logs = sorted(
        (ROOT / "logs").glob("CCAPPS_scenario9-*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    keys = (
        "Starting CP-SAT on the FAS",
        "CP soft preflight",
        "CP preflight",
        "preflight hard",
        "preflight soft",
        "preflight_blocked",
        "CP local reschedule (",
        "CP local outcome",
        "solution_applied",
        "solver_no_solution",
        "Running CP-SAT after FAS",
        "SolverFAS",
    )
    for path in logs[:8]:
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [ln for ln in text.splitlines() if any(k in ln for k in keys)]
        if hits:
            return [f"engine={path.name}"] + hits[:50]
    return []


def extract_ctl(log_path: Path) -> list[str]:
    keys = (
        "CP soft preflight",
        "CP preflight",
        "Starting CP-SAT",
        "Running CP-SAT after FAS",
        "CP result validation",
        "preflight",
        "EXIT:",
    )
    out = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if any(k in line for k in keys):
            out.append(line)
    return out


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report = OUT / f"fas_cp_and_local_{stamp}.md"
    lines = [f"# FAS→CP + local soft smoke {stamp}", ""]
    ok_all = True

    # ----- 1) FAS → CP (hard) -----
    print("===== 1) FAS → CP (hard, local=0) =====", flush=True)
    restore_baseline()
    set_params(
        **{
            "plan.solver": "cp",
            "cp.baseline": "fas",
            "plan.fas_improve_seconds": "10",
            "cp.lot_split": "0",
            "plan.lot_split": "0",
            "cp.planning_mode": "throughput",
            "cp.window_select": "0",
            "cp.horizon_days": "3",
            "cp.objective_method": "lexicographic",
            "cp.lex_stages": "1",
            "cp.early_personnel_resource": "all",
            "cp.seed_mrp": "1",
            "cp.preflight_model": "1",
            "cp.abort_on_conflict": "1",
            "cp.preflight_seconds": "60",
            "cp.time_limit_seconds": "90",
            "cp.local_skip_supply": "0",
            "cp.local_reschedule": "0",
            "cp.local_reschedule_type": "",
            "cp.local_reschedule_level": "",
            "cp.local_changed_resources": "",
            "cp.local_new_demands": "",
            "cp.local_deleted_demands": "",
            "cp.local_changed_materials": "",
            "cp.local_insert_candidates": "0",
        }
    )
    log1 = OUT / f"fas_cp_hard_{stamp}.log"
    t0 = time.time()
    rc1 = run_plan("fas_cp_hard", log1)
    eng1 = extract_engine()
    ctl1 = extract_ctl(log1)
    all1 = eng1 + ctl1
    started_cp = any("Starting CP-SAT on the FAS" in x or "Running CP-SAT after FAS" in x for x in all1)
    hard_mode = not any("CP local reschedule (" in x for x in all1)
    preflight = [x for x in all1 if "CP preflight" in x]
    blocked = any("preflight hard blocked" in x or "stage=preflight_blocked" in x for x in all1)
    applied = any("solution_applied" in x or "applied=" in x for x in all1)
    print(f"exit={rc1} {time.time()-t0:.1f}s started_cp={started_cp} hard_mode={hard_mode} blocked={blocked}", flush=True)
    for h in all1[:30]:
        print(" ", h[:240], flush=True)
    path1_ok = rc1 == 0 and started_cp and hard_mode
    ok_all = ok_all and path1_ok
    lines += [
        "## 1) FAS → CP (hard)",
        f"- exit={rc1} elapsed={time.time()-t0:.1f}s ok={path1_ok}",
        f"- started_cp={started_cp} hard_mode={hard_mode} blocked={blocked} applied_hint={applied}",
        f"- log=`{log1.name}`",
        "",
        "```",
        *all1[:35],
        "```",
        "",
    ]

    # ----- 2) Local reschedule soft -----
    print("\n===== 2) Local reschedule (soft) =====", flush=True)
    restore_baseline()
    info = apply_h01_zero()
    print(f"apply H01=0: {info}", flush=True)
    set_params(
        **{
            "plan.solver": "cp",
            "cp.baseline": "fas",
            "cp.lot_split": "0",
            "plan.lot_split": "0",
            "cp.planning_mode": "throughput",
            "cp.window_select": "0",
            "cp.horizon_days": "3",
            "cp.objective_method": "lexicographic",
            "cp.lex_stages": "1",
            "cp.early_personnel_resource": "all",
            "cp.seed_mrp": "1",
            "cp.preflight_model": "1",
            "cp.abort_on_conflict": "1",
            "cp.preflight_seconds": "45",
            "cp.time_limit_seconds": "60",
            "cp.local_skip_supply": "1",
            "cp.local_reschedule": "1",
            "cp.local_reschedule_type": "resource",
            "cp.local_reschedule_level": "1",
            "cp.local_changed_resources": "H01",
            "cp.local_new_demands": "",
            "cp.local_deleted_demands": "",
            "cp.local_changed_materials": "",
            "cp.local_insert_candidates": "0",
        }
    )
    log2 = OUT / f"local_soft_{stamp}.log"
    t1 = time.time()
    rc2 = run_plan("local_soft", log2)
    eng2 = extract_engine()
    ctl2 = extract_ctl(log2)
    all2 = eng2 + ctl2
    is_local = any("CP local reschedule (" in x for x in all2)
    hard_blocked = any("preflight hard blocked" in x or "stage=preflight_blocked" in x for x in all2)
    soft_continue = (not hard_blocked) and (
        any("preflight soft (local reschedule)" in x for x in all2)
        or any("continuing with advisory seed" in x for x in all2)
        or any("continuing search" in x for x in all2)
        or any("CP local outcome" in x for x in all2)
    )
    print(
        f"exit={rc2} {time.time()-t1:.1f}s local={is_local} soft_continue={soft_continue} hard_blocked={hard_blocked}",
        flush=True,
    )
    for h in all2[:30]:
        print(" ", h[:240], flush=True)
    path2_ok = rc2 == 0 and is_local and soft_continue and not hard_blocked
    ok_all = ok_all and path2_ok
    lines += [
        "## 2) Local reschedule (soft)",
        f"- apply=`{info}`",
        f"- exit={rc2} elapsed={time.time()-t1:.1f}s ok={path2_ok}",
        f"- local={is_local} soft_continue={soft_continue} hard_blocked={hard_blocked}",
        f"- log=`{log2.name}`",
        "",
        "```",
        *all2[:35],
        "```",
        "",
        f"**PASS**={ok_all}",
    ]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nreport: {report}", flush=True)
    print(f"PASS={ok_all}", flush=True)
    if not ok_all:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
