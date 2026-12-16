"""Scenario 7 workshop annotations and reconciled metrics from saved schedules."""
from collections import Counter, defaultdict
from datetime import timedelta

from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill

from scripts.fc_daily_projection import number


def read_resources(cursor):
    cursor.execute("""
        select l.operationplan_id, r.category, r.name
        from operationplanresource l join resource r on r.name=l.resource_id
        where l.quantity<>0 order by l.operationplan_id,r.name
    """)
    resources = defaultdict(lambda: defaultdict(list))
    for r in cursor:
        resources[r["operationplan_id"]][r["category"]].append(r["name"])
    return resources


def section(ws, title, headers, rows):
    n = ws.max_row + 2
    ws.merge_cells(start_row=n, end_row=n, start_column=1, end_column=8)
    for j, row in enumerate([[title], headers, *rows]):
        ws.row_dimensions[n+j].height = 26
        for i, value in enumerate(row, 1):
            c = ws.cell(n+j, i, value)
            c.alignment = Alignment(horizontal="left" if i == 1 else "center",
                                    vertical="center", wrap_text=True)
            c.fill = PatternFill("solid", fgColor="204664" if not j else
                                 "FFE2C3" if j == 1 else "EFF5FA" if j % 2 == 0 else "FFFFFF")
            c.font = Font(name="微软雅黑", size=10, bold=j<2,
                          color="FFFFFF" if not j else "173950")
            if j >= 2 and headers[i-1].endswith("率") and value is not None:
                c.number_format = "0.00%"


def annotate(book, plans, start):
    end = start + timedelta(days=3)
    overview, details, output, missing = [], [], [], []
    for label, (tasks, resources, demands, deliveries) in plans.items():
        # An order can have several shipments. Do not count a partial shipment
        # as a completed order or deduct already shipped units a second time.
        old = {r["name"]: r for r in demands if r["category"] == "预警"
               and r["status"] == "open" and r["due"] < start and r["quantity"] > 0}
        def remaining(k, boundary, inclusive):
            shipped = sum(q for t, q in deliveries[k] if t < boundary or (inclusive and t == boundary))
            return max(0, old[k]["quantity"] - shipped)

        initial = {k: remaining(k, start, False) for k in old}
        initial = {k: q for k,q in initial.items() if q > 0}
        for day in range(1,4):
            cutoff = start + timedelta(days=day)
            pending = {k: remaining(k, cutoff, True) for k in initial}
            completed = len(initial) - sum(q > 0 for q in pending.values())
            units = sum(initial.values())
            overview.append([label, f"第{day}日累计", len(initial), completed,
                             completed/len(initial) if initial else "—", units,
                             units-sum(pending.values()), sum(pending.values())])
        for k in sorted(initial):
            d = old[k]
            details.append([label, d["item_id"], d["due"].strftime("%m-%d %H:%M"),
                            initial[k], *[remaining(k,start+timedelta(days=j),True)
                                          for j in (1,2,3)], "已清" if not pending[k] else "未清"])
        grouped = defaultdict(list)
        items = set()
        for ws in book:
            if not ws.title.startswith(label + "_"):
                continue
            ws.column_dimensions["AI"].width = 32
            ws.column_dimensions["C"].width = 18
            for j in (36,37,38):
                ws.cell(7,j).comment = Comment(
                    "生产日从08时起。当天有到期需求，取各交期扣减后的最低余额；无到期需求取日末余额。"
                    "发货日次日08:00扣减原始预警，准点完工计入当期。未入库订单不扣减。日末预计库存见右侧。", "指标说明")
            for row in range(8,ws.max_row+1):
                ref = ws.cell(row,4).value
                if ref is not None:
                    grouped[str(ref)].append((ws,row))
                    items.add(ws.cell(row,6).value)

        for d in sorted(demands, key=lambda x: (x["due"],x["name"])):
            if (d["category"] != "预警" or d["status"] != "open" or d["item_id"] in items
                    or not start <= d["due"] <= end or d["quantity"] <= 0):
                continue
            flows = deliveries[d["name"]]
            timely = sum(q for t,q in flows if t <= d["due"])
            if timely < d["quantity"]:
                missing.append([label, d["item_id"], d["due"].strftime("%m-%d %H:%M:%S"),
                                d["quantity"], timely, d["quantity"]-timely,
                                sum(q for t,q in flows if t<=end), d["name"]])

        total = Counter()
        for ref, locations in grouped.items():
            task = tasks[ref]
            values = {tuple(sum(number(ws.cell(row,c).value or 0) for c in pair)
                            for pair in [(18,19),(22,23),(27,28)]) for ws,row in locations}
            if len(values) != 1:
                raise ValueError(f"{label} 工单 {ref} 跨工段数量不一致")
            amounts = values.pop()
            for day, qty in enumerate(amounts):
                total[day] += qty
            total["extra"] += (len(locations)-1)*sum(amounts)
            total["duplicate"] += len(locations)>1
            for i,(ws,row) in enumerate(locations):
                remarks = []
                machine = ws.cell(row,3)
                if not machine.value:
                    assigned = resources[ref]
                    if assigned.get("设备"):
                        machine.value = "、".join(assigned["设备"])
                        machine.alignment = Alignment(wrap_text=True,vertical="center")
                    else:
                        remarks.append("未关联机台" + ("（人员、模具）" if assigned.get("模具")
                                                        and assigned.get("人员") else ""))
                        machine.comment = Comment("工单关联资源：" + "、".join(
                            name for names in assigned.values() for name in names), "资源核对")
                finish = task["enddate"].replace(tzinfo=None)
                if finish > end and task["startdate"].replace(tzinfo=None) < end:
                    remarks.append(f"跨期在制 · {finish:%m-%d %H:%M} 完工")
                if len(locations)>1:
                    remarks.append("跨工段 · 汇总计一次" if i == 0 else
                                   f"跨工段 · 已计入{locations[0][0].title.split('_')[-1]}")
                if remarks:
                    c = ws.cell(row,35)
                    c.value = "\n".join(([str(c.value)] if c.value else []) + remarks)
                    c.alignment = Alignment(wrap_text=True,vertical="center")
                    c.font = Font(name="微软雅黑",size=9,color="914200")
                    ws.row_dimensions[row].height = max(ws.row_dimensions[row].height or 0,
                                                         18*len(c.value.splitlines()))
        output.append([label,len(grouped),total["duplicate"],total["extra"],
                       total[0],total[1],total[2],sum(total[i] for i in range(3))])

    ws = book["三日指标"]
    if ws.max_row > 9 and str(ws["A11"].value).startswith("工段表产量"):
        for area in list(ws.merged_cells.ranges):
            if area.min_row >= 11:
                ws.unmerge_cells(str(area))
        ws.delete_rows(10,ws.max_row-9)
    section(ws,"工段表产量  ·  同一方案按任务单号去重，仅统计表内工单，含半成品",
            ["方案","工单数","跨工段工单数","剔除重复数量","首日完工量","次日完工量","第三日完工量","三日完工量"],output)
    section(ws,"期初逾期预警消化  ·  按计划交付累计，不计入上方三日按期率",
            ["方案","统计时点","期初逾期单数","累计补齐单数","逾期消化率","期初欠交量","累计补交量","剩余欠交量"],overview)
    if details:
        section(ws,"期初逾期明细  ·  按原订单分别统计，数量为各生产日结束时尚未交付的件数",
                ["方案","物料","原交期","期初欠交","首日剩余","次日剩余","第三日剩余","三日状态"],details)
    if missing:
        section(ws,"工段表未列出的未按期预警  ·  已计入三日按期率，缺口按原交期计算",
                ["方案","物料","原交期","需求量","按期交付量","交期缺口量","三日累计交付量","订单编号"],missing)
        for row in range(ws.max_row-len(missing)+1,ws.max_row+1):
            ws.row_dimensions[row].height = 52
    notes = book["规则与指标说明"]
    rules = {
        "目标":"优先首日预警交付，兼顾后续交付与未入库生产任务。未入库按完工量考核。",
        "资源关系":"按关联资源显示机台、人员和模具。未关联机台的工单需核实工艺，不能据此认定为人工工序。",
        "库存关系":"期初可用量＝即时库存＋已完工未入库－未发货。未发货为另行预留的订单，与预警独立。期初不足保留负数。库存表无记录的物料按零起算，见起点批注。",
        "交期缺口":"AJ 至 AL 列以次日08:00为交期，扣减前先计入准点完工量。当前每天只有一个交期，故与日末余额相同。负数表示短缺，同一物料重复展示的数值不可相加。",
        "日末预计库存":"AN 至 AP 列＝上日结存＋制造入库－生产领料－原始预警量。按物料流水时间入账，含共模产出。发货日的交期统一为次日08:00。次日08时整完工计入刚结束的夜班，开班领料计入新班次。",
        "指标范围":"三日按期率和逾期明细沿用求解时的净订单及交期。库存独立使用原始报警表，含已被抵扣的预警，不重复扣发货流水。两种统计的订单范围不同。",
        "未入库":"未入库订单仅作为生产任务，不按订单数量或原计划完工时间扣减库存。按本轮排产的完工入库时间增加余额。",
        "逾期消化":"按求解时的订单交期单独考核。累计足量补交单数÷期初逾期单数。已排交付不代表实际发货。",
        "跨工段":"同一任务在参与工段保留完整排产，三日指标按方案及任务单号只计一次。各工段人时保留实际占用。",
        "跨期在制":"窗口内开工但窗口结束后完工，仅计窗口内占用。数量按完成班次归属，不提前计入三日完工量。",
    }
    existing = {c.value:c.row for c in notes["A"]}
    for key,text in rules.items():
        row = existing.get(key,notes.max_row+1)
        notes.cell(row,1,key)
        notes.cell(row,2,text)
        notes.cell(row,2).alignment = Alignment(vertical="center",wrap_text=True)
        notes.row_dimensions[row].height = 42
