#!/usr/bin/env python3
"""Scenario2 special-strategy A/B checks in disposable database copies."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

from validate_inventory_scenarios import ROOT, TABLES, connect, fingerprint
from django.conf import settings
from django.db import connections
from psycopg2 import sql

from ccAPPSdb.input.models import Item

_CHINESE = Item.objects.using('scenario2').filter(pk='德约款网球拍').exists()
ITEM = "德约款网球拍" if _CHINESE else "Novak racket"
HUB = "区域配送中心" if _CHINESE else "RDC"
A = "布鲁塞尔网球门店" if _CHINESE else "Tennis shop Brussels"
B = "巴黎网球门店" if _CHINESE else "Tennis shop Paris"
CUSTOMER = "普通客户" if _CHINESE else "Generic customer"


def execute(connection, statement, parameters=()):
    with connection.cursor() as cursor:
        (
            cursor.execute(statement, parameters)
            if parameters
            else cursor.execute(statement)
        )
        return cursor.fetchall() if cursor.description else None


def configure(connection, case):
    if case.startswith("natural"):
        if case == "natural_priority":
            execute(
                connection,
                "update common_parameter set value='false' where name='distribution.fair_share'",
            )
        return
    execute(
        connection,
        "insert into common_parameter(name,value,description,lastmodified) values('plan.fixBrokenSupplyPath','false','isolation test only',current_timestamp) on conflict(name) do update set value='false'",
    )
    # Controlled stock bounds must not inherit unrelated demo segment caps.
    exclusion = "item.name <> '" + ITEM.replace("'", "''") + "'"
    execute(
        connection,
        'update safetystock_segment set "query"=case when length(trim("query"))=0 then %s else "query" || %s end',
        (exclusion, " AND " + exclusion),
    )
    unit_cost = float(
        execute(connection, "select cost from item where name=%s", (ITEM,))[0][0]
    )
    for name, value in (
        (
            "distribution.rebalancing_part_cost_threshold",
            (
                1e12
                if case == "rebalance_unit_block"
                else unit_cost if case == "rebalance_boundary" else 0
            ),
        ),
        (
            "distribution.rebalancing_total_cost_threshold",
            (
                1e12
                if case in ("rebalance_total_block", "network_cost_block")
                else unit_cost * 90 if case == "rebalance_boundary" else 0
            ),
        ),
        (
            "distribution.rebalancing_burnout_threshold",
            1e9 if case == "rebalance_coverage_ignored" else 60,
        ),
    ):
        execute(
            connection,
            "insert into common_parameter(name,value,lastmodified) values(%s,%s,current_timestamp) on conflict(name) do update set value=excluded.value",
            (name, str(value)),
        )
    fair = case not in ("priority", "reverse_priority")
    rebalance = case.startswith("rebalance_") and case != "rebalance_off"
    network = case in ("network_on", "network_cost_block")
    push = case.startswith("push_") and case != "push_off"
    execute(
        connection,
        "update common_parameter set value=%s where name='distribution.fair_share'",
        ("true" if fair else "false",),
    )
    execute(
        connection,
        "update common_parameter set value=%s where name='distribution.rebalance'",
        ("true" if rebalance else "false",),
    )
    execute(connection, "update forecast set planned=false where item_id=%s", (ITEM,))
    execute(
        connection, "delete from demand where item_id=%s and status='open'", (ITEM,)
    )
    execute(
        connection,
        "update itemsupplier set priority=0,sizeminimum=0,sizemultiple=0,sizemaximum=null where item_id=%s",
        (ITEM,),
    )
    execute(
        connection,
        "update buffer set onhand=0,minimum=0,maximum=0 where item_id=%s",
        (ITEM,),
    )
    execute(
        connection,
        "update itemdistribution set priority=case when location_id=%s then 1 else 2 end,sizeminimum=0,sizemultiple=0,sizemaximum=null where item_id=%s",
        (A, ITEM),
    )
    execute(
        connection,
        "update distribution_buffer_push_policy set push_mode=false where buffer_id in (select id from buffer where item_id=%s)",
        (ITEM,),
    )
    execute(
        connection,
        "update distribution_item_network_policy set global_purchase=%s where item_id=%s",
        (network, ITEM),
    )
    base = {
        "ss_min_qty": 0,
        "ss_max_qty": 0,
        "roq_min_qty": 0,
        "roq_max_qty": 0,
        "fixed_order_cost": 0,
        "order_minimum": 0,
        "order_multiple": 0,
        "storage_capacity": 0,
    }
    for buffer_id, location in execute(
        connection, "select id,location_id from buffer where item_id=%s", (ITEM,)
    ):
        params = dict(base)
        if case.startswith(("rebalance_", "network_")) and location == A:
            params.update(roq_min_qty=10, roq_max_qty=10)
        if case.startswith("rebalance_") and location == B:
            params.update(ss_min_qty=10, ss_max_qty=10)
        if (
            case
            in (
                "rebalance_timeline_early",
                "rebalance_timeline_late",
                "rebalance_forecast",
            )
            and location == A
        ):
            params.update(ss_min_qty=10, ss_max_qty=10, roq_min_qty=0, roq_max_qty=0)

        execute(
            connection,
            "insert into safetystock_inventorypolicy(buffer_id,overrides,lastmodified) values(%s,%s::jsonb,current_timestamp) on conflict(buffer_id) do update set overrides=excluded.overrides",
            (buffer_id, json.dumps(params)),
        )

    def stock(location, quantity):
        execute(
            connection,
            "update buffer set onhand=%s where item_id=%s and location_id=%s",
            (quantity, ITEM, location),
        )

    def demand(location, quantity, name):
        execute(
            connection,
            "insert into demand(name,item_id,location_id,customer_id,quantity,due,status,priority,lastmodified) values(%s,%s,%s,%s,%s,'2021-02-15','open',1,current_timestamp)",
            (name, ITEM, location, CUSTOMER, quantity),
        )

    if case in ("fair", "priority", "reverse_priority"):
        stock(HUB, 20)
        demand(A, 10, "VALIDATE_A")
        demand(B, 30, "VALIDATE_B")
        if case == "reverse_priority":
            execute(
                connection,
                "update itemdistribution set priority=case when location_id=%s then 2 else 1 end where item_id=%s",
                (A, ITEM),
            )
    elif case.startswith("push_"):
        stock(HUB, 90)
        execute(
            connection,
            "update distribution_buffer_push_policy set push_mode=%s where buffer_id=(select id from buffer where item_id=%s and location_id=%s)",
            (push, ITEM, HUB),
        )
        if case in ("push_zero", "push_all_zero"):
            execute(
                connection,
                "update distribution_route_push_policy set push_priority=0 where route_id in (select id from itemdistribution where item_id=%s and (%s or location_id=%s))",
                (ITEM, case == "push_all_zero", B),
            )
    elif case.startswith(("rebalance_", "network_")):
        stock(A, 100)
        if case in ("rebalance_timeline_early", "rebalance_timeline_late"):
            demand(A, 80, "VALIDATE_FUTURE")
            supplier = execute(
                connection,
                "select supplier_id from itemsupplier where item_id=%s limit 1",
                (ITEM,),
            )[0][0]
            arrival = "2021-02-05" if case.endswith("early") else "2021-02-20"
            execute(
                connection,
                "insert into operationplan(reference,type,status,item_id,location_id,quantity,startdate,enddate,supplier_id,lastmodified) values('VALIDATE_FIRM','PO','confirmed',%s,%s,50,'2021-02-01',%s,%s,current_timestamp)",
                (ITEM, A, arrival, supplier),
            )
        if case == "rebalance_forecast":
            execute(
                connection,
                "update forecast set planned=true,method='manual' where item_id=%s and location_id=%s",
                (ITEM, A),
            )
            execute(
                connection,
                "update forecastplan set forecastbaseline=0,forecastoverride=0,forecasttotal=0,forecastnet=0 where item_id=%s and location_id=%s and enddate>'2021-02-01'",
                (ITEM, A),
            )
            execute(
                connection,
                "update forecastplan set forecastbaseline=80,forecastoverride=80,forecasttotal=80,forecastnet=80 where item_id=%s and location_id=%s and startdate='2021-02-01' and enddate='2021-03-01'",
                (ITEM, A),
            )
        if case.startswith("network_"):
            execute(
                connection,
                "update itemsupplier set priority=1 where item_id=%s",
                (ITEM,),
            )
            demand(B, 10, "VALIDATE_NETWORK")
    else:
        raise ValueError(case)


def inspect(connection):
    orders = execute(
        connection,
        "select origin_id,destination_id,startdate,enddate,quantity,coalesce(remark,'') from operationplan where item_id=%s and type='DO' and status='proposed' order by startdate,origin_id,destination_id",
        (ITEM,),
    )
    return {
        "transfers": orders,
        "hub_to_a": sum(float(x[4]) for x in orders if x[0] == HUB and x[1] == A),
        "hub_to_b": sum(float(x[4]) for x in orders if x[0] == HUB and x[1] == B),
        "a_to_hub": sum(float(x[4]) for x in orders if x[0] == A and x[1] == HUB),
        "purchases": execute(
            connection,
            "select count(*),coalesce(sum(quantity),0) from operationplan where item_id=%s and type='PO' and status='proposed'",
            (ITEM,),
        )[0],
        "test_demands": execute(
            connection,
            "select name,quantity,plannedquantity from demand where name like 'VALIDATE_%' order by name",
        ),
        "strategy_markers": execute(
            connection,
            "select coalesce(remark,''),count(*),sum(quantity) from operationplan where type='DO' and status='proposed' group by remark order by remark",
        ),
        "all_route_totals": execute(
            connection,
            "select item_id,origin_id,destination_id,sum(quantity) from operationplan where type='DO' and status='proposed' group by item_id,origin_id,destination_id order by item_id,origin_id,destination_id",
        ),
        "all_transfer_schedule": execute(
            connection,
            "select item_id,origin_id,destination_id,startdate,enddate,quantity from operationplan where type='DO' and status='proposed' order by item_id,origin_id,destination_id,startdate,enddate,quantity",
        ),
        "forecast_for_selected_item": execute(
            connection,
            "select count(*) from forecast where item_id=%s and planned",
            (ITEM,),
        )[0][0],
    }


def verify(case, result):
    expected = {
        "fair": (5, 15, 0),
        "priority": (10, 10, 0),
        "reverse_priority": (0, 20, 0),
        "push_configured": (30, 60, 0),
        "push_off": (0, 0, 0),
        "push_zero": (90, 0, 0),
        "push_all_zero": (0, 0, 0),
        "rebalance_on": (0, 10, 90),
        "rebalance_off": (0, 0, 0),
        "network_on": (0, 10, 90),
        "network_off": (0, 10, 0),
        "rebalance_unit_block": (0, 0, 0),
        "rebalance_total_block": (0, 0, 0),
        "rebalance_boundary": (0, 10, 90),
        "rebalance_coverage_ignored": (0, 10, 90),
        "rebalance_timeline_early": (0, 10, 60),
        "rebalance_timeline_late": (0, 10, 10),
        "rebalance_forecast": (0, 10, 10),
        "network_cost_block": (0, 10, 0),
    }
    if case in expected:
        actual = (result["hub_to_a"], result["hub_to_b"], result["a_to_hub"])
        assert all(
            abs(a - b) < 1e-5 for a, b in zip(actual, expected[case])
        ), f"{case}: {actual} != {expected[case]}"
        assert result["forecast_for_selected_item"] == (
            1 if case == "rebalance_forecast" else 0
        ), "controlled forecast activation differs from the test fixture"
    if case == "network_on":
        assert float(result["purchases"][1]) == 0
    if case in ("network_off", "network_cost_block"):
        assert float(result["purchases"][1]) == 10


def main():
    directory = ROOT / "artifacts" / f"distribution_strategies_{os.getpid()}"
    directory.mkdir(parents=True, mode=0o700)
    prefix = f"ccapps_strategy_{os.getpid()}_"
    original = connect("scenario2")
    tables_extra = (
        "distribution_buffer_push_policy",
        "distribution_route_push_policy",
        "distribution_item_network_policy",
        "itemdistribution",
    )

    def digest_original():
        result = fingerprint(original)
        for table in tables_extra:
            result[table] = execute(
                original,
                sql.SQL(
                    "select count(*),md5(coalesce(string_agg(md5(row_to_json(t)::text),'' order by md5(row_to_json(t)::text)),'')) from {} t"
                ).format(sql.Identifier(table)),
            )[0]
        return result

    before = digest_original()
    report = {
        "status": "running",
        "item": ITEM,
        "controlled_locations": [HUB, A, B],
        "cases": {},
        "checks": {},
    }
    report["original_parameters"] = execute(
        original,
        "select name,value from common_parameter where name like 'distribution.%' order by name",
    )
    report["original_push_buffers"] = execute(
        original,
        "select b.item_id,b.location_id from distribution_buffer_push_policy p join buffer b on b.id=p.buffer_id where p.push_mode",
    )
    report["original_push_weights"] = execute(
        original,
        "select d.item_id,d.location_id,p.push_priority from distribution_route_push_policy p join itemdistribution d on d.id=p.route_id where p.push_priority<>1 order by d.item_id,d.location_id",
    )
    report["policy_contract"] = {
        "surplus_basis": "dated orders, net forecast, firm supply, downstream requirements and safety stock",
        "active_cost_parameters": [
            "distribution.rebalancing_part_cost_threshold",
            "distribution.rebalancing_total_cost_threshold",
        ],
        "deprecated_ignored_parameter": "distribution.rebalancing_burnout_threshold",
    }
    report["original_network_flags"] = execute(
        original,
        "select global_purchase,count(*) from distribution_item_network_policy group by global_purchase",
    )
    manager = connect("default", admin=True)
    created = []
    cases = [
        "natural",
        "natural_priority",
        "fair",
        "priority",
        "reverse_priority",
        "push_configured",
        "push_off",
        "push_zero",
        "push_all_zero",
        "rebalance_on",
        "rebalance_off",
        "network_on",
        "network_off",
        "rebalance_unit_block",
        "rebalance_total_block",
        "rebalance_boundary",
        "rebalance_coverage_ignored",
        "rebalance_timeline_early",
        "rebalance_timeline_late",
        "rebalance_forecast",
        "network_cost_block",
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="ccapps-strategies-") as temporary:
            dumps = {}
            for alias in ("default", "scenario2"):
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
                        "-Fc",
                        "--no-owner",
                        "--no-acl",
                        "-f",
                        str(dump),
                        "-d",
                        cfg["NAME"],
                    ],
                    env=pg_env,
                    capture_output=True,
                    check=True,
                    timeout=90,
                )
                dumps[alias] = (dump, pg_env)

            def restore(alias, target):
                execute(
                    manager,
                    sql.SQL("create database {}").format(sql.Identifier(target)),
                )
                created.append(target)
                dump, pg_env = dumps[alias]
                restored = subprocess.run(
                    ["pg_restore", "--no-owner", "--no-acl", "-d", target, str(dump)],
                    env=pg_env,
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                if restored.returncode:
                    (directory / (target + "-restore.log")).write_text(restored.stderr)
                    raise RuntimeError(
                        "Database restore failed: " + restored.stderr[-1500:]
                    )

            def drop(target):
                execute(
                    manager,
                    "select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()",
                    (target,),
                )
                execute(
                    manager, sql.SQL("drop database {}").format(sql.Identifier(target))
                )
                created.remove(target)

            restore("default", prefix + "0")
            for case in cases:
                restore("scenario2", prefix + "2")
                connection = connect("scenario2", prefix + "2", admin=True)
                configure(connection, case)
                connection.close()
                env = dict(
                    os.environ,
                    POSTGRES_DBNAME=prefix,
                    POSTGRES_HOST=settings.DATABASES["scenario2"]["HOST"],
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
                    "LOCAL_SKIP_SUPPLY",
                    "CP_LOCAL_SKIP_SUPPLY",
                    "loadplan",
                    "noexport",
                ):
                    env.pop(key, None)
                logfile = directory / (case + ".log")
                command = [
                    str(ROOT / "venv/bin/python"),
                    str(ROOT / "ccAPPSctl.py"),
                    "runplan",
                    "--database=scenario2",
                    "--env=inventorypolicy,supply",
                    "--plantype=1",
                    "--constraint=capa,mfg_lt,po_lt,fence",
                ]
                with logfile.open("w") as log:
                    process = subprocess.Popen(
                        command,
                        cwd=ROOT,
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
                    try:
                        code = process.wait(timeout=90)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGTERM)
                        process.wait(timeout=10)
                        raise RuntimeError(case + " timed out")
                assert (
                    code == 0 and "Distribution plan completed" in logfile.read_text()
                ), (case + " planner failed: " + str(logfile))
                connection = connect("scenario2", prefix + "2")
                result = inspect(connection)
                connection.close()
                report["cases"][case] = result
                try:
                    verify(case, result)
                    report["checks"][case] = "passed"
                    print(
                        "PASS",
                        case,
                        result["hub_to_a"],
                        result["hub_to_b"],
                        result["a_to_hub"],
                        "PO",
                        result["purchases"],
                        flush=True,
                    )
                except AssertionError as error:
                    report["checks"][case] = str(error)
                    print("FAIL", case, str(error), flush=True)
                drop(prefix + "2")
            report["natural_fair_share_changes_result"] = (
                report["cases"]["natural"]["all_transfer_schedule"]
                != report["cases"]["natural_priority"]["all_transfer_schedule"]
            )
            report["status"] = (
                "passed"
                if all(x == "passed" for x in report["checks"].values())
                else "failed"
            )
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        print("ERROR", str(error), flush=True)
    finally:
        report["original_unchanged"] = digest_original() == before
        if not report["original_unchanged"]:
            report["status"] = "failed"
        original.close()
        connections.close_all()
        for target in reversed(created[:]):
            execute(
                manager,
                "select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()",
                (target,),
            )
            execute(manager, sql.SQL("drop database {}").format(sql.Identifier(target)))
        manager.close()
        report["temporary_databases_removed"] = True
        output = directory / "report.json"
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        print("REPORT", output, flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
