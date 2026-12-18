"""Real HTTP reschedule tests against an isolated server and disposable databases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.test_fas_rescheduling import CASES, CHANGE, INSERT, prepare, inspect
from scripts.validate_inventory_scenarios import connect, fingerprint, settings, connections
from scripts.compare_jobshop_fas_ga import rows
from psycopg2 import sql
import requests

OUT=Path(os.environ.get('HTTP_TEST_OUTPUT',str(ROOT/'artifacts/reschedule_http_20261201')))
OUT.mkdir(exist_ok=True,parents=True)


LOCK_ORDER='HTTP_PARTIAL_LOCK_ORDER'
SUPPLY_PO='HTTP_SUPPLY_PO'
SUPPLY_RAW='HTTP_LOCK_RAW'


def supply_cases():
    def stock(q): return {'name':SUPPLY_RAW,'location':'FC_FACTORY','onhand':q}
    def po(q=600,arrival='2026-10-16T12:00:00+08:00'):
        return {'name':SUPPLY_RAW,'location':'FC_FACTORY','po':SUPPLY_PO,'quantity':q,'arrival':arrival}
    def material(label,changes,expected=True): return (label,{'category':'material','materials':changes},expected)
    return {
        'stock_increase':material('现有库存增加',[stock(600)]),
        'stock_decrease':material('现有库存减少但总供应充足',[stock(200)]),
        'stock_shortage':material('现有库存减少至零并补充采购',[stock(0)],True),
        'po_increase':material('采购供应量增加',[po(800)]),
        'po_decrease':material('采购供应量减少但总供应充足',[po(400)]),
        'po_shortage':material('采购供应量不足',[po(100)],None),
        'po_cancel':material('采购供应归零',[po(0)],None),
        'po_earlier':material('采购到货提前',[po(arrival='2026-10-16T08:00:00+08:00')]),
        'po_delay':material('采购到货延至当日傍晚',[po(arrival='2026-10-16T16:00:00+08:00')]),
        'po_after_locked':material('采购延期但现货足够覆盖锁定工单',[po(arrival='2026-10-18T08:00:00+08:00')]),
        'locked_material_conflict':material('锁定工单领料前无任何有效供应',[stock(0),po(arrival='2026-10-18T08:00:00+08:00')],False),
        'locked_resource_conflict':('设备停机覆盖锁定工单',{'category':'resource','resources':[{'name':'HTTP_LOCK_MACHINE','start':'2026-10-17T08:00:00+08:00','end':'2026-10-17T12:00:00+08:00','capacity':0}]},False),
        'insert_locked':('插单与锁定工单共用设备和有限物料',{'category':'order','orders':[{'name':INSERT,'action':'insert','quantity':100,'due':'2026-10-17T09:00:00+08:00'}]},True),
        'insert_shortage':('插单使有限物料不足',{'category':'order','orders':[{'name':INSERT,'action':'insert','quantity':500,'due':'2026-10-17T09:00:00+08:00'}]},None),
    }



def bootstrap(path,partial_lock=False,supply_audit=False):
    from django.db import models
    from django.utils import timezone
    from ccAPPSdb.common.models import User,APIKey
    from datetime import timedelta
    admin=User.objects.using('default').get(username='admin')
    identity=max(User.objects.using(a).order_by('-pk').first().pk for a in ['default','scenario9'])+1
    # Bypass the application's all-scenarios user replication only while
    # creating this fixture: only two disposable aliases exist.
    for alias in ['default','scenario9']:
        user=User(id=identity,username='http_test_readonly',is_active=True,is_staff=True,is_superuser=False,databases=['default','scenario9'])
        user.set_unusable_password();models.Model.save(user,using=alias,force_insert=True)
    data={}
    for label,user in [('admin',admin),('readonly',User.objects.using('default').get(pk=identity))]:
        key=APIKey(name='HTTP端到端临时测试',user=user,expiry_date=timezone.now()+timedelta(hours=2))
        data[label]=key.generateKey();key.save(using='default')
    path=Path(path);path.write_text(json.dumps(data));path.chmod(0o600)
    prepare('baseline')
    if partial_lock or supply_audit:
        from datetime import datetime
        from django.db import transaction
        from ccAPPSdb.input.models import Item,Resource,Operation,OperationMaterial,OperationResource,Buffer,Demand,OperationPlan
        with transaction.atomic(using='scenario9'):
            customer=Demand.objects.using('scenario9').get(pk=CHANGE).customer_id
            for name in ['HTTP_LOCK_RAW','HTTP_LOCK_FG']:
                Item.objects.using('scenario9').create(name=name)
            Resource.objects.using('scenario9').create(name='HTTP_LOCK_MACHINE',maximum=1)
            Operation.objects.using('scenario9').create(name='HTTP_LOCK_MAKE',type='time_per',item_id='HTTP_LOCK_FG',location_id='FC_FACTORY',duration_per=timedelta(minutes=1),sizeminimum=1,sizemultiple=1)
            for item,quantity,kind in [('HTTP_LOCK_RAW',-1,'start'),('HTTP_LOCK_FG',1,'end')]:
                OperationMaterial.objects.using('scenario9').create(operation_id='HTTP_LOCK_MAKE',item_id=item,quantity=quantity,type=kind)
            OperationResource.objects.using('scenario9').create(operation_id='HTTP_LOCK_MAKE',resource_id='HTTP_LOCK_MACHINE',quantity=1)
            Buffer.objects.using('scenario9').create(item_id='HTTP_LOCK_RAW',location_id='FC_FACTORY',onhand=1000)
            Demand.objects.using('scenario9').create(name=LOCK_ORDER,item_id='HTTP_LOCK_FG',location_id='FC_FACTORY',customer_id=customer,operation_id='HTTP_LOCK_MAKE',quantity=800,due=datetime(2026,10,20,20),status='open')
            for reference,status,quantity,start,end in [('HTTP_LOCK_FIRM','confirmed',200,datetime(2026,10,17,8),datetime(2026,10,17,11,20)),('HTTP_LOCK_FREE','proposed',600,datetime(2026,10,18,8),datetime(2026,10,18,18))]:
                OperationPlan.objects.using('scenario9').create(reference=reference,type='MO',status=status,quantity=quantity,startdate=start,enddate=end,operation_id='HTTP_LOCK_MAKE',item_id='HTTP_LOCK_FG',location_id='FC_FACTORY',demand_id=LOCK_ORDER)
            if supply_audit:
                from ccAPPSdb.input.models import Supplier,ItemSupplier
                Supplier.objects.using('scenario9').create(name='HTTP_RAW_SUPPLIER')
                ItemSupplier.objects.using('scenario9').create(item_id=SUPPLY_RAW,location_id='FC_FACTORY',supplier_id='HTTP_RAW_SUPPLIER',leadtime=timedelta(days=2),priority=1)
                Buffer.objects.using('scenario9').filter(item_id=SUPPLY_RAW).update(onhand=400)
                OperationPlan.objects.using('scenario9').create(reference=SUPPLY_PO,type='PO',status='confirmed',quantity=600,startdate=datetime(2026,10,16,8),enddate=datetime(2026,10,16,12),item_id=SUPPLY_RAW,location_id='FC_FACTORY',supplier_id='HTTP_RAW_SUPPLIER')



def quantity_snapshot(db,target):
    order=rows(db,"select name,quantity,plannedquantity,due,deliverydate from demand where name='"+target+"'")[0]
    plans=rows(db,"select reference,type,status,quantity,operation_id,startdate,enddate from operationplan where demand_id='"+target+"' and owner_id is null order by reference")
    quantities=rows(db,"select operation_id,status,count(*),sum(quantity) from operationplan where type in ('MO','WO') group by operation_id,status order by operation_id,status")
    flows=rows(db,"select item_id,location_id,sum(quantity) filter(where quantity<0),sum(quantity) filter(where quantity>0) from operationplanmaterial group by item_id,location_id order by item_id,location_id")
    stock=rows(db,"select item_id,min(onhand),max(onhand) from operationplanmaterial where item_id in ('HTTP_LOCK_RAW','HTTP_LOCK_FG') group by item_id")
    total=sum(float(p[3]) for p in plans)
    locked=sum(float(p[3]) for p in plans if p[2] in ('approved','confirmed','completed','closed'))
    requested=float(order[1]);excess=max(total-requested,0);unavoidable=max(locked-requested,0)
    return {'order':order,'linked_root_plans':plans,'total_linked_quantity':total,'locked_quantity':locked,'requested_quantity':requested,'excess_quantity':excess,'avoidable_excess_quantity':max(excess-unavoidable,0),'operation_totals':quantities,'material_totals':flows,'dedicated_stock':stock}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--bootstrap');parser.add_argument('--smoke',action='store_true');parser.add_argument('--failure-only',action='store_true');parser.add_argument('--validation-only',action='store_true');parser.add_argument('--quantity-audit',action='store_true');parser.add_argument('--partial-lock',action='store_true');parser.add_argument('--supply-audit',action='store_true');parser.add_argument('--case',action='append');parser.add_argument('--solver',choices=['fas','mrp','both'],default='both');args=parser.parse_args()
    if args.bootstrap:bootstrap(args.bootstrap,args.partial_lock,args.supply_audit);return
    prefix=f'ccapps_http_reschedule_{os.getpid()}_'
    admin=connect('default',admin=True);source=connect('scenario9');source_default=connect('default')
    original=fingerprint(source);original_default=fingerprint(source_default)
    baseline_solver=os.environ.get('HTTP_BASELINE_SOLVER','fas')
    if baseline_solver not in ('fas','mrp'): raise ValueError('invalid HTTP_BASELINE_SOLVER')
    report={'baseline_solver':baseline_solver,'transport':'real HTTP requests; isolated Django server and real worker/C++ processes','source':'scenario9', 'cases':[], 'protocol':[]}
    created=[];server=None;server_log=None
    env=dict(os.environ,POSTGRES_DBNAME=prefix,POSTGRES_HOST='127.0.0.1',DJANGO_SETTINGS_MODULE='ccAPPSdb.settings',
        CCAPPS_WEBSERVICE='false',CCAPPS_DB_CONN_MAX_AGE='0',CCAPPS_AGENT_WORKSPACE='0',RESCHEDULE_TEST_OUTPUT=str(OUT),
        LD_LIBRARY_PATH=str(ROOT/'bin')+':/home/c/.local/lib/ccapps:'+str(ROOT/'third_party/or-tools/lib'))
    cfg=settings.DATABASES['default'];pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD'])
    def dump(name,path):subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(path),name],env=pg,capture_output=True,check=True)
    def create(name,path):
        with admin.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(name)))
        created.append(name);subprocess.run(['pg_restore','--no-owner','--no-acl','-d',name,str(path)],env=pg,capture_output=True,check=True)
    def processes():
        result=[]
        for p in Path('/proc').iterdir():
            if not p.name.isdigit():continue
            try:
                values=(p/'environ').read_bytes().split(b'\0')
                if ('POSTGRES_DBNAME='+prefix).encode() in values:result.append(int(p.name))
            except (OSError,PermissionError):pass
        return result
    def stop():
        nonlocal server,server_log
        for pid in processes():
            try:os.kill(pid,signal.SIGTERM)
            except ProcessLookupError:pass
        deadline=time.monotonic()+3
        while processes() and time.monotonic()<deadline:time.sleep(.1)
        for pid in processes():
            try:os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:pass
        if server:
            server.wait(timeout=10);server=None
        if server_log:server_log.close();server_log=None
    def drop(name):
        with admin.cursor() as c:
            c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()',[name])
            c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
        created.remove(name)
    def run(label,command):
        with (OUT/(label+'.log')).open('w') as log:
            subprocess.run(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
    try:
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            for alias,index in [('default',0),('scenario9',9)]:
                file=folder/(alias+'.dump');dump(settings.DATABASES[alias]['NAME'],file);create(prefix+str(index),file)
            secrets=folder/'tokens.json'
            run('bootstrap',[sys.executable,__file__,'--bootstrap='+str(secrets)]+(['--partial-lock'] if args.partial_lock else [])+(['--supply-audit'] if args.supply_audit else []))
            tokens=json.loads(secrets.read_text())
            run('baseline',[sys.executable,'ccAPPSctl.py','runplan','--database=scenario9','--env=supply','--solver='+baseline_solver,'--plantype=1','--constraint=capa,mfg_lt,po_lt'])
            db=connect('scenario9',prefix+'9');baseline=inspect(db,'baseline');baseline['schedule']=rows(db,'select reference,quantity,startdate,enddate,operation_id from operationplan order by reference');db.close()
            assert baseline['passed'],'HTTP测试基线未通过审计'
            report['baseline']={k:v for k,v in baseline.items() if k!='schedule'}
            dump(prefix+'9',folder/'baseline.dump');drop(prefix+'9')
            with socket.socket() as listener:listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
            origin=f'http://127.0.0.1:{port}'
            net=requests.Session();net.trust_env=False
            def call(method,path,token='admin',body=None,raw=None,content_type='application/json'):
                headers={'Accept':'application/json','Content-Type':content_type}
                if token:headers['Authorization']='Bearer '+(tokens[token] if token in tokens else token)
                return net.request(method,origin+path,headers=headers,json=body if raw is None else None,data=raw,timeout=30,allow_redirects=False)
            def poll(accepted,trace):
                deadline=time.monotonic()+240
                while time.monotonic()<deadline:
                    response=call('GET',accepted['status_url']);assert response.status_code==200,response.text[:500]
                    data=response.json();row=data[str(accepted['taskid'])]
                    trace.append({'http':response.status_code,'status':row.get('status')})
                    if isinstance(row.get('status'),bool) or row.get('status') in ('Done','Failed','Canceled'):return row
                    time.sleep(1)
                raise TimeoutError('API任务状态轮询超时')
            if args.partial_lock:
                for name,quantity in [('partial_decrease',400),('partial_below_lock',100)]:
                    CASES[name]=('部分锁定减至'+str(quantity),{'category':'order','orders':[{'name':LOCK_ORDER,'action':'change','quantity':quantity}]})
            if args.supply_audit:
                for name,(label,body,expected) in supply_cases().items(): CASES[name]=(label,body)
            selected=list(supply_cases()) if args.supply_audit else ['partial_decrease','partial_below_lock'] if args.partial_lock else ['decrease'] if args.quantity_audit else ['failure_recovery'] if args.failure_only else ['equipment'] if args.validation_only else list(CASES) if not args.smoke else ['equipment','insert','combined']
            if args.case:
                assert set(args.case)<=set(selected), 'unknown test case'
                selected=args.case
            for solver in (['fas'] if args.validation_only else [args.solver] if args.solver!='both' else ['fas','mrp']):
                for case in selected:
                    key=solver+'-'+case;print('START',key,flush=True)
                    create(prefix+'9',folder/'baseline.dump')
                    server_log=(OUT/(key+'-http-server.log')).open('w')
                    server=subprocess.Popen([sys.executable,'ccAPPSctl.py','runserver',f'127.0.0.1:{port}','--noreload'],cwd=ROOT,env=env,stdout=server_log,stderr=subprocess.STDOUT,start_new_session=True)
                    for _ in range(100):
                        try:
                            if net.get(origin+'/data/login/',timeout=1).status_code==200:break
                        except requests.RequestException:pass
                        time.sleep(.1)
                    else:raise RuntimeError('隔离HTTP服务启动失败')
                    net.cookies.clear()
                    path='/scenario9/api/reschedule/'
                    if case=='failure_recovery':
                        def master(endpoint,payload):
                            net.cookies.clear();net.get(origin+'/data/login/',timeout=10)
                            response=net.post(origin+'/scenario9/api/input/'+endpoint+'/',json=payload,headers={'Authorization':'Bearer '+tokens['admin'],'Accept':'application/json','X-CSRFToken':net.cookies.get('csrftoken','')},timeout=20)
                            assert response.status_code==201,response.text[:500]
                        master('item',{'name':'HTTP_NO_SUPPLY_ITEM','category':'接口失败保护测试'})
                        reference=call('GET','/scenario9/api/input/demand/'+CHANGE+'/').json()
                        master('demand',{'name':'HTTP_NO_SUPPLY_ORDER','item':'HTTP_NO_SUPPLY_ITEM','customer':reference['customer'],'location':'FC_FACTORY','status':'open','quantity':1,'due':'2026-10-20T20:00:00+08:00'})
                        def graph():
                            db=connect('scenario9',prefix+'9');value={}
                            for table in ['operationplan','operationplanresource','operationplanmaterial']:
                                value[table]=rows(db,"select count(*),md5(coalesce(string_agg(md5(row_to_json(t)::text),'' order by md5(row_to_json(t)::text)),'')) from "+table+' t')[0]
                            db.close();return value
                        before=graph()
                        bad={'solver':solver,'category':'order','orders':[{'name':'HTTP_NO_SUPPLY_ORDER','action':'insert'}]}
                        response=call('POST',path,body=bad);assert response.status_code==202,response.text[:500]
                        accepted=response.json();failure=poll(accepted,[])
                        result={'solver':solver,'case':case,'label':'失败保护与恢复','accepted':accepted,'failure_terminal':failure,
                            'checks':{'failure_returned_as_false':failure.get('status') is False,'previous_plan_preserved':before==graph()}}
                        recovery={'solver':solver,'category':'order','orders':[{'name':'HTTP_NO_SUPPLY_ORDER','action':'delete'}]}
                        response=call('POST',path,body=recovery);assert response.status_code==202,response.text[:500]
                        recovered=poll(response.json(),[]);result['recovery_terminal']=recovered
                        result['checks']['recovery_success']=recovered.get('status') is True
                        previous=call('GET',accepted['status_url']).json()[str(accepted['taskid'])]
                        result['checks']['old_failure_not_replaced_by_new_outcome']=previous.get('status') is False
                        db=connect('scenario9',prefix+'9');audit=inspect(db,'baseline',baseline);db.close()
                        result['checks']['recovery_global_audit']=audit['passed'];result['recovery_audit']=audit
                        result['passed']=all(result['checks'].values());report['cases'].append(result)
                        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
                        print('DONE',key,result['passed'],result['checks'],flush=True);stop();drop(prefix+'9');continue
                    body=dict(CASES[case][1],solver=solver,level='auto')
                    if args.quantity_audit or args.partial_lock:
                        db=connect('scenario9',prefix+'9');before_quantity=quantity_snapshot(db,LOCK_ORDER if args.partial_lock else CHANGE);db.close()
                    if solver=='fas' and case=='equipment':
                        # Separate clients for anonymous/invalid auth so no
                        # authenticated session cookie can bypass the test.
                        checks=[('missing_auth','POST',None,body,None,'application/json',401),
                            ('invalid_token','POST','invalid-http-test-token',body,None,'application/json',403),
                            ('no_permission','POST','readonly',body,None,'application/json',403),
                            ('wrong_method','GET','admin',None,None,'application/json',405),
                            ('malformed_json','POST','admin',None,'{','application/json',400),
                            ('wrong_content_type','POST','admin',None,'category=resource','text/plain',400),
                            ('invalid_solver','POST','admin',dict(body,solver='invalid'),None,'application/json',400),
                            ('invalid_level','POST','admin',dict(body,level='custom'),None,'application/json',400),
                            ('invalid_constraint','POST','admin',dict(body,constraint='invalid'),None,'application/json',400),
                            ('mixed_category','POST','admin',dict(body,orders=[{'name':CHANGE,'action':'change','quantity':900}]),None,'application/json',400),
                            ('missing_resource','POST','admin',dict(body,resources=[dict(body['resources'][0],name='HTTP_MISSING_RESOURCE')]),None,'application/json',400),
                            ('missing_order','POST','admin',{'solver':'fas','category':'order','orders':[{'name':'HTTP_MISSING_ORDER','action':'insert','quantity':1}]},None,'application/json',400)]
                        db=connect('scenario9',prefix+'9');before=fingerprint(db);task_count=rows(db,'select count(*) from execute_log')[0][0];db.close()
                        for label,method,token,payload,raw,content_type,expected in checks:
                            net.cookies.clear();response=call(method,path,token,payload,raw,content_type)
                            record={'test':label,'http':response.status_code,'expected':expected,'passed':response.status_code==expected,'body':response.text[:500]}
                            report['protocol'].append(record)
                        for endpoint in ['status','log']:
                            for label,token,expected in [('anonymous',None,401),('no_permission','readonly',403)]:
                                net.cookies.clear();response=call('GET','/scenario9/execute/api/'+endpoint+'/?id=1',token)
                                report['protocol'].append({'test':label+'_'+endpoint,'http':response.status_code,'expected':expected,'passed':response.status_code==expected,'body':response.text[:500]})
                        db=connect('scenario9',prefix+'9');report['rejected_requests_unchanged']=fingerprint(db)==before and rows(db,'select count(*) from execute_log')[0][0]==task_count;db.close()
                        source_order=call('GET','/scenario9/api/input/demand/'+CHANGE+'/').json()
                        net.cookies.clear();net.get(origin+'/data/login/',timeout=10)
                        headers={'Authorization':'Bearer '+tokens['admin'],'Accept':'application/json','X-CSRFToken':net.cookies.get('csrftoken','')}
                        incomplete={'name':'HTTP_MISSING_CUSTOMER','item':source_order['item'],'location':source_order['location'],'due':source_order['due'],'quantity':1}
                        response=net.post(origin+'/scenario9/api/input/demand/',json=incomplete,headers=headers,timeout=20)
                        report['protocol'].append({'test':'new_order_requires_customer','http':response.status_code,'expected':400,'passed':response.status_code==400 and 'customer' in response.json(),'body':response.text[:500]})
                        net.cookies.clear();net.get(origin+'/data/login/',timeout=10)
                        headers['X-CSRFToken']=net.cookies.get('csrftoken','')
                        response=net.post(origin+'/scenario9/api/input/demand/',json={'name':CHANGE,'quantity':source_order['quantity']},headers=headers,timeout=20)
                        report['protocol'].append({'test':'existing_order_partial_upsert','http':response.status_code,'expected':201,'passed':response.status_code==201,'body':response.text[:200]})
                    if any(o.get('action')=='insert' for o in body.get('orders',[])):
                        response=call('GET','/scenario9/api/input/demand/'+(LOCK_ORDER if args.supply_audit else CHANGE)+'/');assert response.status_code==200,response.text[:500]
                        original_order=response.json()
                        payload={k:original_order[k] for k in ['item','customer','location','operation','priority','category','minshipment','maxlateness'] if k in original_order}
                        insertion=next(o for o in body['orders'] if o.get('action')=='insert')
                        payload.update(name=INSERT,description='真实HTTP接口插单测试',quantity=insertion.get('quantity',80),due=insertion.get('due','2026-10-20T20:00:00+08:00'),status='open')
                        # The standard REST data endpoint uses session CSRF
                        # protection after middleware API-key authentication.
                        net.cookies.clear();net.get(origin+'/data/login/',timeout=10)
                        headers={'Authorization':'Bearer '+tokens['admin'],'Accept':'application/json','X-CSRFToken':net.cookies.get('csrftoken','')}
                        response=net.post(origin+'/scenario9/api/input/demand/',json=payload,headers=headers,timeout=20)
                        assert response.status_code==201,'HTTP创建插单失败 '+str(response.status_code)+' '+response.text[:500]
                    def saved_graph():
                        db=connect('scenario9',prefix+'9')
                        try:
                            return {table: rows(db,"select count(*),md5(coalesce(string_agg(md5(row_to_json(t)::text),'' order by md5(row_to_json(t)::text)),'')) from "+table+' t'+(" where reference<>'"+SUPPLY_PO+"'" if args.supply_audit and table=='operationplan' else ''))[0] for table in ['operationplan','operationplanresource','operationplanmaterial']}
                        finally: db.close()
                    prior_graph=saved_graph() if case=='partial_below_lock' or args.supply_audit else None
                    trace=[];started=time.monotonic()
                    if solver=='fas' and case=='equipment':
                        def concurrent(_):
                            client=requests.Session();client.trust_env=False
                            return client.post(origin+path,json=body,headers={'Authorization':'Bearer '+tokens['admin'],'Accept':'application/json'},timeout=30)
                        with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(concurrent,range(2)))
                        codes=sorted(x.status_code for x in responses)
                        report['concurrency']={'http_codes':codes,'passed':codes==[202,409]}
                        response=next(x for x in responses if x.status_code==202)
                    else:response=call('POST',path,body=body)
                    assert response.status_code==202,'HTTP重调度受理失败 '+str(response.status_code)+' '+response.text[:500]
                    accepted=response.json();terminal=poll(accepted,trace)
                    if args.supply_audit:
                        expected=supply_cases()[case][2]
                        success=terminal.get('status') is True
                        rejected=terminal.get('status') is False
                        result={'solver':solver,'case':case,'label':CASES[case][0], 'expected':expected,
                                'terminal':terminal,'seconds':round(time.monotonic()-started,3),'checks':{}}
                        checks=result['checks']
                        checks['boolean_business_outcome']=success or rejected
                        checks['expected_outcome']=expected is None or success is expected
                        db=connect('scenario9',prefix+'9')
                        try:
                            from datetime import datetime
                            for change in body.get('materials',[]):
                                if 'onhand' in change:
                                    actual=rows(db,"select onhand from buffer where item_id='HTTP_LOCK_RAW' and location_id='FC_FACTORY'")
                                    checks['requested_onhand_persisted']=bool(actual) and abs(float(actual[0][0])-float(change['onhand']))<1e-5
                                if 'po' in change:
                                    actual=rows(db,"select quantity,enddate from operationplan where reference='HTTP_SUPPLY_PO'")
                                    checks['requested_purchase_persisted']=(not actual and float(change['quantity'])==0) or bool(actual) and abs(float(actual[0][0])-float(change['quantity']))<1e-5 and actual[0][1]==datetime.fromisoformat(change['arrival'])
                            result['quantity']=quantity_snapshot(db,LOCK_ORDER)
                            result['purchase_orders']=rows(db,"select reference,status,quantity,startdate,enddate from operationplan where item_id='HTTP_LOCK_RAW' and type='PO' order by reference")
                            result['raw_flows']=rows(db,"select m.operationplan_id,m.flowdate,m.quantity,m.onhand from operationplanmaterial m where item_id='HTTP_LOCK_RAW' order by flowdate,quantity desc")
                            fixed=rows(db,"select reference,status,quantity,startdate,enddate from operationplan where type<>'STCK' and status in ('approved','confirmed','completed','closed') and reference<>'"+SUPPLY_PO+"' order by reference")
                            checks['other_locked_plans_preserved']=fixed==[r for r in baseline['fixed'] if r[0]!=SUPPLY_PO]
                            if success:
                                detail=inspect(db,case)
                                result['audit']=detail
                                checks['all_orders_covered']=detail['checks']['all_orders_covered']
                                checks['finite_stock_valid']=detail['global_audit']['stock_passed']
                                checks['capacity_valid']=detail['global_audit']['capacity_passed']
                                stale=rows(db,"select p.reference from operationplan p join operationplanmaterial m on m.operationplan_id=p.reference where p.reference='HTTP_SUPPLY_PO' and (m.quantity<>p.quantity or m.flowdate<>p.enddate)")
                                checks['purchase_flows_match_saved_supply']=not stale
                                checks['existing_order_quantity_preserved']=abs(result['quantity']['total_linked_quantity']-800)<1e-5
                                consumption=rows(db,"select -sum(quantity) from operationplanmaterial where item_id='HTTP_LOCK_RAW' and quantity<0")[0][0]
                                expected_consumption=800+sum(float(o.get('quantity',0)) for o in body.get('orders',[]) if o.get('action')=='insert')
                                checks['raw_consumption_matches_orders']=abs(float(consumption or 0)-expected_consumption)<1e-5

                                if case.startswith('insert'):
                                    result['inserted_order']=quantity_snapshot(db,INSERT)
                                    checks['insert_quantity_covered']=result['inserted_order']['total_linked_quantity']+1e-5>=result['inserted_order']['requested_quantity']
                            else:
                                checks['previous_plan_outputs_preserved']=prior_graph==saved_graph()
                                checks['failure_reason_present']=bool(terminal.get('local_outcome',{}).get('preflight_conflicts') or terminal.get('local_outcome',{}).get('error'))
                        finally: db.close()
                        checks['task_log_readable']=call('GET',accepted['log_url']).status_code==200
                        result['passed']=all(checks.values());report['cases'].append(result)
                        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
                        print('DONE',key,result['passed'],'status',terminal.get('status'),[k for k,v in checks.items() if not v],flush=True)
                        stop();drop(prefix+'9');continue
                    if case=='partial_below_lock':
                        checks={'conflict_returned_as_false':terminal.get('status') is False,
                                'previous_plan_preserved':prior_graph==saved_graph(),
                                'specific_conflict': '小于已锁定供应数量 200' in terminal.get('local_outcome',{}).get('preflight_conflicts','')}
                        result={'solver':solver,'case':case,'terminal':terminal,'checks':checks,'passed':all(checks.values())}
                        report['cases'].append(result)
                        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
                        print('DONE',solver,case,result['passed'],checks,flush=True)
                        stop();drop(prefix+'9');continue
                    db=connect('scenario9',prefix+'9');result=inspect(db,case,baseline);db.close()
                    result.update(solver=solver,case=case,label=CASES[case][0],http_submit=response.status_code,accepted=accepted,terminal=terminal,poll_trace=trace,seconds=round(time.monotonic()-started,3))
                    result['checks']['http_terminal_success']=terminal.get('status') is True
                    result['checks']['task_owned_by_api_user']=terminal.get('user')=='admin'
                    if args.quantity_audit or args.partial_lock:
                        db=connect('scenario9',prefix+'9');after_quantity=quantity_snapshot(db,LOCK_ORDER if args.partial_lock else CHANGE);db.close()
                        result['quantity_before']=before_quantity;result['quantity_after']=after_quantity
                        result['checks']['no_avoidable_excess']=after_quantity['avoidable_excess_quantity']<=1e-5
                        result['locked_over_demand']=after_quantity['locked_quantity']>after_quantity['requested_quantity']+1e-5
                    result['http_result_counts']={}
                    for endpoint,table,predicate in [('manufacturingorder','operationplan'," where type='MO'"),('operationplanresource','operationplanresource',''),('operationplanmaterial','operationplanmaterial','')]:
                        readback=call('GET','/scenario9/api/input/'+endpoint+'/?format=json');assert readback.status_code==200,readback.text[:500]
                        data=readback.json();count=len(data) if isinstance(data,list) else len(data.get('results',[]))
                        while isinstance(data,dict) and data.get('next'):
                            link=data['next'];next_path=link.removeprefix(origin)
                            readback=call('GET',next_path);assert readback.status_code==200
                            data=readback.json();count+=len(data.get('results',[]))
                        db=connect('scenario9',prefix+'9');expected=rows(db,'select count(*) from '+table+predicate)[0][0];db.close()
                        result['http_result_counts'][endpoint]={'http_rows':count,'saved_rows':expected}
                    result['checks']['http_result_readback']=all(v['http_rows']==v['saved_rows'] for v in result['http_result_counts'].values())
                    if case=='repeat':
                        db=connect('scenario9',prefix+'9');aggregate="select type,operation_id,item_id,location_id,status,sum(quantity) from operationplan where type<>'STCK' group by 1,2,3,4,5 order by 1,2,3,4,5";first=rows(db,aggregate);db.close()
                        again=call('POST',path,body=body);assert again.status_code==202,again.text[:500]
                        result['repeat_terminal']=poll(again.json(),[])
                        db=connect('scenario9',prefix+'9');result['checks']['no_duplicate_supply']=first==rows(db,aggregate);db.close()
                        result['checks']['repeat_http_success']=result['repeat_terminal'].get('status') is True
                    log=call('GET',accepted['log_url']);result['checks']['http_log_access']=log.status_code==200
                    result['passed']=all(result['checks'].values())
                    report['cases'].append(result)
                    (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
                    print('DONE',key,result['passed'],[k for k,v in result['checks'].items() if not v],flush=True)
                    stop();drop(prefix+'9')
            report['status']='passed' if all(c['passed'] for c in report['cases']) and (args.supply_audit or args.quantity_audit or args.partial_lock or args.failure_only or (all(c['passed'] for c in report['protocol']) and report.get('concurrency',{}).get('passed') and report.get('rejected_requests_unchanged'))) else 'failed'
    except Exception as exc:
        report.update(status='failed',error=str(exc));print('FAILED',exc,flush=True)
    finally:
        stop();report['original_unchanged']=fingerprint(source)==original;source.close()
        report['default_unchanged']=fingerprint(source_default)==original_default;source_default.close();connections.close_all()
        for name in list(reversed(created)):drop(name)
        admin.close();report['temporary_databases_removed']=True
        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
    if report.get('status')!='passed':raise SystemExit(1)


if __name__=='__main__':main()
