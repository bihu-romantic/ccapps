"""核对机加工案例的询期、报价及汇总；确认转单仅允许在副本中测试。"""
import os,sys,json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
import django;django.setup()
from ccAPPSdb.quote.models import DeliveryQuote
from ccAPPSdb.quote.ctp import perform
from ccAPPSdb.quote.batch import quote_selected,inquire_selected
from ccAPPSdb.input.models import Demand,OperationPlan
from ccAPPSdb.common.report import getCurrentDate
from scripts.validate_inventory_scenarios import connect,fingerprint

db='scenario3';before_plans=list(OperationPlan.objects.using(db).order_by('reference').values());before_orders=list(Demand.objects.using(db).order_by('name').values())
ids=[str(q.pk) for q in DeliveryQuote.objects.using(db).filter(name__startswith='机加工询价-').order_by('name')]
actor='机加工流程验证' if os.environ.get('POSTGRES_DBNAME','').startswith('ccapps_jobshop_') else 'admin'
prices=quote_selected(db,ids,actor=actor);assert prices['failed_count']==0
assert prices['quote_data']['cost_complete']
assert Decimal(str(prices['quote_data']['total_cost']))==sum(Decimal(str(r['quote_data']['total_cost'])) for r in prices['records'])
inquiry=inquire_selected(db,ids)
assert len(inquiry['records'])==8
assert all(r['quote_data']['cost_complete'] for r in inquiry['records'])
assert before_plans==list(OperationPlan.objects.using(db).order_by('reference').values())
assert before_orders==list(Demand.objects.using(db).order_by('name').values())
report={'prices':prices,'inquiry':inquiry,'orders_and_supply_unchanged':True}
if '--confirm' in sys.argv:
 from django.conf import settings
 if not settings.DATABASES[db]['NAME'].startswith('ccapps_jobshop_'):
  raise RuntimeError('确认转单测试只允许在临时副本数据库执行')
 source=DeliveryQuote.objects.using(db).get(pk=ids[0])
 row=perform(db,'save',values={'name':'隔离验证-机加工确认转单','item':source.item_id,'location':source.location_id,'customer':source.customer_id,'quantity':'1','due':(getCurrentDate(db)+timedelta(days=365)).isoformat(),'maxlateness_days':'365'})
 row=perform(db,'inquiry',identifier=row['id']);assert row['result']['complete'],row
 row=perform(db,'quote',identifier=row['id']);assert row['quote_data']['cost_complete']
 row=perform(db,'confirm',identifier=row['id'],actor='隔离验证')
 if row.get('review_required'):row=perform(db,'confirm',identifier=row['id'],actor='隔离验证')
 assert row['status']=='confirmed',row
 d=Demand.objects.using(db).get(pk=row['demand']);assert d.status=='open' and d.quantity==1
 assert d.quote['total_with_tax']==row['quote_data']['total_with_tax']
 report['confirmation']=row
Path(ROOT/'artifacts/jobshop_five_agents_20261129'/('quotes'+('-clone' if '--confirm' in sys.argv else '-live')+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
print('8条联合询期、单条报价、汇总报价、金额核对通过；询期报价不修改正式订单及供应计划。')
