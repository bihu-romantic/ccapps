# -*- coding: utf-8 -*-
"""需求与任务构建

流程：
1. 顶层净需求：报警表(+备库需求) 按交期从早到晚，用库存和在产冲抵；
2. BOM 展开：顶层任务逐级展开出自制子件任务（子件交期 = 父件交期 - 提前期），
   并记录父子前置关系（父件开工不得早于全部子件完工）；
3. 齐套校验：外购子件按 库存 + 到货计划 抵扣，缺口进「缺料明细」，
   并叠加「未领料」中该子件的未领风险；
4. 任务拆分：单任务加工时长超过阈值且有并行资源（多副模具/多台机）时拆成多份。
"""
import math
from datetime import timedelta

import config
from bom import BomExplorer


def build_jobs(data: dict):
    """构建全部排产任务。

    返回 (jobs, assembly_tasks, shortages, unissued_risk, stats)
    job 字段：id, material, name, org, due, qty, level, parent_id, source,
             is_component, prereq_ids, split_idx, split_total
    """
    bom = BomExplorer(data)
    jobs, shortages = [], []
    jid = 0

    # ---------------- 1. 顶层净需求 ----------------
    demand = data["demand"].dropna(subset=["发货日期"])
    demand = demand[demand["发货数量"].fillna(0) > 0]
    demand = demand.sort_values(["发货日期", "物料编码"])

    supply = {}
    supply.update(data.get("inventory", {}))
    for key, qty in data.get("wip", {}).items():
        supply[key] = supply.get(key, 0.0) + qty

    top_jobs = []
    for _, r in demand.iterrows():
        key = (r["物料编码"], r["组织编码"])
        need = float(r["发货数量"])
        avail = supply.get(key, 0.0)
        if avail >= need:
            supply[key] = avail - need
            continue
        net = need - avail
        if net < 1:
            continue
        supply[key] = 0.0
        top_jobs.append({
            "material": r["物料编码"], "org": r["组织编码"],
            "due": r["发货日期"], "qty": net, "source": r.get("来源", ""),
        })

    # ---------------- 2. BOM 展开生成子件任务 + 外购子件需求行 ----------------
    assembly_tasks = []
    for t in top_jobs:
        mat = t["material"]
        jid += 1
        parent_id = jid
        entry = {
            "id": parent_id, "material": mat,
            "name": data["material_name"].get(mat, ""),
            "org": t["org"], "due": t["due"], "qty": t["qty"],
            "level": bom.low_level(mat), "parent_id": None,
            "source": t["source"], "is_component": False,
            "prereq_ids": [], "split_idx": 0, "split_total": 1,
        }
        if data["material_machines"].get(mat):
            jobs.append(entry)
        else:
            assembly_tasks.append(entry)
        _expand_children(data, bom, entry, jobs, shortages)

    # 组件任务排序：层级深（低位码大）的先排，同级按交期
    jobs.sort(key=lambda j: (-j["level"], j["due"], j["material"]))

    # ---------------- 3. 齐套校验（外购子件：库存 + 到货计划 抵扣） ----------------
    shortage_rows = _net_shortages(data, shortages)

    # 未领料风险（独立清单，不参与抵扣，提示占用工单库存）
    unissued_risk = [
        {"子件物料": c, "物料名称": data["material_name"].get(c, ""),
         "未领数量": q, "风险说明": "已下达订单尚未领料，开工前需先发料"}
        for c, q in sorted(data.get("unissued", {}).items(), key=lambda x: -x[1])
        if q > 0]

    # ---------------- 4. 大任务拆分 ----------------
    split_count = _split_jobs(data, jobs)

    stats = {
        "顶层任务": len(top_jobs),
        "机台任务": len([j for j in jobs if not j["is_component"]]),
        "子件任务": len([j for j in jobs if j["is_component"]]),
        "装配任务": len(assembly_tasks),
        "拆分任务数": split_count,
        "拆分后任务总数": len(jobs),
        "缺料行数": len(shortage_rows),
        "BOM环路": len(bom.cycle_report()),
    }
    return jobs, assembly_tasks, shortage_rows, unissued_risk, stats


# ------------------------------------------------------------------
# 子件任务 / 外购需求行生成
# ------------------------------------------------------------------
def _expand_children(data, bom, parent_job, jobs, shortages):
    """按 BOM 广度优先展开父件任务的下级任务（深度受限防环）"""
    frontier = [(parent_job, 0)]
    guard = 0
    while frontier and guard < 20000:
        guard += 1
        pjob, depth = frontier.pop(0)
        if depth >= config.BOM_MAX_LEVEL:
            continue
        for child, per in bom.direct_children(pjob["material"]):
            if per <= 0:
                continue
            need = pjob["qty"] * per
            if need < 1:
                continue
            cname = data["material_name"].get(child, "")
            mfg = bom.is_mfg(child)
            has_machine = bool(data["material_machines"].get(child))
            if mfg and has_machine:
                # 自制子件 -> 生成机台任务，交期按层级提前
                child_due = pjob["due"] - timedelta(
                    hours=config.COMPONENT_LEAD_HOURS * (depth + 1))
                cj = {
                    "id": f"{pjob['id']}.{depth}.{len(jobs)}",
                    "material": child, "name": cname, "org": pjob["org"],
                    "due": child_due, "qty": need,
                    "level": bom.low_level(child), "parent_id": pjob["id"],
                    "source": f"{pjob['material']}的子件(L{depth + 1})",
                    "is_component": True,
                    "prereq_ids": [], "split_idx": 0, "split_total": 1,
                }
                jobs.append(cj)
                pjob["prereq_ids"].append(cj["id"])
                frontier.append((cj, depth + 1))
            else:
                # 外购/外协子件 -> 只做齐套校验
                shortages.append({
                    "子件物料": child, "物料名称": cname,
                    "父件物料": pjob["material"],
                    "需求数量": math.ceil(need),
                    "需要时间": pjob["due"] - timedelta(
                        hours=config.COMPONENT_LEAD_HOURS),
                })


def _net_shortages(data, shortages):
    """外购子件需求：按需要时间排序，用 库存 + 到货计划 抵扣，返回缺口行"""
    stock = dict(data.get("inventory_by_mat", {}))
    arrivals = data.get("arrivals", {})
    unissued = data.get("unissued", {})

    shortages = sorted(shortages, key=lambda r: (r["需要时间"], r["子件物料"]))
    rows = []
    for row in shortages:
        mat = row["子件物料"]
        need = row["需求数量"]
        avail = stock.get(mat, 0.0)
        used = min(avail, need)
        stock[mat] = avail - used
        arrived = sum(q for t, q in arrivals.get(mat, []) if t <= row["需要时间"])
        gap = need - used - arrived
        risk = unissued.get(mat, 0.0)
        if gap <= 0:
            row["缺口"] = 0
            row["现有库存"] = math.floor(avail)
            row["说明"] = "库存/到货可满足"
        else:
            row["缺口"] = math.ceil(gap)
            row["现有库存"] = math.floor(avail)
            row["说明"] = (f"缺料 {math.ceil(gap)}"
                          + (f"；另有在途未领料 {risk:g} 占用" if risk > 0 else ""))
        rows.append(row)
    # 有缺口的排前面
    rows.sort(key=lambda r: (-r["缺口"], r["子件物料"]))
    return rows


# ------------------------------------------------------------------
# 大任务拆分
# ------------------------------------------------------------------
def _split_jobs(data, jobs):
    """加工时长超过阈值且有并行资源时拆成多份，返回拆分任务数"""
    split_count = 0
    new_jobs = []
    for job in jobs:
        std = data["std_hours"].get(job["material"])
        if not std or std["小时产量"] <= 0:
            new_jobs.append(job)
            continue
        hours = job["qty"] / std["小时产量"]
        if hours <= config.SPLIT_MAX_HOURS or job["qty"] < config.SPLIT_MIN_QTY * 2:
            new_jobs.append(job)
            continue
        machines = data["material_machines"].get(job["material"], [])
        mold = data["material_mold"].get(job["material"])
        copies = data["mold_qty"].get(mold, 1) if mold else max(len(machines), 1)
        k = min(math.ceil(hours / config.SPLIT_MAX_HOURS),
                max(1, len(machines)), max(1, copies), config.SPLIT_MAX_PARTS)
        if k <= 1:
            new_jobs.append(job)
            continue
        base = job["qty"] // k
        parts = [base] * k
        for i in range(int(job["qty"] - base * k)):
            parts[i] += 1
        split_count += 1
        part_ids = []
        for i, q in enumerate(parts):
            if q <= 0:
                continue
            pj = dict(job)
            pj["id"] = f"{job['id']}#p{i}"
            pj["qty"] = q
            pj["split_idx"] = i
            pj["split_total"] = k
            new_jobs.append(pj)
            part_ids.append(pj["id"])
        # 原任务被 k 份替代：父件的前置引用重定向到全部拆分件
        job["_part_ids"] = part_ids

    # 重定向前置引用（原 id -> 拆分件 id 列表）
    remap = {j["id"]: j["_part_ids"] for j in jobs if j.get("_part_ids")}
    if remap:
        for job in new_jobs:
            expanded = []
            for pid in job["prereq_ids"]:
                expanded += remap.get(pid, [pid])
            job["prereq_ids"] = expanded
    return split_count
