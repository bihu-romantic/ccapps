#!/usr/bin/env python3
"""将机加工案例（scenario3）主数据英文名改为中文，并同步种子 JSON。

- 更新 demo_data/jobshop 下的 JSON，便于以后重新导入
- 在指定数据库中重命名 PK/FK 文本字段，并改写报价快照 JSON
- 不改系统参数名（quote.* / plan.* 等）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")

import django

django.setup()

from django.db import connections, transaction

# 长键优先替换，避免 Customer A 抢先改掉 Customer A Industries
MAP: dict[str, str] = {
    # 物料
    "All items": "全部物料",
    "Bearing Housing": "轴承座",
    "Drilled Bracket": "钻孔支架",
    "Drilled Gear": "钻孔齿轮",
    "Drilled Housing": "钻孔轴承座",
    "Drive Shaft": "传动轴",
    "Gear Blank": "齿轮毛坯",
    "Ground Gear": "磨削齿轮",
    "Ground Shaft": "磨削轴",
    "Hardened Gear": "热处理齿轮",
    "Milled Bracket": "铣削支架",
    "Milled Gear Teeth": "铣齿齿轮",
    "Milled Housing": "铣削轴承座",
    "Milled Shaft": "铣削轴",
    "Mounting Bracket": "安装支架",
    "Steel Block 100mm": "钢块100mm",
    "Steel Plate 10mm": "钢板10mm",
    "Steel Rod Ø50mm": "钢棒Ø50mm",
    "Turned Gear": "车削齿轮",
    "Turned Housing": "车削轴承座",
    "Turned Shaft": "车削轴",
    # 地点
    "All locations": "全部地点",
    "Customer A": "客户A仓",
    "Customer B": "客户B仓",
    "Factory": "工厂",
    # 客户
    "All customers": "全部客户",
    "Customer A Industries": "客户A工业",
    "Customer B Manufacturing": "客户B制造",
    # 供应商
    "Steel Supplier": "钢材供应商",
    # 工序
    "Drill Bracket Holes": "支架钻孔",
    "Drill Gear Center": "齿轮中心钻孔",
    "Drill Housing Bolt Holes": "轴承座螺栓孔钻孔",
    "Grind Gear": "齿轮磨削",
    "Grind Shaft": "轴磨削",
    "Heat Treat Gear": "齿轮热处理",
    "Inspect Bracket": "支架检验",
    "Inspect Gear": "齿轮检验",
    "Inspect Housing": "轴承座检验",
    "Inspect Shaft": "轴检验",
    "Mill Bracket": "支架铣削",
    "Mill Gear Teeth": "齿轮铣齿",
    "Mill Housing Face": "轴承座端面铣削",
    "Mill Shaft Keyway": "轴键槽铣削",
    "Turn Gear Blank": "齿轮毛坯车削",
    "Turn Housing": "轴承座车削",
    "Turn Shaft": "轴车削",
    # 资源
    "Drill Press": "钻床",
    "Grinder": "磨床",
    "Heat Treat Furnace": "热处理炉",
    "Inspection": "检验台",
    "Lathe": "车床",
    "Milling Machine": "铣床",
    # 日历
    "Heat Treat Calendar": "热处理日历",
    "Standard Week": "标准周",
    "Working Hours": "工作时段",
}

DEMAND_PREFIX = (
    ("History ", "历史 "),
    ("Forecast ", "预测 "),
)

SEED_FILES = (
    "input.json",
    "quote_examples.json",
    "quote_history_examples.json",
    "forecast.json",
    "execute.json",
)

# 子表先改、主键表后改；同表内 owner 等自引用随列一起改
PK_TABLES = (
    "item",
    "location",
    "customer",
    "supplier",
    "operation",
    "resource",
    "calendar",
    "demand",
)

FK_COLUMNS = (
    ("buffer", "item_id"),
    ("buffer", "location_id"),
    ("buffer", "maximum_calendar_id"),
    ("buffer", "minimum_calendar_id"),
    ("calendarbucket", "calendar_id"),
    ("customer", "owner_id"),
    ("demand", "customer_id"),
    ("demand", "item_id"),
    ("demand", "location_id"),
    ("demand", "operation_id"),
    ("distribution_item_network_policy", "item_id"),
    ("forecast", "customer_id"),
    ("forecast", "item_id"),
    ("forecast", "location_id"),
    ("forecast", "operation_id"),
    ("forecast", "name"),
    ("forecasthierarchy", "customer_id"),
    ("forecasthierarchy", "item_id"),
    ("forecasthierarchy", "location_id"),
    ("forecastplan", "customer_id"),
    ("forecastplan", "item_id"),
    ("forecastplan", "location_id"),
    ("item", "owner_id"),
    ("itemdistribution", "item_id"),
    ("itemdistribution", "location_id"),
    ("itemdistribution", "origin_id"),
    ("itemdistribution", "resource_id"),
    ("itemsupplier", "item_id"),
    ("itemsupplier", "location_id"),
    ("itemsupplier", "resource_id"),
    ("itemsupplier", "supplier_id"),
    ("location", "owner_id"),
    ("location", "available_id"),
    ("operation", "item_id"),
    ("operation", "location_id"),
    ("operation", "owner_id"),
    ("operation", "available_id"),
    ("operation_dependency", "blockedby_id"),
    ("operation_dependency", "operation_id"),
    ("operationmaterial", "item_id"),
    ("operationmaterial", "location_id"),
    ("operationmaterial", "operation_id"),
    ("operationplan", "destination_id"),
    ("operationplan", "item_id"),
    ("operationplan", "location_id"),
    ("operationplan", "operation_id"),
    ("operationplan", "origin_id"),
    ("operationplan", "owner_id"),
    ("operationplan", "supplier_id"),
    ("operationplan", "name"),
    ("operationplanmaterial", "item_id"),
    ("operationplanmaterial", "location_id"),
    ("operationplanresource", "resource_id"),
    ("operationresource", "operation_id"),
    ("operationresource", "resource_id"),
    ("quote_batch_inventory", "item_id"),
    ("quote_batch_inventory", "location_id"),
    ("quote_deliveryquote", "customer_id"),
    ("quote_deliveryquote", "item_id"),
    ("quote_deliveryquote", "location_id"),
    ("quote_deliveryquote", "operation_id"),
    ("quote_document", "customer_id"),
    ("resource", "efficiency_calendar_id"),
    ("resource", "location_id"),
    ("resource", "maximum_calendar_id"),
    ("resource", "owner_id"),
    ("resourceskill", "resource_id"),
    ("safetystock_replenishmentassignment", "calendar_id"),
    ("safetystock_replenishmentcalendar", "calendar_id"),
    ("setuprule", "resource_id"),
    ("suboperation", "operation_id"),
    ("suboperation", "suboperation_id"),
    ("supplier", "owner_id"),
    ("supplier", "available_id"),
    ("ax_buffer", "item"),
    ("ax_buffer", "location"),
    ("ax_demand", "customer"),
    ("ax_demand", "item"),
    ("ax_demand", "location"),
    ("ax_demand", "name"),
    ("ax_operationplan", "item"),
    ("ax_operationplan", "location"),
    ("ax_operationplan", "name"),
    ("ax_operationplan", "operation"),
    ("ax_operationplan", "supplier"),
    ("out_constraint", "item"),
    ("out_constraint", "name"),
    ("out_problem", "name"),
    ("out_resourceplan", "resource"),
)


def ordered_pairs() -> list[tuple[str, str]]:
    pairs = list(MAP.items())
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


def translate_text(value: str) -> str:
    if not value:
        return value
    for english, chinese in ordered_pairs():
        if english in value:
            value = value.replace(english, chinese)
    for english, chinese in DEMAND_PREFIX:
        if value.startswith(english):
            value = chinese + value[len(english) :]
    return value


def parse_json(value):
    if isinstance(value, (bytes, memoryview)):
        value = bytes(value).decode()
    if isinstance(value, str):
        value = json.loads(value)
        while isinstance(value, str):
            value = json.loads(value)
    return value


def rewrite_json(node):
    node = parse_json(node) if isinstance(node, (str, bytes, memoryview)) else node
    if isinstance(node, dict):
        return {
            translate_text(k) if isinstance(k, str) else k: rewrite_json(v)
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [rewrite_json(v) for v in node]
    if isinstance(node, str):
        return translate_text(node)
    return node


def update_seed_files(seed_dir: Path) -> list[str]:
    changed = []
    for name in SEED_FILES:
        path = seed_dir / name
        if not path.exists():
            continue
        original = path.read_text(encoding="utf-8")
        updated = original
        for english, chinese in ordered_pairs():
            updated = updated.replace(english, chinese)
        for english, chinese in DEMAND_PREFIX:
            updated = updated.replace(f'"{english}', f'"{chinese}')
            updated = updated.replace(f": {english}", f": {chinese}")
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed.append(str(path.relative_to(ROOT)))
    return changed


def table_exists(cursor, table: str) -> bool:
    cursor.execute(
        "select 1 from information_schema.tables where table_schema='public' and table_name=%s",
        [table],
    )
    return cursor.fetchone() is not None


def column_exists(cursor, table: str, column: str) -> bool:
    cursor.execute(
        """
        select 1 from information_schema.columns
        where table_schema='public' and table_name=%s and column_name=%s
        """,
        [table, column],
    )
    return cursor.fetchone() is not None


def rename_database(database: str) -> dict:
    stats = {"columns": 0, "pk_rows": 0, "demand_rows": 0, "snapshots": 0, "segments": 0}
    pairs = ordered_pairs()
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            # 暂时关闭 FK 触发，避免 NO ACTION 阻断主键更名
            cursor.execute("set local session_replication_role = replica")

            for table, column in FK_COLUMNS:
                if not table_exists(cursor, table) or not column_exists(cursor, table, column):
                    continue
                for english, chinese in pairs:
                    cursor.execute(
                        f'update "{table}" set "{column}" = %s where "{column}" = %s',
                        [chinese, english],
                    )
                    stats["columns"] += cursor.rowcount
                if table in {"demand", "ax_demand"} and column == "name":
                    for english, chinese in DEMAND_PREFIX:
                        cursor.execute(
                            f"""
                            update "{table}"
                            set "{column}" = %s || substr("{column}", %s)
                            where "{column}" like %s
                            """,
                            [chinese, len(english) + 1, english + "%"],
                        )
                        stats["demand_rows"] += cursor.rowcount

            for table in PK_TABLES:
                if not table_exists(cursor, table):
                    continue
                for english, chinese in pairs:
                    cursor.execute(
                        f'update "{table}" set name = %s where name = %s',
                        [chinese, english],
                    )
                    stats["pk_rows"] += cursor.rowcount
                if table == "demand":
                    for english, chinese in DEMAND_PREFIX:
                        cursor.execute(
                            """
                            update demand
                            set name = %s || substr(name, %s)
                            where name like %s
                            """,
                            [chinese, len(english) + 1, english + "%"],
                        )
                        stats["demand_rows"] += cursor.rowcount

            if table_exists(cursor, "quote_costsnapshot"):
                cursor.execute("select id, input_data, result from quote_costsnapshot")
                rows = cursor.fetchall()
                for identifier, input_data, result in rows:
                    new_input = rewrite_json(input_data)
                    new_result = rewrite_json(result)
                    if new_input != input_data or new_result != result:
                        cursor.execute(
                            """
                            update quote_costsnapshot
                            set input_data = %s::jsonb, result = %s::jsonb
                            where id = %s
                            """,
                            [json.dumps(new_input, ensure_ascii=False), json.dumps(new_result, ensure_ascii=False), identifier],
                        )
                        stats["snapshots"] += 1

            if table_exists(cursor, "quote_deliveryquote"):
                cursor.execute("select id, quote_data from quote_deliveryquote where quote_data is not null")
                for identifier, quote_data in cursor.fetchall():
                    new_data = rewrite_json(quote_data)
                    if new_data != quote_data:
                        cursor.execute(
                            "update quote_deliveryquote set quote_data = %s::jsonb where id = %s",
                            [json.dumps(new_data, ensure_ascii=False), identifier],
                        )

            if table_exists(cursor, "safetystock_segment"):
                cursor.execute(
                    """
                    update safetystock_segment
                    set query = %s
                    where name = %s or query like %s
                    """,
                    [
                        "item.name like '钢%'",
                        "机加工原料库",
                        "%Steel %",
                    ],
                )
                stats["segments"] += cursor.rowcount

            # 预测模型主键常拼成 "Item @ Location @ Customer"，需整行改成中文
            if table_exists(cursor, "forecast"):
                cursor.execute(
                    """
                    update forecast
                    set name = item_id || ' @ ' || location_id || ' @ ' || customer_id,
                        description = '基于机加工案例两年历史订单的日度预测。'
                    where method = 'automatic'
                       or name ~ '[A-Za-z]'
                    """
                )
                stats["forecast_names"] = cursor.rowcount

            cursor.execute("set local session_replication_role = DEFAULT")
    return stats


def remaining_english(database: str) -> list[str]:
    leftovers = []
    with connections[database].cursor() as cursor:
        for table in ("item", "location", "customer", "supplier", "operation", "resource", "calendar"):
            cursor.execute(f'select name from "{table}" order by name')
            for (name,) in cursor.fetchall():
                if re.search(r"[A-Za-z]", name or ""):
                    leftovers.append(f"{table}:{name}")
        cursor.execute("select name from demand where name ~ '[A-Za-z]' order by name limit 20")
        leftovers.extend(f"demand:{name}" for (name,) in cursor.fetchall())
        cursor.execute("select item_id, location_id, customer_id from quote_deliveryquote")
        for item, location, customer in cursor.fetchall():
            for label, value in (("item", item), ("location", location), ("customer", customer)):
                if value and re.search(r"[A-Za-z]", value):
                    leftovers.append(f"quote.{label}:{value}")
    return leftovers


def main():
    parser = argparse.ArgumentParser(description="机加工案例英文主数据转中文")
    parser.add_argument("--database", default="scenario3")
    parser.add_argument("--skip-seed", action="store_true")
    parser.add_argument("--skip-db", action="store_true")
    args = parser.parse_args()

    seed_dir = ROOT / "demo_data" / "jobshop"
    if not args.skip_seed:
        changed = update_seed_files(seed_dir)
        print("已更新种子文件:", ", ".join(changed) or "无变化")

    # 同步智能体配置脚本中的原料筛选
    prepare = ROOT / "scripts" / "prepare_jobshop_agents.py"
    text = prepare.read_text(encoding="utf-8")
    new_text = text.replace(
        "item.name like 'Steel %'",
        "item.name like '钢%'",
    )
    if new_text != text:
        prepare.write_text(new_text, encoding="utf-8")
        print("已更新 scripts/prepare_jobshop_agents.py 原料筛选")

    if not args.skip_db:
        stats = rename_database(args.database)
        print("数据库重命名统计:", json.dumps(stats, ensure_ascii=False))
        leftovers = remaining_english(args.database)
        if leftovers:
            print("仍含拉丁字母的名称（可能可接受）:")
            for item in leftovers[:40]:
                print(" ", item)
        else:
            print("主数据与报价外键已无英文名")


if __name__ == "__main__":
    main()
