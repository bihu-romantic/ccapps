#!/usr/bin/env python3
"""Move example business timelines near a reference date, preserving weekdays.

Dry run updates and validates within a transaction which is then rolled back.
Audit timestamps, real calendar periods and sentinel dates are not shifted.
"""
import argparse
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST','127.0.0.1')
import django
django.setup()
from django.db import connections,transaction
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.common.report import getCurrentDate
from psycopg2 import sql
from psycopg2.extras import Json

BUSINESS={
 'demand':['due','deliverydate'],
 'operationplan':['startdate','enddate','due'],
 'operationplanmaterial':['flowdate'],
 'forecastplan':['startdate','enddate'],
 'calendarbucket':['startdate','enddate'],
 'itemdistribution':['effective_start','effective_end'],
 'itemsupplier':['effective_start','effective_end'],
 'operation':['effective_start','effective_end'],
 'operationmaterial':['effective_start','effective_end'],
 'operationresource':['effective_start','effective_end'],
 'resourceskill':['effective_start','effective_end'],
 'suboperation':['effective_start','effective_end'],
 'out_constraint':['startdate','enddate'],
 'out_problem':['startdate','enddate'],
 'out_resourceplan':['startdate'],
 'safetystock_inventoryresult':['asof'],
 'quote_deliveryquote':['due'], 'quote_document':['due'],
 'ax_manager':['snapshot_date'], 'ax_buffer':['snapshot_date_id'],
 'ax_demand':['snapshot_date_id','due','deliverydate'],
 'ax_operationplan':['snapshot_date_id','startdate','enddate','due'],
 'common_user':['horizonstart','horizonend'],
}
JSON_COLUMNS={'operationplan':('reference',['plan']), 'demand':('name',['plan','quote']),
 'safetystock_inventoryresult':('buffer_id',['details']),
 'quote_deliveryquote':('id',['result','quote_data']),
 'quote_document':('id',['result','quote_data'])}
ISO=re.compile(r'^\d{4}-\d\d-\d\d(?:[ T]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?)?$')
AUDIT_KEYS={'created','created_at','updated','calculated_at','confirmed_at','timestamp','lastmodified'}
LOW='1971-01-03';HIGH='2030-01-01'


def shift_text(value,days):
 if not isinstance(value,str) or not ISO.fullmatch(value):return value
 if not LOW<=value[:10]<HIGH:return value
 date=datetime.fromisoformat(value.replace('Z','+00:00'))+timedelta(days=days)
 if len(value)==10:return date.date().isoformat()
 return date.isoformat(sep='T' if 'T' in value else ' ')


def shift_json(value,days,forecasts):
 if isinstance(value,dict):
  result={}
  for key,child in value.items():
   newkey=key
   if ' - ' in key:
    prefix,date=key.rsplit(' - ',1)
    if prefix in forecasts:newkey=prefix+' - '+shift_text(date,days)
   result[newkey]=child if key in AUDIT_KEYS else shift_json(child,days,forecasts)
  return result
 if isinstance(value,list):return [shift_json(v,days,forecasts) for v in value]
 if isinstance(value,str):
  # Some imported plan payloads contain a JSON string inside JSONB.
  if value.startswith(('{','[')):
   try:
    decoded=json.loads(value)
    shifted=shift_json(decoded,days,forecasts)
    return json.dumps(shifted,ensure_ascii=False) if shifted!=decoded else value
   except (ValueError,TypeError):pass
  return shift_text(value,days)
 return value


def digest(cursor,table):
 cursor.execute(sql.SQL("select count(*),md5(coalesce(string_agg(md5((to_jsonb(t)-ARRAY(SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s AND (data_type like 'timestamp%%' or data_type='date' or data_type in ('json','jsonb'))))::text),'' order by md5((to_jsonb(t)-ARRAY(SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s AND (data_type like 'timestamp%%' or data_type='date' or data_type in ('json','jsonb'))))::text)),'')) from {} t").format(sql.Identifier(table)),[table,table])
 return cursor.fetchone()


def shift(alias,reference,apply):
 anchor=getCurrentDate(alias)
 days=round((reference.date()-anchor.date()).days/7)*7
 new=anchor+timedelta(days=days)
 result={'database':alias,'old_anchor':str(anchor),'new_anchor':str(new),'offset_days':days,'applied':False,'columns':{},'json_rows':{}}
 if not days:
  result['reason']='Already near reference date; no changes'
  return result
 with transaction.atomic(using=alias):
  with connections[alias].cursor() as c:
   c.execute("set local lock_timeout='5s'")
   c.execute('set constraints all deferred')
   c.execute("select table_name,column_name from information_schema.columns where table_schema='public'")
   columns={}
   for table,column in c.fetchall():columns.setdefault(table,set()).add(column)
   checked=[t for t in ['item','buffer','demand','operationplan','operationplanmaterial','forecastplan','calendarbucket','itemsupplier','itemdistribution','operation','operationmaterial','operationresource','resource'] if t in columns]
   before={t:digest(c,t) for t in checked}
   forecasts=set()
   if 'forecast' in columns:
    c.execute('select name from forecast');forecasts={r[0] for r in c.fetchall()}
   for table,wanted in BUSINESS.items():
    if table not in columns:continue
    for field in wanted:
     if field not in columns[table]:continue
     c.execute(sql.SQL('select count(*),coalesce(sum(extract(epoch from {})),0) from {} where {} >= %s::timestamp and {} < %s::timestamp').format(sql.Identifier(field),sql.Identifier(table),sql.Identifier(field),sql.Identifier(field)),[LOW,HIGH])
     count,epoch=c.fetchone()
     c.execute(sql.SQL("with moved as (update {} set {}={} + %s * interval '1 day' where {} >= %s::timestamp and {} < %s::timestamp returning {}) select count(*),coalesce(sum(extract(epoch from {})),0) from moved").format(sql.Identifier(table),sql.Identifier(field),sql.Identifier(field),sql.Identifier(field),sql.Identifier(field),sql.Identifier(field),sql.Identifier(field)),[days,LOW,HIGH])
     moved_count,moved_epoch=c.fetchone()
     assert moved_count==count and moved_epoch==epoch+count*days*86400,(alias,table,field,'date offset mismatch')
     if count:result['columns'][table+'.'+field]=count

   for table,(pk,wanted) in JSON_COLUMNS.items():
    if table not in columns:continue
    for field in wanted:
     if field not in columns[table]:continue
     c.execute(sql.SQL('select {},{} from {} where {} is not null').format(sql.Identifier(pk),sql.Identifier(field),sql.Identifier(table),sql.Identifier(field)))
     updates=[]
     for key,payload in c.fetchall():
      shifted=shift_json(payload,days,forecasts)
      if payload!=shifted:updates.append((Json(shifted),key))
     for payload,key in updates:
      c.execute(sql.SQL('update {} set {}=%s where {}=%s').format(sql.Identifier(table),sql.Identifier(field),sql.Identifier(pk)),[payload,key])
     if updates:result['json_rows'][table+'.'+field]=len(updates)
   # The CCPL sample contains only a short, already-expired finite availability
   # window. Move that window to the new plan start instead of leaving it past.
   if alias=='scenario5' and 'calendarbucket' in columns:
    c.execute("select min(b.startdate),max(b.enddate) from calendarbucket b join calendar c on c.name=b.calendar_id where c.name like 'ccpl-calendar-%%' and c.defaultvalue=0")
    first,last=c.fetchone()
    if first and last and last.replace(tzinfo=None)<=new:
     extra=(new.date()-first.date()).days
     c.execute("update calendarbucket b set startdate=b.startdate+%s*interval '1 day',enddate=b.enddate+%s*interval '1 day' from calendar c where c.name=b.calendar_id and c.name like 'ccpl-calendar-%%' and c.defaultvalue=0",[extra,extra])
     result['expired_resource_calendar_extra_days']=extra
   Parameter.objects.using(alias).update_or_create(name='currentdate',defaults={'value':new.strftime('%Y-%m-%d %H:%M:%S')})
   previous=Parameter.getValue('last_currentdate',alias,None)
   if previous:
    Parameter.objects.using(alias).filter(name='last_currentdate').update(value=shift_text(previous,days))
   for table,expected in before.items():
    actual=digest(c,table)
    assert actual==expected,(alias,table,'non-date data changed',expected,actual)
   c.execute('set constraints all immediate')
   c.execute("select matviewname from pg_matviews where schemaname='public'")
   for (view,) in c.fetchall():
    if view=='forecastreport_view':c.execute(sql.SQL('refresh materialized view {}').format(sql.Identifier(view)))
   c.execute('select status,count(*),min(due),max(due) from demand group by status')
   result['demand_ranges']=c.fetchall()
   result['numeric_data_and_counts_unchanged']=True
   result['applied']=apply
  if not apply:transaction.set_rollback(True,using=alias)
 return result


def main():
 p=argparse.ArgumentParser(description=__doc__)
 from zoneinfo import ZoneInfo
 p.add_argument('--reference',default=datetime.now(ZoneInfo('Asia/Shanghai')).date().isoformat())
 p.add_argument('--apply',action='store_true')
 p.add_argument('--report',required=True)
 p.add_argument('--scenario',action='append',choices=['scenario'+str(i) for i in range(1,6)])
 args=p.parse_args();reference=datetime.fromisoformat(args.reference)
 report=[]
 try:
  for alias in args.scenario or ['scenario'+str(i) for i in range(1,6)]:
   entry=shift(alias,reference,args.apply);report.append(entry)
   print(json.dumps(entry,ensure_ascii=False,default=str),flush=True)
 finally:Path(args.report).write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))

if __name__=='__main__':main()
