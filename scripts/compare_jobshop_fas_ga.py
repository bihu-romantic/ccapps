"""Compare FAS with GA on its exact supply output in disposable databases."""
import json
import argparse
from datetime import timedelta
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.validate_inventory_scenarios import connect, fingerprint, settings, connections, ROOT
from psycopg2 import sql


def rows(connection, query):
    with connection.cursor() as cursor:
        cursor.execute(query)
        return cursor.fetchall()


def metrics(connection):
    orders = rows(connection, """
      select d.name,d.quantity,d.due,coalesce(sum(p.quantity),0),max(p.enddate),
        coalesce(sum(p.quantity*greatest(extract(epoch from p.enddate-d.due)/3600,0)),0)
      from demand d left join operationplan p on p.demand_id=d.name and p.owner_id is null
      where d.status='open' group by d.name,d.quantity,d.due order by d.name
    """)
    covered = [r for r in orders if float(r[3]) >= float(r[1]) - 0.00001]
    late = [r for r in covered if r[4] and r[4] > r[2]]
    late_hours = [max((r[4]-r[2]).total_seconds()/3600, 0) for r in covered if r[4]]
    plans = rows(connection, """select p.reference,p.type,p.status,p.quantity,
      case when p.status='proposed' and o.type='alternate' then parent.operation_id else p.operation_id end,
      p.item_id,p.location_id,p.owner_id
      from operationplan p left join operationplan parent on parent.reference=p.owner_id
      left join operation o on o.name=parent.operation_id
      where p.type<>'STCK' order by p.reference""")
    fixed = rows(connection, """select reference,status,quantity,startdate,enddate
      from operationplan where type<>'STCK' and status in ('approved','confirmed','completed','closed') order by reference""")
    span = rows(connection, "select min(startdate),max(enddate),count(*) from operationplan where type='MO'")[0]
    capacity = rows(connection, """with events as (
      select r.resource_id,p.startdate AS day,r.quantity qty from operationplanresource r
      join operationplan p on p.reference=r.operationplan_id
      union all select r.resource_id,p.enddate,-r.quantity from operationplanresource r
      join operationplan p on p.reference=r.operationplan_id),
      grouped as(select resource_id,day,sum(qty) qty from events group by resource_id,day),
      levels as(select resource_id,day,sum(qty) over(partition by resource_id order by day) qty from grouped)
      select l.resource_id,max(l.qty),r.maximum from levels l join resource r on r.name=l.resource_id
      where not exists(select 1 from resource child where child.owner_id=r.name)
      group by l.resource_id,r.maximum order by l.resource_id""")
    stock = rows(connection, 'select item_id,location_id,min(onhand) from operationplanmaterial group by item_id,location_id')
    return {
      'parameters':dict(rows(connection,"select name,value from common_parameter where name like 'ga.%' or name like 'plan.fas%' order by name")),
      'open_orders':len(orders),'fully_covered_orders':len(covered),'late_orders':len(late),
      'on_time_orders':len(covered)-len(late),
      'on_time_percent':round(100*(len(covered)-len(late))/len(orders),3) if orders else None,
      'total_order_late_hours':round(sum(late_hours),3),
      'quantity_weighted_late_hours':round(sum(float(r[5]) for r in orders),3),
      'max_order_late_days':round(max(late_hours,default=0)/24,3),
      'manufacturing_plans':span[2],'first_manufacturing_start':str(span[0]),
      'last_manufacturing_end':str(span[1]),
      'manufacturing_span_days':round((span[1]-span[0]).total_seconds()/86400,3) if span[0] else None,
      'capacity_passed':all(float(a)<=float(m)+1e-6 for _,a,m in capacity),
      'negative_stock_buffers':[(i,l,str(q)) for i,l,q in stock if q is not None and float(q)<-1e-5],
      'problems':rows(connection,'select name,count(*) from out_problem group by name order by name'),
      'resource_totals':rows(connection,'select resource,sum(available),sum(load),sum(setup) from out_resourceplan group by resource order by resource'),
      'plans':plans,'fixed':fixed,'order_results':orders,'capacity':capacity,
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',default='scenario3',choices=['scenario3','scenario4','scenario5'])
    parser.add_argument('--fas-only',action='store_true')
    parser.add_argument('--extend-case-calendar',action='store_true',help='Extend scenario5 finite shifts in the disposable copy')
    parser.add_argument('--direct-raw-receipts',action='store_true',help='Try direct battery raw-material receipt in the disposable copy')
    parser.add_argument('--repair-case',action='store_true',help='Try scenario4 case configuration fixes only in the disposable copy')
    args=parser.parse_args()
    alias=args.database
    index=int(alias[8:])
    out=ROOT/('artifacts/jobshop_fas_ga_20261130' if alias=='scenario3' else f'artifacts/{alias}_fas_ga_20261130')
    out.mkdir(exist_ok=True)
    prefix=f'ccapps_fas_ga_{os.getpid()}_'
    admin=connect('default',admin=True)
    original=connect(alias)
    before=fingerprint(original)
    created=[]
    report={'comparison':'FAS supply validation' if args.fas_only else 'FAS supply baseline versus GA scheduling the same baseline','stages':[]}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for source,number in [('default',0),(alias,index)]:
                cfg=settings.DATABASES[source]
                target=prefix+str(number)
                dump=Path(tmp)/(source+'.dump')
                pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD'])
                subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(dump),cfg['NAME']],env=pg,capture_output=True,check=True)
                with admin.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(target)))
                created.append(target)
                subprocess.run(['pg_restore','--no-owner','--no-acl','-d',target,str(dump)],env=pg,capture_output=True,check=True)
            env=dict(os.environ,POSTGRES_DBNAME=prefix,CCAPPS_WEBSERVICE='false',POSTGRES_HOST='127.0.0.1',DJANGO_SETTINGS_MODULE='ccAPPSdb.settings',
                LD_LIBRARY_PATH='/home/c/ccapps/bin:/home/c/.local/lib/ccapps:/home/c/ccapps/third_party/or-tools/lib',
                GA_DUMP_APPLY_DECISION=str(out/'ga-decision.json'),GA_DUMP_APPLY_VERIFY=str(out/'ga-verify.json'))
            if args.repair_case and alias=='scenario4':
                db=connect(alias,prefix+str(index),admin=True)
                with db.cursor() as c:
                    c.execute("update calendar set defaultvalue=1 where name='FJSP 24x7'")
                    c.execute("update calendarbucket set value=1 where calendar_id='FJSP 24x7' and value>0")
                    c.execute("""delete from operationmaterial m using operation child, operation parent
                      where m.operation_id=child.name and child.owner_id=parent.name
                        and parent.type='routing' and m.quantity>0
                        and exists(select 1 from operationmaterial routeflow
                          where routeflow.operation_id=parent.name and routeflow.item_id=m.item_id and routeflow.quantity>0)""")
                    for key,value in {'plan.solver':'fas','plan.scheduler':'ga','plan.loglevel':'1','ga.population':'20','ga.generations':'15','ga.time_limit_seconds':'30','ga.enable_vns':'false','ga.stage2_solutions':'0'}.items():
                        c.execute('insert into common_parameter(name,value,lastmodified) values(%s,%s,now()) on conflict(name) do update set value=excluded.value',[key,value])
                db.close()
            if args.extend_case_calendar and alias=='scenario5':
                db=connect(alias,prefix+str(index),admin=True)
                with db.cursor() as c:
                    c.execute("select max(due)+interval '30 days' from demand where status='open'")
                    end=c.fetchone()[0]
                    c.execute("select column_name from information_schema.columns where table_name='calendarbucket' and column_name not in ('id','startdate','enddate') order by ordinal_position")
                    columns=[r[0] for r in c.fetchall()]
                    c.execute("select calendar_id,max(enddate) from calendarbucket where calendar_id like 'ccpl-calendar-%' group by calendar_id")
                    calendars=c.fetchall()
                    for name,last in calendars:
                        c.execute(sql.SQL('select {} from calendarbucket where calendar_id=%s and value>0 order by enddate desc limit 1').format(sql.SQL(',').join(map(sql.Identifier,columns))),[name])
                        sample=c.fetchone();day=last
                        while day<end:
                            c.execute(sql.SQL('insert into calendarbucket ({},startdate,enddate) values ({},%s,%s)').format(sql.SQL(',').join(map(sql.Identifier,columns)),sql.SQL(',').join(sql.Placeholder() for _ in columns)),[*sample,day,day+timedelta(days=1)])
                            day+=timedelta(days=1)
                db.close()
            if args.direct_raw_receipts and alias=='scenario5':
                from scripts.simplify_battery_raw_receipts import simplify
                db=connect(alias,prefix+str(index),admin=True)
                db.autocommit=False
                try:report['raw_receipt_changes']=simplify(db);db.commit()
                except Exception:db.rollback();raise
                finally:db.close()
            stages=[('fas',['--solver=fas','--plantype=1','--constraint=capa,mfg_lt,po_lt,fence'])]
            if not args.fas_only:stages.append(('ga',['--solver=ga','--schedule-only']))
            for stage,options in stages:
                print('START',stage,flush=True)
                start=time.monotonic()
                with (out/(stage+'.log')).open('w') as log:
                    p=subprocess.Popen([sys.executable,'ccAPPSctl.py','runplan','--database='+alias,'--env=supply']+options,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                    try:rc=p.wait(timeout=360)
                    except subprocess.TimeoutExpired:
                        os.killpg(p.pid,signal.SIGKILL);p.wait();raise RuntimeError(stage+' timed out')
                if rc:raise RuntimeError(stage+' failed; see '+str(out/(stage+'.log')))
                db=connect(alias,prefix+str(index))
                data=metrics(db)
                data['task']=rows(db,'select id,status,message from execute_log order by id desc limit 1')[0]
                data['seconds']=round(time.monotonic()-start,3)
                db.close()
                report['stages'].append(dict(stage=stage,**data))
                assert data['task'][1]=='Done',data['task']
                (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
                print('DONE',stage,json.dumps({k:v for k,v in data.items() if k not in ('plans','fixed','order_results','capacity')},ensure_ascii=False,default=str),flush=True)
            if args.fas_only:
                fas=report['stages'][0]
                assert fas['capacity_passed'] and not fas['negative_stock_buffers']
                assert fas['fully_covered_orders']==fas['open_orders']
            else:
                fas,ga=report['stages']
                report['supply_quantities_unchanged']=fas['plans']==ga['plans']
                report['fixed_orders_unchanged']=fas['fixed']==ga['fixed']
                report['ga_decision']=json.loads((out/'ga-decision.json').read_text())
                assert report['supply_quantities_unchanged'] and report['fixed_orders_unchanged']
            report['status']='completed'
    except Exception as exc:
        report['status']='failed';report['error']=str(exc);print('FAILED',exc,flush=True)
    finally:
        report['original_unchanged']=before==fingerprint(original)
        original.close();connections.close_all()
        for name in reversed(created):
            with admin.cursor() as c:
                c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()',[name])
                c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
        admin.close()
        report['temporary_databases_removed']=created
        (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,default=str,indent=2))
    if report.get('status')!='completed':raise SystemExit(1)


if __name__=='__main__':main()
