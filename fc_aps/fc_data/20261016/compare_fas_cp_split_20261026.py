#!/usr/bin/env python3
"""Run FAS / CP-nosplit / CP-spliton and plot metric comparison."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import psycopg2
from psycopg2.extras import RealDictCursor

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DB = "ccapps8"
SCENARIO = "scenario8"
PG = {
    "host": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
    "user": "ccapps",
    "password": "ccapps",
    "dbname": DB,
}


def psql(sql: str) -> None:
    subprocess.check_call(
        [
            "psql",
            "-h",
            PG["host"],
            "-U",
            "ccapps",
            "-d",
            DB,
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql,
        ],
        env={**os.environ, "PGPASSWORD": "ccapps"},
    )


def set_params(**kwargs) -> None:
    for name, value in kwargs.items():
        psql(
            "INSERT INTO common_parameter (name, value, lastmodified) "
            f"VALUES ('{name}', '{value}', now()) "
            f"ON CONFLICT (name) DO UPDATE SET value='{value}', lastmodified=now();"
        )


def run_plan(label: str, log_path: Path) -> int:
    env = {
        **os.environ,
        "POSTGRES_HOST": PG["host"],
        "POSTGRES_PASSWORD": "ccapps",
        "CCAPPS_WEBSERVICE": "false",
        "supply_plan_end": "2026-10-30T00:00:00",
        "LD_LIBRARY_PATH": f"{ROOT}/third_party/or-tools/lib:{ROOT}/bin",
    }
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"=== {label} {datetime.now():%F %T} ===\n")
        log.flush()
        psql("TRUNCATE TABLE operationplan CASCADE;")
        psql("TRUNCATE TABLE out_resourceplan CASCADE;")
        psql("UPDATE demand SET plannedquantity=0 WHERE status IN ('open','quote');")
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


def _tier(name: str, category: str | None) -> str:
    if (name or "").startswith("FC_ALARM") or category == "预警":
        return "alarm"
    if (name or "").startswith("FC_UNIN") or category == "未入库":
        return "unin"
    if (name or "").startswith("FC_STOCK") or category == "备库":
        return "stock"
    return "other"


def _cp_aligned_lateness(cur, window_start: str, window_end: str) -> dict[str, dict]:
    """Lateness aligned with CP lex tardiness objective.

    CP: for each demand, completion = max(job last-op end) over manufacturing
    lots linked to that demand (demand_id / batch / pegging_downstream); late
    = completion > due. Stock-only (no MO job) does not add tardiness.

    DB mirror: use exported operationplan.plan->'pegging' (written by the
    exporter from pegging_demand) and take max(MO.enddate) per demand.
    Do NOT use DLVR.enddate.
    """
    cur.execute(
        """
        SELECT d.name, d.due, d.quantity, coalesce(d.plannedquantity,0) AS planned,
               d.category, dl.enddate AS dlvr_end
        FROM demand d
        LEFT JOIN LATERAL (
          SELECT enddate FROM operationplan
          WHERE type='DLVR' AND demand_id = d.name
          ORDER BY enddate DESC NULLS LAST, reference
          LIMIT 1
        ) dl ON true
        WHERE d.status IN ('open','quote') AND d.quantity > 1e-9
          AND d.due >= %s AND d.due < %s
        """,
        (window_start, window_end),
    )
    demands = [dict(r) for r in cur.fetchall()]
    if not demands:
        return {}

    names = [d["name"] for d in demands]
    # MO (and parent routing) ends pegged to each window demand.
    # Also accept demand_id / batch shared with a demand-bearing plan — mirrors
    # scheduleWithCp's demandByBatch + getDemand path when pegging jsonb is thin.
    cur.execute(
        """
        WITH window_d AS (
          SELECT unnest(%s::text[]) AS name
        ),
        pegged AS (
          SELECT d.name AS demand_name, op.enddate, op.reference
          FROM window_d d
          JOIN operationplan op
            ON op.type = 'MO'
           AND op.enddate IS NOT NULL
           AND op.plan ? 'pegging'
           AND (op.plan -> 'pegging') ? d.name
          UNION
          SELECT op.demand_id AS demand_name, op.enddate, op.reference
          FROM operationplan op
          JOIN window_d d ON d.name = op.demand_id
          WHERE op.type = 'MO' AND op.enddate IS NOT NULL AND op.demand_id IS NOT NULL
          UNION
          -- Same-batch manufacturing as a demand-tagged plan (CP demandByBatch).
          SELECT tagged.demand_id AS demand_name, mo.enddate, mo.reference
          FROM operationplan tagged
          JOIN window_d d ON d.name = tagged.demand_id
          JOIN operationplan mo
            ON mo.type = 'MO'
           AND mo.batch IS NOT NULL
           AND mo.batch = tagged.batch
           AND mo.enddate IS NOT NULL
          WHERE tagged.demand_id IS NOT NULL AND tagged.batch IS NOT NULL
        )
        SELECT demand_name, max(enddate) AS completion, count(*) AS n_mo
        FROM pegged
        GROUP BY demand_name
        """,
        (names,),
    )
    completion_by = {r["demand_name"]: dict(r) for r in cur.fetchall()}

    out: dict[str, dict] = {}
    for d in demands:
        name = d["name"]
        planned = float(d["planned"] or 0)
        qty = float(d["quantity"] or 0)
        full = planned + 1e-6 >= qty
        due = d["due"]
        dlvr_end = d.get("dlvr_end")
        cinfo = completion_by.get(name) or {}
        completion = cinfo.get("completion")
        # CP: no manufacturing job → no tardiness contribution (stock OK).
        late_cp = bool(
            full and completion is not None and due is not None and completion > due
        )
        late_dlvr = bool(
            full and dlvr_end is not None and due is not None and dlvr_end > due
        )
        out[name] = {
            "tier": _tier(name, d.get("category")),
            "full": full,
            "completion": completion,
            "n_mo": int(cinfo.get("n_mo") or 0),
            "dlvr_end": dlvr_end,
            "due": due,
            "late_cp": late_cp,
            "late_dlvr": late_dlvr,
        }
    return out


def collect_metrics(label: str) -> dict:
    conn = psycopg2.connect(**PG)
    cur = conn.cursor(cursor_factory=RealDictCursor)
    # Fill / lateness口径 = demands due in the same 3-day util window CP scores:
    #   [2026-10-16 08:00, 2026-10-19 08:00). Do NOT use all open demands.
    # Lateness = max(pegged MO.end) vs due — same as CP tardiness completion.
    # NOT DLVR.enddate (often pinned to window end → fake late).
    person_res = "PERSON_制造部4工段"
    window_start = "2026-10-16 08:00:00+08"
    window_end = "2026-10-19 08:00:00+08"
    cur.execute(
        """
        SELECT
          count(*) FILTER (WHERE status IN ('open','quote') AND quantity > 1e-9)
            AS open_all,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
          ) AS open_n,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
              AND coalesce(plannedquantity,0) + 1e-6 >= quantity
          ) AS full_n,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
              AND coalesce(plannedquantity,0) <= 1e-6
          ) AS zero_n,
          count(*) FILTER (
            WHERE status IN ('open','quote') AND quantity > 1e-9
              AND due >= %s AND due < %s
              AND coalesce(plannedquantity,0) > 1e-6
              AND coalesce(plannedquantity,0) + 1e-6 < quantity
          ) AS partial_n
        FROM demand
        """,
        (
            window_start,
            window_end,
            window_start,
            window_end,
            window_start,
            window_end,
            window_start,
            window_end,
        ),
    )
    cov = cur.fetchone()
    lateness = _cp_aligned_lateness(cur, window_start, window_end)
    by_tier: dict[str, dict] = {}
    for row in lateness.values():
        t = row["tier"]
        b = by_tier.setdefault(
            t, {"tier": t, "n": 0, "full": 0, "late_full": 0, "late_dlvr": 0}
        )
        b["n"] += 1
        if row["full"]:
            b["full"] += 1
            if row["late_cp"]:
                b["late_full"] += 1
            if row["late_dlvr"]:
                b["late_dlvr"] += 1
    # PERSON_4 util over the first 3 production days:
    #   [current 08:00, current+3d 08:00) = 2026-10-16 08:00 → 10-19 08:00.
    # out_resourceplan is daily buckets at 00:00, so align with date_trunc:
    #   startdate >= trunc(16 08:00) AND startdate < trunc(19 08:00)
    #   → buckets 16/17/18 (NOT 19). load/available are already person-hours.
    cur.execute(
        """
        SELECT startdate::date AS d,
               round((sum(load)/nullif(sum(available),0)*100)::numeric,1) AS util,
               round(sum(load)::numeric,1) AS load_h,
               round(sum(available)::numeric,1) AS avail_h
        FROM out_resourceplan
        WHERE resource = %s
          AND startdate >= date_trunc('day', %s::timestamptz)
          AND startdate <  date_trunc('day', %s::timestamptz)
        GROUP BY 1
        ORDER BY 1
        """,
        (person_res, window_start, window_end),
    )
    util_days = []
    for r in cur.fetchall():
        row = dict(r)
        if row.get("d") is not None:
            row["d"] = str(row["d"])
        util_days.append(row)
    cur.execute(
        """
        SELECT round((sum(load)/nullif(sum(available),0)*100)::numeric,1) AS util_3d,
               round(sum(load)::numeric,1) AS load_h,
               round(sum(available)::numeric,1) AS avail_h
        FROM out_resourceplan
        WHERE resource = %s
          AND startdate >= date_trunc('day', %s::timestamptz)
          AND startdate <  date_trunc('day', %s::timestamptz)
        """,
        (person_res, window_start, window_end),
    )
    util3 = cur.fetchone() or {}
    cur.execute(
        """
        SELECT count(*) AS mo,
               count(*) FILTER (WHERE status='confirmed') AS confirmed,
               count(*) FILTER (WHERE status='proposed') AS proposed
        FROM operationplan WHERE type='MO'
        """
    )
    mo = cur.fetchone() or {}
    cur.execute(
        """
        SELECT count(*) AS multi_dlvr
        FROM (
          SELECT demand_id FROM operationplan
          WHERE type='DLVR' AND demand_id IS NOT NULL
          GROUP BY demand_id HAVING count(*) > 1
        ) t
        """
    )
    multi = cur.fetchone() or {}
    # Clean split: same demand_id, >1 top-level MO, qty sum ≈ demand qty.
    cur.execute(
        """
        WITH split AS (
          SELECT dem.name,
                 dem.quantity,
                 dem.due,
                 dem.category,
                 count(*) AS n_pieces,
                 sum(op.quantity) AS mo_qty
          FROM operationplan op
          JOIN demand dem ON dem.name = op.demand_id
          WHERE op.type = 'MO' AND op.owner_id IS NULL
            AND op.demand_id IS NOT NULL
          GROUP BY dem.name, dem.quantity, dem.due, dem.category
          HAVING count(*) > 1
             AND abs(sum(op.quantity) - dem.quantity) < 1e-3
        )
        SELECT
          count(*) AS split_demands,
          coalesce(sum(n_pieces), 0) AS split_pieces,
          coalesce(sum(n_pieces - 1), 0) AS split_extra,
          count(*) FILTER (
            WHERE due >= %s AND due < %s
              AND (name LIKE 'FC_ALARM%%' OR category = '预警')
          ) AS split_window_alarm,
          count(*) FILTER (
            WHERE name LIKE 'FC_ALARM%%' OR category = '预警'
          ) AS split_alarm,
          count(*) FILTER (
            WHERE name LIKE 'FC_UNIN%%' OR category = '未入库'
          ) AS split_unin
        FROM split
        """,
        (window_start, window_end),
    )
    split = cur.fetchone() or {}
    cur.execute(
        """
        SELECT dem.name,
               CASE
                 WHEN dem.name LIKE 'FC_ALARM%%' OR dem.category = '预警' THEN 'alarm'
                 WHEN dem.name LIKE 'FC_UNIN%%' OR dem.category = '未入库' THEN 'unin'
                 ELSE 'other'
               END AS tier,
               dem.quantity AS dmd_qty,
               dem.due,
               (dem.due >= %s AND dem.due < %s) AS in_window,
               count(*) AS n_pieces,
               round(sum(op.quantity)::numeric, 1) AS mo_qty_sum,
               string_agg(
                 op.reference || ':' || round(op.quantity::numeric, 0)::text,
                 '+' ORDER BY op.startdate, op.reference
               ) AS pieces
        FROM operationplan op
        JOIN demand dem ON dem.name = op.demand_id
        WHERE op.type = 'MO' AND op.owner_id IS NULL AND op.demand_id IS NOT NULL
        GROUP BY dem.name, dem.category, dem.quantity, dem.due
        HAVING count(*) > 1
           AND abs(sum(op.quantity) - dem.quantity) < 1e-3
        ORDER BY tier, in_window DESC, n_pieces DESC, dem.name
        """,
        (window_start, window_end),
    )
    split_detail = []
    for r in cur.fetchall():
        row = dict(r)
        if row.get("due") is not None:
            row["due"] = row["due"].isoformat()
        if row.get("dmd_qty") is not None:
            row["dmd_qty"] = float(row["dmd_qty"])
        if row.get("mo_qty_sum") is not None:
            row["mo_qty_sum"] = float(row["mo_qty_sum"])
        split_detail.append(row)
    cur.execute(
        """
        SELECT count(*) AS mo_top
        FROM operationplan WHERE type='MO' AND owner_id IS NULL
        """
    )
    mo_top = cur.fetchone() or {}
    conn.close()
    alarm = by_tier.get("alarm", {})
    unin = by_tier.get("unin", {})
    return {
        "label": label,
        "due_window": "2026-10-16 08:00 → 2026-10-19 08:00",
        "late_metric": "cp_pegged_mo_end_vs_due",
        "open_all": int(cov["open_all"] or 0),
        "open": int(cov["open_n"] or 0),
        "full": int(cov["full_n"] or 0),
        "zero": int(cov["zero_n"] or 0),
        "partial": int(cov["partial_n"] or 0),
        "full_rate": round(
            100.0 * float(cov["full_n"] or 0) / max(1, float(cov["open_n"] or 1)), 1
        ),
        "alarm_full": int(alarm.get("full") or 0),
        "alarm_n": int(alarm.get("n") or 0),
        "alarm_late": int(alarm.get("late_full") or 0),
        "alarm_late_rate": round(
            100.0
            * float(alarm.get("late_full") or 0)
            / max(1, float(alarm.get("full") or alarm.get("n") or 1)),
            1,
        ),
        "alarm_late_dlvr": int(alarm.get("late_dlvr") or 0),
        "unin_full": int(unin.get("full") or 0),
        "unin_n": int(unin.get("n") or 0),
        "util_resource": person_res,
        "util_window": "2026-10-16 08:00 → 2026-10-19 08:00",
        "util_3d": float(util3.get("util_3d") or 0),
        "load_h_3d": float(util3.get("load_h") or 0),
        "avail_h_3d": float(util3.get("avail_h") or 0),
        "util_days": [
            {
                "d": r["d"],
                "util": float(r.get("util") or 0),
                "load_h": float(r.get("load_h") or 0),
                "avail_h": float(r.get("avail_h") or 0),
            }
            for r in util_days
        ],
        "mo": int(mo.get("mo") or 0),
        "mo_top": int(mo_top.get("mo_top") or 0),
        "multi_dlvr": int(multi.get("multi_dlvr") or 0),
        "split_demands": int(split.get("split_demands") or 0),
        "split_pieces": int(split.get("split_pieces") or 0),
        "split_extra": int(split.get("split_extra") or 0),
        "split_window_alarm": int(split.get("split_window_alarm") or 0),
        "split_alarm": int(split.get("split_alarm") or 0),
        "split_unin": int(split.get("split_unin") or 0),
        "split_detail": split_detail,
        "by_tier": by_tier,
    }


def plot(metrics: list[dict], out_png: Path) -> None:
    plt.rcParams["font.sans-serif"] = [
        "Noto Sans CJK SC",
        "WenQuanYi Micro Hei",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("FAS / CP nosplit / CP split / 2-stage split", fontsize=14)
    short = {
        "FAS": "FAS",
        "CP不拆单": "CP nosplit",
        "CP拆单": "CP split",
        "二阶段拆单": "2-stage split",
    }
    colors = ["#4C78A8", "#F58518", "#54A24B", "#B279A2"]
    labels = [short.get(m["label"], m["label"]) for m in metrics]
    palette = colors[: len(labels)]

    ax = axes[0, 0]
    vals = [m["full_rate"] for m in metrics]
    bars = ax.bar(labels, vals, color=palette)
    ax.set_ylabel("%")
    ax.set_title("Fill rate (due in 3d window)")
    ax.set_ylim(0, 105)
    for b, v, m in zip(bars, vals, metrics):
        ax.text(
            b.get_x() + b.get_width() / 2,
            v + 1,
            f"{v:.1f}%\n({m['full']}/{m['open']})",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax = axes[0, 1]
    vals = [m["util_3d"] for m in metrics]
    bars = ax.bar(labels, vals, color=palette)
    ax.set_ylabel("%")
    ax.set_title("PERSON_4 util (16 08:00–19 08:00)")
    ax.set_ylim(0, 105)
    for b, v, m in zip(bars, vals, metrics):
        ax.text(
            b.get_x() + b.get_width() / 2,
            v + 1,
            f"{v:.1f}%\n{m['load_h_3d']:.0f}/{m.get('avail_h_3d', 0):.0f}ph",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax = axes[1, 0]
    alarm_late = [m["alarm_late"] for m in metrics]
    split_n = [m.get("split_demands", 0) for m in metrics]
    x = range(len(labels))
    w = 0.35
    ax.bar(
        [i - w / 2 for i in x],
        alarm_late,
        w,
        label="alarm late (CP MO end)",
        color="#E45756",
    )
    ax.bar(
        [i + w / 2 for i in x],
        split_n,
        w,
        label="split demands (clean)",
        color="#72B7B2",
    )
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_title("Lateness / clean splits")
    ax.legend(fontsize=7)

    ax = axes[1, 1]
    days = ["16→17 08h", "17→18 08h", "18→19 08h"]
    width = 0.18
    for i, m in enumerate(metrics):
        day_map = {
            str(r["d"]): float(r["util"] or 0) for r in m.get("util_days", [])
        }
        vals = [
            day_map.get("2026-10-16", 0),
            day_map.get("2026-10-17", 0),
            day_map.get("2026-10-18", 0),
        ]
        xs = [j + (i - (len(metrics) - 1) / 2) * width for j in range(3)]
        ax.bar(xs, vals, width, label=labels[i], color=palette[i])
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(days)
    ax.set_ylabel("%")
    ax.set_title("PERSON_4 by production day (8→8)")
    ax.set_ylim(0, 105)
    ax.legend(fontsize=7)

    fig.tight_layout()
    fig.savefig(out_png, dpi=140)
    plt.close(fig)


def _chinese_font():
    """Resolve a CJK-capable font for matplotlib labels."""
    from matplotlib import font_manager

    candidates = [
        OUT / "fonts" / "SimHei.ttf",
        Path.home() / ".local/share/fonts/SimHei.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    ]
    for path in candidates:
        if path.is_file():
            font_manager.fontManager.addfont(str(path))
            return font_manager.FontProperties(fname=str(path))
    for name in (
        "Noto Sans CJK SC",
        "WenQuanYi Micro Hei",
        "Source Han Sans SC",
        "SimHei",
    ):
        try:
            path = font_manager.findfont(name, fallback_to_default=False)
            if path and "DejaVu" not in path:
                return font_manager.FontProperties(fname=path)
        except (ValueError, RuntimeError):
            continue
    return font_manager.FontProperties()


def plot_lines(metrics: list[dict], out_png: Path) -> None:
    """折线图：延期率 + 四工段利用率（上下两行，中文标注）。"""
    plt.rcParams["axes.unicode_minus"] = False
    zh = _chinese_font()
    labels = [m["label"] for m in metrics]
    x = list(range(len(labels)))
    late_rate = [
        float(
            m.get("alarm_late_rate")
            if m.get("alarm_late_rate") is not None
            else (
                100.0
                * float(m.get("alarm_late") or 0)
                / max(1, float(m.get("alarm_full") or m.get("alarm_n") or 1))
            )
        )
        for m in metrics
    ]
    util = [float(m.get("util_3d") or 0) for m in metrics]
    day_keys = ["2026-10-16", "2026-10-17", "2026-10-18"]
    day_labels = ["第1天 16→17", "第2天 17→18", "第3天 18→19"]

    if zh.get_name():
        plt.rcParams["font.family"] = zh.get_name()
        plt.rcParams["font.sans-serif"] = [zh.get_name(), "DejaVu Sans"]

    fig, axes = plt.subplots(2, 1, figsize=(10, 8.5))
    fig.suptitle(
        "指标变化（plan.lot_split=0）— 延期率与四工段人工利用率",
        fontsize=14,
        fontproperties=zh,
    )

    ax = axes[0]
    ax.plot(
        x,
        late_rate,
        marker="o",
        linewidth=2.2,
        markersize=8,
        color="#E45756",
        label="告警延期率",
    )
    ax.plot(
        x,
        util,
        marker="s",
        linewidth=2.2,
        markersize=8,
        color="#4C78A8",
        label="四工段利用率（3日）",
    )
    for i, (lr, u) in enumerate(zip(late_rate, util)):
        ax.annotate(
            f"{lr:.1f}%",
            (i, lr),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=9,
            color="#E45756",
            fontproperties=zh,
        )
        ax.annotate(
            f"{u:.1f}%",
            (i, u),
            textcoords="offset points",
            xytext=(0, -14),
            ha="center",
            fontsize=9,
            color="#4C78A8",
            fontproperties=zh,
        )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontproperties=zh, fontsize=11)
    ax.set_ylabel("%", fontproperties=zh)
    ax.set_ylim(-5, 110)
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(prop=zh, fontsize=10, loc="best")
    ax.set_title("各方案：延期率 vs 四工段利用率", fontproperties=zh)

    ax = axes[1]
    day_colors = ["#F58518", "#54A24B", "#B279A2"]
    for di, (dk, dl, col) in enumerate(zip(day_keys, day_labels, day_colors)):
        vals = []
        for m in metrics:
            day_map = {
                str(r["d"]): float(r["util"] or 0) for r in m.get("util_days", [])
            }
            vals.append(day_map.get(dk, 0.0))
        ax.plot(
            x,
            vals,
            marker="o",
            linewidth=2.0,
            markersize=7,
            color=col,
            label=dl,
        )
        for i, v in enumerate(vals):
            ax.annotate(
                f"{v:.1f}%",
                (i, v),
                textcoords="offset points",
                xytext=(0, 7 if di % 2 == 0 else -13),
                ha="center",
                fontsize=8,
                color=col,
                fontproperties=zh,
            )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontproperties=zh, fontsize=11)
    ax.set_ylabel("%", fontproperties=zh)
    ax.set_ylim(0, 110)
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(prop=zh, fontsize=10, loc="best")
    ax.set_title("各方案：四工段分日利用率", fontproperties=zh)

    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def main() -> int:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    runs = [
        (
            "FAS",
            {
                "plan.solver": "fas",
                # plan.lot_split defaults off; do not enable for this compare.
                "plan.lot_split": "0",
                "cp.lot_split": "0",
                "cp.lex_stages": "1",
            },
        ),
        (
            "CP不拆单",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "0",
                "cp.lex_stages": "1",
                "cp.time_limit_seconds": "120",
                "cp.planning_mode": "all",
            },
        ),
        (
            "CP拆单",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                # Only CP XOR split; FAS shaping stays off.
                "plan.lot_split": "0",
                "cp.lot_split": "1",
                "cp.lex_stages": "1",
                "cp.time_limit_seconds": "120",
                "cp.planning_mode": "all",
            },
        ),
        (
            "二阶段拆单",
            {
                "plan.solver": "cp",
                "cp.baseline": "fas",
                "plan.lot_split": "0",
                "cp.lot_split": "1",
                # Hard two-stage lex: min tardiness then early-personnel.
                "cp.lex_stages": "3",
                "cp.time_limit_seconds": "120",
                "cp.planning_mode": "all",
            },
        ),
    ]
    metrics = []
    for label, params in runs:
        print(f"==> running {label}", flush=True)
        set_params(**params)
        log = OUT / f"compare_{label}_{stamp}.log"
        rc = run_plan(label, log)
        m = collect_metrics(label)
        m["exit"] = rc
        m["log"] = str(log)
        m["params"] = params
        metrics.append(m)
        print(
            json.dumps(
                {
                    k: v
                    for k, v in m.items()
                    if k not in ("by_tier", "split_detail")
                },
                ensure_ascii=False,
                default=str,
            ),
            flush=True,
        )

    json_path = OUT / f"compare_fas_cp_split_{stamp}.json"
    png_path = OUT / f"compare_fas_cp_split_{stamp}.png"
    line_png = OUT / f"compare_fas_cp_split_{stamp}_lines.png"
    json_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    plot(metrics, png_path)
    plot_lines(metrics, line_png)
    # restore default solver
    set_params(
        **{
            "plan.solver": "fas",
            "cp.lot_split": "0",
            "plan.lot_split": "0",
            "cp.lex_stages": "1",
        }
    )
    print(f"JSON={json_path}", flush=True)
    print(f"PNG={png_path}", flush=True)
    print(f"LINES={line_png}", flush=True)
    return 0 if all(m.get("exit") == 0 for m in metrics) else 1


if __name__ == "__main__":
    sys.exit(main())
