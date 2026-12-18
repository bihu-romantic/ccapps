# -*- coding: utf-8 -*-
"""Excel 报表输出：排产计划 / 机台负荷 / 延期 / 缺料 / 优化 / 仿真 等页签"""
import os
from datetime import datetime

import pandas as pd

import config

_RECORD_COLS = ["任务id", "物料编码", "物料名称", "组织编码", "任务类型", "交期",
                "排产数量", "加工时长(h)", "换模时长(h)", "机台", "工段", "模具",
                "人员", "计划开始", "计划结束", "延期天数", "是否按期",
                "拆分序号", "拆分总数", "需求来源"]


def _records_df(result):
    rows = [{k: r.get(k) for k in _RECORD_COLS} for r in result.records]
    df = pd.DataFrame(rows, columns=_RECORD_COLS)
    if not df.empty:
        df = df.sort_values(["工段", "机台", "计划开始"])
    return df


def write_excel(path, *, result, engine, jobs_stats, shortage_rows,
                unissued_risk, opt_report, opt_result, sim_scenarios):
    """输出完整排产结果 Excel"""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    df_plan = _records_df(result)
    df_load = pd.DataFrame(engine.machine_load(result))
    df_late = df_plan[df_plan["是否按期"] == "否"] if not df_plan.empty else pd.DataFrame()
    df_short = pd.DataFrame(shortage_rows)
    if not df_short.empty:
        df_short = df_short[["子件物料", "物料名称", "父件物料", "需求数量",
                            "现有库存", "缺口", "需要时间", "说明"]]
    df_unissued = pd.DataFrame(unissued_risk)
    df_unsched = pd.DataFrame([{k: u.get(k) for k in
                              ("id", "material", "name", "org", "due", "qty",
                               "source", "原因")} for u in result.unscheduled])
    if not df_unsched.empty:
        df_unsched.columns = ["任务id", "物料编码", "物料名称", "组织编码",
                              "交期", "数量", "来源", "原因"]

    # ---- 汇总 ----
    m = result.metrics
    rows = [
        ("生成时间", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("", ""),
        ("净需求任务数(机台)", len(result.records)),
        ("成功排产任务", m.get("按期任务", 0) + m.get("延期任务", 0)),
        ("按期任务", m.get("按期任务", 0)),
        ("延期任务", m.get("延期任务", 0)),
        ("总延期天数", m.get("总延期天数", 0)),
        ("平均延期(天)", round(m.get("平均延期", 0), 2)),
        ("换模次数", m.get("换模次数", 0)),
        ("完工时间", result.makespan_end.strftime("%Y-%m-%d %H:%M")
                    if result.makespan_end else "-"),
        ("排产总量(件)", int(m.get("排产总量", 0))),
        ("", ""),
        ("—— 任务构成 ——", ""),
    ]
    for k, v in jobs_stats.items():
        rows.append((k, v))
    if opt_report:
        rows += [("", ""), ("—— 优化 ——", "")]
        for k, v in opt_report.items():
            rows.append((k, v))
    df_summary = pd.DataFrame(rows, columns=["指标", "数值"])

    # ---- 优化对比 ----
    opt_rows = []
    if opt_result is not None:
        for name, res in (("基线(EDD)", None), ("优化后", opt_result)):
            mm = (result.metrics if res is None else res.metrics)
            opt_rows.append({
                "方案": name,
                "按期任务": mm["按期任务"], "延期任务": mm["延期任务"],
                "总延期天数": mm["总延期天数"],
                "平均延期(天)": round(mm["平均延期"], 2),
                "换模次数": mm["换模次数"],
                "完工小时": round(mm["完工小时"], 1),
                "负载方差": mm["负载方差"],
                "目标值": round((res or result).objective(), 1),
            })
    df_opt = pd.DataFrame(opt_rows)

    # ---- 仿真对比 ----
    sim_rows = []
    for sc in (sim_scenarios or []):
        sim_rows.extend(sc["rows"])
    df_sim = pd.DataFrame(sim_rows)

    with pd.ExcelWriter(path, engine="openpyxl") as w:
        df_summary.to_excel(w, sheet_name="排产汇总", index=False)
        df_plan.to_excel(w, sheet_name="排产计划", index=False)
        df_load.to_excel(w, sheet_name="机台负荷", index=False)
        df_late.to_excel(w, sheet_name="延期明细", index=False)
        df_short.to_excel(w, sheet_name="缺料明细", index=False)
        df_unissued.to_excel(w, sheet_name="未领料风险", index=False)
        df_opt.to_excel(w, sheet_name="优化对比", index=False)
        df_sim.to_excel(w, sheet_name="仿真对比", index=False)
        df_unsched.to_excel(w, sheet_name="未排产明细", index=False)

        # 列宽微调
        for ws in w.book.worksheets:
            for col in ws.columns:
                width = max((len(str(c.value)) for c in col if c.value is not None),
                            default=8)
                ws.column_dimensions[col[0].column_letter].width = min(width + 2, 40)

    return path
