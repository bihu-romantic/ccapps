"""在可清理的数据库副本中验证机加工案例五智能体。"""
import os,sys,json,subprocess,tempfile,time,signal,re
from decimal import Decimal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.validate_inventory_scenarios import connect,fingerprint,settings,connections,inspect_database,ROOT
from psycopg2 import sql
out=ROOT/'artifacts/jobshop_five_agents_20261129';out.mkdir(exist_ok=True)
prefix=f'ccapps_jobshop_{os.getpid()}_';manager=connect('default',admin=True);created=[]
originals={a:connect(a) for a in ['default','scenario3']};before={a:fingerprint(c) for a,c in originals.items()};report={'stages':[]}
try:
 with tempfile.TemporaryDirectory() as tmp:
  for alias,index in [('default',0),('scenario3',3)]:
   cfg=settings.DATABASES[alias];target=prefix+str(index);dump=Path(tmp)/(alias+'.dump');pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD'])
   subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(dump),cfg['NAME']],env=pg,capture_output=True,check=True)
   with manager.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(target)))
   created.append(target);subprocess.run(['pg_restore','--no-owner','--no-acl','-d',target,str(dump)],env=pg,capture_output=True,check=True)
  env=dict(os.environ,POSTGRES_DBNAME=prefix,CCAPPS_WEBSERVICE='false',POSTGRES_HOST='127.0.0.1',DJANGO_SETTINGS_MODULE='ccAPPSdb.settings',LD_LIBRARY_PATH='/home/c/ccapps/bin:/home/c/.local/lib/ccapps:/home/c/ccapps/third_party/or-tools/lib')
  for name in ['ga-apply-decision.json','ga-apply-verify.json']:
   (out/name).unlink(missing_ok=True)
  env['GA_DUMP_APPLY_DECISION']=str(out/'ga-apply-decision.json')
  env['GA_DUMP_APPLY_VERIFY']=str(out/'ga-apply-verify.json')
  commands=[('migrate',[sys.executable,'ccAPPSctl.py','migrate','--database=scenario3','--noinput']),('prepare',[sys.executable,'scripts/prepare_jobshop_agents.py'])]+[(stage,[sys.executable,'ccAPPSctl.py','runplan','--database=scenario3','--env='+stage,'--plantype=1','--constraint=capa,mfg_lt,po_lt,fence']) for stage in ['fcst','inventorypolicy','supply']]+[('schedule',[sys.executable,'ccAPPSctl.py','runplan','--database=scenario3','--env=supply','--solver=ga','--schedule-only']),('quote',[sys.executable,'scripts/check_jobshop_quote_flow.py','--confirm'])]
  def signature(connection):
   with connection.cursor() as cur:
    cur.execute("select reference,type,status,quantity,operation_id from operationplan where type<>'STCK' order by reference")
    plans=cur.fetchall()
    cur.execute("select p.item_id,p.location_id,p.customer_id,p.startdate,coalesce(p.forecastbaseline,0),coalesce(p.forecastoverride,-1),coalesce(p.forecastnet,0),coalesce(p.forecasttotal,0) from forecastplan p join forecast f on (f.item_id,f.location_id,f.customer_id)=(p.item_id,p.location_id,p.customer_id) where f.planned and f.method<>'aggregate' order by 1,2,3,4")
    return plans,cur.fetchall()
  for stage,cmd in commands:
   if stage=='schedule':
    c=connect('scenario3',prefix+'3');saved=signature(c);c.close()
   start=time.monotonic();print('START',stage,flush=True)
   with (out/(stage+'.log')).open('w') as log:
    p=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    try:rc=p.wait(timeout=240)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGTERM);p.wait();raise RuntimeError(stage+' timeout')
   c=connect('scenario3',prefix+'3');data=inspect_database(c)
   if stage=='supply':
    with c.cursor() as cur:
     cur.execute('select p.reference,p.operation_id,p.quantity,p.startdate,p.enddate,r.resource_id,r.quantity,o.duration,o.duration_per,o.type from operationplan p join operationplanresource r on r.operationplan_id=p.reference join operation o on o.name=p.operation_id order by p.startdate')
     (out/'supply-resources.json').write_text(json.dumps(cur.fetchall(),default=str,ensure_ascii=False))
   c.close();report['stages'].append({'stage':stage,'exit':rc,'seconds':round(time.monotonic()-start,2),'data':data});print('DONE',stage,rc,flush=True)
   (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
   if rc:raise RuntimeError(stage+' failed')
   if stage=='fcst':assert Decimal(str(data['future_forecast'][1]))>0,'未生成净预测'
   if stage=='inventorypolicy':assert sum(row[1] for row in data['targets'])==3 and all(row[2] for row in data['targets']),'原料库存目标口径错误'
   if stage=='supply':assert Decimal(str(data['customer_demand_coverage'][1]))==0,'正式订单仍有未覆盖数量'
   if stage=='schedule':
    decision=json.loads((out/'ga-apply-decision.json').read_text())
    applied=json.loads((out/'ga-apply-verify.json').read_text())
    assert decision['material_feasible'] and decision['precedence_feasible'] and decision['unscheduled_count']==0,decision
    assert len(applied['moved'])>0,'GA未实际应用排产结果'
    with connect('scenario3',prefix+'3') as check:
     with check.cursor() as cur:
      cur.execute("with events as (select r.resource_id,p.startdate as day,r.quantity as qty from operationplanresource r join operationplan p on p.reference=r.operationplan_id union all select r.resource_id,p.enddate,-r.quantity from operationplanresource r join operationplan p on p.reference=r.operationplan_id), grouped as (select resource_id,day,sum(qty) qty from events group by resource_id,day), levels as (select resource_id,day,sum(qty) over(partition by resource_id order by day) qty from grouped) select l.resource_id,max(l.qty),r.maximum from levels l join resource r on r.name=l.resource_id group by l.resource_id,r.maximum")
      capacity=cur.fetchall()
      assert all(float(actual)<=float(maximum)+1e-6 for _,actual,maximum in capacity),capacity
      cur.execute('select item_id,location_id,min(onhand) from operationplanmaterial group by item_id,location_id')
      stock=cur.fetchall()
      assert all(q is None or float(q)>=-1e-5 for _,_,q in stock),stock
    c=connect('scenario3',prefix+'3');after_schedule=signature(c);c.close()
    assert saved[0]==after_schedule[0],'排产改变供应或交付数量、状态、工序'
    assert saved[1]==after_schedule[1],'排产改变预测值或净预测'
    report['ga_validation']={'applied':len(applied['moved']),'decision':decision,'capacity':capacity,'minimum_projected_stock':stock}
  report['status']='passed'
except Exception as e:report['status']='failed';report['error']=str(e);print('FAILED',e,flush=True)
finally:
 report['originals_unchanged']={a:fingerprint(c)==before[a] for a,c in originals.items()}
 for c in originals.values():c.close()
 connections.close_all()
 with manager.cursor() as c:
  for name in reversed(created):
   c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()',[name]);c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
 manager.close();report['temporary_databases_removed']=True;(out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str));print('REPORT',out/'report.json',flush=True)

raise SystemExit(0 if report.get('status')=='passed' and all(report['originals_unchanged'].values()) else 1)
