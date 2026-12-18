"""Exercise GA as an HTTP schedule-only consumer of saved FAS work orders."""
import argparse,json,os,signal,socket,subprocess,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.validate_inventory_scenarios import connect,fingerprint,settings,connections
from scripts.compare_jobshop_fas_ga import rows,metrics
from scripts.audit_saved_plan import audit
from psycopg2 import sql
import requests
from scripts import scenario4_reschedule_cases as business
OUT=Path(os.environ.get('GA_TEST_OUTPUT',str(ROOT/'artifacts/ga_scheduling_20261201/http')));OUT.mkdir(parents=True,exist_ok=True)


def configure(alias,tokenfile):
    from ccAPPSdb.common.models import Parameter,APIKey,User
    from django.utils import timezone
    from datetime import timedelta
    from django.db import connections,transaction
    assert settings.DATABASES[alias]['NAME'].startswith('ccapps_ga_http_')
    with connections[alias].cursor() as cursor:
        cursor.execute("update execute_log set status='Canceled',finished=now(),processid=null where finished is null")
    values={'plan.scheduler':'ga','plan.webservice':'false','plan.skip_supply':'0',
            'local.reschedule':'0','cp.local_reschedule':'0','local.one_shot':'0','cp.local_one_shot':'0',
            'ga.population':os.environ.get('GA_TEST_POPULATION','20'),'ga.generations':os.environ.get('GA_TEST_GENERATIONS','15'),'ga.time_limit_seconds':os.environ.get('GA_TEST_TIME_LIMIT','20'),
            'ga.timeout_seconds':os.environ.get('GA_TEST_TIMEOUT','90'),'ga.enable_vns':'false','ga.stage2_solutions':'0','plan.loglevel':'1'}
    if os.environ.get('GA_TEST_STAGNATION'):values['ga.stagnation_limit']=os.environ['GA_TEST_STAGNATION']
    if os.environ.get('GA_BUSINESS_SCHEDULER')=='cp':
        values.update({'plan.scheduler':'cp','cp.time_limit_seconds':os.environ.get('CP_TEST_TIME_LIMIT','20'),
                       'cp.objective_method':'weighted','cp.material_mode':'all','cp.lot_split':'0'})
    for k,v in values.items():Parameter.objects.using(alias).update_or_create(name=k,defaults={'value':v})
    if os.environ.get('GA_CONTROL')=='1':
        from datetime import datetime
        from ccAPPSdb.input.models import Item,Location,Buffer,Resource,Operation,OperationMaterial,OperationResource,Demand,OperationPlan,OperationPlanResource,Supplier,ItemSupplier
        assert settings.DATABASES[alias]['NAME'].startswith('ccapps_ga_http_'), 'fixture only in disposable databases'
        customer=Demand.objects.using(alias).first().customer_id
        with transaction.atomic(using=alias):
            with connections[alias].cursor() as cursor:
                cursor.execute('truncate operationplan,demand,forecast cascade')
                cursor.execute("update execute_log set status='Canceled',finished=now(),processid=null where finished is null")
            Location.objects.using(alias).create(name='GA_TEST_FACTORY')
            for name in ['GA_TEST_RAW','GA_TEST_FG']:Item.objects.using(alias).create(name=name)
            Buffer.objects.using(alias).create(item_id='GA_TEST_RAW',location_id='GA_TEST_FACTORY',onhand=30)
            Supplier.objects.using(alias).create(name='GA_TEST_SUPPLIER')
            ItemSupplier.objects.using(alias).create(item_id='GA_TEST_RAW',location_id='GA_TEST_FACTORY',supplier_id='GA_TEST_SUPPLIER',leadtime=timedelta(0),priority=1)
            Resource.objects.using(alias).create(name='GA_TEST_GROUP',maximum=1,constrained=True)
            for name in ['GA_TEST_M1','GA_TEST_M2']:
                Resource.objects.using(alias).create(name=name,owner_id='GA_TEST_GROUP',maximum=1,constrained=True)
            Resource.objects.using(alias).create(name='GA_TEST_PEOPLE',maximum=2,constrained=True)
            Operation.objects.using(alias).create(name='GA_TEST_MAKE',type='time_per',item_id='GA_TEST_FG',location_id='GA_TEST_FACTORY',duration_per=timedelta(minutes=6))
            for item,qty,kind in [('GA_TEST_RAW',-1,'start'),('GA_TEST_FG',1,'end')]:
                OperationMaterial.objects.using(alias).create(operation_id='GA_TEST_MAKE',item_id=item,quantity=qty,type=kind)
            for resource in ['GA_TEST_GROUP','GA_TEST_PEOPLE']:
                OperationResource.objects.using(alias).create(operation_id='GA_TEST_MAKE',resource_id=resource,quantity=1)
            for name,qty,hour,status,machine in [('A',10,8,'proposed','GA_TEST_M1'),('B',10,9,'proposed','GA_TEST_M1'),('FIRM',5,10,'confirmed','GA_TEST_M2')]:
                demand='GA_TEST_ORDER_'+name
                Demand.objects.using(alias).create(name=demand,item_id='GA_TEST_FG',location_id='GA_TEST_FACTORY',customer_id=customer,operation_id='GA_TEST_MAKE',quantity=qty,due=datetime(2026,12,1,17),status='open')
                reference='GA_TEST_'+name
                OperationPlan.objects.using(alias).create(reference=reference,type='MO',status=status,quantity=qty,startdate=datetime(2026,12,1,hour),enddate=datetime(2026,12,1,hour)+timedelta(minutes=qty*6),item_id='GA_TEST_FG',location_id='GA_TEST_FACTORY',operation_id='GA_TEST_MAKE',demand_id=demand)
                for resource in [machine,'GA_TEST_PEOPLE']:
                    OperationPlanResource.objects.using(alias).create(operationplan_id=reference,resource_id=resource,quantity=1)
            for k,v in {'currentdate':'2026-12-01 08:00:00','plan.horizon_end':'2026-12-10T08:00:00','cp.horizon_days':'3','ga.material_mode':'precheck'}.items():
                Parameter.objects.using(alias).update_or_create(name=k,defaults={'value':v})
    key=APIKey(name='GA排产隔离测试',user=User.objects.using('default').get(username='admin'),expiry_date=timezone.now()+timedelta(hours=3))
    token=key.generateKey();key.save(using='default')
    file=Path(tokenfile);file.write_text(token);file.chmod(0o600)


def signature(db):
    # A proposed alternate's child is the machine/process choice for the same
    # work slot. Preserve its reference, owner, material, quantity and status.
    return rows(db,"""select p.reference,p.type,p.status,p.quantity,p.owner_id,p.demand_id,p.item_id,p.location_id,
      case when p.status='proposed' and parent.status='proposed' and o.type='alternate'
      then parent.operation_id else p.operation_id end
      from operationplan p left join operationplan parent on p.owner_id=parent.reference
      left join operation o on o.name=parent.operation_id order by p.reference""")


def snapshot(db):
    m=metrics(db);check=audit(db)
    fixed=rows(db,"""select p.reference,p.operation_id,p.status,p.quantity,p.startdate,p.enddate,
      array(select r.resource_id from operationplanresource r where r.operationplan_id=p.reference order by resource_id)
      from operationplan p where p.status in ('approved','confirmed','completed','closed') order by p.reference""")
    graph={table:rows(db,"select count(*),md5(coalesce(string_agg(md5(row_to_json(t)::text),'' order by md5(row_to_json(t)::text)),'')) from "+table+' t')[0] for table in ['operationplan','operationplanresource','operationplanmaterial']}
    dates=rows(db,'select reference,operation_id,startdate,enddate from operationplan order by reference')
    return {'signature':signature(db),'fixed':fixed,'dates':dates,'graph':graph,'audit':check,
            'metrics':{k:v for k,v in m.items() if k not in ['plans','fixed','order_results','capacity','resource_totals']},
            'orders':m['order_results'],
            'used_resources':rows(db,"select r.resource_id,x.category,count(*) from operationplanresource r join resource x on x.name=r.resource_id group by r.resource_id,x.category order by r.resource_id")}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--configure');parser.add_argument('--tokenfile');parser.add_argument('--database',choices=['scenario1','scenario3','scenario4','scenario9']);args=parser.parse_args()
    if args.configure:configure(args.configure,args.tokenfile);return
    aliases=[args.database] if args.database else ['scenario1','scenario3','scenario4']
    prefix=f'ccapps_ga_http_{os.getpid()}_'
    admin=connect('default',admin=True);original={a:connect(a) for a in ['default',*aliases]};before={a:fingerprint(c) for a,c in original.items()}
    cfg=settings.DATABASES['default'];pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD'])
    env=dict(os.environ,POSTGRES_DBNAME=prefix,POSTGRES_HOST='127.0.0.1',DJANGO_SETTINGS_MODULE='ccAPPSdb.settings',CCAPPS_WEBSERVICE='false',CCAPPS_DB_CONN_MAX_AGE='0',CCAPPS_AGENT_WORKSPACE='0',GA_SEED='123456',GA_POPULATION=os.environ.get('GA_TEST_POPULATION','20'),GA_GENERATIONS=os.environ.get('GA_TEST_GENERATIONS','15'),GA_TIME_LIMIT_SECONDS=os.environ.get('GA_TEST_TIME_LIMIT','20'),
             LD_LIBRARY_PATH=str(ROOT/'bin')+':/home/c/.local/lib/ccapps:'+str(ROOT/'third_party/or-tools/lib'))
    created=[];server=None;serverlog=None;report={'baseline_mode':'saved' if os.environ.get('GA_USE_SAVED_PLAN')=='1' else 'fas','position':'GA schedules saved work orders; no supply generation','cases':[],'baselines':[]}
    def dump(name,file):subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(file),name],env=pg,capture_output=True,check=True)
    def create(name,file):
        with admin.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(name)))
        created.append(name);subprocess.run(['pg_restore','--no-owner','--no-acl','-d',name,str(file)],env=pg,capture_output=True,check=True)
    def processes():
        found=[]
        for p in Path('/proc').glob('[0-9]*/environ'):
            try:
                if ('POSTGRES_DBNAME='+prefix).encode() in p.read_bytes().split(b'\0'):found.append(int(p.parent.name))
            except OSError:pass
        return found
    def stop():
        nonlocal server,serverlog
        for pid in processes():
            try:os.kill(pid,signal.SIGTERM)
            except ProcessLookupError:pass
        limit=time.monotonic()+3
        while processes() and time.monotonic()<limit:time.sleep(.1)
        for pid in processes():
            try:os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:pass
        if server:server.wait(timeout=10);server=None
        if serverlog:serverlog.close();serverlog=None
    def drop(name):
        with admin.cursor() as c:
            c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()',[name])
            c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
        created.remove(name)
    def run(label,command,customenv=None):
        with (OUT/(label+'.log')).open('w') as log:subprocess.run(command,env=customenv or env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=300,check=True)
    try:
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);dump(settings.DATABASES['default']['NAME'],folder/'default.dump');create(prefix+'0',folder/'default.dump')
            for alias in aliases:
                number=alias[8:];dbname=prefix+number
                try:
                    dump(settings.DATABASES[alias]['NAME'],folder/(alias+'-source.dump'));create(dbname,folder/(alias+'-source.dump'))
                    tokenfile=folder/(alias+'-token')
                    run(alias+'-configure',[sys.executable,__file__,'--configure='+alias,'--tokenfile='+str(tokenfile)])
                    print('BASELINE',alias,flush=True)
                    if os.environ.get('GA_USE_SAVED_PLAN')!='1':
                        run(alias+'-fas',[sys.executable,'ccAPPSctl.py','runplan','--database='+alias,'--env=supply','--solver=fas','--plantype=1','--constraint=capa,mfg_lt,po_lt'])
                    db=connect(alias,dbname);base=snapshot(db);db.close()
                    valid=base['audit']['capacity_passed'] and base['audit']['stock_passed'] and base['metrics']['open_orders']==base['metrics']['fully_covered_orders']
                    initial_base=base
                    adjustments=[]
                    if os.environ.get('GA_MATERIAL_READY')=='1' and not base['audit']['stock_passed']:
                        db=connect(alias,dbname,admin=True)
                        with db.cursor() as c:
                            for item,location,minimum in base['audit']['finite_stock_violations']:
                                c.execute('update buffer set onhand=coalesce(onhand,0)+%s where item_id=%s and location_id=%s',[-minimum,item,location])
                                adjustments.append({'item':item,'location':location,'added_onhand':str(-minimum),'updated_rows':c.rowcount})
                        db.close()
                        run(alias+'-material-ready-fas',[sys.executable,'ccAPPSctl.py','runplan','--database='+alias,'--env=supply','--solver=fas','--plantype=1','--constraint=capa,mfg_lt,po_lt'])
                        db=connect(alias,dbname);base=snapshot(db);db.close()
                        valid=base['audit']['capacity_passed'] and base['audit']['stock_passed'] and base['metrics']['open_orders']==base['metrics']['fully_covered_orders']
                    report['baselines'].append({'scenario':alias,'passed':valid,'initial_snapshot':initial_base,'copy_only_material_adjustments':adjustments,'snapshot':base})
                    if os.environ.get('GA_BUSINESS_SUITE')=='1':
                        saved_cp = os.environ.get('CP_DIRECT')=='1' and os.environ.get('GA_USE_SAVED_PLAN')=='1'
                        assert alias in ('scenario3','scenario4') and (valid or saved_cp and base['audit']['capacity_passed'] and base['audit']['stock_passed']), 'Business suite requires a feasible saved schedule'
                        db=connect(alias,dbname,admin=True);business.lock_fixture(db);db.close()
                    baselinefile=folder/(alias+'-baseline.dump');dump(dbname,baselinefile);drop(dbname)
                    cases=['default'] if valid else ['invalid-baseline']
                    if valid and alias=='scenario3':cases+=['repeat','different-seed','material-shortage','empty-plan']
                    if valid and alias=='scenario4':cases+=['with-vns']
                    if os.environ.get('GA_CONTROL')=='1':cases=os.environ.get('GA_CONTROL_CASES','local-move,local-fixed-conflict,local-due,local-insert').split(',')
                    elif os.environ.get('GA_CASES'):cases=os.environ['GA_CASES'].split(',')
                    if os.environ.get('GA_BUSINESS_SUITE')=='1':cases=os.environ.get('GA_BUSINESS_CASES',','.join(business.CASES)).split(',')
                    repeatfile=folder/(alias+'-ga-once.dump')
                    for case in cases:
                        label=alias+'-'+case;print('START',label,flush=True)
                        restore=repeatfile if case=='repeat' and repeatfile.exists() else baselinefile
                        create(dbname,restore)
                        if case in ['material-shortage','empty-plan']:
                            db=connect(alias,dbname,admin=True)
                            with db.cursor() as c:
                                if case=='empty-plan':c.execute('truncate operationplan cascade')
                                else:
                                    candidates=rows(db,"""select b.item_id,b.location_id from buffer b join operationplanmaterial m on m.item_id=b.item_id and m.location_id=b.location_id
                                      where coalesce(b.type,'default')<>'infinite' and m.quantity<0 and exists(select 1 from itemsupplier s where s.item_id=b.item_id)
                                      group by b.item_id,b.location_id order by -sum(m.quantity) desc limit 1""")
                                    if not candidates:raise RuntimeError('No purchased raw material for shortage boundary test')
                                    item,location=candidates[0];c.execute('update buffer set onhand=0 where item_id=%s and location_id=%s',[item,location]);c.execute("update operationplan set quantity=0 where type='PO' and item_id=%s and location_id=%s",[item,location])
                            db.close()
                        if case=='different-seed':
                            db=connect(alias,dbname,admin=True)
                            with db.cursor() as cursor:cursor.execute("insert into common_parameter(name,value,lastmodified) values('ga.seed','654321',now()) on conflict(name) do update set value=excluded.value")
                            db.close()
                        if case=='local-insert':
                            db=connect(alias,dbname,admin=True)
                            with db.cursor() as cursor:
                                cursor.execute("insert into demand(name,item_id,location_id,customer_id,operation_id,quantity,due,status,priority,lastmodified) select 'GA_TEST_NEW',item_id,location_id,customer_id,operation_id,5,due,'open',priority,now() from demand where name='GA_TEST_ORDER_A'")
                            db.close()
                        if case=='local-shortage':
                            db=connect(alias,dbname,admin=True)
                            with db.cursor() as cursor:
                                cursor.execute("update common_parameter set value='postcheck' where name='ga.material_mode'")
                                cursor.execute("update buffer set onhand=5 where item_id='GA_TEST_RAW'")
                                cursor.execute("update operationplan set quantity=5 where type='STCK' and item_id='GA_TEST_RAW'")
                            db.close()
                        context=None
                        if case.startswith('business-'):
                            db=connect(alias,dbname,admin=True);context=business.prepare(db,case);db.close()
                        db=connect(alias,dbname);prior=snapshot(db);db.close()
                        caseenv=dict(env,GA_SEED='654321' if case=='different-seed' else '123456',GA_ENABLE_VNS='true' if case=='with-vns' else 'false',GA_STAGE2_SOLUTIONS='1' if case=='with-vns' else '0',GA_DUMP_APPLY_DECISION=str(OUT/(label+'-decision.json')),GA_DUMP_APPLY_VERIFY=str(OUT/(label+'-verify.json')))
                        with socket.socket() as listener:listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
                        origin=f'http://127.0.0.1:{port}';net=requests.Session();net.trust_env=False
                        serverlog=(OUT/(label+'-server.log')).open('w');server=subprocess.Popen([sys.executable,'ccAPPSctl.py','runserver',f'127.0.0.1:{port}','--noreload'],env=caseenv,cwd=ROOT,stdout=serverlog,stderr=subprocess.STDOUT,start_new_session=True)
                        for _ in range(100):
                            try:
                                if net.get(origin+'/data/login/',timeout=1).status_code==200:break
                            except requests.RequestException:pass
                            time.sleep(.1)
                        else:raise RuntimeError('HTTP server startup failed')
                        headers={'Authorization':'Bearer '+tokenfile.read_text(),'X-CSRFToken':net.cookies.get('csrftoken','')}
                        start=time.monotonic()
                        scope_rejections={}
                        if os.environ.get('TEST_REJECT_SUPPLY_SCOPE')=='1' and context:
                            assert context['payload']['solver'] in ('fas','mrp')
                            assert not context['payload'].get('scheduler')
                            db=connect(alias,dbname)
                            task_count=rows(db,'select count(*) from execute_log')[0][0]
                            db.close()
                            for field,value in [('level','auto'),('window_days',7),('scope',{})]:
                                invalid=dict(context['payload'],**{field:value})
                                rejected=net.post(origin+'/'+alias+'/api/reschedule/',json=invalid,headers=headers,timeout=30)
                                scope_rejections[field]={'status':rejected.status_code,'body':rejected.json()}
                                assert rejected.status_code==400,(field,rejected.status_code,rejected.text[:500])
                            db=connect(alias,dbname)
                            unchanged=snapshot(db)
                            assert rows(db,'select count(*) from execute_log')[0][0]==task_count
                            assert unchanged['graph']==prior['graph'] and unchanged['orders']==prior['orders']
                            db.close()
                        if case.startswith('business-'):
                            response=net.post(origin+'/'+alias+'/api/reschedule/',json=context['payload'],headers=headers,timeout=30)
                        elif case.startswith('local-'):
                            resource='GA_TEST_M1' if case=='local-move' else 'GA_TEST_M2'
                            payload={'solver':'ga','category':'resource','level':'auto','resources':[{'name':resource,'start':'2026-12-01T08:00:00+08:00' if case=='local-move' else '2026-12-01T10:00:00+08:00','end':'2026-12-01T12:00:00+08:00' if case=='local-move' else '2026-12-01T11:00:00+08:00','capacity':0}]}
                            if case=='local-due':payload={'solver':'ga','category':'order','level':'2','orders':[{'name':'GA_TEST_ORDER_A','action':'change','due':'2026-12-01T09:30:00+08:00'}]}
                            if case=='local-shortage':payload={'solver':'ga','category':'material','level':'auto','materials':[{'name':'GA_TEST_RAW','location':'GA_TEST_FACTORY','onhand':5}]}
                            if case=='local-insert':payload={'solver':'ga','category':'order','level':'auto','orders':[{'name':'GA_TEST_NEW','action':'insert'}]}
                            response=net.post(origin+'/'+alias+'/api/reschedule/',json=payload,headers=headers,timeout=30)
                        else:
                            response=net.post(origin+'/'+alias+'/execute/api/runschedule/',data={'plantype':'1','constraint':'capa,mfg_lt,po_lt'},headers=headers,timeout=30)
                        if case == 'business-locked-delete':
                            db=connect(alias,dbname);after=snapshot(db);db.close()
                            checks={
                                'request_rejected':response.status_code==400,
                                'locked_reference_reported':context['blocked_reference'] in response.text,
                                'plan_and_order_preserved':after['graph']==prior['graph'] and after['orders']==prior['orders'],
                            }
                            result={'scenario':alias,'case':case,'http_status':response.status_code,
                                    'checks':checks,'passed':all(checks.values())}
                            report['cases'].append(result)
                            print('DONE',alias+'-'+case,result['passed'],response.status_code,flush=True)
                            stop()
                            drop(dbname)
                            continue
                        assert response.status_code in [200,202], (response.status_code,response.text[:1000])
                        accepted=response.json();taskid=accepted.get('taskid');assert taskid,accepted
                        terminal=None;trace=[];limit=time.monotonic()+180
                        while time.monotonic()<limit:
                            status=net.get(origin+'/'+alias+'/execute/api/status/',params={'id':taskid},headers=headers,timeout=15)
                            assert status.status_code==200,(status.status_code,status.text[:1000])
                            row=status.json()[str(taskid)];trace.append(row['status'])
                            if row['status'] in ['Done','Failed','Canceled'] or isinstance(row['status'],bool):terminal=row;break
                            time.sleep(1)
                        if not terminal:raise RuntimeError('GA HTTP status timeout')
                        log=net.get(origin+'/'+alias+'/execute/api/log/',params={'id':taskid},headers=headers,timeout=15);(OUT/(label+'-task.log')).write_text(log.text)
                        db=connect(alias,dbname);after=snapshot(db);db.close()
                        checks={'actual_schedule_only_entry':terminal.get('local_outcome',{}).get('solver')=='ga' if case.startswith('local-') else '--schedule-only' in terminal['arguments'] and '--solver=ga' in terminal['arguments'],
                                'supply_identity_quantity_unchanged':prior['signature']==after['signature'],
                                'locked_dates_resources_unchanged':prior['fixed']==after['fixed'],'log_readable':log.status_code==200}
                        success=terminal['status'] in ('Done',True)
                        if case.startswith('business-'):
                            checks.pop('actual_schedule_only_entry');checks.pop('supply_identity_quantity_unchanged')
                            db=connect(alias,dbname);checks.update(business.check(db,case,context,prior,after,terminal));db.close()
                        elif case in ['local-fixed-conflict','local-insert','local-shortage']:
                            checks.update(infeasible_rejected=not success,old_plan_outputs_preserved=prior['graph']==after['graph'])
                        elif case=='invalid-baseline':
                            if success:
                                checks.update(capacity_valid=after['audit']['capacity_passed'],finite_stock_valid=after['audit']['stock_passed'],orders_covered=after['metrics']['open_orders']==after['metrics']['fully_covered_orders'])
                            else:
                                checks.update(failed_cleanly=terminal['status']=='Failed',old_plan_outputs_preserved=prior['graph']==after['graph'])
                        elif case in ['material-shortage','empty-plan']:
                            checks['no_supply_created']=prior['signature']==after['signature']
                            if case=='material-shortage':checks.update(infeasible_rejected=not success,old_plan_outputs_preserved=prior['graph']==after['graph'])
                            else:checks['no_orders_created']=not after['signature']
                        else:
                            checks.update(task_success=success,capacity_valid=after['audit']['capacity_passed'],finite_stock_valid=after['audit']['stock_passed'],orders_covered=after['metrics']['open_orders']==after['metrics']['fully_covered_orders'])
                        result={'scenario':alias,'case':case,'terminal':terminal,'seconds':round(time.monotonic()-start,3),'checks':checks,'passed':all(checks.values()),'before':prior,'after':after,'poll_trace':trace}
                        if os.environ.get('CP_DIRECT')=='1':
                            trigger=accepted.get('trigger',{})
                            evidence=log.text+(OUT/(label+'-server.log')).read_text()
                            result['route_checks']={
                                'cp_only_accepted':trigger.get('solver')=='cp' and not trigger.get('scheduler'),
                                'cp_solved_or_missing_work_rejected':('CP-SAT input:' in log.text or
                                    terminal['status'] is False and 'matched no root work orders' in log.text),
                                'no_supply_solver_execution':not any(marker in evidence for marker in ('Local FAS entry:','Local MRP entry:','Schedule follow-up after','FAS: expanding','Start safety stock replenishment')),
                            }
                        if scope_rejections:result['scope_rejections']=scope_rejections
                        if context:result['request']=context['payload']
                        if case not in ['material-shortage','empty-plan']:
                            result['metric_changes']={k:{'before':prior['metrics'][k],'after':after['metrics'][k]} for k in ['on_time_percent','late_orders','total_order_late_hours','quantity_weighted_late_hours','manufacturing_span_days']}
                            result['changed_schedule_records']=sum(1 for a,b in zip(prior['dates'],after['dates']) if a!=b) if len(prior['dates'])==len(after['dates']) else None
                        report['cases'].append(result);(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
                        if not result['passed'] and os.environ.get('GA_SAVE_FAILED')=='1':dump(dbname,OUT/(label+'-failed.dump'))
                        print('DONE',label,result['passed'],terminal['status'],[k for k,v in checks.items() if not v],flush=True)
                        stop()
                        if case=='default' and success:dump(dbname,repeatfile)
                        drop(dbname)
                except Exception as exc:
                    report.setdefault('errors',[]).append({'scenario':alias,'error':str(exc)});print('ERROR',alias,str(exc),flush=True)
                    stop()
                    if dbname in created:drop(dbname)
            report['status']='passed' if report['cases'] and all(c['passed'] for c in report['cases']) and not report.get('errors') else 'failed'
    finally:
        stop();report['source_unchanged']={a:fingerprint(c)==before[a] for a,c in original.items()}
        for c in original.values():c.close()
        connections.close_all()
        for name in list(reversed(created)):drop(name)
        admin.close();report['temporary_databases_removed']=True
        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
    if report.get('status')!='passed':raise SystemExit(1)


if __name__=='__main__':main()
