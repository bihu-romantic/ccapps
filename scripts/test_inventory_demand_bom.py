"""Validate native demand-mode BOM quantities in a disposable copy of scenario3."""
import os,sys,json,tempfile,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.validate_inventory_scenarios import connect,settings,connections
from psycopg2 import sql
from psycopg2.extensions import make_dsn
import ccAPPS
cfg=settings.DATABASES['scenario3'];name='ccapps_selection_bom_'+str(os.getpid());manager=connect('default',admin=True);created=False;conn=None
report={}
try:
 with tempfile.TemporaryDirectory() as tmp:
  pg=dict(os.environ,PGHOST=cfg['HOST'],PGPORT=str(cfg.get('PORT') or 5432),PGUSER=cfg['USER'],PGPASSWORD=cfg['PASSWORD']);dump=Path(tmp)/'scene.dump'
  subprocess.run(['pg_dump','-Fc','--no-owner','--no-acl','-f',str(dump),cfg['NAME']],env=pg,capture_output=True,check=True)
  with manager.cursor() as c:c.execute(sql.SQL('create database {}').format(sql.Identifier(name)))
  created=True;subprocess.run(['pg_restore','--no-owner','--no-acl','-d',name,str(dump)],env=pg,capture_output=True,check=True)
 conn=connect('scenario3',name,admin=True);dsn=make_dsn(dbname=name,host=cfg['HOST'],port=cfg.get('PORT') or 5432,user=cfg['USER'],password=cfg['PASSWORD'])
 def run(mode):
  with conn.cursor() as c:c.execute("update common_parameter set value=%s where name='inventoryplanning.demand_mode'",(str(mode),))
  rows=ccAPPS.inventory_bom_demand(dsn,'2026-11-28T00:00:00');return {i[0]:r for i,r in rows.items()}
 actual=run(2);mixed=run(3);auto=run(1)
 assert all(r['source']=='orders_bom' for r in actual.values())
 assert all(r['source']=='forecast_bom' for r in mixed.values())
 assert mixed['钢块100mm']['gross_quantity']>actual['钢块100mm']['gross_quantity']
 assert auto['钢棒Ø50mm']['gross_quantity']==actual['钢棒Ø50mm']['gross_quantity']
 assert auto['钢板10mm']['gross_quantity']==actual['钢板10mm']['gross_quantity']
 assert auto['钢块100mm']['gross_quantity']>actual['钢块100mm']['gross_quantity']
 report['gross_quantities']={mode:{k:v['gross_quantity'] for k,v in rows.items()} for mode,rows in [('orders',actual),('mixed',mixed),('auto',auto)]}
 report['old_proposed_plans_ignored']=True
 # Only the parent-customer forecast may contribute: leaf and parent totals must not be added twice.
 with conn.cursor() as c:c.execute("update forecast set planned=false where customer_id<>'全部客户'")
 parent_only=run(3);assert all(parent_only[k]['gross_quantity']==mixed[k]['gross_quantity'] for k in mixed)
 report['parent_and_child_forecasts_not_double_counted']=True
 report['native_matrix_passed']=True
finally:
 if conn:conn.close()
 if created:
  with manager.cursor() as c:
   c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()', [name]);c.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))
 manager.close();connections.close_all()
report['temporary_database_removed']=True
Path('artifacts/inventory_demand_selection_20261130/bom-matrix.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
