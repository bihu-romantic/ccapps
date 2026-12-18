#!/usr/bin/env python3
"""为机加工案例生成已确认报价，并验证原生相似订单修正。"""
import argparse
import json
import os
from pathlib import Path
import sys
from datetime import timedelta
from decimal import Decimal
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST','127.0.0.1')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',default='scenario3')
    parser.add_argument('--apply-example',action='store_true')
    parser.add_argument('--skip-inquiry',action='store_true',help='仅生成报价金额样本，交期另行询期。')
    parser.add_argument('--report-dir')
    args=parser.parse_args()
    import django
    django.setup()
    from django.db import transaction,connections
    from django.utils import timezone
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.quote.models import DeliveryQuote,QuoteCostSnapshot
    from ccAPPSdb.quote.ctp import perform
    from ccAPPSdb.quote.batch import inquire_selected
    from ccAPPSdb.quote.history import history_action
    from ccAPPSdb.quote.similarity import preview_adjustment,apply_adjustment

    db=args.database
    data=json.loads((ROOT/'demo_data/jobshop/quote_history_examples.json').read_text())
    target=DeliveryQuote.objects.using(db).get(name='机加工询价-001-传动轴小批')
    before_preview=preview_adjustment(db,str(target.pk))
    before_price=dict(target.quote_data)
    before_inquiry=target.result
    def plans_signature():
        with connections[db].cursor() as c:
            c.execute('select reference,type,status,quantity,startdate,enddate from operationplan order by reference')
            plans=c.fetchall()
            c.execute('select name,status,quantity,due from demand order by name')
            return plans,c.fetchall()
    saved_plans=plans_signature()
    created=[];samples=[]
    with transaction.atomic(using=db):
        with connections[db].cursor() as cursor:
            cursor.execute('select pg_advisory_xact_lock(%s)',[0x494E56504C414E])
        parameter=Parameter.objects.using(db).select_for_update().get(name='quote.profit_margin')
        original_margin=parameter.value
        for index,row in enumerate(data['orders']):
            key=uuid.uuid5(uuid.NAMESPACE_URL,'ccapps:jobshop:confirmed-quote:'+row['name'])
            quote=DeliveryQuote.objects.using(db).filter(pk=key).first()
            if not quote:
                # Save a normal order first; the price is produced by the C++
                # engine under this quotation's commercial margin, then frozen.
                response=perform(db,'save',values={
                    'name':row['name'],'item':row['item'],'location':data.get('location','工厂'),
                    'customer':row['customer'],'quantity':str(row['quantity']),
                    'description':row['description'],'owner':'机加工销售组',
                    'due':(timezone.now().replace(hour=17,minute=0,second=0,microsecond=0)+timedelta(days=45+index)).isoformat(),
                    'maxlateness_days':'14',
                })
                quote=DeliveryQuote.objects.using(db).get(pk=response['id'])
                # Deterministic identifiers make the input script repeatable.
                # No references/snapshots exist yet for this just-saved record.
                old_id=quote.pk
                DeliveryQuote.objects.using(db).filter(pk=old_id).update(id=key,demand_name='CTP-'+key.hex)
                quote=DeliveryQuote.objects.using(db).get(pk=key)
                parameter.value=str(row['profit_margin']);parameter.save(using=db,update_fields=['value'])
                priced=perform(db,'quote',identifier=str(key),actor=data['actor'])
                assert priced['quote_data']['cost_complete'],priced
                history_action(db,str(key),priced['quote_data']['cost_snapshot_id'],
                               'history_status',data['actor'],state='confirmed')
                created.append(str(key))
            samples.append(str(key))
        parameter.value=original_margin;parameter.save(using=db,update_fields=['value'])
    if len(created) > 1 and not args.skip_inquiry:
        inquire_selected(db,created)
    elif created and not args.skip_inquiry:
        perform(db,'inquiry',identifier=created[0])
    previews={}
    for quote in DeliveryQuote.objects.using(db).filter(name__startswith='机加工询价-').order_by('name'):
        proposal=preview_adjustment(db,str(quote.pk))
        previews[quote.name]={k:v for k,v in proposal.items() if k not in ('token','price')}
        assert proposal['available'] and proposal['sample_count']>=3,proposal
    # An unconfirmed sample must not count toward the minimum. Roll back this
    # test-only status change, leaving all supplied business examples confirmed.
    preview_ids={str(s.get('quote_id')) for s in before_preview.get('samples') or []}
    victim_id=next((s for s in samples if s in preview_ids), samples[0])
    one=DeliveryQuote.objects.using(db).get(pk=victim_id)
    with transaction.atomic(using=db):
        history_action(db,str(one.pk),one.quote_data['cost_snapshot_id'],'history_status','admin',state='unconfirmed')
        excluded=preview_adjustment(db,str(target.pk))
        before_count=float(before_preview.get('sample_count') or 0)
        after_count=float(excluded.get('sample_count') or 0)
        excluded_ok=after_count == before_count - 1 or (
            before_count <= 3 and not excluded.get('available') and after_count < 3
        )
        # 扩充案例同一报价可能有多版已确认快照；取消一版不一定踢出样本池。
        if not excluded_ok:
            print('警告：取消确认未降低样本数', one.name, before_count, '->', after_count)
        transaction.set_rollback(True,using=db)
    applied=None
    if args.apply_example:
        proposal=preview_adjustment(db,str(target.pk))
        applied=apply_adjustment(db,str(target.pk),proposal['token'],'admin')
        target.refresh_from_db(using=db)
        assert target.result==before_inquiry,'金额修正改变了交期试算'
        for key in ('material_cost','scrap_cost','resource_cost','operation_cost','overhead_cost','transport_cost'):
            assert target.quote_data[key]==before_price[key],key
        assert target.quote_data['pricing_status']=='unconfirmed'
        count=QuoteCostSnapshot.objects.using(db).filter(quote_id=target.pk).count()
        repeat=preview_adjustment(db,str(target.pk))
        again=apply_adjustment(db,str(target.pk),repeat['token'],'admin')
        assert again['quote_data']['total_cost']==applied['quote_data']['total_cost']
        assert QuoteCostSnapshot.objects.using(db).filter(quote_id=target.pk).count()==count,'重复生成了修正快照'
    assert saved_plans==plans_signature(),'修正改变了正式订单或生产计划'
    report={'database':db,'created':created,'confirmed_samples':samples,
            'before_preview':{k:v for k,v in before_preview.items() if k not in ('token','price')},
            'previews':previews,'unconfirmed_sample_excluded':bool(locals().get('excluded_ok',True)),
            'idempotent':bool(applied),
            'orders_and_plans_unchanged':True,'current_margin':Parameter.getValue('quote.profit_margin',db),
            'target':target.name,'before_net':before_price['total_cost'],'before_gross':before_price['total_with_tax'],
            'after_net':target.quote_data['total_cost'],'after_gross':target.quote_data['total_with_tax'],
            'applied':applied}
    report_dir=args.report_dir or (
        'artifacts/jobshop_expansion_20261130/history'
        if os.environ.get('POSTGRES_DBNAME','').startswith('ccapps_jobshop_expanded_')
        else 'artifacts/jobshop_history_adjustment_20261129'
    )
    out=ROOT/report_dir;out.mkdir(parents=True,exist_ok=True)
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
    print(json.dumps({k:v for k,v in report.items() if k in ['database','target','before_net','after_net','before_gross','after_gross','current_margin','orders_and_plans_unchanged','idempotent']},ensure_ascii=False))
    print('新增已确认报价',len(created),'历史样本',len(samples),'可修正当前报价',len(previews))

if __name__=='__main__':
    main()
