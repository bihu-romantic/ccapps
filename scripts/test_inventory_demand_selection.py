#!/usr/bin/env python3
"""Exercise native order coverage against an isolated PostgreSQL fixture database."""
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST', '127.0.0.1')
import django
django.setup()
from django.conf import settings
from django.db import connections
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import make_dsn
import ccAPPS


def main():
    config = settings.DATABASES['default']
    options = {target: config[source] for source, target in {
        'NAME': 'dbname', 'USER': 'user', 'PASSWORD': 'password', 'HOST': 'host', 'PORT': 'port'
    }.items() if config.get(source)}
    name = 'ccapps_demand_selection_%s' % os.getpid()
    manager = psycopg2.connect(**options)
    manager.autocommit = True
    connection = None
    checks = []
    now = datetime(2026, 11, 30)
    try:
        with manager.cursor() as c:
            c.execute(sql.SQL('create database {}').format(sql.Identifier(name)))
        options['dbname'] = name
        connection = psycopg2.connect(**options)
        connection.autocommit = True
        with connection.cursor() as c:
            c.execute('create table common_parameter (name text primary key,value text)')
            c.execute('create table demand (item_id text,location_id text,status text,due timestamp,quantity numeric)')
            c.execute('create table forecast (item_id text,location_id text,planned bool)')
            c.execute("insert into forecast values ('A','工厂',true),('B','工厂',true),('无历史','工厂',true)")
        def parameter(key, value):
            with connection.cursor() as c:
                c.execute('insert into common_parameter values (%s,%s) on conflict(name) do update set value=excluded.value',
                          (key, str(value)))
        def reset():
            with connection.cursor() as c:
                c.execute('truncate demand')
                c.execute("insert into demand values ('A','工厂','closed',%s,3650),('B','工厂','closed',%s,3650)",
                          (now-timedelta(days=100), now-timedelta(days=100)))
            for k, v in {'demand_mode':1,'history_days':365,'order_coverage_days':90,
                         'order_volume_ratio':80,'order_check_days':30}.items():
                parameter('inventoryplanning.'+k,v)
        def orders(item, values):
            with connection.cursor() as c:
                for offset, qty in values:
                    c.execute("insert into demand values (%s,'工厂','open',%s,%s)",
                              (item, now+timedelta(days=offset), qty))
        def run():
            return {r['item']: r for r in ccAPPS.inventory_demand_selection(make_dsn(**options), now.isoformat())}
        def check(label, condition):
            assert condition, label
            checks.append(label)
        reset();orders('A', [(15,240),(45,240),(75,240)])
        r=run();check('各区间恰好达到百分之八十时仅用订单', not r['A']['use_forecast'] and r['A']['coverage_days']==90)
        check('物料分别判断，不混用其他物料订单', r['B']['use_forecast'])
        check('缺少历史基准时保留订单并补净预测', r['无历史']['use_forecast'])
        check('缺少已生成预测时明确提示而不伪造需求',
              not r['无历史']['forecast_available'] and '需先生成预测' in r['无历史']['reason'])
        reset();orders('A', [(75,900)])
        r=run();check('远期单张大单无法掩盖近期断档',r['A']['use_forecast'] and r['A']['coverage_days']==0)
        reset();orders('A', [(15,300),(75,600)])
        r=run();check('中间区间断档不能只看总量',r['A']['use_forecast'] and r['A']['coverage_days']==30)
        reset();orders('A', [(15,239),(45,240),(75,240)])
        check('任一区间数量不足即补净预测',run()['A']['use_forecast'])
        parameter('inventoryplanning.demand_mode',2)
        check('手工仅订单模式覆盖自动判断', all(not c['use_forecast'] for c in run().values()))
        parameter('inventoryplanning.demand_mode',3)
        check('手工订单加净预测模式生效', all(c['use_forecast'] for c in run().values()))
        parameter('inventoryplanning.demand_mode',0)
        check('兼容模式不改变既有计划输入',run()=={})
        reset();parameter('inventoryplanning.order_coverage_days',61)
        orders('A',[(15,240),(45,240),(60,8)])
        check('末尾不足整区间按实际天数比较',not run()['A']['use_forecast'])
        reset();parameter('inventoryplanning.order_check_days',180);orders('A',[(45,720)])
        check('检查区间大于覆盖时长时按覆盖天数比较',not run()['A']['use_forecast'])
        for key, value in [('order_coverage_days',0),('order_volume_ratio','nan'),('demand_mode','1.5'),('history_days','365.5')]:
            reset();parameter('inventoryplanning.'+key,value)
            try:run()
            except ccAPPS.DataException:checks.append('拒绝非法参数 '+key)
            else:raise AssertionError(key)
        from django.core.exceptions import ValidationError
        from ccAPPSdb.common.models import Parameter
        for key, value in [('demand_mode',4),('order_coverage_days','1.5'),
                           ('order_check_days',0),('order_volume_ratio','nan')]:
            try:Parameter(name='inventoryplanning.'+key,value=str(value)).clean()
            except ValidationError:checks.append('参数编辑拒绝非法值 '+key)
            else:raise AssertionError(key)
    finally:
        if connection:connection.close()
        with manager.cursor() as c:
            c.execute('select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()', (name,))
            c.execute(sql.SQL('drop database if exists {}').format(sql.Identifier(name)))
        manager.close();connections.close_all()
    print(json.dumps({'passed':len(checks),'checks':checks,'temporary_database_removed':True},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
