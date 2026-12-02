#!/usr/bin/env python3
"""补齐机加工演示费率、询价单并调用现有 C++ 报价流程；不生成正式订单。"""
import argparse
from datetime import datetime, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST', '127.0.0.1')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default='scenario3')
    parser.add_argument('--skip-inquiry', action='store_true', help='仅生成金额，交期在页面另行询期。')
    args = parser.parse_args()
    import django
    django.setup()
    from django.db import transaction
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.input.models import Resource, ItemSupplier, Operation
    from ccAPPSdb.quote.models import DeliveryQuote
    from ccAPPSdb.quote.batch import quote_selected, inquire_selected
    from ccAPPSdb.quote.parameter_defaults import DEFAULT_PARAMETERS

    db = args.database
    config = json.loads((ROOT / 'demo_data/jobshop/quote_examples.json').read_text())
    origin = Parameter.getValue('currentdate', db, 'today')
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = today if origin == 'today' else datetime.fromisoformat(origin)
    start = max(start, today)
    created = []
    with transaction.atomic(using=db):
        # Fill gaps only: retain user-maintained costs and existing example edits.
        for name, value in config['resource_rates'].items():
            Resource.objects.using(db).filter(name=name, cost__isnull=True).update(cost=Decimal(value))
        Operation.objects.using(db).filter(cost__isnull=True).update(cost=Decimal(config['operation_cost']))
        for row in ItemSupplier.objects.using(db).select_related('item'):
            fields = []
            if row.cost is None:
                row.cost = row.item.cost
                fields.append('cost')
            if row.transport_cost_per_unit is None:
                row.transport_cost_per_unit = Decimal(config['purchase_transport_cost_per_unit'])
                fields.append('transport_cost_per_unit')
            if fields:
                row.save(using=db, update_fields=fields)
        for key, value in config['parameters'].items():
            p, added = Parameter.objects.using(db).get_or_create(name=key, defaults={'value': value, 'description': DEFAULT_PARAMETERS[key][1]})
            if not added and p.value in ('0', '0.0', ''):
                p.value = value
                p.save(using=db, update_fields=['value'])
        for index, row in enumerate(config['orders']):
            identifier = uuid.uuid5(uuid.NAMESPACE_URL, 'ccapps:jobshop:quote:' + row['name'])
            quote, added = DeliveryQuote.objects.using(db).get_or_create(pk=identifier, defaults={
                'name': row['name'], 'item_id': row['item'], 'customer_id': row['customer'],
                'location_id': config.get('location', '工厂'), 'quantity': Decimal(row['quantity']),
                'due': (start + timedelta(days=row['due_days'])).replace(hour=17),
                'priority': 10 + index, 'minshipment': Decimal(row['quantity']),
                'maxlateness': timedelta(days=7), 'owner': '机加工销售组',
                'description': row.get('description', ''),
                'demand_name': 'CTP-' + identifier.hex,
            })
            if added:
                created.append(str(quote.pk))
    report = {'database': db, 'created': created}
    if created:
        report['pricing'] = quote_selected(db, created, actor=config.get('actor', 'admin'))
        assert report['pricing']['failed_count'] == 0, report['pricing']['failures']
        assert report['pricing']['quote_data']['cost_complete'], report['pricing']['quote_data']
        report['joint_inquiry'] = inquire_selected(db, created) if len(created) > 1 and not args.skip_inquiry else None
    out = ROOT / 'artifacts/jobshop_quote_examples_20261129'
    out.mkdir(exist_ok=True)
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    print('新增询价单', len(created), '报告', out / 'report.json')
    for row in DeliveryQuote.objects.using(db).filter(pk__in=created).order_by('name'):
        print(row.name, row.quote_data.get('total_cost'), row.quote_data.get('total_with_tax'), row.quote_data.get('cost_complete'))


if __name__ == '__main__':
    main()
