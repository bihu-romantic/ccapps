"""整理场景3机加工案例的业务字段，并同步可导入种子。"""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CUSTOMERS = {
    "客户-A": ("工业传动", "按框架合同分批叫料，配套设备装配。", "工业配套业务组", "A"),
    "客户-B": ("通用机械", "按装配批次接收轴、齿轮和支架。", "工业配套业务组", "B"),
    "客户-HY": ("自动化装备", "按产线项目分批验收传动件和连接件。", "自动化业务组", "HY"),
    "客户-YH": ("液压装备", "装配计划驱动阀块、轴套和通用机加件的滚动补单。", "液压业务组", "YH"),
    "客户-JC": ("机器人集成", "小批装配使用法兰、轴套和定位零件。", "自动化业务组", "JC"),
    "客户-HX": ("设备维保", "按维修工单采购备件，订单批量小。", "售后备件组", "HX"),
}
PRODUCTS = {
    "传动轴": ("轴类件", "工业传动装配用轴，经车削、键槽铣削、外圆磨削和终检。", "01"),
    "齿轮毛坯": ("齿轮件", "齿轮毛坯是销售品名，交付前完成铣齿、钻孔、热处理、磨削和检验。", "02"),
    "安装支架": ("支撑件", "装配底座用板式支架，经铣面、钻孔和尺寸检验。", "03"),
    "轴承座": ("轴承座件", "支承结构用座体，经车削、端面铣削、螺栓孔钻削和终检。", "04"),
    "法兰盘": ("连接件", "装备接口用法兰，经车削、端面铣削、钻孔和检验。", "05"),
    "精密轴套": ("轴套件", "导向与支承用耐磨轴套，车削后精镗内孔并检验。", "06"),
    "定位销": ("定位件", "定位夹具及维修用销，车削后外圆磨削并检验。", "07"),
    "液压阀块": ("液压件", "液压分配组件，经铣削、钻孔、攻丝、清洗和封堵检验。", "08"),
}
LEGACY_FAMILIES = {
    "shaft": "传动轴", "gear": "齿轮毛坯", "bracket": "安装支架", "housing": "轴承座",
}
PROCESS = {
    "车削": ("车削", "按图加工回转表面，并检查首件尺寸。"),
    "磨削": ("磨削", "精加工接触表面，检查尺寸与粗糙度。"),
    "铣齿": ("齿形加工", "加工齿形，并检查齿距与轮廓。"),
    "铣削": ("铣削", "完成基准面或槽加工，并检查关键尺寸。"),
    "精镗": ("精镗", "精加工内孔，控制孔径和同轴度。"),
    "钻孔": ("钻孔", "按孔位图加工并检查孔径及位置。"),
    "攻丝": ("攻丝", "按图加工螺纹，使用通止规检验。"),
    "清洗": ("清洗", "清除切削液、毛刺和通道残屑。"),
    "热处理": ("热处理", "按炉次处理，出炉后检查硬度。"),
    "检验": ("质量检验", "按图纸检查关键尺寸，合格后入成品区。"),
}
SUPPLIERS = {
    "钢材供应商": ("主供", "钢棒、钢板和钢块的常规补货渠道，按采购路径的起订量和交期下单。"),
    "应急材料供应商": ("应急备供", "常用钢材的较短交期备供渠道，采购单价高于主供。"),
    "华东有色金属": ("主供", "供应法兰、阀块及轴套使用的定尺铝坯和黄铜坯。"),
    "不锈钢材料供应商": ("专料供应", "提供定位销使用的定尺不锈钢圆坯。"),
    "精工标准件供应商": ("标准件供应", "按整包供应液压阀块封堵用的螺纹堵头。"),
}
SHOP_AREAS = {
    "车床": "车削工段", "铣床": "铣削工段", "钻床": "钻攻工段",
    "磨床": "磨削工段", "检验台": "质量检验", "清洗台": "清洗工段",
    "热处理炉": "热处理工段",
}
FIRM_NOTES = {
    "MO-JG-ZZ-001": "已下达车削工单，领用钢棒并产出轴件半成品，后续转键槽铣削。",
    "MO-JG-ZZ-002": "已下达法兰钻孔工单，使用已铣毛坯，钻孔后转终检。",
    "PO-JG-ZT-001": "钢棒常规采购，供应商已确认交付。",
    "PO-JG-ZT-002": "法兰铝坯补货，供应商已确认到货日期。",
    "PO-JG-ZT-003": "阀块封堵件整包采购，供应商已确认到货日期。",
}


def order_fields(values):
    customer = CUSTOMERS.get(values["customer"])
    product = PRODUCTS.get(values["item"])
    if values["status"] != "open" or not (customer and product):
        return {}
    item = values["item"]
    if item == "定位销" or values["customer"] == "客户-HX":
        kind, reason = "维修备件", "跟随维修或备件领用需求交付。"
    elif values.get("category") in ("滚动订单", "滚动补单") or item == "液压阀块":
        kind, reason = "滚动补单", "依据客户下一装配周期的补货需求交付。"
    elif values["customer"] in ("客户-HY", "客户-JC") and item in ("法兰盘", "精密轴套"):
        kind, reason = "项目分批交付", "按项目装配节点备货，终检合格后发运。"
    else:
        kind, reason = "框架合同叫料", "按客户装配批次分批交付，同一框架号可对应多条交付明细。"
    contract = f"HJ-{customer[3]}-{product[2]}"
    return {
        "category": kind,
        "subcategory": contract,
        "owner": values.get("owner") or customer[2],
        "description": f"{contract} · {values['customer']} · {item}。{reason}",
    }


def case_fields(model, key, values):
    if model == "input.demand":
        return order_fields(values)
    if model == "input.customer" and key in CUSTOMERS:
        sector, desc, _, _ = CUSTOMERS[key]
        return {"category": "工业客户", "subcategory": sector, "description": desc}
    if model == "input.supplier" and key in SUPPLIERS:
        role, desc = SUPPLIERS[key]
        return {"category": "材料供应商", "subcategory": role, "description": desc}
    if model == "input.item":
        if key in PRODUCTS:
            family, desc, _ = PRODUCTS[key]
            return {"subcategory": family, "description": desc}
        if values.get("subcategory") in LEGACY_FAMILIES:
            product = LEGACY_FAMILIES[values["subcategory"]]
            return {"subcategory": PRODUCTS[product][0], "description": f"{product}工序中间件，按件流转。"}
        if values.get("subcategory") == "steel":
            return {"subcategory": "定尺钢坯"}
    if model == "input.operation" and values.get("item"):
        for word, (process, desc) in PROCESS.items():
            if word in key:
                return {"category": "机加工", "subcategory": process, "description": f"{values['item']}工序。{desc}"}
    if model == "input.resource":
        group = values.get("owner") or key
        area = SHOP_AREAS.get(group)
        if area:
            detail = (
                "设备组，工艺按可用成员及班次分配。"
                if key == group and group not in ("清洗台", "热处理炉")
                else "按设备班次和能力约束承接工序。"
            )
            return {"subcategory": area, "description": f"{area} · {key}。{detail}"}
    if model == "input.location" and key == "工厂":
        return {"category": "生产工厂", "description": "华辰精密机械零部件厂。原料收货、机加、热处理、终检和成品交付集中管理。"}
    if model == "input.buffer" and values.get("location") == "工厂":
        inventory_area = values.get("_case_inventory_area")
        if inventory_area:
            return {"category": inventory_area, "description": f"{inventory_area}的计划起点可用量，按件计量。"}
    if model == "input.operationplan" and key in FIRM_NOTES and values.get("status") == "confirmed":
        return {"remark": FIRM_NOTES[key]}
    return {}


def refine(rows):
    areas = {"原材料": "原料库", "半成品": "工序间周转", "成品": "成品待发"}
    item_areas = {
        row["pk"]: areas.get(row["fields"].get("category"))
        for row in rows if row["model"] == "input.item"
    }
    changes = []
    for row in rows:
        model, key, fields = row["model"], row["pk"], row["fields"]
        values = fields
        if model == "input.buffer":
            values = {**fields, "_case_inventory_area": item_areas.get(fields["item"])}
        new_fields = case_fields(model, key, values)
        if new_fields:
            changes.append((model, key, new_fields))
    return changes


def main():
    from collections import Counter, defaultdict
    import os
    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
    os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
    django.setup()
    from django.apps import apps
    from django.db import transaction

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="同步源文件和场景3现有记录")
    args = parser.parse_args()
    alias = "scenario3"
    fixture = ROOT / "demo_data/jobshop/input.json"
    rows = json.loads(fixture.read_text())
    live_changes = defaultdict(list)
    fixture_changes = 0
    for model, key, update in refine(rows):
        live_changes[model].append((key, update))
    by_record = {(row["model"], row["pk"]): row["fields"] for row in rows}
    for model, updates in live_changes.items():
        for key, update in updates:
            fields = by_record[model, key]
            if any(fields.get(k) != value for k, value in update.items()):
                fields.update(update)
                fixture_changes += 1

    modified = Counter()
    with transaction.atomic(using=alias):
        for model, updates in live_changes.items():
            manager = apps.get_model(model).objects.using(alias)
            queryset = manager.select_for_update() if args.apply else manager
            live = queryset.in_bulk([key for key, _ in updates])
            if len(live) != len(updates):
                missing = sorted({str(key) for key, _ in updates if key not in live})
                raise ValueError(f"{model} 源数据与场景3缺少对应记录：{missing[:10]}")
            updates_by_fields = defaultdict(list)
            for key, fields in updates:
                obj = live[key]
                if model == "input.demand" and obj.status != "open":
                    raise ValueError(f"订单 {key} 已关闭或状态已变更，请先核对源数据")
                if model == "input.operationplan" and obj.status != "confirmed":
                    raise ValueError(f"计划 {key} 的确认状态已变更，请先核对源数据")
                changed = {k: v for k, v in fields.items() if getattr(obj, k) != v}
                for field, value in changed.items():
                    setattr(obj, field, value)
                if changed:
                    updates_by_fields[tuple(changed)].append(obj)
                    modified[model] += 1
            if args.apply:
                for fields, objects in updates_by_fields.items():
                    manager.bulk_update(objects, fields, batch_size=250)
        if args.apply and fixture_changes:
            # input.json is a symlink to the fixture discovered by loaddata.
            path = fixture.resolve()
            temporary = path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
            temporary.replace(path)
    print(json.dumps({"updated_live": modified, "updated_fixture_rows": fixture_changes, "applied": args.apply}, ensure_ascii=False))


if __name__ == "__main__":
    main()
