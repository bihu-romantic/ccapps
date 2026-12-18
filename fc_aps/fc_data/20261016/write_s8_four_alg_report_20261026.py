#!/usr/bin/env python3
"""Write scenario8 four-algorithm HTML (same style as 全工段算法对比报告)."""
from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent
SRC = OUT / "compare_fas_cp_split_20261026_163247.json"
DAYS = ["2026-10-16", "2026-10-17", "2026-10-18"]
DAY_H = ["10/16", "10/17", "10/18"]
# Display order; rename CP不拆单 → CP
ORDER = ["FAS", "CP", "CP拆单", "二阶段拆单"]


def cell(r):
    if not r:
        return "—"
    return f"{float(r['util']):.1f}% ({float(r['load_h']):.0f}/{float(r['avail_h']):.0f}h)"


def table_html(headers, rows):
    th = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = []
    for row in rows:
        body.append("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def normalize(metrics: list[dict]) -> dict[str, dict]:
    by = {}
    for m in metrics:
        lab = m["label"]
        if lab == "CP不拆单":
            lab = "CP"
            m = {**m, "label": "CP"}
        by[lab] = m
    return by


def write_report(metrics: list[dict], out_html: Path) -> None:
    by = normalize(metrics)
    missing = [x for x in ORDER if x not in by]
    if missing:
        raise SystemExit(f"missing labels: {missing}")

    # Overview: metrics as rows, algorithms as columns (same as 全工段报告)
    late_row = ["预警延期率"]
    util_row = ["四工段3日利用率"]
    for lab in ORDER:
        m = by[lab]
        late_row.append(
            f"{float(m['alarm_late_rate']):.1f}%（{m['alarm_late']}/{m['alarm_full']}）"
        )
        util_row.append(
            f"{float(m['util_3d']):.1f}%（{float(m['load_h_3d']):.0f}/{float(m['avail_h_3d']):.0f}h）"
        )

    day_rows = []
    for lab in ORDER:
        m = by[lab]
        dm = {r["d"]: r for r in m.get("util_days") or []}
        day_rows.append([lab, *[f"{float((dm.get(d) or {}).get('util') or 0):.1f}%" for d in DAYS]])

    sections = []
    sections.append("<h2>1. 总览</h2>")
    sections.append(table_html(["指标", *ORDER], [late_row, util_row]))
    fas, cp = by["FAS"], by["CP"]
    sections.append(
        f"<p>结论：延期 {fas['alarm_late_rate']:.1f}% → {cp['alarm_late_rate']:.1f}%；"
        f"四工段利用率 {fas['util_3d']:.1f}% → {cp['util_3d']:.1f}%。"
        f"CP拆单 / 二阶段拆单再抬至 {by['CP拆单']['util_3d']:.1f}% / {by['二阶段拆单']['util_3d']:.1f}%。</p>"
    )

    sections.append("<h2>2. 四工段分日利用率</h2>")
    sections.append(table_html(["方案"] + DAY_H, day_rows))

    for i, lab in enumerate(ORDER, start=3):
        m = by[lab]
        dm = {r["d"]: r for r in m.get("util_days") or []}
        row = [
            "4工段",
            *[cell(dm.get(d)) for d in DAYS],
            f"{float(m['util_3d']):.1f}% ({float(m['load_h_3d']):.0f}/{float(m['avail_h_3d']):.0f}h)",
        ]
        sections.append(f"<h2>{i}. {lab} 四工段分日利用率</h2>")
        sections.append(table_html(["工段"] + DAY_H + ["3日合计"], [row]))

    link = ""
    detail = OUT / "场景8_订单设备人员模具排产结果.html"
    if detail.exists():
        link = f'<p><a href="{escape(detail.name)}">{escape(detail.name)}</a></p>'

    html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>四工段算法对比报告</title>
<style>
body{{font-family:"Microsoft YaHei",sans-serif;margin:24px;color:#182230;line-height:1.5}}
h1{{font-size:24px}} h2{{font-size:18px;margin-top:28px;border-bottom:1px solid #e5eaf1;padding-bottom:6px}}
table{{border-collapse:collapse;width:100%;margin:12px 0;font-size:13px}}
th,td{{border:1px solid #d0d7de;padding:8px 10px;text-align:left}}
th{{background:#f6f8fa}} tr:nth-child(even) td{{background:#fafbfc}}
.note{{color:#667085;font-size:13px}} a{{color:#0969da}}
</style></head><body>
<h1>四工段算法对比报告</h1>
<p class="note">对比：FAS / CP / CP拆单 / 二阶段拆单。资源：制造部4工段人员（备注：人员调整为9人）。</p>
{link}
{''.join(sections)}
</body></html>"""
    out_html.write_text(html, encoding="utf-8")
    print(f"HTML={out_html}", flush=True)


def main() -> int:
    path = SRC
    if not path.exists():
        cands = sorted(OUT.glob("compare_fas_cp_split_20261026_*.json"))
        if not cands:
            print("no compare json", file=sys.stderr)
            return 1
        path = cands[-1]
    metrics = json.loads(path.read_text(encoding="utf-8"))
    write_report(metrics, OUT / "四工段算法对比报告_20261026.html")
    print(f"SRC={path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
