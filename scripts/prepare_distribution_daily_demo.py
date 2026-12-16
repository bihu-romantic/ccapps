#!/usr/bin/env python3
"""Convert distribution demo weekly sales into explicitly simulated daily sales.

Fixed seed, integer units, identical totals for every source weekly record.
No demand estimation or planning algorithm is implemented here.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SOURCE = ROOT/'demo_data/distribution_demo/input.json'
FORECAST = ROOT/'demo_data/distribution_demo/forecast.json'
MARKER = 'demo_distribution_daily_simulated'


def daily_records(records):
    """Rebuild consecutive Monday-Sunday weeks ending before the plan date."""
    result, totals = [], []
    groups = defaultdict(list)
    anchor = None
    insert_at = None
    for record in records:
        if record.get('model') == 'common.parameter' and record.get('pk', record['fields'].get('name')) == 'currentdate':
            anchor = datetime.fromisoformat(record['fields']['value'])
        if record.get('model') != 'input.demand':
            result.append(record)
            continue
        fields = dict(record['fields'])
        fields.setdefault('name', record.get('pk'))
        if fields.get('status') != 'closed':
            result.append(record)
            continue
        name = fields['name']
        if insert_at is None:
            insert_at = len(result)
        if fields.get('source') == MARKER:
            name = name.split('·模拟日')[0]
        match = re.search(r'(\d+)年第(\d+)周$', name)
        if not match:
            raise ValueError('源数据不是已知的周销量，拒绝自动拆分：'+fields['name'])
        groups[(tuple(map(int, match.groups())), name)].append(fields)
    if not groups or not anchor or anchor.weekday() != 0 or anchor.time() != datetime.min.time():
        raise ValueError('需要周销量和周一零点的计划起点')
    # Week labels are sequential demo periods, not ISO years. A leap year
    # shifted some original due dates from Sundays to Mondays.
    weeks = sorted({week for week, _ in groups})
    starts = {week: anchor - timedelta(weeks=len(weeks)-i) for i, week in enumerate(weeks)}
    daily = []
    for (week, name), rows in groups.items():
        fields = dict(rows[0], name=name)
        simulated = fields.get('source') == MARKER
        if len(rows) != (7 if simulated else 1) or any(
            (row.get('source') == MARKER) != simulated for row in rows
        ):
            raise ValueError('周销量记录不完整或重复：' + name)
        amounts_in = [Decimal(str(row['quantity'])) for row in rows]
        if any(q < 0 or q != q.to_integral_value() for q in amounts_in):
            raise ValueError('本案例仅支持非负整数周销量')
        qty = sum(amounts_in)
        days = [starts[week]+timedelta(days=i) for i in range(7)]
        # This is synthetic sample generation, not recovered actual sales.
        seed = int(hashlib.sha256(fields['name'].encode()).hexdigest(),16)
        rng = random.Random(seed)
        amounts = [0]*7
        weights = [1.0,1.0,1.0,1.0,1.2,1.4,0.8]
        for index in rng.choices(range(7), weights=[weights[d.weekday()] for d in days], k=int(qty)):
            amounts[index] += 1
        assert sum(amounts) == qty
        for day, amount in zip(days, amounts):
            f = dict(fields, name=fields['name']+'·模拟日'+day.strftime('%Y%m%d'),
                     due=day.strftime('%Y-%m-%d %H:%M:%S'), quantity=amount, source=MARKER)
            if simulated:
                f['due'] = day.isoformat()
                f['quantity'] = f'{amount:.8f}'
                daily.append(dict(model='input.demand', pk=f.pop('name'), fields=f))
            else:
                daily.append(dict(model='input.demand', fields=f))
        totals.append({'week':fields['name'],'quantity':int(qty),'daily_sum':sum(amounts)})
    result[insert_at:insert_at] = daily
    names = [r['fields'].get('name', r.get('pk')) for r in result if r.get('model')=='input.demand']
    assert len(names)==len(set(names))
    return result, totals


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',default='scenario2')
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--write-source',action='store_true')
    parser.add_argument('--report',required=True)
    args=parser.parse_args()
    records, totals=daily_records(json.loads(SOURCE.read_text()))
    rows=[dict(r['fields'],name=r['fields'].get('name',r.get('pk'))) for r in records if r.get('model')=='input.demand' and r['fields'].get('source')==MARKER]
    total=sum(Decimal(str(r['quantity'])) for r in rows)
    report={'daily_rows':len(rows),'daily_quantity':int(total) if total==total.to_integral_value() else str(total),
            'weekly_checks':len(totals),'weekly_totals_preserved':all(r['quantity']==r['daily_sum'] for r in totals),
            'simulation_source':MARKER,'database':args.database,'applied':False}
    if args.apply:
        os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
        os.environ.setdefault('POSTGRES_HOST','127.0.0.1')
        import django
        django.setup()
        from django.db import transaction, connections
        from ccAPPSdb.common.models import Parameter
        from ccAPPSdb.common.report import getCurrentDate
        from ccAPPSdb.input.models import Demand
        with transaction.atomic(using=args.database):
            if getCurrentDate(args.database) != max(datetime.fromisoformat(r['due']) for r in rows) + timedelta(days=1):
                raise ValueError('场景计划起点与案例不一致')
            with connections[args.database].cursor() as cursor:
                cursor.execute("""
                    select split_part(name, '·模拟日', 1), sum(quantity)
                    from demand where status='closed' group by 1
                """)
                existing = dict(cursor.fetchall())
                if existing and existing != {t['week']: t['quantity'] for t in totals}:
                    raise ValueError('场景历史销量与案例周销量不一致，取消替换')
                for table,col in [('operationplan','demand_id'),('quote_history','demand_id'),
                                  ('quote_batch_inventory','source_demand_id'),('quote_batch_inventory','consumed_by_id')]:
                    cursor.execute(f"select count(*) from {table} where {col} in (select name from demand where status='closed')")
                    if cursor.fetchone()[0]:
                        raise ValueError('历史需求存在引用，拒绝删除：'+table+'.'+col)
                cursor.execute('select count(*) from forecastplan where forecastoverride is not null or coalesce(ordersadjustment,0)<>0')
                if cursor.fetchone()[0]:
                    raise ValueError('存在手工预测调整，需先处理后再切换粒度')
            report['old_closed_rows']=Demand.objects.using(args.database).filter(status='closed').count()
            Demand.objects.using(args.database).filter(status='closed').delete()
            Demand.objects.using(args.database).bulk_create([Demand(**{Demand._meta.get_field(k).attname:v for k,v in r.items()}) for r in rows],batch_size=1000)
            Parameter.objects.using(args.database).update_or_create(name='forecast.calendar',defaults={'value':'day'})
            with connections[args.database].cursor() as cursor:
                # Old month buckets cannot coexist with the new daily grid.
                cursor.execute('delete from forecastplan')
            report['applied']=True
    if args.write_source:
        SOURCE.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
        forecast=json.loads(FORECAST.read_text())
        for r in forecast:
            if r.get('model')=='common.parameter' and r.get('pk',r.get('fields',{}).get('name'))=='forecast.calendar':
                r['fields']['value']='day'
        if forecast != json.loads(FORECAST.read_text()):
            FORECAST.write_text(json.dumps(forecast,ensure_ascii=False,indent=2)+'\n')
    Path(args.report).write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__': main()
