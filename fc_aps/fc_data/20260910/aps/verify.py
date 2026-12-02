import pandas as pd, sys, json, re
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8")
out = r"C:\Users\CC\Desktop\fc_aps\aps\output\排产结果.xlsx"

xl = pd.ExcelFile(out)
print("页签:", xl.sheet_names)

plan = pd.read_excel(out, sheet_name="排产计划")
print("\n排产计划:", len(plan), "行  延期:", int((plan["是否按期"]=="否").sum()))
for c in ["计划开始", "计划结束", "交期"]:
    plan[c] = pd.to_datetime(plan[c])

# 1) 机台不重叠
bad = 0
for m, g in plan.sort_values(["机台","计划开始"]).groupby("机台"):
    prev = None
    for _, r in g.iterrows():
        if prev is not None and r["计划开始"] < prev:
            bad += 1
        prev = r["计划结束"]
print("机台重叠冲突:", bad)

# 2) 模具并行份数
mold_qty = pd.read_excel(r"C:\Users\CC\Desktop\fc_aps\模具.xlsx").set_index("模具编号")["模具数量"].to_dict()
mold_bad = 0
for mold, g in plan[plan["模具"].notna()].groupby("模具"):
    if isinstance(mold, str):
        events = []
        for _, r in g.iterrows():
            events.append((r["计划开始"], 1)); events.append((r["计划结束"], -1))
        events.sort(key=lambda x: (x[0], x[1]))
        cur = 0
        for _, d in events:
            cur += d
            if cur > mold_qty.get(mold, 1):
                mold_bad += 1; break
print("模具超并行冲突:", mold_bad)

# 3) 人员约束：工段×班次窗口 并发人数 <= 出勤
import data_loader, sys as _
sys.path.insert(0, r"C:\Users\CC\Desktop\fc_aps\aps")
data = data_loader.load_all()
hc_bad = 0
for sec, intervals in data["calendar"].items():
    for (s, e) in intervals:
        used = 0
        for _, r in plan[plan["工段"]==sec].iterrows():
            # 与窗口有重叠的记录占用人员（保守）
            if r["计划开始"] < e and r["计划结束"] > s:
                used += r["人员"]
        cap = data["interval_headcount"].get((sec, s, e), 0)
        if used > cap:
            hc_bad += 1
print("人员超班次冲突(窗口数):", hc_bad)

# 4) 前置关系：父件开始 >= 子件结束（通过任务id关联：子件id形如 'N.L.K'，parent_id 记录在来源里没有——用 demand 重建）
import demand as dm
jobs, at, sr, ur, st = dm.build_jobs(data)
recs = {str(r["任务id"]): r for _, r in plan.iterrows()}
pre_bad = pre_ok = 0
for j in jobs:
    for pid in j.get("prereq_ids", []):
        if str(pid) in recs and str(j["id"]) in recs:
            if recs[str(j["id"])]["计划开始"] < recs[str(pid)]["计划结束"]:
                pre_bad += 1
            else:
                pre_ok += 1
print(f"前置关系: 满足 {pre_ok}, 违反 {pre_bad}")

# 5) 仿真对比
sim = pd.read_excel(out, sheet_name="仿真对比")
print("\n仿真对比:")
print(sim.to_string(index=False))

# 6) 甘特图 HTML 数据完整性
html = open(r"C:\Users\CC\Desktop\fc_aps\aps\output\排产甘特图.html", encoding="utf-8").read()
m = re.search(r'const DATA = (\{.*?\});\n', html, re.S)
d = json.loads(m.group(1))
print("\n甘特图数据集:", list(d.keys()))
for k, v in d.items():
    print(f"  {k}: {len(v['records'])} 条记录, 延期 {v['summary']['延期任务']}")
