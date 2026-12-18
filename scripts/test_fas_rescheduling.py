"""Exercise the real FAS reschedule request preparation in disposable scenario9 copies."""
import argparse
import copy
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.validate_inventory_scenarios import connect, fingerprint, settings, connections
from scripts.compare_jobshop_fas_ga import metrics, rows
from psycopg2 import sql

CHANGE='FC_UNIN_QYJG_01.04.00646_WWDDQYJG2610106513_R00302'
DELETE='FC_UNIN_QY_01.04.00774_SCQY2610000165_R00190'
INSERT='FAS_TEST_URGENT_20261130'
ITEM='04.09.00289'
PO='FAS_TEST_PO_20261130'
OUT=Path(os.environ.get('RESCHEDULE_TEST_OUTPUT',str(ROOT/'artifacts/global_rescheduling_20261201')))
OUT.mkdir(exist_ok=True)

RESOURCE={'name':'H01','start':'2026-10-16T08:00:00+08:00','end':'2026-10-17T08:00:00+08:00','capacity':0}
PERSON={'name':'PERSON_制造部4工段','start':'2026-10-16T08:00:00+08:00','end':'2026-10-16T20:00:00+08:00','capacity':12}
MATERIAL={'name':ITEM,'location':'FC_FACTORY','po':PO,'quantity':200,'arrival':'2026-10-18T08:00:00+08:00'}
URGENT={'name':INSERT,'action':'insert','quantity':80,'due':'2026-10-20T20:00:00+08:00'}
INCREASE={'name':CHANGE,'action':'change','quantity':920}
DUE={'name':CHANGE,'action':'change','due':'2026-10-20T20:00:00+08:00'}
CANCEL={'name':DELETE,'action':'delete'}
EARLY='FC_ALARM_QYJG_01.04.00094B_20261016_R00212'
CASES={
 'equipment':('设备停机',{'category':'resource','resources':[RESOURCE]}),
 'idle_resource':('空闲设备变更',{'category':'resource','resources':[dict(RESOURCE,name='H03')]}),
 'personnel':('人员减容',{'category':'resource','resources':[PERSON]}),
 'material':('原料到货延期',{'category':'material','materials':[MATERIAL]}),
 'insert':('插入急单',{'category':'order','orders':[URGENT]}),
 'increase':('订单数量增加',{'category':'order','orders':[INCREASE]}),
 'decrease':('订单数量减少',{'category':'order','orders':[dict(INCREASE,quantity=400)]}),
 'due':('交期提前',{'category':'order','orders':[DUE]}),
 'due_later':('交期推迟',{'category':'order','orders':[{'name':EARLY,'action':'change','due':'2026-10-23T20:00:00+08:00'}]}),
 'cancel':('取消订单',{'category':'order','orders':[CANCEL]}),
 'repeat':('重复执行',{'category':'order','orders':[dict(INCREASE,quantity=800)]}),
 'combined':('组合变更',{'category':'all','orders':[dict(INCREASE,due=DUE['due']),URGENT,CANCEL],
     'resources':[RESOURCE,dict(RESOURCE,name='H02',start='2026-10-16T12:00:00+08:00',end='2026-10-16T20:00:00+08:00'),PERSON],
     'materials':[MATERIAL]}),
}


def prepare(case,solver='fas'):
    from django.db import transaction
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.input.models import Demand
    from ccAPPSdb.execute.views import _reschedule_values,_validate_reschedule_refs,_apply_reschedule_changes,_prepare_pure_order_deletes
    with transaction.atomic(using='scenario9'):
        if case=='baseline':
            with connections['scenario9'].cursor() as c:
                c.execute("update buffer set type='default',onhand=0 where item_id=%s and location_id='FC_FACTORY'",[ITEM])
                c.execute("update operationplan set quantity=0 where type='STCK' and item_id=%s",[ITEM])
                c.execute("insert into supplier(name,lastmodified) values('FAS_TEST_SUPPLIER',now()) on conflict do nothing")
                c.execute("insert into itemsupplier(item_id,location_id,supplier_id,leadtime,priority,lastmodified) values(%s,'FC_FACTORY','FAS_TEST_SUPPLIER',interval '2 days',1,now())",[ITEM])
                c.execute("""insert into operationplan(reference,type,status,quantity,startdate,enddate,item_id,location_id,supplier_id,lastmodified)
                  values(%s,'PO','confirmed',200,'2026-10-16 08:00+08','2026-10-16 08:00+08',%s,'FC_FACTORY','FAS_TEST_SUPPLIER',now())""",[PO,ITEM])
            values={'plan.solver':'fas','plan.skip_supply':'0','local.reschedule':'0','cp.local_reschedule':'0',
                'local.one_shot':'0','cp.local_one_shot':'0','plan.webservice':'false','plan.loglevel':'1',
                'plan.horizon_end':'2027-05-01T00:00:00'}
        else:
            body=copy.deepcopy(CASES[case][1]);body.update(solver=solver,level='auto')
            if any(r.get('action')=='insert' for r in body.get('orders',[])):
                d=Demand.objects.using('scenario9').get(name=CHANGE)
                d.pk=INSERT;d.name=INSERT;d.quantity=80;d.description='重调度验证急单'
                d.plan=None;d.plannedquantity=None;d.deliverydate=None;d.save(using='scenario9',force_insert=True)
            values=_reschedule_values(body)
            _validate_reschedule_refs('scenario9',values)
            _apply_reschedule_changes('scenario9',values)
            freed=_prepare_pure_order_deletes('scenario9',values)
            (OUT/(case+'-request.json')).write_text(json.dumps({'request':body,'freed_resources':freed,'parameters':values},default=str,ensure_ascii=False,indent=2))
        for key,value in values.items():
            if not key.startswith('_'):Parameter.objects.using('scenario9').update_or_create(name=key,defaults={'value':str(value)})
    connections.close_all()


def inspect(db,case,baseline=None):
    m=metrics(db)
    infinite=set(rows(db,"select item_id,location_id from buffer where type='infinite'"))
    unlimited=[r for r in m['negative_stock_buffers'] if tuple(r[:2]) in infinite]
    m['negative_stock_buffers']=[r for r in m['negative_stock_buffers'] if tuple(r[:2]) not in infinite]
    result={k:v for k,v in m.items() if k not in ('plans','order_results','resource_totals','capacity')}
    result['orders']=[r for r in m['order_results'] if r[0] in (CHANGE,INSERT,DELETE,EARLY)]
    result['unlimited_supply_negative_balances']=len(unlimited)
    result['task']=rows(db,"select id,status,message from execute_log where name='runplan' order by id desc limit 1")[0]
    result['outcome']=rows(db,"select value from common_parameter where name='local.last_outcome'")
    result['checks']={'task_done':result['task'][1]=='Done','all_orders_covered':m['open_orders']==m['fully_covered_orders'],
        'nonnegative_stock':not m['negative_stock_buffers']}
    # Read global overload diagnostics as well as checking the explicit changed
    # windows below. An engine Done status alone is never a pass.
    result['checks']['no_global_overload']=not any(name=='overload' and count for name,count in m['problems'])
    from scripts.audit_saved_plan import audit
    result['global_audit']=audit(db)
    result['checks']['independent_global_capacity']=result['global_audit']['capacity_passed']
    result['checks']['independent_finite_stock']=result['global_audit']['stock_passed']
    body=CASES[case][1] if case in CASES else {}
    window_results=[]
    for change in body.get('resources',[]):
        start=datetime.fromisoformat(change['start']);end=datetime.fromisoformat(change['end'])
        loads=rows(db,"""select p.reference,p.startdate,p.enddate,abs(r.quantity),p.plan
          from operationplanresource r join operationplan p on p.reference=r.operationplan_id
          where r.resource_id='%s' and p.startdate<'%s' and p.enddate>'%s'""" % (change['name'],end.isoformat(),start.isoformat()))
        events={start:0,end:0}
        for reference,a,b,quantity,plan in loads:
            pieces=[(max(a,start),min(b,end))]
            for pause in (plan or {}).get('interruptions',[]):
                left=datetime.fromisoformat(pause[0]);right=datetime.fromisoformat(pause[1])
                if left.tzinfo is None:left=left.replace(tzinfo=start.tzinfo)
                if right.tzinfo is None:right=right.replace(tzinfo=start.tzinfo)
                split=[]
                for x,y in pieces:
                    if right<=x or left>=y:split.append((x,y))
                    else:
                        if x<left:split.append((x,min(y,left)))
                        if right<y:split.append((max(x,right),y))
                pieces=split
            for a,b in pieces:
                if b>a:events[a]=events.get(a,0)+float(quantity);events[b]=events.get(b,0)-float(quantity)
        used=peak=0
        for date,delta in sorted(events.items()):used+=delta;peak=max(peak,used)
        window_results.append(dict(resource=change['name'],peak=peak,capacity=change['capacity']))
    result['resource_windows']=window_results
    result['checks']['changed_capacity_honored']=all(x['peak']<=float(x['capacity'])+1e-6 for x in window_results)
    if case=='decrease':
        order=next(row for row in m['order_results'] if row[0]==CHANGE)
        locked=rows(db,"select coalesce(sum(quantity),0) from operationplan where demand_id='"+CHANGE+"' and owner_id is null and status in ('approved','confirmed','completed','closed')")[0][0]
        result['avoidable_order_excess']=max(float(order[3])-max(float(order[1]),float(locked)),0)
        result['checks']['no_avoidable_order_excess']=result['avoidable_order_excess']<=1e-5
    if body.get('materials'):
        result['material_first_consume']=rows(db,"select min(flowdate) from operationplanmaterial where item_id='"+ITEM+"' and quantity<0")[0][0]
        result['checks']['late_supply_honored']=result['material_first_consume'] is not None and result['material_first_consume']>=datetime.fromisoformat(MATERIAL['arrival'])
    if any(r.get('action')=='delete' for r in body.get('orders',[])):
        result['checks']['deleted_order_absent']=not rows(db,"select name from demand where name='"+DELETE+"'")
        result['checks']['deleted_deliveries_absent']=not rows(db,"select reference from operationplan where demand_id='"+DELETE+"'")
    if baseline:
        expected=copy.deepcopy(baseline['fixed'])
        if body.get('materials'):
            expected=[(ref,status,qty,a,datetime.fromisoformat(MATERIAL['arrival']) if ref==PO else b) for ref,status,qty,a,b in expected]
        result['checks']['fixed_preserved']=expected==m['fixed']
        before={str(r[0]):r for r in baseline['schedule']}
        after=rows(db,'select reference,quantity,startdate,enddate,operation_id from operationplan order by reference')
        result['changed_plans']=sum(str(r[0]) not in before or tuple(r)!=tuple(before[str(r[0])]) for r in after)
    result['passed']=all(result['checks'].values())
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare',choices=['baseline',*CASES]);parser.add_argument('--solver',choices=['fas','mrp','both'],default='both');args=parser.parse_args()
    if args.prepare:prepare(args.prepare,args.solver);return
    prefix=f'ccapps_fas_reschedule_{os.getpid()}_';created=[]
    admin=connect('default',admin=True);original=connect('scenario9');before=fingerprint(original)
    report={'source':'scenario9','cases':[],'test_dates':'保持案例计划起点2026-10-16，不修改真实场景'}
    env=dict(os.environ,POSTGRES_DBNAME=prefix,CCAPPS_WEBSERVICE='false',POSTGRES_HOST='127.0.0.1',DJANGO_SETTINGS_MODULE='ccAPPSdb.settings',
        LD_LIBRARY_PATH=str(ROOT/'bin')+':/home/c/.local/lib/ccapps:'+str(ROOT/'third_party/or-tools/lib'))
    cfg=settings.DATABASES['scenario9'];pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD'])
    def run(label,command):
        started=time.monotonic()
        with (OUT/(label+'.log')).open('w') as log:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            try:rc=process.wait(timeout=240)
            except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait();rc=124
        return rc,round(time.monotonic()-started,3)
    def dump(name,path):subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(path),name],env=pg,capture_output=True,check=True)
    def create(name,path):
        with admin.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(name)))
        created.append(name);subprocess.run(['pg_restore','--no-owner','--no-acl','-d',name,str(path)],env=pg,capture_output=True,check=True)
    def drop(name):
        with admin.cursor() as c:
            c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()',[name])
            c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
        created.remove(name)
    command=[sys.executable,'ccAPPSctl.py','runplan','--database=scenario9','--env=supply','--solver=fas','--plantype=1','--constraint=capa,mfg_lt,po_lt']
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            for alias,index in [('default',0),('scenario9',9)]:
                path=tmp/(alias+'.dump');dump(settings.DATABASES[alias]['NAME'],path);create(prefix+str(index),path)
            rc,_=run('baseline-prepare',[sys.executable,__file__,'--prepare=baseline','--solver=fas']);assert rc==0,'baseline preparation failed'
            print('START baseline',flush=True);rc,elapsed=run('baseline',command)
            db=connect('scenario9',prefix+'9');base=inspect(db,'baseline');base['schedule']=rows(db,'select reference,quantity,startdate,enddate,operation_id from operationplan order by reference');db.close()
            report['baseline']={k:v for k,v in base.items() if k!='schedule'};report['baseline']['seconds']=elapsed
            assert rc==0 and base['passed'],'基线未通过校验，请查看baseline.log与report.json'
            dump(prefix+'9',tmp/'baseline.dump');drop(prefix+'9')
            for solver in (['fas','mrp'] if args.solver=='both' else [args.solver]):
                solver_out=OUT/solver;solver_out.mkdir(exist_ok=True)
                env['RESCHEDULE_TEST_OUTPUT']=str(solver_out)
                for case,(label,body) in CASES.items():
                    key=solver+'-'+case
                    print('START',solver,case,label,flush=True);create(prefix+'9',tmp/'baseline.dump')
                    rc,seconds=run(key+'-prepare',[sys.executable,__file__,'--prepare='+case,'--solver='+solver])
                    solve_command=[part if part!='--solver=fas' else '--solver='+solver for part in command]
                    if not rc:rc,seconds=run(key,solve_command)
                    db=connect('scenario9',prefix+'9');result=inspect(db,case,base)
                    if case=='repeat' and rc==0:
                        aggregate="select type,operation_id,item_id,location_id,status,sum(quantity) from operationplan where type<>'STCK' group by 1,2,3,4,5 order by 1,2,3,4,5"
                        first=rows(db,aggregate);db.close()
                        rc2,_=run(key+'-repeat-prepare',[sys.executable,__file__,'--prepare='+case,'--solver='+solver])
                        if rc2==0:rc2,_=run(key+'-repeat',solve_command)
                        db=connect('scenario9',prefix+'9');again=inspect(db,case,base)
                        again['checks']['no_duplicate_supply']=first==rows(db,aggregate)
                        again['repeat_exit']=rc2;again['first_checks']=result['checks'];result=again
                        result['passed']=all(result['checks'].values()) and rc2==0
                    db.close()
                    result.update(solver=solver,case=case,label=label,exit=rc,seconds=seconds)
                    result['passed']=result['passed'] and rc==0
                    report['cases'].append(result)
                    (OUT/'report.json').write_text(json.dumps(report,default=str,ensure_ascii=False,indent=2))
                    print('DONE',solver,case,result['passed'],result['checks'],flush=True);drop(prefix+'9')
            report['status']='passed' if all(r['passed'] for r in report['cases']) else 'failed'
    except Exception as exc:report.update(status='failed',error=str(exc));print('FAILED',exc,flush=True)
    finally:
        report['original_unchanged']=before==fingerprint(original);original.close();connections.close_all()
        for name in list(reversed(created)):drop(name)
        admin.close();report['temporary_databases_removed']=True
        (OUT/'report.json').write_text(json.dumps(report,default=str,ensure_ascii=False,indent=2))
    if report.get('status')!='passed':raise SystemExit(1)


if __name__=='__main__':main()
