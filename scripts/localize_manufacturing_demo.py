#!/usr/bin/env python3
"""中文化家具厂或分销示例源文件，并同步已有场景；不重置业务数量、费率或日期。"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST', '127.0.0.1')

NAMES = {
    'All items': '全部物料', 'All locations': '全部地点', 'All customers': '全部客户',
    'chair': '椅子', 'varnished chair': '上漆椅子', 'round table': '圆桌',
    'square table': '方桌', 'table leg': '桌腿', 'chair leg': '椅腿',
    'wooden beam': '木梁', 'wooden panel': '木板', 'grinded wooden panel': '打磨木板',
    'cushion': '坐垫', 'screws': '螺钉',
    'shop 1': '门店1', 'shop 2': '门店2', 'warehouse': '仓库', 'factory': '工厂',
    'Customer near shop 1': '门店1客户', 'Customer near shop 2': '门店2客户',
    'chair supplier': '椅子供应商', 'cushion supplier': '坐垫供应商',
    'screw supplier': '螺钉供应商', 'wood supplier': '木材供应商',
    'assembly line': '装配线', 'grinder': '打磨设备', 'operators': '操作人员', 'saw': '锯切设备',
    'Antonio': '安东尼奥', 'Carl': '卡尔', 'Philippe': '菲利普',
    'Varnish chair': '椅子上漆', 'Apply varnish for chair': '椅子涂漆',
    'Drying varnish for chair': '椅子漆面干燥', 'Assemble chair': '组装椅子',
    'Assemble round table': '组装圆桌', 'Assemble square table': '组装方桌',
    'Grind wooden panel': '打磨木板工序', 'Saw chair leg': '锯切椅腿', 'Saw table leg': '锯切桌腿',
    'Sawing skill': '锯切技能', 'Varnish skill': '涂漆技能',
    'Working Days': '工作日历', 'Calendar for Antonio': '安东尼奥工作日历',
    'Calendar for Carl': '卡尔工作日历', 'Calendar for Philippe': '菲利普工作日历',
    'assembly line capacity @ factory': '工厂装配线产能日历',
    'grinder capacity @ factory': '工厂打磨设备产能日历',
    'saw capacity @ factory': '工厂锯切设备产能日历',
    'furniture component': '家具部件', 'raw material': '原材料', 'furniture': '家具',
    'assessory': '配件', 'table': '桌类', 'general': '通用', 'varnish': '涂漆',
    'assembling': '装配', 'transforming': '加工', 'production': '生产',
    'human': '人员', 'machine': '设备',
}
NAMES.update({f'History {i}': f'历史订单{i}' for i in range(1, 205)})
NAMES.update({f'Demand {i:02}': f'销售订单{i:02}' for i in range(1, 17)})
PATTERN = re.compile(r'(?<![A-Za-z0-9_])(?:' + '|'.join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True)) + r')(?![A-Za-z0-9_])')
DATASET = 'manufacturing_demo'
FIXTURE_APPS = ('input', 'forecast', 'execute', 'metrics', 'archive')


def configure_dataset(alias):
    global NAMES, PATTERN, DATASET, FIXTURE_APPS
    if alias == 'scenario1':
        return
    DATASET = 'distribution_demo'
    FIXTURE_APPS = ('input', 'forecast', 'execute')
    NAMES = {
        'All items': '全部物料', 'All material': '全部器材', 'All sports gear': '全部运动装备',
        'All locations': '全部地点', 'Generic customer': '普通客户',
        'All-surface tennis shoes': '全场地网球鞋', 'Clay tennis shoes': '红土场网球鞋',
        'Tennis tee-shirt long sleeves': '长袖网球运动衫',
        'Clay tennis ball pack': '红土场网球四只装',
        'All-surface tennis ball pack': '全场地网球四只装',
        'Hard tennis ball pack': '硬地网球四只装',
        'Tennis racket': '网球拍', 'Novak racket': '德约款网球拍',
        'Tennis short': '网球运动短裤', 'Socks': '运动袜', 'Umpire chair': '裁判椅',
        'Tennis shoes': '网球鞋', 'Tennis tee-shirt': '网球运动衫',
        'Tennis ball pack': '网球套装', 'Tennis socks': '网球运动袜',
        'Tennis shop Paris': '巴黎网球门店', 'Tennis shop Brussels': '布鲁塞尔网球门店',
        'RDC': '区域配送中心', 'Tennis gear supplier': '网球装备供应商',
        'Tennis material supplier': '网球器材供应商',
        'This item is used for aggregated forecasting information': '用于汇总预测信息的上级物料',
        '4 tennis balls in a pack for clay surface': '适用于红土场地，每包四只网球',
        '4 yellow balls for all surfaces': '适用于各类场地，每包四只黄色网球',
        '4 yellow tennis balls for hard surface': '适用于硬地场地，每包四只黄色网球',
        'The racket everyone is dreaming of': '专业款网球拍',
        'Tennis shop at Paris': '巴黎网球用品门店',
        'Tennis shop at Brussels': '布鲁塞尔网球用品门店',
        'Regional Distribution Center': '区域配送中心',
        'Dummy location for aggregating forecast results': '用于汇总预测结果的上级地点',
        'All parts in RDC': '配送中心全部物料',
        'All parts in shops': '门店全部物料',
        'Cheap parts in Paris': '巴黎门店低价物料',
        'Expensive parts in Brussels': '布鲁塞尔门店高价物料',
        'parts less than 20 in Tennis shop Paris': '巴黎网球门店单价不高于20的物料',
        'Parts with a price higher than 50 in Tennis shop Brussels location': '布鲁塞尔网球门店单价高于50的物料',
        'No more than 3 months of forecast as safety stock': '安全库存不超过三个月的预测需求',
        'Fill rate minimum of 98% for cheap parts in Paris': '巴黎门店低价物料的满足率不低于百分之九十八',
        'Always replenish a minimum of 3 months of forecast from suppliers': '向供应商补货时至少覆盖三个月的预测需求',
        'shop': '门店',
    }
    PATTERN = re.compile(r'(?<![A-Za-z0-9_])(?:' + '|'.join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True)) + r')(?![A-Za-z0-9_])')


def translate(value):
    if isinstance(value, str):
        # 采购和配送的自动操作名称也是引擎查找键，保留其固定语法。
        value = re.sub(r'采购([^\n]+?)至([^\n]+?)（供应商：([^\n]+?)）', r'Purchase \1 @ \2 from \3', value)
        value = re.sub(r'配送([^\n]+?)（从([^\n]+?)至([^\n]+?)）', r'Ship \1 from \2 to \3', value)
        value = PATTERN.sub(lambda m: NAMES[m.group()], value)
        if DATASET == 'distribution_demo':
            value = re.sub(r'^sale\s+', '销售 ', value)
            value = re.sub(r'\b(\d+) W(\d+)\b', r'\1年第\2周', value)
        return value
    if isinstance(value, list):
        return [translate(v) for v in value]
    if isinstance(value, dict):
        return {translate(k): translate(v) for k, v in value.items()}
    return value


def source_files():
    return [ROOT / 'ccAPPSdb' / app / 'fixtures' / (DATASET + '.json')
            for app in FIXTURE_APPS]


def localize_sources(artifact, write):
    from ccAPPSdb.common.parameter_descriptions import parameter_description
    labels = json.loads((ROOT / 'ccAPPSdb/forecast/frontend/src/i18n/translations/zh-hans.json').read_text())['measure']
    for path in source_files():
        original = path.read_text()
        records = json.loads(original)
        for record in records:
            fields = record['fields']
            if record['model'] == 'common.userpreference':
                # UI preferences contain executable mode names, field keys and filters.
                # They are not business labels and must never be translated.
                continue
            elif record['model'] == 'common.parameter':
                key = fields.get('name', record.get('pk'))
                description = parameter_description(key)
                if description:
                    fields['description'] = description
            elif record['model'] == 'forecast.measure':
                fields['label'] = labels.get(fields['name'], fields.get('label'))
                descriptions = {'forecasttotal': '用于生成供应计划的预测需求总量。',
                                'nodata': '标记销售历史中缺少数据的时间段。'}
                if fields['name'] in descriptions:
                    fields['description'] = descriptions[fields['name']]
            else:
                record.update(translate(record))
        if write:
            (artifact / (path.parent.parent.name + '_source_before.json')).write_text(original)
            path.write_text(json.dumps(records, ensure_ascii=False, indent=4) + '\n')
        print('源文件', path.relative_to(ROOT), len(records))


def synchronize(alias, artifact, apply):
    from django.conf import settings
    from django.db import connections, transaction
    from psycopg2 import sql
    connection = connections[alias]
    # 明确限定业务表，技术枚举、算法名称、参数键和用户账号不作替换。
    excluded = {'common_parameter', 'measure', 'common_user', 'common_attribute', 'common_scenario',
                'common_bucket', 'common_bucketdetail', 'common_follower', 'common_notification',
                'common_preference'}
    def business(table):
        return (table.startswith(('quote_', 'safetystock_', 'distribution_', 'out_', 'ax_')) or table in {
            'item','location','customer','supplier','resource','calendar','calendarbucket','skill',
            'resourceskill','buffer','demand','forecast','forecastplan','forecasthierarchy',
            'operation','operation_dependency','operationmaterial','operationresource',
            'operationplan','operationplanmaterial','operationplanresource','suboperation',
            'itemsupplier','itemdistribution','common_preference','common_comment'}) and table not in excluded
    protected = {'type','status','method','out_method','source','entity','rule','actor','confirmed_by',
                 'inventory_type','username','email','key','property','content_type_id'}
    with connection.cursor() as cursor:
        cursor.execute("SELECT table_name,column_name,data_type FROM information_schema.columns WHERE table_schema='public' AND data_type IN ('text','character varying','json','jsonb') ORDER BY table_name,ordinal_position")
        columns = {}
        for table, name, datatype in cursor.fetchall():
            if business(table) and name not in protected:
                columns.setdefault(table, []).append((name, datatype))
    if apply:
        config = settings.DATABASES[alias]
        env = {**os.environ, 'PGPASSWORD': config.get('PASSWORD', '')}
        target = artifact / 'scenario_before.dump'
        subprocess.run(['pg_dump','-Fc','-h',config.get('HOST') or '127.0.0.1',
                        '-p',str(config.get('PORT') or 5432),'-U',config['USER'],
                        '-f',str(target),config['NAME']],env=env,check=True)
        target.chmod(0o600)
    report = {}
    with transaction.atomic(using=alias):
        with connection.cursor() as cursor:
            cursor.execute("SELECT conrelid::regclass::text,conname FROM pg_constraint WHERE contype='f' AND NOT condeferrable AND confrelid='demand'::regclass")
            immediate = cursor.fetchall()
            if apply:
                for table, constraint in immediate:
                    cursor.execute(sql.SQL('ALTER TABLE {} ALTER CONSTRAINT {} DEFERRABLE INITIALLY DEFERRED').format(sql.Identifier(table),sql.Identifier(constraint)))
                cursor.execute('SET CONSTRAINTS ALL DEFERRED')
            for table, fields in columns.items():
                cursor.execute(sql.SQL('SELECT ctid::text,{} FROM {}').format(
                    sql.SQL(',').join(sql.Identifier(n) for n,_ in fields),sql.Identifier(table)))
                rows = cursor.fetchall()
                changed = 0
                for row in rows:
                    updates = []
                    for (name, datatype), value in zip(fields, row[1:]):
                        if datatype in ('json', 'jsonb') and isinstance(value, str):
                            value = json.loads(value)
                        original_value = value
                        new = translate(value)
                        if datatype in ('json', 'jsonb'):
                            assert type(new) is type(value), (table, name, '结构化字段类型不应改变')
                        if new != original_value:
                            updates.append((name,datatype,new))
                    if not updates:
                        continue
                    changed += 1
                    if apply:
                        assignments = sql.SQL(',').join(sql.SQL('{} = %s' + ('::jsonb' if typ in ('json','jsonb') else '')).format(sql.Identifier(name)) for name,typ,_ in updates)
                        args = [json.dumps(v,ensure_ascii=False) if typ in ('json','jsonb') else v for _,typ,v in updates]
                        cursor.execute(sql.SQL('UPDATE {} SET {} WHERE ctid=%s::tid').format(sql.Identifier(table),assignments),args+[row[0]])
                if changed:
                    report[table] = changed
            if apply:
                # 导入源文件中的指标中文标题；编码和计算公式保持原样。
                for record in json.loads(source_files()[1].read_text()):
                    if record['model'] == 'forecast.measure':
                        f=record['fields'];cursor.execute('UPDATE measure SET label=%s WHERE name=%s',[f['label'],f['name']])
                        if 'description' in f:
                            cursor.execute('UPDATE measure SET description=%s WHERE name=%s',[f['description'],f['name']])
                cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
                for table, constraint in immediate:
                    cursor.execute(sql.SQL('ALTER TABLE {} ALTER CONSTRAINT {} NOT DEFERRABLE').format(sql.Identifier(table),sql.Identifier(constraint)))
    (artifact / ('import_report.json' if apply else 'preview.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('同步记录',json.dumps(report,ensure_ascii=False))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',default='scenario1')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if args.database not in ('scenario1', 'scenario2'):
        parser.error('此脚本仅用于场景1家具厂和场景2分销示例')
    configure_dataset(args.database)
    import django
    django.setup()
    artifact=ROOT/'artifacts'/(DATASET+'_zh_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
    artifact.mkdir(parents=True)
    localize_sources(artifact,args.apply)
    synchronize(args.database,artifact,args.apply)
    print('备份与报告',artifact)


if __name__=='__main__':
    main()
