#!/usr/bin/env python3
"""Write scenario7 FAS vs CP不拆单 Chinese docx + export detail HTML."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, Cm

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
JSON_PATH = OUT / "s7_fas_cp_all_ws_20261026_190709.json"
DOCX_PATH = OUT / "场景7_全工段算法对比报告_20261026.docx"
HTML_CP = OUT / "场景7_CP不拆单_订单设备人员模具排产结果.html"
HTML_FAS = OUT / "场景7_FAS_订单设备人员模具排产结果.html"
WS_SHORT = {
    "PERSON_制造部1工段": "1工段",
    "PERSON_制造部2工段": "2工段",
    "PERSON_制造部3工段": "3工段",
    "PERSON_制造部4工段": "4工段",
    "PERSON_制造部5工段": "5工段",
}
DAY_LABEL = {
    "2026-10-16": "10/16",
    "2026-10-17": "10/17",
    "2026-10-18": "10/18",
}


def _set_run_font(run, size=11, bold=False):
    run.font.size = Pt(size)
    run.bold = bold
    run.font.name = "Microsoft YaHei"
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        _set_run_font(run, size=16 if level == 1 else 13, bold=True)
    return p


def add_para(doc, text, size=11, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    _set_run_font(run, size=size, bold=bold)
    return p


def fill_table(table, rows):
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            table.cell(i, j).text = ""
            p = table.cell(i, j).paragraphs[0]
            run = p.add_run(str(cell))
            _set_run_font(run, size=10, bold=(i == 0))
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT


def workshop_day_matrix(m: dict) -> list[list[str]]:
    days = ["2026-10-16", "2026-10-17", "2026-10-18"]
    header = ["工段", "10/16", "10/17", "10/18", "3日合计"]
    rows = [header]
    by = m.get("util_days_by_workshop") or {}
    for full, short in WS_SHORT.items():
        day_map = {r["d"]: r for r in by.get(full, [])}
        cells = [short]
        for d in days:
            r = day_map.get(d) or {}
            util = r.get("util")
            load = r.get("load_h")
            avail = r.get("avail_h")
            if util is None:
                cells.append("—")
            else:
                cells.append(f"{util:.1f}%\n({load:.0f}/{avail:.0f}h)")
        w = (m.get("util_by_workshop") or {}).get(full) or {}
        cells.append(
            f"{float(w.get('util_3d') or 0):.1f}%\n"
            f"({float(w.get('load_h') or 0):.0f}/{float(w.get('avail_h') or 0):.0f}h)"
        )
        rows.append(cells)
    # all-workshop day row
    day_all = {r["d"]: r for r in m.get("util_days") or []}
    cells = ["全工段"]
    for d in days:
        r = day_all.get(d) or {}
        cells.append(
            f"{float(r.get('util') or 0):.1f}%\n"
            f"({float(r.get('load_h') or 0):.0f}/{float(r.get('avail_h') or 0):.0f}h)"
        )
    cells.append(
        f"{float(m.get('util_3d') or 0):.1f}%\n"
        f"({float(m.get('load_h_3d') or 0):.0f}/{float(m.get('avail_h_3d') or 0):.0f}h)"
    )
    rows.append(cells)
    return rows


def write_docx(metrics: list[dict], path: Path) -> None:
    by = {m["label"]: m for m in metrics}
    fas = by["FAS"]
    cp = by["CP不拆单"]
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(2)
        section.right_margin = Cm(2)

    add_heading(doc, "场景7 全工段算法对比报告", 1)
    add_para(
        doc,
        "对比方案：FAS（基线）与 CP不拆单（plan.lot_split=0，cp.lot_split=0）。"
        "人员出勤按人数表：四工段白班22 / 夜班25。指标口径：延期=pegged MO完工 vs 交期；"
        "利用率=PERSON_1～5 在 2026-10-16 08:00～10-19 08:00 的人时负荷/可用。"
        "本文不采用窗口齐套率作为对比主指标。",
    )
    add_para(
        doc,
        f"数据文件：{JSON_PATH.name}；详细排产见同目录 HTML。",
        size=10,
    )

    add_heading(doc, "1. 总览对比", 2)
    t = doc.add_table(rows=3, cols=3)
    t.style = "Table Grid"
    fill_table(
        t,
        [
            ["指标", "FAS", "CP不拆单"],
            [
                "预警延期率",
                f"{fas['alarm_late_rate']:.1f}%（{fas['alarm_late']}/{fas['alarm_full']}）",
                f"{cp['alarm_late_rate']:.1f}%（{cp['alarm_late']}/{cp['alarm_full']}）",
            ],
            [
                "全工段3日利用率",
                f"{fas['util_3d']:.1f}%（{fas['load_h_3d']:.0f}/{fas['avail_h_3d']:.0f}h）",
                f"{cp['util_3d']:.1f}%（{cp['load_h_3d']:.0f}/{cp['avail_h_3d']:.0f}h）",
            ],
        ],
    )
    add_para(
        doc,
        "结论：CP不拆单显著压低预警延期（24.6%→1.9%），全工段利用率基本持平（81.0%→80.8%）。",
    )

    add_heading(doc, "2. 全工段分日利用率", 2)
    t = doc.add_table(rows=3, cols=4)
    t.style = "Table Grid"
    fill_table(
        t,
        [
            ["方案", "10/16", "10/17", "10/18"],
            [
                "FAS",
                *[f"{r['util']:.1f}%" for r in fas["util_days"]],
            ],
            [
                "CP不拆单",
                *[f"{r['util']:.1f}%" for r in cp["util_days"]],
            ],
        ],
    )

    add_heading(doc, "3. FAS：分工段 × 分日利用率", 2)
    add_para(doc, "单元格为利用率%，括号内为人时 负荷/可用。", size=10)
    matrix = workshop_day_matrix(fas)
    t = doc.add_table(rows=len(matrix), cols=len(matrix[0]))
    t.style = "Table Grid"
    fill_table(t, matrix)

    add_heading(doc, "4. CP不拆单：分工段 × 分日利用率", 2)
    add_para(doc, "单元格为利用率%，括号内为人时 负荷/可用。", size=10)
    matrix = workshop_day_matrix(cp)
    t = doc.add_table(rows=len(matrix), cols=len(matrix[0]))
    t.style = "Table Grid"
    fill_table(t, matrix)

    add_heading(doc, "5. 分工段 3 日利用率对照", 2)
    t = doc.add_table(rows=6, cols=3)
    t.style = "Table Grid"
    rows = [["工段", "FAS", "CP不拆单"]]
    for full, short in WS_SHORT.items():
        a = fas["util_by_workshop"][full]
        b = cp["util_by_workshop"][full]
        rows.append(
            [
                short,
                f"{a['util_3d']:.1f}%（{a['load_h']:.0f}/{a['avail_h']:.0f}h）",
                f"{b['util_3d']:.1f}%（{b['load_h']:.0f}/{b['avail_h']:.0f}h）",
            ]
        )
    fill_table(t, rows)

    add_heading(doc, "6. 详细结果文件", 2)
    add_para(doc, f"· FAS 详细排产：{HTML_FAS.name}")
    add_para(doc, f"· CP不拆单 详细排产：{HTML_CP.name}")
    add_para(
        doc,
        "HTML 含订单 / 设备 / 人员 / 模具页签，可搜索筛选，离线可打开。",
        size=10,
    )

    doc.save(path)
    print(f"DOCX={path}", flush=True)


def export_html(label: str, out_path: Path) -> None:
    cmd = [
        str(ROOT / "venv/bin/python"),
        str(ROOT / "scripts/export_schedule_html.py"),
        "--database=ccapps7",
        f"--scenario=场景7_{label}",
        f"--output={out_path}",
        "--window-start=2026-10-16T08:00:00",
        "--window-end=2026-10-19T08:00:00",
        "--util-days=3",
    ]
    env = {
        **os.environ,
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PASSWORD": "ccapps",
    }
    print(f"==> export HTML {label}", flush=True)
    subprocess.check_call(cmd, cwd=str(ROOT), env=env)


def run_fas_for_html() -> None:
    """Re-plan FAS so we can export FAS detail HTML (overwrites current plan)."""
    sys.path.insert(0, str(OUT))
    from run_scenario7_fas_cp_all_ws_20261026 import set_params, run_plan

    set_params(
        **{
            "plan.solver": "fas",
            "plan.lot_split": "0",
            "cp.lot_split": "0",
            "cp.early_personnel_resource": "all",
            "currentdate": "2026-10-16 08:00:00",
        }
    )
    log = OUT / "s7_FAS_for_html_20261026.log"
    rc = run_plan("FAS", log)
    if rc != 0:
        raise SystemExit(f"FAS for HTML failed rc={rc}")


def main() -> int:
    metrics = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    write_docx(metrics, DOCX_PATH)

    # Current DB still holds CP不拆单 plan from last compare.
    export_html("CP不拆单", HTML_CP)

    run_fas_for_html()
    export_html("FAS", HTML_FAS)

    # leave solver as fas
    sys.path.insert(0, str(OUT))
    from run_scenario7_fas_cp_all_ws_20261026 import set_params

    set_params(**{"plan.solver": "fas", "cp.lot_split": "0", "plan.lot_split": "0"})
    print(f"HTML_CP={HTML_CP}", flush=True)
    print(f"HTML_FAS={HTML_FAS}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
