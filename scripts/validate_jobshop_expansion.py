"""Run the expanded case in disposable default/scenario3 databases."""
import json,os,signal,subprocess,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.validate_inventory_scenarios import connect,fingerprint,settings,connections,inspect_database,ROOT
from psycopg2 import sql

out=ROOT/'artifacts/jobshop_expansion_20261130';out.mkdir(exist_ok=True)
prefix=f'ccapps_jobshop_expanded_{os.getpid()}_'
manager=connect('default',admin=True);created=[];report={'stages':[]}
original=connect('scenario3');before=fingerprint(original);firm_before=None
try:
 with tempfile.TemporaryDirectory() as tmp:
  for alias,index in [('default',0),('scenario3',3)]:
   cfg=settings.DATABASES[alias];target=prefix+str(index);dump=Path(tmp)/(alias+'.dump')
   pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD'])
   subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(dump),cfg['NAME']],env=pg,capture_output=True,check=True)
   with manager.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(target)))
   created.append(target);subprocess.run(['pg_restore','--no-owner','--no-acl','-d',target,str(dump)],env=pg,capture_output=True,check=True)
  env=dict(os.environ,POSTGRES_DBNAME=prefix,CCAPPS_WEBSERVICE='false',POSTGRES_HOST='127.0.0.1',DJANGO_SETTINGS_MODULE='ccAPPSdb.settings',
           LD_LIBRARY_PATH='/home/c/ccapps/bin:/home/c/.local/lib/ccapps:/home/c/ccapps/third_party/or-tools/lib',
           GA_DUMP_APPLY_DECISION=str(out/'ga-decision.json'),GA_DUMP_APPLY_VERIFY=str(out/'ga-verify.json'))
  commands=[('expand',[sys.executable,'scripts/expand_jobshop_case.py','--apply','--quotes']),
            ('prepare',[sys.executable,'scripts/prepare_jobshop_agents.py'])]
  commands += [(stage,[sys.executable,'ccAPPSctl.py','runplan','--database=scenario3','--env='+stage,'--plantype=1','--constraint=capa,mfg_lt,po_lt,fence']) for stage in ['fcst','inventorypolicy','supply']]
  commands += [('schedule',[sys.executable,'ccAPPSctl.py','runplan','--database=scenario3','--env=supply','--solver=ga','--schedule-only']),
               ('history',[sys.executable,'scripts/seed_jobshop_quote_history.py','--skip-inquiry','--report-dir','artifacts/jobshop_expansion_20261130/history']),
               ('quotes',[sys.executable,'scripts/check_expanded_jobshop_quotes.py'])]
  for stage,cmd in commands:
   started=time.monotonic();print('START',stage,flush=True)
   with (out/(stage+'.log')).open('w') as log:
    proc=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    try:rc=proc.wait(timeout=360)
    except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait();raise RuntimeError(stage+' timed out')
   check=connect('scenario3',prefix+'3');data=inspect_database(check)
   with check.cursor() as c:
    c.execute("select count(*) from item where category='成品'");data['finished_products']=c.fetchone()[0]
    c.execute("select count(*) from item where category='原材料'");data['raw_materials']=c.fetchone()[0]
    c.execute("select reference,status,quantity,startdate,enddate from operationplan where reference like 'MO-JG-ZZ-%' or reference like 'PO-JG-ZT-%' order by reference");data['firm_orders']=c.fetchall()
   check.close();report['stages'].append({'stage':stage,'exit':rc,'seconds':round(time.monotonic()-started,2),'data':data})
   (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2));print('DONE',stage,rc,'seconds',round(time.monotonic()-started,2),flush=True)
   if rc:raise RuntimeError(stage+' failed; see '+str(out/(stage+'.log')))
   assert data['finished_products']==8 and data['raw_materials']==8
   assert len(data['firm_orders'])==5
   if stage=='expand':firm_before=data['firm_orders']
   else:assert firm_before==data['firm_orders'],'计划改动了已确认单据的数量或日期'
   if stage=='fcst':assert data['future_forecast'][1]>0
   if stage=='inventorypolicy':assert sum(r[1] for r in data['targets'])==8
   if stage=='supply':assert data['customer_demand_coverage'][1]==0
   if stage=='schedule':
    decision=json.loads((out/'ga-decision.json').read_text())
    assert decision['material_feasible'] and decision['precedence_feasible'] and decision['unscheduled_count']==0,decision
    applied=json.loads((out/'ga-verify.json').read_text());assert len(applied['moved'])>0
    check=connect('scenario3',prefix+'3')
    with check.cursor() as c:
     c.execute("with events as (select r.resource_id,p.startdate AS day,r.quantity qty from operationplanresource r join operationplan p on p.reference=r.operationplan_id union all select r.resource_id,p.enddate,-r.quantity from operationplanresource r join operationplan p on p.reference=r.operationplan_id), grouped as (select resource_id,day,sum(qty) qty from events group by resource_id,day), levels as (select resource_id,day,sum(qty) over(partition by resource_id order by day) qty from grouped) select l.resource_id,max(l.qty),r.maximum from levels l join resource r on r.name=l.resource_id where not exists(select 1 from resource child where child.owner_id=r.name) group by l.resource_id,r.maximum")
     capacity=c.fetchall();assert all(float(actual)<=float(maximum)+1e-6 for _,actual,maximum in capacity),capacity
     c.execute('select item_id,location_id,min(onhand) from operationplanmaterial group by item_id,location_id')
     stock=c.fetchall();assert all(q is None or float(q)>=-1e-5 for _,_,q in stock),stock
    check.close()
    report['ga_validation']={'moved':len(applied['moved']),'decision':decision,'capacity':capacity,'minimum_stock':stock}
  report['status']='passed'
except Exception as exc:
 report['status']='failed';report['error']=str(exc);print('FAILED',exc,flush=True)
finally:
 report['original_unchanged']=before==fingerprint(original);original.close();connections.close_all()
 for name in reversed(created):
  with manager.cursor() as c:
   c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()',[name]);c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
 manager.close();report['temporary_databases_removed']=created
 (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
if report.get('status')!='passed':raise SystemExit(1)
