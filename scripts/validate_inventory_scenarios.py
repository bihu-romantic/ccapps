#!/usr/bin/env python3
"""Validate real scenario data in disposable databases, without publishing plans."""

import hashlib
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
import django

django.setup()
import psycopg2
from psycopg2 import sql
from django.conf import settings
from django.db import connections

TABLES = (
    "buffer",
    "operationplan",
    "operationplanmaterial",
    "forecastplan",
    "safetystock_inventoryresult",
    "safetystock_inventorypolicy",
    "common_parameter",
)


def connect(alias, name=None, admin=False):
    cfg = settings.DATABASES[alias]
    connection = psycopg2.connect(
        host=cfg["HOST"],
        port=cfg.get("PORT") or 5432,
        user=cfg["USER"],
        password=cfg["PASSWORD"],
        dbname=name or cfg["NAME"],
        connect_timeout=10,
    )
    connection.autocommit = True
    if not admin:
        connection.set_session(readonly=True)
    return connection


def fingerprint(connection):
    result = {}
    with connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute("select to_regclass(%s)", (table,))
            if cursor.fetchone()[0] is None:
                continue
            cursor.execute(
                sql.SQL(
                    "select count(*),md5(coalesce(string_agg(md5(row_to_json(t)::text),'' order by md5(row_to_json(t)::text)),'')) from {} t"
                ).format(sql.Identifier(table))
            )
            result[table] = cursor.fetchone()
    return result


def inspect_database(connection):
    result = {}
    with connection.cursor() as cursor:
        cursor.execute(
            "select name,value from common_parameter where name in ('currentdate','plan.solver','forecast.calendar','forecast.runnetting') order by name"
        )
        result["parameters"] = dict(cursor.fetchall())
        cursor.execute(
            "select type,status,count(*),coalesce(sum(quantity),0) from operationplan group by type,status order by type,status"
        )
        result["orders"] = cursor.fetchall()
        cursor.execute(
            "select count(*),min(due),max(due) from demand where status='open'"
        )
        result["open_demand_dates"] = cursor.fetchone()
        cursor.execute(
            "select count(*),coalesce(sum(quantity),0) from demand where status='open'"
        )
        result["open_demand"] = cursor.fetchone()
        cursor.execute(
            "select count(*),coalesce(sum(p.forecastnet),0),coalesce(sum(p.forecastplanned),0) from forecastplan p join forecast f on f.item_id=p.item_id and f.location_id=p.location_id and f.customer_id=p.customer_id where f.planned and coalesce(f.method,'automatic')<>'aggregate' and p.enddate>(select coalesce(nullif(value,'today'),'now')::timestamp from common_parameter where name='currentdate')"
        )
        result["future_forecast"] = cursor.fetchone()
        cursor.execute(
            "select details->>'replenishment_strategy',count(*),bool_and(abs(ss-(details->>'minimum_stock')::double precision)<0.00001 and abs(ss+roq-(details->>'target_stock')::double precision)<0.00001) from safetystock_inventoryresult group by 1"
        )
        result["targets"] = cursor.fetchall()
        cursor.execute(
            "select name,count(*) from out_problem group by name order by name"
        )
        result["problems"] = cursor.fetchall()
        cursor.execute(
            "select owner,description,startdate,enddate from out_problem where name='material shortage' order by startdate,owner limit 12"
        )
        result["shortage_examples"] = cursor.fetchall()
        cursor.execute(
            "select count(*),coalesce(sum(greatest(0,quantity-coalesce(plannedquantity,0))),0),count(*) filter(where coalesce(delay,interval '0')>interval '0') from demand where status='open'"
        )
        result["customer_demand_coverage"] = cursor.fetchone()
        cursor.execute(
            "select b.item_id,b.location_id,r.mean,r.ss,r.roq,r.details->>'target_basis',r.details->>'demand_source' from safetystock_inventoryresult r join buffer b on b.id=r.buffer_id order by b.item_id,b.location_id"
        )
        result["stock_targets"] = cursor.fetchall()
        cursor.execute(
            "select id,status,message from execute_log where name='runplan' order by id desc limit 1"
        )
        result["last_plan_task"] = cursor.fetchone()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', choices=('scenario1', 'scenario2'), action='append')
    parser.add_argument('--staged', action='store_true', help='Run forecast, inventory targets and supply as separate user steps')
    parser.add_argument('--tests', action='store_true', help='Run inventory tests against disposable copies')
    options = parser.parse_args()
    selected = list(dict.fromkeys(options.scenario or ['scenario1', 'scenario2']))
    aliases = ['default'] + selected
    report_dir = ROOT / "artifacts" / f"inventory_validation_{os.getpid()}"
    report_dir.mkdir(parents=True, mode=0o700)
    prefix = f"ccapps_validation_{os.getpid()}_"
    report = {
        "status": "running",
        "mode": "disposable database copies",
        "scenarios": {},
    }
    report_file = report_dir / "report.json"
    originals = {
        alias: connect(alias) for alias in aliases
    }
    before = {alias: fingerprint(connection) for alias, connection in originals.items()}
    manager = connect("default", admin=True)
    created = []
    try:
        with tempfile.TemporaryDirectory(prefix="ccapps-validation-") as temporary:
            for alias in aliases:
                index = {'default': 0, 'scenario1': 1, 'scenario2': 2}[alias]
                target = prefix + str(index)
                cfg = settings.DATABASES[alias]
                pg_env = dict(
                    os.environ,
                    PGHOST=cfg["HOST"],
                    PGPORT=str(cfg.get("PORT") or 5432),
                    PGUSER=cfg["USER"],
                    PGPASSWORD=cfg["PASSWORD"],
                )
                dump = Path(temporary) / (alias + ".dump")
                subprocess.run(
                    [
                        "pg_dump",
                        "--format=custom",
                        "--no-owner",
                        "--no-acl",
                        "--file",
                        str(dump),
                        "--dbname",
                        cfg["NAME"],
                    ],
                    env=pg_env,
                    check=True,
                    timeout=90,
                    capture_output=True,
                )
                with manager.cursor() as cursor:
                    cursor.execute(
                        sql.SQL("create database {}").format(sql.Identifier(target))
                    )
                created.append(target)
                subprocess.run(
                    [
                        "pg_restore",
                        "--no-owner",
                        "--no-acl",
                        "--dbname",
                        target,
                        str(dump),
                    ],
                    env=pg_env,
                    check=True,
                    timeout=90,
                    capture_output=True,
                )
                print(f"COPY READY {alias}", flush=True)
            if options.tests:
                test_env = dict(os.environ, POSTGRES_DBNAME=prefix,
                                POSTGRES_HOST=settings.DATABASES['default']['HOST'],
                                LD_LIBRARY_PATH=str(ROOT/'bin')+':/home/c/.local/lib/ccapps:'+str(ROOT/'third_party/or-tools/lib'))
                code = "import django,unittest;django.setup();suite=unittest.defaultTestLoader.discover('ccAPPSdb/safetystock/tests');result=unittest.TextTestRunner(verbosity=2).run(suite);raise SystemExit(not result.wasSuccessful())"
                tested = subprocess.run([str(ROOT/'venv/bin/python'), '-c', code], cwd=ROOT,
                                        env=test_env, capture_output=True, text=True, timeout=180)
                (report_dir/'inventory-tests.log').write_text(tested.stdout+tested.stderr)
                report['unit_tests'] = {'exit_code': tested.returncode, 'log': str(report_dir/'inventory-tests.log')}
                print('INVENTORY TESTS', tested.returncode, flush=True)
            for alias in selected:
                target = prefix + ("1" if alias == "scenario1" else "2")
                clone = connect(alias, target)
                report["scenarios"][alias] = {"before": inspect_database(clone)}
                clone.close()
                env = dict(
                    os.environ,
                    POSTGRES_DBNAME=prefix,
                    POSTGRES_HOST=settings.DATABASES[alias]["HOST"],
                    DJANGO_SETTINGS_MODULE="ccAPPSdb.settings",
                    PYTHONUNBUFFERED="1",
                    CCAPPS_WEBSERVICE="false",
                )
                env["LD_LIBRARY_PATH"] = (
                    str(ROOT / "bin")
                    + ":/home/c/.local/lib/ccapps:"
                    + str(ROOT / "third_party/or-tools/lib")
                )
                for key in (
                    "CCAPPS_DATABASE",
                    "CCAPPS_TASKID",
                    "CCAPPS_LOGFILE",
                    "CP_LOCAL_SKIP_SUPPLY",
                    "LOCAL_SKIP_SUPPLY",
                    "loadplan",
                    "noexport",
                ):
                    env.pop(key, None)
                log = report_dir / (alias + ".log")
                command = [
                    str(ROOT / "venv/bin/python"),
                    str(ROOT / "ccAPPSctl.py"),
                    "runplan",
                    "--database=" + alias,
                    "--env=fcst,inventorypolicy,supply",
                    "--plantype=1",
                    "--constraint=capa,mfg_lt,po_lt,fence",
                ]
                print(f"PLAN START {alias}", flush=True)
                start = time.monotonic()
                stage_names = ['fcst', 'inventorypolicy', 'supply'] if options.staged else ['fcst,inventorypolicy,supply']
                report["scenarios"][alias]["stages"] = []
                with log.open("w") as stream:
                    for stage in stage_names:
                        stage_command=[('--env='+stage if arg.startswith('--env=') else arg) for arg in command]
                        stream.write("\nSTAGE "+stage+"\n");stream.flush()
                        stage_start=time.monotonic()
                        process = subprocess.Popen(stage_command,cwd=ROOT,env=env,stdout=stream,
                                                   stderr=subprocess.STDOUT,start_new_session=True)
                        try:
                            code=process.wait(timeout=240)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid,signal.SIGTERM);process.wait(timeout=10)
                            raise RuntimeError(f"{alias} {stage} timed out; see {log}")
                        stage_connection=connect(alias,target)
                        stage_data=inspect_database(stage_connection)
                        if options.staged:
                            with stage_connection.cursor() as cursor:
                                cursor.execute("select f.name,p.startdate,p.enddate,p.forecastbaseline,p.forecastoverride,p.forecasttotal,p.forecastnet from forecastplan p join forecast f on f.item_id=p.item_id and f.location_id=p.location_id and f.customer_id=p.customer_id where f.planned and f.method<>'aggregate' and p.enddate>(select coalesce(nullif(value,'today'),'now')::timestamp from common_parameter where name='currentdate') order by f.name,p.startdate")
                                (report_dir/(alias+'-'+stage+'-forecast.json')).write_text(json.dumps(cursor.fetchall(),ensure_ascii=False,default=str))
                        stage_connection.close()
                        report["scenarios"][alias]["stages"].append({
                            "step":stage,"exit_code":code,"seconds":round(time.monotonic()-stage_start,2),
                            "data":stage_data,
                        })
                        print(f"STAGE {alias} {stage}: {code}",flush=True)
                        if code or not stage_data["last_plan_task"] or stage_data["last_plan_task"][1]!="Done":
                            raise RuntimeError(f"{alias} {stage} failed; see {log}")
                clone = connect(alias, target)
                after = inspect_database(clone)
                clone.close()
                report["scenarios"][alias].update(
                    after=after,
                    exit_code=code,
                    seconds=round(time.monotonic() - start, 2),
                    log=str(log),
                )
                if (
                    code
                    or not after["last_plan_task"]
                    or after["last_plan_task"][1] != "Done"
                ):
                    raise RuntimeError(f"{alias} plan failed; see {log}")
                log_text = log.read_text()
                expected_completion = (
                    "Distribution plan completed"
                    if alias == "scenario2"
                    else "MRP-only planning mode"
                )
                report["scenarios"][alias][
                    "expected_solver_completion"
                ] = expected_completion
                if (
                    expected_completion not in log_text
                    or "Unsupported plan.solver" in log_text
                ):
                    raise RuntimeError(
                        f"{alias} did not complete the configured solver branch; see {log}"
                    )
                if not after["targets"] or any(
                    row[2] is not True for row in after["targets"]
                ):
                    raise RuntimeError(f"{alias} invalid stock target mapping")
                page_code = """import django,json;django.setup()
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from ccAPPSdb.safetystock.views import inventory_view
alias=__import__('sys').argv[1]
request=RequestFactory().get('/'+alias+'/inventory/policies/')
request.user=get_user_model().objects.using('default').filter(is_superuser=True).first()
request.database=alias;request.prefix='/'+alias;request.LANGUAGE_CODE='zh-hans';request.session={}
response=inventory_view(request)
assert response.status_code==200
assert '安全库存'.encode() in response.content
assert '小 s'.encode() not in response.content
result={'http_status':response.status_code,'projected_stock_labels':True}
if alias=='scenario2':
 from concurrent.futures import ThreadPoolExecutor
 from threading import Barrier
 from unittest.mock import patch
 from django.db import connections
 from ccAPPSdb.safetystock.views import queue_replenishment_plan
 from ccAPPSdb.execute.models import Task
 barrier=Barrier(2)
 def submit():
  try:
   barrier.wait(timeout=10)
   return queue_replenishment_plan(alias,user=None)
  finally: connections.close_all()
 with patch('ccAPPSdb.execute.management.commands.runworker.launchWorker') as launch:
  with ThreadPoolExecutor(max_workers=2) as pool:
   futures=[pool.submit(submit) for _ in range(2)]
   identifiers=[future.result(timeout=20) for future in futures]
  accepted=[identifier for identifier in identifiers if identifier is not None]
  try:
   assert len(accepted)==1,identifiers
   assert launch.call_count==1
   result['concurrent_queue_accepted']=len(accepted)
  finally: Task.objects.using(alias).filter(pk__in=accepted).delete()
print(json.dumps(result))
"""
                rendered = subprocess.run(
                    [str(ROOT / "venv/bin/python"), "-c", page_code, alias],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if rendered.returncode:
                    (report_dir / (alias + "-page.log")).write_text(rendered.stderr)
                    raise RuntimeError(f"{alias} inventory page failed to render")
                report["scenarios"][alias]["inventory_page"] = json.loads(
                    rendered.stdout
                )
                print(
                    f'PLAN PASS {alias}: {report["scenarios"][alias]["seconds"]} seconds',
                    flush=True,
                )
            report["status"] = "passed" if report.get('unit_tests', {}).get('exit_code', 0) == 0 else "failed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        print("VALIDATION FAILED:", str(error), flush=True)
    finally:
        for alias, connection in originals.items():
            same = fingerprint(connection) == before[alias]
            report.setdefault("originals_unchanged", {})[alias] = same
            if not same:
                report["status"] = "failed"
            connection.close()
        connections.close_all()
        for name in reversed(created):
            with manager.cursor() as cursor:
                cursor.execute(
                    "select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()",
                    (name,),
                )
                cursor.execute(sql.SQL("drop database {}").format(sql.Identifier(name)))
        manager.close()
        report["temporary_databases_removed"] = True
        report_file.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, default=str)
        )
        print("REPORT", report_file, flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
