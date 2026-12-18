#!/usr/bin/env python3
"""Exercise RescheduleAPI validation on scenario9 (no long CP run)."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta

ROOT = "/home/c/ccapps"
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_USER", "ccapps")
os.environ.setdefault("POSTGRES_PASSWORD", "ccapps")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.utils import timezone

from ccAPPSdb.execute.models import Task
from ccAPPSdb.execute.views import RescheduleAPI
from ccAPPSdb.input.models.customer import Customer
from ccAPPSdb.input.models.demand import Demand
from ccAPPSdb.input.models.item import Item
from ccAPPSdb.input.models.location import Location
from ccAPPSdb.input.models.operationplan import OperationPlan
from ccAPPSdb.input.models.resource import Resource

DB = "scenario9"
INSERT_NAME = f"API_VAL_INSERT_{datetime.now():%Y%m%d_%H%M%S}"


def cancel_active():
    qs = (
        Task.objects.using(DB)
        .filter(name="runplan", finished__isnull=True)
        .exclude(status__in=("Done", "Failed", "Canceled"))
    )
    n = qs.update(status="Canceled", finished=timezone.now(), message="api validation cancel")
    return n


def call(body: dict):
    user = get_user_model().objects.using("default").filter(is_superuser=True).first()
    if user is None:
        raise RuntimeError("no superuser")
    # Ensure perm check passes (superuser usually ok; mirror API path)
    rf = RequestFactory()
    req = rf.post(
        f"/{DB}/execute/api/reschedule/",
        data=json.dumps(body),
        content_type="application/json",
    )
    req.user = user
    req.database = DB
    req.prefix = f"/{DB}"
    resp = RescheduleAPI(req)
    payload = json.loads(resp.content.decode("utf-8"))
    if resp.status_code == 202 and payload.get("taskid"):
        Task.objects.using(DB).filter(id=payload["taskid"]).update(
            status="Canceled",
            finished=timezone.now(),
            message="api validation cancel after accept",
        )
    return resp.status_code, payload


def ensure_insert_demand():
    sample = Demand.objects.using(DB).filter(status__in=("open", "quote")).first()
    if sample is None:
        raise RuntimeError("no sample demand")
    Demand.objects.using(DB).filter(name=INSERT_NAME).delete()
    Demand.objects.using(DB).create(
        name=INSERT_NAME,
        customer=sample.customer,
        item=sample.item,
        location=sample.location,
        due=sample.due or (timezone.now() + timedelta(days=3)),
        quantity=sample.quantity or 1,
        status="open",
        priority=sample.priority or 10,
        quote_enabled=True,
    )
    assert (
        not OperationPlan.objects.using(DB).filter(demand_id=INSERT_NAME).exists()
    )
    return INSERT_NAME


def cleanup_insert():
    OperationPlan.objects.using(DB).filter(demand_id=INSERT_NAME).delete()
    Demand.objects.using(DB).filter(name=INSERT_NAME).delete()


def main():
    cancel_active()
    scheduled = (
        OperationPlan.objects.using(DB)
        .exclude(demand_id=None)
        .values_list("demand_id", flat=True)
        .first()
    )
    item = Item.objects.using(DB).values_list("name", flat=True).first()
    resource = (
        Resource.objects.using(DB)
        .exclude(name__startswith="All ")
        .values_list("name", flat=True)
        .first()
    )

    insert_name = ensure_insert_demand()
    cases = []

    def run(title, body, expect_status, expect_substr=None):
        code, payload = call(body)
        msg = payload.get("message") or payload.get("status")
        ok = code == expect_status and (
            expect_substr is None or expect_substr in json.dumps(payload, ensure_ascii=False)
        )
        cases.append(
            {
                "title": title,
                "ok": ok,
                "status": code,
                "expect": expect_status,
                "message": msg,
                "payload": payload,
            }
        )
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {title} -> {code} {msg}", flush=True)

    try:
        run(
            "reject: new_orders missing demand",
            {
                "category": "order",
                "level": "1",
                "new_orders": ["__NO_SUCH_DEMAND__"],
            },
            400,
            "new_orders not found",
        )
        run(
            "reject: deleted_orders missing demand",
            {
                "category": "order",
                "level": "1",
                "deleted_orders": ["__NO_SUCH_DEMAND__"],
            },
            400,
            "deleted_orders not found",
        )
        run(
            "reject: insert already in historical plan",
            {
                "category": "order",
                "level": "1",
                "new_orders": [scheduled],
            },
            400,
            "already present in historical plan",
        )
        run(
            "reject: material missing",
            {
                "category": "material",
                "level": "1",
                "materials": ["__NO_SUCH_ITEM__"],
            },
            400,
            "materials not found",
        )
        run(
            "reject: resource missing",
            {
                "category": "resource",
                "level": "1",
                "resources": ["__NO_SUCH_RESOURCE__"],
            },
            400,
            "resources not found",
        )
        run(
            "accept: pure insert ready (demand exists, no op)",
            {
                "category": "order",
                "level": "1",
                "new_orders": [insert_name],
            },
            202,
            "accepted",
        )
        run(
            "accept: change both lists (scheduled demand)",
            {
                "category": "order",
                "level": "1",
                "new_orders": [scheduled],
                "deleted_orders": [scheduled],
            },
            202,
            "accepted",
        )
        run(
            "accept: delete only (demand still present)",
            {
                "category": "order",
                "level": "1",
                "deleted_orders": [scheduled],
            },
            202,
            "accepted",
        )
        run(
            "accept: material exists",
            {"category": "material", "level": "1", "materials": [item]},
            202,
            "accepted",
        )
        run(
            "accept: resource exists",
            {"category": "resource", "level": "1", "resources": [resource]},
            202,
            "accepted",
        )
        run(
            "reject: single category with mixed triggers",
            {
                "category": "order",
                "level": "1",
                "new_orders": [insert_name],
                "resources": [resource],
            },
            400,
            "category=all",
        )
        run(
            "accept: category=all order+material+resource",
            {
                "category": "all",
                "level": "1",
                "new_orders": [insert_name],
                "materials": [item],
                "resources": [resource],
            },
            202,
            "accepted",
        )
        run(
            "accept: category=all material+resource only",
            {
                "category": "all",
                "level": "1",
                "materials": [item],
                "resources": [resource],
            },
            202,
            "accepted",
        )
    finally:
        cancel_active()
        cleanup_insert()

    failed = [c for c in cases if not c["ok"]]
    print(f"\n{len(cases) - len(failed)}/{len(cases)} passed", flush=True)
    if failed:
        for c in failed:
            print(" FAIL detail:", c["title"], c["payload"], flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
