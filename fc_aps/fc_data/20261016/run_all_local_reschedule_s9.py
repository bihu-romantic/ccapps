#!/usr/bin/env python3
"""Full local-reschedule retest suite on scenario9 (post full-capa fix)."""
from __future__ import annotations

import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/c/ccapps")
OUT = ROOT / "fc_data" / "20261016"
PY = ROOT / "venv" / "bin" / "python"

# Skip types smoke (no named seeds / full FAS) — focus on skip_supply cases.
SCRIPTS = (
    "test_local_order_insert_s9.py",
    "test_local_order_delete_s9.py",
    "test_local_order_delete_insert_s9.py",
    "test_local_order_change_qty_s9.py",
    "test_local_order_change_prio_s9.py",
    "test_local_material_supply_s9.py",
    "test_local_resource_change_s9.py",
)


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suite_log = OUT / f"local_reschedule_full_retest_{stamp}.log"
    summary = OUT / f"local_reschedule_full_retest_{stamp}.md"
    blocks = [
        f"# 重调度全量复测 @ {stamp}\n",
        "- binary: full 设备/人员/模具 Cumulative (no local skip)\n",
        "- quality gate: removed (有解+触发清掉即可)\n\n",
    ]
    rows: list[str] = []
    t_suite = time.time()
    with suite_log.open("w", encoding="utf-8") as slog:
        for name in SCRIPTS:
            script = OUT / name
            print(f"\n######## RUN {name} ########", flush=True)
            slog.write(f"\n######## {name} {datetime.now():%F %T} ########\n")
            slog.flush()
            # Drop any leftover backend holding ccapps9 before restore_baseline.
            subprocess.run(
                [
                    "psql",
                    "-h",
                    "127.0.0.1",
                    "-U",
                    "ccapps",
                    "-d",
                    "postgres",
                    "-c",
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname='ccapps9' AND pid <> pg_backend_pid();",
                ],
                env={**__import__("os").environ, "PGPASSWORD": "ccapps"},
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            t0 = time.time()
            env = {
                **__import__("os").environ,
                "LD_LIBRARY_PATH": f"{ROOT}/third_party/or-tools/lib:{ROOT}/bin:"
                + __import__("os").environ.get("LD_LIBRARY_PATH", ""),
                "PYTHONUNBUFFERED": "1",
            }
            proc = subprocess.Popen(
                [str(PY), "-u", str(script)],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=env,
            )
            chunks: list[str] = []
            assert proc.stdout is not None
            for line in proc.stdout:
                chunks.append(line)
                slog.write(line)
                slog.flush()
                print(line, end="", flush=True)
            rc = proc.wait()
            elapsed = time.time() - t0
            out = "".join(chunks)
            slog.write(f"\nSCRIPT_EXIT:{rc} elapsed={elapsed:.1f}s\n")
            slog.flush()
            print(f"## {name} exit={rc} {elapsed:.1f}s", flush=True)

            # Parse per-case lines: ===== ... ===== then exit=... pass=...
            case = None
            passes = fails = 0
            overloads = []
            for line in out.splitlines():
                m = re.match(r"=+\s*(.+?)\s*=+$", line.strip())
                if m:
                    case = m.group(1).strip()
                    continue
                if line.startswith("exit="):
                    if "pass=True" in line:
                        passes += 1
                    elif "pass=False" in line:
                        fails += 1
                    rows.append(
                        f"| `{name}` | `{case or '?'}` | {line.strip()} |"
                    )
                if "schedule_problems=" in line:
                    overloads.append(f"{case}: {line.strip()}")
            blocks.append(f"\n## `{name}` (exit={rc}, {elapsed:.1f}s)\n")
            blocks.append(f"- pass_lines≈{passes} fail_lines≈{fails}\n")
            if overloads:
                blocks.append("- overload hints:\n")
                for o in overloads[-12:]:
                    blocks.append(f"  - `{o}`\n")
            # link latest summary md written by script
            mds = sorted(OUT.glob(name.replace("test_", "").replace("_s9.py", "_") + "*.md"))
            # broader: recent md
            recent = sorted(OUT.glob("local_*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
            for md in recent[:3]:
                if md.stat().st_mtime >= t0 - 5:
                    blocks.append(f"- report: `{md.name}`\n")
                    break

    suite_elapsed = time.time() - t_suite
    blocks.insert(
        4,
        f"- suite elapsed: **{suite_elapsed/60:.1f} min**\n"
        f"- suite log: `{suite_log.name}`\n\n"
        "## Case exits\n\n"
        "| script | case | exit line |\n|--------|------|----------|\n"
        + "\n".join(rows)
        + "\n",
    )
    summary.write_text("".join(blocks), encoding="utf-8")
    print(f"\nSUITE DONE {suite_elapsed/60:.1f}min summary={summary}", flush=True)


if __name__ == "__main__":
    main()
