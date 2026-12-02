#!/usr/bin/env python3
"""Move the two remaining demo_data examples near a reference date.

Only the source examples change; no scenario database is imported or replanned.
"""
import argparse
from datetime import datetime,timedelta
import hashlib
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.shift_scenario_dates import shift_json,shift_text,ISO
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'demo_data'
CASES=['demo','flow_line']


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def params(data):
 return data.get('parameters',[]) if isinstance(data,dict) else [dict(name=r.get('pk',r.get('fields',{}).get('name')),value=r.get('fields',{}).get('value')) for r in data if r.get('model')=='common.parameter']

def signature(value):
 if isinstance(value,dict):return {k:signature(v) for k,v in value.items()}
 if isinstance(value,list):return [signature(v) for v in value]
 if isinstance(value,str) and ISO.fullmatch(value):return '<DATE>'
 return value

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--reference',default=datetime.now(ZoneInfo('Asia/Shanghai')).date().isoformat())
 parser.add_argument('--apply',action='store_true')
 parser.add_argument('--report',required=True)
 args=parser.parse_args();target=datetime.fromisoformat(args.reference)
 protected={str(p.resolve()):digest(p) for p in (DATA/'fc_factory').glob('*.json')}
 report={'reference':args.reference,'applied':args.apply,'datasets':{},'fc_factory_unchanged':False}
 for case in CASES:
  files=list((DATA/case).glob('*.json'))
  loaded={p:json.loads(p.read_text()) for p in files}
  anchors=[entry['value'] for data in loaded.values() for entry in params(data) if entry['name']=='currentdate']
  if not anchors:raise ValueError('No known plan anchor: '+case)
  old=datetime.fromisoformat(anchors[0])
  offset=round((target.date()-old.date()).days/7)*7
  new=old+timedelta(days=offset)
  detail={'old_anchor':str(old),'new_anchor':str(new),'offset_days':offset,'files':[]}
  for path,data in loaded.items():
   # Scalar ISO dates move; object names and references remain identical.
   updated=shift_json(data,offset,set())
   assert signature(updated)==signature(data),(case,str(path),'non-date data changed')
   if isinstance(updated,list):
    rows=[r['fields'] for r in updated if r.get('model')=='input.demand']
    for r in rows:
     if r.get('due'):datetime.fromisoformat(r['due'])
   else:rows=updated.get('data',{}).get('demands',[])
   if rows:
    dates=[r['due'] for r in rows if r.get('due')]
    if dates:detail['demand_range']=[min(dates),max(dates)]
   changed=updated!=data
   if args.apply and changed:
    text=path.read_text();match=re.search(r'\n( +)[{\"]',text)
    indent=len(match.group(1)) if match else 2
    path.write_text(json.dumps(updated,ensure_ascii=False,indent=indent)+'\n')
   detail['files'].append({'path':str(path.relative_to(ROOT)),'changed':changed,'anchor_added':False})
  report['datasets'][case]=detail
  print(case,str(old),'->',str(new),flush=True)
 assert all(digest(Path(p))==h for p,h in protected.items())
 report['fc_factory_unchanged']=True
 Path(args.report).write_text(json.dumps(report,ensure_ascii=False,indent=2))
 print('PASS: non-date data preserved; fc_factory unchanged',flush=True)

if __name__=='__main__':main()
