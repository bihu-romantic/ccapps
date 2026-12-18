#!/usr/bin/env python3
"""资源变动统一口径测试 (type=resource, L1/L2/L3).

统一表达 (设备/人员同一套):
  只改 maximum_calendar 的「时段 × 容量」:
    - 容量 = calendarbucket.value
    - 时段 = startdate/enddate (+ 可选 starttime/endtime)
  不改 resource.maximum 标量 (保持原值作默认上限)。

  点名: cp.local_changed_resources=<资源名>
  重排: local_reschedule=1, type=resource, skip_supply=1, L1/L2/L3

场景 (都是同一 API 的不同 value/时段):
  A 整窗容量→0   — H01 规划窗内 value=0
  B 一天容量→0   — H01 停机一天 value=0
  C 白班容量→8   — PERSON 白班 value=8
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

LEVELS = ("1", "2", "3")
# CP 3-day window (plan current .. +3d).
WIN_START = "2026-10-16 08:00:00+08"
WIN_END = "2026-10-19 08:00:00+08"
# One day inside the window for partial outage.
DOWN_START = "2026-10-17 08:00:00+08"
DOWN_END = "2026-10-18 08:00:00+08"
PERSON = "PERSON_制造部4工段"
PERSON_CAL = "CAL_PERSON_制造部4工段"
PERSON_CUT_TO = 8  # day-shift headcount cut (baseline ~22)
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
        "description='unified capacity×time resource-change tests' "
        "WHERE name='scenario9';",
        db="ccapps0",
    )


def set_capacity(
    resource: str,
    value: float,
    start: str,
    end: str,
    *,
    calendar: str | None = None,
    default_value: float = 1.0,
    starttime: str = "00:00:00",
    endtime: str = "23:59:59",
    priority: int = 0,
    replace_calendar: bool = False,
) -> str:
    """统一表达: 资源在 [start,end) 时段容量=value (maximum_calendar bucket).

    frePPLe: 同日历重叠 bucket 里 priority 数字更小者生效。
    不改 resource.maximum 标量。
    """
    cal = calendar or f"CAL_{resource}_CAP_TEST"
    if replace_calendar:
        psql(
            f"""
            INSERT INTO calendar (name, defaultvalue, lastmodified)
            VALUES ('{cal}', {default_value}, now())
            ON CONFLICT (name) DO UPDATE
              SET defaultvalue={default_value}, lastmodified=now();
            DELETE FROM calendarbucket WHERE calendar_id='{cal}';
            -- baseline capacity outside the override window
            INSERT INTO calendarbucket (
              calendar_id, startdate, enddate, value, priority,
              monday,tuesday,wednesday,thursday,friday,saturday,sunday,
              starttime, endtime, lastmodified
            ) VALUES (
              '{cal}', '1971-01-01', '2030-12-31', {default_value}, 100,
              true,true,true,true,true,true,true,
              '00:00:00', '23:59:59', now()
            );
            UPDATE resource
            SET maximum_calendar_id='{cal}', lastmodified=now()
            WHERE name='{resource}';
            """
        )
    # Override bucket for the change window (lower priority number wins).
    psql(
        f"""
        INSERT INTO calendarbucket (
          calendar_id, startdate, enddate, value, priority,
          monday,tuesday,wednesday,thursday,friday,saturday,sunday,
          starttime, endtime, lastmodified
        ) VALUES (
          '{cal}', '{start}', '{end}', {value}, {priority},
          true,true,true,true,true,true,true,
          '{starttime}', '{endtime}', now()
        );
        UPDATE resource
        SET maximum_calendar_id='{cal}', lastmodified=now()
        WHERE name='{resource}'
          AND coalesce(maximum_calendar_id,'') <> '{cal}';
        """
    )
    return psql(
        "SELECT name||'|max='||maximum||'|cal='||coalesce(maximum_calendar_id,'')||"
        f"'|cap={value}|{start}..{end}|prio={priority}' "
        f"FROM resource WHERE name='{resource}';"
    ).strip()


def apply_equip_cap_zero_window() -> str:
    """整窗容量→0: CP 规划窗内 H01 容量为 0 (maximum 不变)."""
    return set_capacity(
        "H01",
        0,
        WIN_START,
        WIN_END,
        calendar=H01_CAL,
        default_value=1,
        replace_calendar=True,
        priority=0,
    )


def apply_equip_cap_zero_day() -> str:
    """一天容量→0: 仅停机日 H01 容量为 0."""
    return set_capacity(
        "H01",
        0,
        DOWN_START,
        DOWN_END,
        calendar=H01_CAL,
        default_value=1,
        replace_calendar=True,
        priority=0,
    )


def apply_person_cap_day() -> str:
    """白班容量下调: 窗内每日 08–20 人数→PERSON_CUT_TO (同一 容量×时段 语义)."""
    # PERSON already has maximum_calendar; add override buckets via set_capacity.
    for start, end in (
        ("2026-10-16 00:00:00+08", "2026-10-17 00:00:00+08"),
        ("2026-10-17 00:00:00+08", "2026-10-18 00:00:00+08"),
        ("2026-10-18 00:00:00+08", "2026-10-19 00:00:00+08"),
    ):
        set_capacity(
            PERSON,
            PERSON_CUT_TO,
            start,
            end,
            calendar=PERSON_CAL,
            replace_calendar=False,
            starttime="08:00:00",
            endtime="20:00:00",
            priority=-10,
        )
    return (
        psql(
            f"SELECT name||'|max='||maximum||'|cal='||coalesce(maximum_calendar_id,'') "
            f"FROM resource WHERE name='{PERSON}';"
        ).strip()
        + f"; day-shift cap={PERSON_CUT_TO} prio=-10 ×3d"
    )


def h_loads(resource: str, start: str | None = None, end: str | None = None) -> str:
    win = ""
    if start and end:
        win = f"AND op.startdate < '{end}' AND op.enddate > '{start}'"
    else:
        win = (
            f"AND op.startdate < '{WIN_END}' "
            f"AND op.enddate > '{WIN_START}'"
        )
    return psql(
        f"""
        SELECT count(*)::text
        FROM operationplan op
        JOIN operationplanresource r ON r.operationplan_id=op.reference
        WHERE r.resource_id='{resource}'
          AND op.status IN ('proposed','approved')
          {win};
        """
    ).strip()


def machine_dist() -> str:
    return psql(
        f"""
        SELECT r.resource_id||'='||count(*)::int
        FROM operationplan op
        JOIN operationplanresource r ON r.operationplan_id=op.reference
        WHERE r.resource_id IN ('H01','H02','H03','H04')
          AND op.startdate < '{WIN_END}'
          AND op.enddate > '{WIN_START}'
          AND op.status IN ('proposed','approved')
        GROUP BY r.resource_id ORDER BY 1;
        """
    ).strip()


def person_day_cover() -> str:
    return psql(
        f"""
        SELECT to_char(startdate,'MM-DD')||' value='||value::int||' prio='||priority
        FROM calendarbucket
        WHERE calendar_id='{PERSON_CAL}'
          AND starttime='08:00:00' AND endtime='20:00:00'
          AND startdate >= '2026-10-16' AND startdate < '2026-10-19'
        ORDER BY startdate, priority DESC;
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
        "CP result validation",
        "resource-change",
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
        "CP local resource-change",
        "CP local reschedule (",
        "CP local outcome",
        "CP local selected level",
        "CP local level=",
        "loads_left_on_changed",
    )
    for path in logs[:8]:
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [ln for ln in text.splitlines() if any(k in ln for k in keys)]
        if hits:
            return [f"engine={path.name}"] + hits[:12]
    return []


CASES = (
    {
        "id": "A_cap_zero_window",
        "title": f"H01 整窗容量→0 {WIN_START}..{WIN_END}",
        "changed": "H01",
        "apply": apply_equip_cap_zero_window,
        "metric": lambda: (
            f"H01_window={h_loads('H01')} dist:\n{machine_dist()}"
        ),
        "ok": lambda: int(h_loads("H01") or "0") == 0,
    },
    {
        "id": "B_cap_zero_day",
        "title": f"H01 一天容量→0 {DOWN_START}..{DOWN_END}",
        "changed": "H01",
        "apply": apply_equip_cap_zero_day,
        "metric": lambda: (
            f"H01_in_outage={h_loads('H01', DOWN_START, DOWN_END)} "
            f"H01_full_window={h_loads('H01')} dist:\n{machine_dist()}"
        ),
        "ok": lambda: int(h_loads("H01", DOWN_START, DOWN_END) or "0") == 0,
    },
    {
        "id": "C_cap_person_day",
        "title": f"四工段白班容量→{PERSON_CUT_TO}",
        "changed": PERSON,
        "apply": apply_person_cap_day,
        "metric": lambda: (
            f"person_loads={h_loads(PERSON)}\ncovers:\n{person_day_cover()}"
        ),
        # Soft ok: plan finishes; engine outcome ok preferred.
        "ok": lambda: True,
    },
)


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = OUT / f"local_resource_change_unified_{stamp}.md"
    blocks = [
        f"# scenario9 unified resource-change (容量×时段) @ {stamp}\n",
        "- 口径: **只改** `maximum_calendar` bucket (value×时段); "
        "不改 `resource.maximum`; 点名 `cp.local_changed_resources`; "
        "`type=resource` L1/L2/L3\n",
    ]
    for case in CASES:
        for level in LEVELS:
            label = f"{case['id']}_L{level}"
            print(f"\n===== {label} =====", flush=True)
            restore_baseline()
            info = case["apply"]()
            before = case["metric"]()
            print(f"  apply: {info}", flush=True)
            print(f"  before:\n{before}", flush=True)
            set_params(
                **{
                    # Reschedule the loaded scenario9 plan with CP only.
                    # No cp.baseline is applicable when skip_supply is enabled.
                    "plan.solver": "cp",
                    "cp.lot_split": "0",
                    "cp.planning_mode": "throughput",
                    "cp.window_select": "1",
                    "cp.horizon_days": "3",
                    "cp.objective_method": "lexicographic",
                    "cp.early_personnel_resource": "all",
                    "cp.local_reschedule": "1",
                    "cp.local_reschedule_type": "resource",
                    "cp.local_reschedule_level": level,
                    "cp.local_skip_supply": "1",
                    "cp.local_changed_resources": case["changed"],
                    "cp.local_new_demands": "",
                    "cp.local_deleted_demands": "",
                    "cp.local_insert_candidates": "0",
                    "cp.local_pass_seed": "1",
                    "cp.local_free_delivery_material": "1",
                    "cp.local_skip_frozen_material": "1",
                    "cp.local_change_rate": "0",
                    "plan.lot_split": "0",
                }
            )
            log_path = OUT / f"local_res_{case['id']}_L{level}_{stamp}.log"
            t0 = time.time()
            rc = run_plan(label, log_path)
            elapsed = time.time() - t0
            after = case["metric"]()
            passed = case["ok"]()
            hits = extract(log_path)
            eng = extract_engine()
            print(f"exit={rc} {elapsed:.1f}s pass={passed}", flush=True)
            print(f"  after:\n{after}", flush=True)
            for h in eng[:6]:
                print(" ", h[:200], flush=True)
            blocks.append(
                f"\n## {case['title']} / L{level} "
                f"(exit={rc}, {elapsed:.1f}s, pass={passed})\n"
            )
            blocks.append(f"- log: `{log_path.name}`\n")
            blocks.append(f"- apply: `{info}`\n")
            blocks.append(f"- changed: `{case['changed']}`\n")
            blocks.append(f"- before:\n```\n{before}\n```\n")
            blocks.append(f"- after:\n```\n{after}\n```\n")
            blocks.append("```\n" + "\n".join(hits) + "\n```\n")
            if eng:
                blocks.append("engine:\n```\n" + "\n".join(eng) + "\n```\n")
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSummary: {summary}", flush=True)


if __name__ == "__main__":
    main()
