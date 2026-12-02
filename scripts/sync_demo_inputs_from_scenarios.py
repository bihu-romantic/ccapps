#!/usr/bin/env python3
"""Synchronize scenario1..5 case inputs from current databases, read-only to DB.

Generated forecasts, proposed plans, execution logs, users and quotations are
not exported. Existing approved/confirmed supplies remain planning inputs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST','127.0.0.1')
import django
django.setup()
from django.apps import apps
from django.core import serializers
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connections,transaction
from ccAPPSdb.common.report import getCurrentDate

CASES={'scenario1':'manufacturing_demo','scenario2':'distribution_demo','scenario3':'jobshop','scenario4':'job_schedule','scenario5':'battery_factory'}
INPUT=['calendar','calendarbucket','location','customer','supplier','item','skill','setupmatrix','setuprule','resource','resourceskill','operation','suboperation','operationdependency','operationmaterial','operationresource','itemsupplier','itemdistribution','buffer','demand','operationplan','operationplanmaterial','operationplanresource']
POLICIES=['segment','businessrule','inventorypolicy','replenishmentcalendar','replenishmentassignment']
OUTPUT_FIELDS={'demand':{'plan','quote','plannedquantity','deliverydate','delay'},'operationplan':{'plan','criticality','delay','color','forecast'},'forecast':{'out_method','out_smape','out_deviation','out_deviationvalue'}}
OUTPUT_FIELDS['operationplanmaterial']={'onhand','minimum','periodofcover'}


def records(alias,label):
 model=apps.get_model(label)
 if model._meta.db_table not in connections[alias].introspection.table_names():return []
 queryset=model.objects.using(alias).order_by(model._meta.pk.name)
 if label=='input.operationplan':
  queryset=queryset.filter(status__in=['approved','confirmed']).exclude(type__in=['STCK','DLVR'])
 if label in ('input.operationplanmaterial','input.operationplanresource'):
  queryset=queryset.filter(operationplan__status__in=['approved','confirmed'],operationplan__type__in=['MO','WO'])
 if label=='common.parameter':
  queryset=queryset.exclude(name='last_currentdate').exclude(name__startswith='demo.inventory.')
  for token in ['password','secret','api_key','apikey','token']:
   queryset=queryset.exclude(name__icontains=token)
 fields=[f.name for f in model._meta.concrete_fields if (f.editable or f.name=='due')
         and not f.primary_key and f.name not in OUTPUT_FIELDS.get(model._meta.model_name,set())]
 result=serializers.serialize('python',queryset,fields=fields)
 if label=='common.parameter':
  for row in result:
   if row['pk']=='currentdate':row['fields']['value']=getCurrentDate(alias).strftime('%Y-%m-%d %H:%M:%S')
 return result


def normalized(data):return json.loads(json.dumps(data,cls=DjangoJSONEncoder,ensure_ascii=False))


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');p.add_argument('--report',required=True)
 p.add_argument('--scenario',choices=tuple(CASES),action='append')
 args=p.parse_args();report={}
 for alias,case in CASES.items():
  if args.scenario and alias not in args.scenario:continue
  with transaction.atomic(using=alias):
   with connections[alias].cursor() as c:c.execute('set transaction read only')
   inputs=[];counts={}
   for name in INPUT:
    rows=records(alias,'input.'+name);inputs.extend(rows);counts['input.'+name]=len(rows)
   params=records(alias,'common.parameter');inputs.extend(params)
   for name in POLICIES:
    rows=records(alias,'safetystock.'+name);inputs.extend(rows)
    if rows:counts['safetystock.'+name]=len(rows)
   forecasts=records(alias,'forecast.measure')+records(alias,'forecast.forecast')
   counts['forecast.forecast']=sum(r['model']=='forecast.forecast' for r in forecasts)
   current=str(getCurrentDate(alias))
  if case=='battery_factory':
   # A Django-fixture JSON preserves all CCPL fields and hierarchy accurately;
   # the standard importer also accepts this form.
   proposed={ROOT/'demo_data/battery_factory/data.json':normalized(inputs+forecasts)}
  else:
   folder=ROOT/'demo_data'/case
   input_path=folder/'input.json'
   proposed={input_path:normalized(inputs)}
   forecast_path=folder/'forecast.json'
   if forecasts:proposed[forecast_path]=normalized(forecasts)
   # Remove obsolete parameter copies; all actual parameters now live in input.
   for path in folder.glob('*.json'):
    if path in proposed:continue
    old=json.loads(path.read_text())
    if not isinstance(old,list):continue  # Companion inputs, e.g. quotation examples.
    proposed[path]=[r for r in old if r.get('model') not in ['common.parameter','common.userpreference']]
  changes=[]
  for path,data in proposed.items():
   before=json.loads(path.read_text()) if path.exists() else None
   changed=before!=data
   if args.apply and changed:
    if not path.exists():path.symlink_to(Path('../../ccAPPSdb/forecast/fixtures')/(case+'.json'))
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
   if args.apply:assert json.loads(path.read_text())==data
   changes.append({'path':str(path.relative_to(ROOT)),'changed':changed,'rows':len(data)})
  report[alias]={'case':case,'currentdate':current,'models':counts,'parameters':len(params),'files':changes,'applied':args.apply,'database_modified':False}
  print(alias,case,current,'models',counts,flush=True)
 Path(args.report).write_text(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
