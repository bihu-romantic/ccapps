# -*- coding: utf-8 -*-
"""数据加载模块：读取 fc_aps 目录下的 Excel 排产基础数据，整理成算法可用的结构。

数据文件说明：
  报警表.xlsx         -> 按物料、按发货日期的需求（主要需求来源）
  备库需求.xlsx       -> 周备库计划（补充需求）
  库存.xlsx           -> 即时库存 / 已完工未入库 / 未发货（冲抵需求）
  未入库.xlsx         -> 在产未入库数量（冲抵需求）
  BOM.xlsx            -> 父子件结构（多层展开、齐套校验）
  未领料.xlsx         -> 已下达订单尚未领料的子件数量（齐套风险）
  物料到货计划.xlsx    -> 子件到货计划（齐套供给，当前为空也兼容）
  标准工时.xlsx        -> 小时产量、配置人数、CT 时间
  机台.xlsx            -> 机台 -> 工段 归属
  人数.xlsx            -> 各工段每天每班次的上下班时间、出勤人数（工作日历+人员约束）
  物料机台对照表.xlsx    -> 物料可用的主机台 / 额定机台 / 备用机台
  物料模具对照表.xlsx    -> 物料对应的模具
  模具.xlsx            -> 模具数量（决定可并行开台的份数）
  物料.xlsx            -> 物料主数据（物料名称、生产属性）
"""
import os
from datetime import datetime, timedelta

import pandas as pd

import config


# ------------------------------------------------------------------
# 基础工具
# ------------------------------------------------------------------
def _read(name: str) -> pd.DataFrame:
    path = os.path.join(config.DATA_DIR, name)
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_excel(path)


def parse_date(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    try:
        d = pd.to_datetime(v)
        return None if pd.isna(d) else d.to_pydatetime()
    except Exception:
        return None


def _parse_clock(base_day: datetime, hhmm):
    if pd.isna(hhmm):
        return None
    hhmm = str(hhmm).strip()
    parts = hhmm.split(":")
    hh, mm = int(parts[0]), int(parts[1])
    return base_day.replace(hour=hh, minute=mm, second=0, microsecond=0)


def _split_machines(s):
    if pd.isna(s):
        return []
    return [x.strip() for x in str(s).split("&") if x.strip()]


def _f(v, default=0.0):
    try:
        if pd.isna(v):
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------
# 主加载入口
# ------------------------------------------------------------------
def load_all():
    """读取全部基础数据，返回包含各种索引结构的字典"""
    data = {}

    # ---------- 需求：报警表（按日发货需求） ----------
    alarm = _read("报警表.xlsx")
    alarm["发货日期"] = alarm["发货日期"].apply(parse_date)
    demand = alarm[["物料编码", "组织编码", "发货日期", "发货数量"]].copy()
    demand["来源"] = "发货报警"

    # ---------- 需求：备库需求（周计划总数作为补充需求） ----------
    if config.INCLUDE_BACKUP_DEMAND:
        backup = _read("备库需求.xlsx")
        backup = backup[backup["周计划总数"].fillna(0) > 0]
        if len(backup):
            due = datetime.strptime(config.BACKUP_DUE_DEFAULT, "%Y-%m-%d")
            demand = pd.concat([demand, pd.DataFrame({
                "物料编码": backup["物料编码"].values,
                "组织编码": backup["组织编码"].values,
                "发货日期": [due] * len(backup),
                "发货数量": backup["周计划总数"].values,
                "来源": ["备库计划"] * len(backup),
            })], ignore_index=True)
    data["demand"] = demand

    # ---------- 供给：库存（冲抵需求） ----------
    inv = _read("库存.xlsx")
    inv["可用库存"] = (inv["即时库存"].fillna(0) + inv["已完工未入库"].fillna(0)
                     - inv["未发货"].fillna(0))
    data["inventory"] = {
        (r["物料编码"], r["组织编码"]): _f(r["可用库存"])
        for _, r in inv.iterrows() if _f(r["可用库存"]) > 0
    }
    # 子件库存按物料维度（跨组织可借用的简化口径）
    data["inventory_by_mat"] = {}
    for (mat, _org), qty in data["inventory"].items():
        data["inventory_by_mat"][mat] = data["inventory_by_mat"].get(mat, 0.0) + qty

    # ---------- 供给：在产未入库（冲抵需求） ----------
    wip = _read("未入库.xlsx")
    data["wip"] = {}
    for _, r in wip.iterrows():
        key = (r["物料编码"], r["组织编码"])
        data["wip"][key] = data["wip"].get(key, 0.0) + _f(r["未入库数量"])

    # ---------- BOM：父 -> [(子, 单耗)] ----------
    bom = _read("BOM.xlsx")
    bom["单耗"] = bom.apply(
        lambda r: (_f(r["分子"], 1) / _f(r["分母"], 1)) if _f(r["分母"], 1) != 0 else 0.0,
        axis=1)
    bom = bom[bom["单耗"] > 0]
    data["bom"] = {}          # 父项编码 -> [(子项编码, 单耗), ...]
    for _, r in bom.iterrows():
        data["bom"].setdefault(r["父项编码"], []).append((r["子项编码"], r["单耗"]))
    # 子项汇总（用于判断物料是否出现在 BOM 中）
    data["bom_children"] = set()
    for children in data["bom"].values():
        for c, _q in children:
            data["bom_children"].add(c)

    # ---------- 未领料：子件 -> 未领总量（齐套风险） ----------
    wl = _read("未领料.xlsx")
    data["unissued"] = {}
    for _, r in wl.iterrows():
        child = r["子项物料编码"]
        data["unissued"][child] = data["unissued"].get(child, 0.0) + _f(r["未领数量"])

    # ---------- 到货计划：物料 -> [(到货时间, 数量)] ----------
    arr = _read("物料到货计划.xlsx")
    data["arrivals"] = {}
    for _, r in arr.iterrows():
        t = parse_date(r.get("到货日期"))
        if t is None or pd.isna(r.get("到货数量")):
            continue
        data["arrivals"].setdefault(r["物料编码"], []).append(
            (t, _f(r["到货数量"])))
    for v in data["arrivals"].values():
        v.sort(key=lambda x: x[0])

    # ---------- 标准工时 ----------
    hours = _read("标准工时.xlsx").drop_duplicates("物料编码")
    data["std_hours"] = {
        r["物料编码"]: {
            "小时产量": _f(r.get("小时产量")),
            "配置人数": max(_f(r.get("配置人数"), 1.0), 0.5),
            "CT时间": _f(r.get("CT时间")),
        }
        for _, r in hours.iterrows()
    }

    # ---------- 机台：机台 -> 工段 ----------
    machines = _read("机台.xlsx").dropna(subset=["设备名称", "生产车间"])
    data["machine_section"] = dict(zip(machines["设备名称"], machines["生产车间"]))
    data["machine_list"] = sorted(data["machine_section"].keys())

    # ---------- 物料 -> 机台偏好序列（主机台 > 额定 > 备用） ----------
    mapping = _read("物料机台对照表.xlsx")
    data["material_machines"] = {}
    data["raw_mapping"] = mapping  # 保留原始对照，供仿真与诊断
    for _, r in mapping.iterrows():
        ordered = []
        if pd.notna(r.get("主机台")):
            ordered.append(str(r["主机台"]).strip())
        ordered += _split_machines(r.get("额定机台"))
        ordered += _split_machines(r.get("备用机台"))
        seen, uniq = set(), []
        for m in ordered:
            if m and m not in seen:
                seen.add(m)
                uniq.append(m)
        data["material_machines"][r["物料编码"]] = uniq

    # ---------- 物料 -> 模具；模具 -> 数量 ----------
    mold_map = _read("物料模具对照表.xlsx").dropna(subset=["模具编号"])
    data["material_mold"] = dict(zip(mold_map["物料编码"], mold_map["模具编号"]))
    molds = _read("模具.xlsx").dropna(subset=["模具编号"])
    data["mold_qty"] = {
        r["模具编号"]: (int(r["模具数量"]) if pd.notna(r["模具数量"]) and r["模具数量"] > 0 else 1)
        for _, r in molds.iterrows()
    }

    # ---------- 物料主数据 ----------
    mats = _read("物料.xlsx").drop_duplicates("物料编码")
    data["material_name"] = dict(zip(mats["物料编码"], mats["物料名称"]))
    data["material_attr"] = dict(zip(mats["物料编码"], mats["生产属性"]))
    data["mfg_mats"] = {m for m, a in data["material_attr"].items()
                        if a in config.MFG_ATTRS}

    # ---------- 工作日历 + 出勤人数 ----------
    shifts = _read("人数.xlsx")
    shift_rows = []
    for _, r in shifts.iterrows():
        day = parse_date(r["日期"])
        t1 = _parse_clock(day, r["上班时间"])
        t2 = _parse_clock(day, r["下班时间"])
        if day is None or t1 is None or t2 is None or pd.isna(r.get("生产车间")):
            continue
        if t2 <= t1:  # 夜班跨天
            t2 += timedelta(days=1)
        headcount = int(_f(r.get("出勤人数"), 0))
        shift_rows.append((str(r["生产车间"]), day, t1, t2, headcount))
    shift_rows.sort(key=lambda x: (x[0], x[2]))

    calendar, attendance = {}, {}
    for sec, day, t1, t2, n in shift_rows:
        calendar.setdefault(sec, []).append((t1, t2))
        attendance[(sec, day.date())] = attendance.get((sec, day.date()), 0) + n

    # 日历之外按「各工段最后一天」的班次模式顺延（人员按均值）
    last_day = max(day for _, day, _, _, _ in shift_rows)
    extended = set()
    for sec in list(calendar.keys()):
        template = [(t1.hour, t1.minute, t2.hour, t2.minute)
                    for s2, day, t1, t2, n in shift_rows
                    if s2 == sec and day.date() == last_day.date()]
        avg_head = (sum(n for s2, day, t1, t2, n in shift_rows
                        if s2 == sec and day.date() == last_day.date())
                    / max(len([1 for s2, day, t1, t2, n in shift_rows
                               if s2 == sec and day.date() == last_day.date()]), 1))
        for k in range(1, config.EXTEND_CALENDAR_DAYS + 1):
            extra_day = last_day + timedelta(days=k)
            for h1, m1, h2, m2 in template:
                s = extra_day.replace(hour=h1, minute=m1)
                e = extra_day.replace(hour=h2, minute=m2)
                if e <= s:
                    e += timedelta(days=1)
                calendar[sec].append((s, e))
                attendance[(sec, extra_day.date())] = attendance.get(
                    (sec, extra_day.date()), 0) + int(avg_head)
            extended.add(extra_day.date())
        calendar[sec].sort()

    data["calendar"] = calendar          # 工段 -> [(开始, 结束)] 排序班次窗口
    data["attendance"] = attendance      # (工段, 日期) -> 出勤人数
    data["calendar_extended_from"] = min(extended) if extended else None

    # 班次窗口 -> 出勤人数（人员约束用：窗口即班次，一一对应）
    interval_headcount = {}
    for sec, intervals in calendar.items():
        for (s, e) in intervals:
            interval_headcount[(sec, s, e)] = attendance.get((sec, s.date()), 0)
    data["interval_headcount"] = interval_headcount

    return data
