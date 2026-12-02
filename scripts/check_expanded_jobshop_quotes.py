"""Run current native quote and inquiry flows for the expanded machining case."""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST','127.0.0.1')
import django
django.setup()
from django.db import connections
from ccAPPSdb.quote.models import DeliveryQuote
from ccAPPSdb.quote.batch import quote_selected,inquire_selected
from ccAPPSdb.quote.similarity import preview_adjustment,apply_adjustment

D='scenario3'
def signature():
    with connections[D].cursor() as c:
        output=[]
        for table in ['operationplan','operationplanmaterial','operationplanresource','demand']:
            c.execute("select md5(coalesce(string_agg(t::text,'' order by t::text),'')) from "+table+' t');output.append(c.fetchone()[0])
        return output
before=signature()
quotes=list(DeliveryQuote.objects.using(D).filter(name__startswith='JG-QT-').order_by('name'))
assert len(quotes)==16
result=quote_selected(D,[str(q.pk) for q in quotes],actor='admin')
assert result['failed_count']==0 and result['quote_data']['cost_complete'],result
selected=[next(q for q in quotes if q.item_id==item) for item in ['法兰盘','液压阀块']]
inquiry=inquire_selected(D,[str(q.pk) for q in selected])
assert inquiry.get('failed_count',0)==0,inquiry
preview=preview_adjustment(D,str(selected[0].pk))
assert preview['available'] and preview['sample_count']>=3,preview
applied=apply_adjustment(D,str(selected[0].pk),preview['token'],'admin')
assert before==signature(),'报价或询期不应保存试算供应计划或创建正式订单'
print(json.dumps({'priced':len(quotes),'cost_complete':True,'inquiry':inquiry,'correction_samples':preview['sample_count'],
                  'corrected_quote':selected[0].name,'correction':applied.get('quote_data',{}).get('similarity_adjustment'),
                  'business_plan_unchanged':True},ensure_ascii=False,default=str,indent=2))
connections.close_all()
