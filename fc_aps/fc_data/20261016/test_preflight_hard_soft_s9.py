#!/usr/bin/env python3
"""Smoke: model-preflight hard (seed continue) vs soft (local reschedule).

Setup: restore scenario9 baseline, set H01 capacity=0 in the CP window so the
loaded seed is CP-infeasible on that equipment.

  A) local_reschedule=0  → hard: stage=preflight_blocked + conflict lines
  B) local_reschedule=1  → soft: conflict logged, search continues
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
        "description='preflight hard/soft smoke' WHERE name='scenario9';",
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
        UPDATE resource
        SET maximum_calendar_id='{cal}', lastmodified=now()
        WHERE name='H01';
        """
    )
    return psql(
        "SELECT name||'|cal='||coalesce(maximum_calendar_id,'') "
        "FROM resource WHERE name='H01';"
    ).strip()


def common_cp_params(*, local: bool) -> dict:
    p = {
        "plan.solver": "cp",
        "cp.baseline": "fas",
        "cp.lot_split": "0",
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
        "cp.local_insert_candidates": "0",
        "cp.local_new_demands": "",
        "cp.local_deleted_demands": "",
        "cp.local_changed_materials": "",
        "plan.lot_split": "0",
    }
    if local:
        p.update(
            {
                "cp.local_reschedule": "1",
                "cp.local_reschedule_type": "resource",
                "cp.local_reschedule_level": "1",
                "cp.local_changed_resources": "H01",
            }
        )
    else:
        p.update(
            {
                "cp.local_reschedule": "0",
                "cp.local_reschedule_type": "",
                "cp.local_reschedule_level": "",
                "cp.local_changed_resources": "",
            }
        )
    return p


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
        "CP preflight",
        "CP result validation",
        "preflight_blocked",
        "preflight hard",
        "preflight soft",
        "conflict",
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
        "CP preflight",
        "preflight_blocked",
        "CP soft preflight",
        "CP local reschedule (",
        "CP local outcome",
        "solution_applied",
    )
    for path in logs[:6]:
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [ln for ln in text.splitlines() if any(k in ln for k in keys)]
        if hits:
            return [f"engine={path.name}"] + hits[:40]
    return []


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report = OUT / f"preflight_hard_soft_{stamp}.md"
    lines = [
        f"# preflight hard/soft smoke {stamp}",
        "",
        "H01 window capacity → 0; skip-supply CP on loaded baseline.",
        "",
    ]
    print("restore baseline…", flush=True)
    restore_baseline()
    info = apply_h01_zero()
    print(f"apply H01=0: {info}", flush=True)
    lines.append(f"- apply: `{info}`")
    lines.append("")

    # A: hard seed continue
    print("\n===== A hard seed-continue =====", flush=True)
    set_params(**common_cp_params(local=False))
    log_a = OUT / f"preflight_hard_A_{stamp}.log"
    t0 = time.time()
    rc_a = run_plan("hard_seed", log_a)
    eng_a = extract_engine()
    hits_a = extract(log_a)
    hard_ok = any("preflight hard blocked" in x for x in eng_a + hits_a) or any(
        "preflight_blocked" in x for x in eng_a + hits_a
    )
    conflict_ok = any(
        re.search(
            r"CP preflight solver conflicts:|solution_info=|num_conflicts=",
            x,
        )
        for x in eng_a + hits_a
    )
    print(f"exit={rc_a} {time.time()-t0:.1f}s hard_block={hard_ok} conflicts={conflict_ok}", flush=True)
    for h in (eng_a + hits_a)[:25]:
        print(" ", h[:240], flush=True)
    lines += [
        "## A hard (seed continue, local=0)",
        f"- exit={rc_a} elapsed={time.time()-t0:.1f}s",
        f"- hard_block={hard_ok} conflict_lines={conflict_ok}",
        f"- log=`{log_a.name}`",
        "",
        "```",
        *(eng_a + hits_a)[:30],
        "```",
        "",
    ]

    # B: soft local reschedule (same DB / H01=0)
    print("\n===== B soft reschedule =====", flush=True)
    set_params(**common_cp_params(local=True))
    log_b = OUT / f"preflight_soft_B_{stamp}.log"
    t1 = time.time()
    rc_b = run_plan("soft_local", log_b)
    eng_b = extract_engine()
    hits_b = extract(log_b)
    hard_blocked_b = any(
        "preflight hard blocked" in x or "stage=preflight_blocked" in x
        for x in eng_b + hits_b
    )
    soft_ok = (not hard_blocked_b) and any(
        "preflight soft (local reschedule)" in x
        or "continuing with advisory seed" in x
        or "continuing search" in x
        or "CP local outcome" in x
        for x in eng_b + hits_b
    )
    continued = soft_ok
    print(
        f"exit={rc_b} {time.time()-t1:.1f}s soft_ok={soft_ok} "
        f"hard_blocked={hard_blocked_b}",
        flush=True,
    )
    for h in (eng_b + hits_b)[:25]:
        print(" ", h[:240], flush=True)
    lines += [
        "## B soft (local reschedule=1)",
        f"- exit={rc_b} elapsed={time.time()-t1:.1f}s",
        f"- soft_ok={soft_ok} hard_blocked={hard_blocked_b}",
        f"- log=`{log_b.name}`",
        "",
        "```",
        *(eng_b + hits_b)[:30],
        "```",
        "",
        f"**PASS**={hard_ok and conflict_ok and soft_ok}",
    ]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nreport: {report}", flush=True)
    if not (hard_ok and conflict_ok and soft_ok):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
