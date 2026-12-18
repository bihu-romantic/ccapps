"""Real native CTP validation in disposable database copies only."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.validate_inventory_scenarios import (
    connect,
    fingerprint,
    settings,
    connections,
    ROOT,
)
from psycopg2 import sql


def scenario1_cases():
    """Exercise the copied scenario1 BOM, routing, calendars and saved plan first."""
    from datetime import timedelta
    from decimal import Decimal
    from ccAPPSdb.common.report import getCurrentDate
    from ccAPPSdb.quote.ctp import perform
    from ccAPPSdb.quote.batch import inquire_selected, quote_selected
    from ccAPPSdb.quote.models import DeliveryQuote
    from ccAPPSdb.input.models import Demand, OperationPlan

    database = "scenario1"
    connection = connect(database)
    baseline = fingerprint(connection)
    orders = list(Demand.objects.using(database).order_by("name").values())
    plans = list(OperationPlan.objects.using(database).order_by("reference").values())
    source = (
        DeliveryQuote.objects.using(database)
        .filter(item_id="round table", location_id="shop 1")
        .first()
    )
    assert source, "Missing scenario1 round-table fixture"
    cases = []
    ids = []
    for label, quantity, due, lateness in [
        ("原交期小单", "1", source.due, "7"),
        ("原交期标准单", "20", source.due, "7"),
        ("原交期大单", "2000", source.due, "7"),
        ("延后交期", "10", source.due + timedelta(days=120), "7"),
        ("过期且禁止延期", "10", getCurrentDate(database) - timedelta(days=30), "0"),
    ]:
        values = dict(
            name="隔离验证-" + label,
            item=source.item_id,
            location=source.location_id,
            customer=source.customer_id,
            quantity=quantity,
            due=due.isoformat(),
            maxlateness_days=lateness,
        )
        row = perform(database, "inquiry", values)
        ids.append(row["id"])
        result = row["result"]
        assert "planned_quantity" in result
        assert Decimal(str(result["planned_quantity"])) <= Decimal(quantity)
        if label == "过期且禁止延期":
            assert not result["complete"], row
        price = perform(database, "quote", identifier=row["id"])
        assert price["result"] == result, "Pricing changed delivery trial"
        saved_price = price["quote_data"]
        repeated = perform(database, "inquiry", identifier=row["id"])
        assert repeated["quote_data"] == saved_price, "Inquiry changed money"
        cases.append(
            dict(
                case=label,
                quantity=quantity,
                due=due.isoformat(),
                complete=result["complete"],
                planned_quantity=result["planned_quantity"],
                deliveries=result.get("deliveries", []),
                constraints=result.get("constraints", []),
                net=saved_price.get("total_cost"),
                gross=saved_price.get("total_with_tax"),
                cost_complete=saved_price.get("cost_complete"),
                warnings=saved_price.get("quote_warnings", []),
            )
        )
        assert fingerprint(connection) == baseline
    joint = inquire_selected(database, ids[:2])
    assert len(joint["records"]) == 2
    prices = quote_selected(database, ids[:2], actor="isolated-scenario1-validation")
    assert prices["success_count"] == 2 and prices["failed_count"] == 0
    assert Decimal(str(prices["quote_data"]["total_cost"])) == sum(
        Decimal(str(row["quote_data"]["total_cost"])) for row in prices["records"]
    )
    assert list(Demand.objects.using(database).order_by("name").values()) == orders
    assert (
        list(OperationPlan.objects.using(database).order_by("reference").values())
        == plans
    )
    assert fingerprint(connection) == baseline
    print(
        json.dumps(
            {
                "scenario1_real_data_cases": cases,
                "joint_inquiry": joint,
                "batch_price": prices,
                "original_orders_and_plans_unchanged": True,
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )
    connection.close()


def scenario1_complete_flows():
    """Complete acceptance journeys against the copied, unmodified scenario1 routes."""
    from datetime import timedelta
    from decimal import Decimal
    from ccAPPSdb.quote.ctp import perform
    from ccAPPSdb.quote.batch import inquire_selected, quote_selected, selected_prices
    from ccAPPSdb.quote.models import DeliveryQuote, QuoteCostSnapshot
    from ccAPPSdb.input.models import Demand, OperationPlan, Resource
    from ccAPPSdb.common.report import getCurrentDate

    database = "scenario1"
    source = (
        DeliveryQuote.objects.using(database)
        .filter(item_id="round table", location_id="shop 1")
        .first()
    )
    saved_plans = list(
        OperationPlan.objects.using(database).order_by("reference").values()
    )
    saved_orders = list(Demand.objects.using(database).order_by("name").values())
    due = source.due + timedelta(days=180)
    created_orders = []
    report = []

    def values(label, quantity="1", deadline=due):
        return dict(
            name="完整流程-" + label,
            item=source.item_id,
            location=source.location_id,
            customer=source.customer_id,
            quantity=quantity,
            due=deadline.isoformat(),
            maxlateness_days="7",
        )

    def confirm(row):
        result = perform(
            database, "confirm", identifier=row["id"], actor="acceptance-test"
        )
        if result.get("review_required"):
            assert result["result"]["complete"], result
            result = perform(
                database, "confirm", identifier=row["id"], actor="acceptance-test"
            )
        assert result["status"] == "confirmed", result
        order = Demand.objects.using(database).get(pk=result["demand"])
        assert order.status == "open"
        assert (
            order.item_id == source.item_id and order.customer_id == source.customer_id
        )
        assert order.location_id == source.location_id
        assert order.quantity == Decimal(result["quantity"])
        assert order.due.isoformat() == result["due"]
        assert order.quote["total_cost"] == result["quote_data"]["total_cost"]
        assert order.quote["total_with_tax"] == result["quote_data"]["total_with_tax"]
        assert (
            QuoteCostSnapshot.objects.using(database)
            .get(pk=result["quote_data"]["cost_snapshot_id"])
            .status
            == "confirmed"
        )
        created_orders.append(order.pk)
        return dict(
            quote=result["number"],
            order=order.pk,
            quantity=str(order.quantity),
            net=order.quote["total_cost"],
            gross=order.quote["total_with_tax"],
            status=order.status,
        )

    def blocked(row):
        try:
            result = perform(database, "confirm", identifier=row["id"])
        except ValueError as exc:
            result = {"error": str(exc)}
        assert not Demand.objects.using(database).filter(pk=row["demand"]).exists()
        assert result.get("error") or result.get("review_required"), result
        return result.get("error") or result.get("message")

    # 1. New -> inquiry -> quote -> confirm -> formal order.
    single = perform(database, "inquiry", values("单条"))
    assert single["result"]["complete"] and not single["quote_data"]
    priced = perform(database, "quote", identifier=single["id"])
    assert (
        priced["result"] == single["result"] and priced["quote_data"]["cost_complete"]
    )
    report.append(dict(flow="单条正常流程", passed=True, formal_order=confirm(priced)))

    # 2. Checked rows -> joint inquiry -> batch quote -> totals/individual -> current only.
    rows = [
        perform(database, "inquiry", values("批量" + str(i), str(i))) for i in (1, 2)
    ]
    ids = [row["id"] for row in rows]
    joint = inquire_selected(database, ids)
    assert all(row["result"]["complete"] for row in joint["records"]), joint
    batch = quote_selected(database, ids, actor="acceptance-test")
    assert batch["success_count"] == 2 and batch["failed_count"] == 0
    stored = selected_prices(database, ids)
    assert stored["quote_data"]["total_cost"] == batch["quote_data"]["total_cost"]
    assert Decimal(str(batch["quote_data"]["total_cost"])) == sum(
        Decimal(str(row["quote_data"]["total_cost"])) for row in batch["records"]
    )
    current = confirm(batch["records"][0])
    other = DeliveryQuote.objects.using(database).get(pk=ids[1])
    assert (
        other.status == "quoted"
        and not Demand.objects.using(database).filter(pk=other.demand_name).exists()
    )
    report.append(
        dict(
            flow="多条批量流程",
            passed=True,
            joint_complete=True,
            individual_net=[
                row["quote_data"]["total_cost"] for row in batch["records"]
            ],
            total_net=batch["quote_data"]["total_cost"],
            confirmed_current=current,
            other_remains_quotation=True,
        )
    )

    # 3a. Impossible delivery -> reason -> correct date -> re-inquire/reprice -> confirm.
    bad_values = values(
        "交期异常", deadline=getCurrentDate(database) - timedelta(days=30)
    )
    bad_values["maxlateness_days"] = "0"
    late = perform(database, "inquiry", bad_values)
    assert not late["result"]["complete"]
    late = perform(database, "quote", identifier=late["id"])
    reason = blocked(late)
    corrected = perform(database, "inquiry", values("交期异常"), identifier=late["id"])
    assert corrected["result"]["complete"], corrected
    corrected = perform(database, "quote", identifier=corrected["id"])
    report.append(
        dict(
            flow="异常处理：无法交付",
            passed=True,
            blocked_reason=reason,
            formal_order_after_correction=confirm(corrected),
        )
    )

    # 3b. Missing rate -> warning/confirmation blocked -> restore real copied rate -> reprice.
    resource = Resource.objects.using(database).get(pk="assembly line")
    original_rate = resource.cost
    try:
        Resource.objects.using(database).filter(pk=resource.pk).update(cost=None)
        missing = perform(database, "inquiry", values("成本异常"))
        missing = perform(database, "quote", identifier=missing["id"])
        assert missing["quote_data"]["cost_complete"] is False
        warnings = missing["quote_data"].get("quote_warnings", [])
        assert warnings
        reason = blocked(missing)
    finally:
        Resource.objects.using(database).filter(pk=resource.pk).update(
            cost=original_rate
        )
    fixed = perform(database, "quote", identifier=missing["id"])
    assert fixed["quote_data"]["cost_complete"] is True
    fixed = perform(database, "inquiry", identifier=fixed["id"])
    report.append(
        dict(
            flow="异常处理：成本缺失",
            passed=True,
            warnings=warnings,
            blocked_reason=reason,
            formal_order_after_correction=confirm(fixed),
        )
    )
    assert (
        list(OperationPlan.objects.using(database).order_by("reference").values())
        == saved_plans
    )
    assert (
        list(
            Demand.objects.using(database)
            .exclude(pk__in=created_orders)
            .order_by("name")
            .values()
        )
        == saved_orders
    )
    print(
        json.dumps(
            {
                "scenario1_complete_flows": report,
                "new_formal_orders_in_copy": len(created_orders),
                "saved_plans_unchanged": True,
                "existing_formal_orders_unchanged": True,
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )


def scenario1_import_save():
    from datetime import timedelta
    from io import BytesIO
    from types import SimpleNamespace
    from unittest.mock import patch
    from django.core.files.uploadedfile import SimpleUploadedFile
    from rest_framework.test import APIRequestFactory, force_authenticate
    from ccAPPSdb.quote.imports import import_api, read_file
    from ccAPPSdb.quote.ctp import perform
    from ccAPPSdb.quote.models import DeliveryQuote
    from ccAPPSdb.input.models import Demand, OperationPlan
    from openpyxl import Workbook

    database = "scenario1"
    source = DeliveryQuote.objects.using(database).filter(item_id="round table").first()
    data = dict(
        name="导入保存验证",
        item=source.item_id,
        customer=source.customer_id,
        location=source.location_id,
        quantity="2",
        due=(source.due + timedelta(days=180)).isoformat(),
    )
    before_orders = list(Demand.objects.using(database).order_by("name").values())
    before_plans = list(
        OperationPlan.objects.using(database).order_by("reference").values()
    )
    with patch(
        "ccAPPSdb.quote.ctp.native_calculate",
        side_effect=AssertionError("Save invoked planning"),
    ):
        saved = perform(database, "save", data)
        assert (
            saved["status"] == "inquiry"
            and not saved["quote_data"]
            and "planned_quantity" not in saved["result"]
        )
        edited = perform(
            database,
            "save",
            dict(data, quantity="3", version=saved["version"]),
            identifier=saved["id"],
        )
        assert edited["id"] == saved["id"] and float(edited["quantity"]) == 3
    priced = perform(database, "quote", identifier=saved["id"])
    revised = perform(
        database,
        "save",
        dict(data, quantity="4", version=priced["version"]),
        identifier=saved["id"],
    )
    assert not revised["quote_data"] and not revised["result"]
    factory = APIRequestFactory()
    user = SimpleNamespace(
        is_authenticated=True,
        has_perm=lambda p: True,
        get_username=lambda: "import-validation",
    )

    def request(payload, fmt="json", actor=user):
        req = factory.post("/api/quote/import/", payload, format=fmt)
        req.database = database
        force_authenticate(req, user=actor)
        return import_api(req)

    csv = "名称,物料,客户,地点,数量,需求日期\n导入测试1,{item},{customer},{location},2,{due}\n导入测试2,{item},{customer},{location},3,{due}\n".format(
        **data
    ).encode(
        "utf-8-sig"
    )
    count = DeliveryQuote.objects.using(database).count()
    preview = request({"file": SimpleUploadedFile("inquiry.csv", csv)}, "multipart")
    assert (
        preview.status_code == 200
        and not preview.data["errors"]
        and len(preview.data["records"]) == 2
    )
    assert DeliveryQuote.objects.using(database).count() == count
    with patch(
        "ccAPPSdb.quote.ctp.native_calculate",
        side_effect=AssertionError("Import invoked planning"),
    ):
        imported = request({"action": "import", "records": preview.data["records"]})
    assert imported.status_code == 200 and imported.data["count"] == 2
    assert all(
        not row["quote_data"] and "planned_quantity" not in row["result"]
        for row in imported.data["records"]
    )
    count = DeliveryQuote.objects.using(database).count()
    invalid = request(
        {"action": "import", "records": [data, dict(data, item="MISSING-ITEM")]}
    )
    assert (
        invalid.status_code == 400
        and DeliveryQuote.objects.using(database).count() == count
    )
    invalid = request({"action": "import", "records": [dict(data, id=saved["id"])]})
    assert invalid.status_code == 400
    reader = SimpleNamespace(
        is_authenticated=True, has_perm=lambda p: p == "input.view_demand"
    )
    assert (
        request({"action": "import", "records": [data]}, actor=reader).status_code
        == 403
    )
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["物料", "客户", "地点", "数量", "需求日期"])
    sheet.append([data["item"], data["customer"], data["location"], 2, source.due])
    stream = BytesIO()
    workbook.save(stream)
    parsed = read_file(SimpleUploadedFile("inquiry.xlsx", stream.getvalue()))
    assert len(parsed) == 1 and parsed[0]["due"] == source.due.isoformat()
    sheet.cell(2, 4, "=1+1")
    stream = BytesIO()
    workbook.save(stream)
    try:
        read_file(SimpleUploadedFile("inquiry.xlsx", stream.getvalue()))
    except ValueError:
        pass
    else:
        raise AssertionError("Formula accepted")
    assert (
        list(Demand.objects.using(database).order_by("name").values()) == before_orders
    )
    assert (
        list(OperationPlan.objects.using(database).order_by("reference").values())
        == before_plans
    )
    print(
        "PASS: inquiry save/edit/invalidation, CSV preview/import, XLSX, formulas rejected, atomic invalid import, permissions, no planning or formal orders.",
        flush=True,
    )


def child():
    from datetime import timedelta
    from django.core.management import call_command
    from ccAPPSdb.common.report import getCurrentDate
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.input.models import (
        Item,
        Location,
        Customer,
        Resource,
        Operation,
        OperationResource,
        OperationMaterial,
        Buffer,
        OperationPlan,
        OperationPlanMaterial,
        OperationPlanResource,
        Demand,
    )
    from ccAPPSdb.quote.ctp import perform
    from ccAPPSdb.quote.models import DeliveryQuote

    database = os.environ.get("CCAPPS_CTP_VALIDATION_SCENARIO", "scenario2")
    if database == "scenario1":
        scenario1_import_save()
        scenario1_cases()
        scenario1_complete_flows()
    call_command("migrate", "quote", database=database, interactive=False, verbosity=0)
    with connections[database].cursor() as cursor:
        cursor.execute("truncate operationplan cascade")
        cursor.execute("update demand set status='closed'")
        cursor.execute("update forecast set planned=false")
        cursor.execute(
            "update buffer set onhand=1000000,minimum=0,maximum=0,minimum_calendar_id=null,maximum_calendar_id=null"
        )
    for name, value in {
        "quote.profit_margin": "0",
        "quote.material_scrap_rate": "0",
        "quote.overhead_rate": "0",
        "quote.tax_rate": "0",
        "quote.rounding_precision": "2",
        "quote.rounding_increment": "0.01",
        "quote.operation_cost_includes_resources": "false",
        "quote.batch_cost_allocation": "inventory_credit",
    }.items():
        Parameter.objects.using(database).update_or_create(
            name=name, defaults={"value": value}
        )
    location = Location.objects.using(database).first()
    customer = Customer.objects.using(database).create(
        name="Quote-cost-validation-customer", margin_rate=0, discount_rate=0
    )
    item = Item.objects.using(database).create(
        name="Quote-cost-validation-product", cost=1, scrap_rate=0
    )
    raw = Item.objects.using(database).create(name="Quote-cost-validation-raw", cost=3)
    resource = Resource.objects.using(database).create(
        name="Quote-cost-validation-machine",
        maximum=1,
        type="default",
        constrained=True,
        cost=10,
    )
    operation = Operation.objects.using(database).create(
        name="Quote-cost-validation-make",
        type="fixed_time",
        location=location,
        item=item,
        duration=timedelta(hours=1),
        cost=2,
    )
    OperationResource.objects.using(database).create(
        operation=operation, resource=resource, quantity=1
    )
    OperationMaterial.objects.using(database).create(
        operation=operation, item=item, quantity=1, type="end"
    )
    OperationMaterial.objects.using(database).create(
        operation=operation, item=raw, quantity=-2, type="start"
    )
    Buffer.objects.using(database).create(
        item=item, location=location, onhand=0, minimum=0, maximum=0
    )
    Buffer.objects.using(database).create(
        item=raw, location=location, onhand=100, minimum=0, maximum=0
    )
    values = {
        "name": "Quote-cost validation",
        "item": item.pk,
        "location": location.pk,
        "customer": customer.pk,
        "quantity": "5",
        "due": (getCurrentDate(database) + timedelta(days=1)).isoformat(),
    }
    connection = connect(database)
    baseline = fingerprint(connection)
    inquiry = perform(database, "inquiry", values)
    assert inquiry["result"]["complete"], inquiry
    assert fingerprint(connection) == baseline, "Inquiry modified plan"
    first = perform(database, "quote", identifier=inquiry["id"])
    assert first["status"] == "quoted", first
    assert first["quote_data"]["total_cost"] == 50, first["quote_data"]
    assert first["quote_data"]["cost_complete"], first["quote_data"]
    assert (
        fingerprint(connection) == baseline
    ), "Money quotation modified orders or plans"
    assert not Demand.objects.using(database).filter(pk=first["demand"]).exists()
    saved_price = dict(first["quote_data"])
    only_inquiry = perform(database, "inquiry", identifier=first["id"])
    assert only_inquiry["operation"] == "inquiry"
    assert only_inquiry["quote_data"] == saved_price, "Inquiry changed quotation amount"
    assert fingerprint(connection) == baseline, "Inquiry after pricing changed plan"
    count = DeliveryQuote.objects.using(database).count()
    repeated = perform(database, "quote", identifier=first["id"])
    assert (
        repeated["quote_data"]["total_cost"] == 50
        and DeliveryQuote.objects.using(database).count() == count
    )
    second = perform(database, "quote", values)
    assert fingerprint(connection) == baseline, "Batch-style quotes reserved resources"
    from ccAPPSdb.quote.batch import inquire_selected

    before_prices = {
        str(row.pk): row.quote_data
        for row in DeliveryQuote.objects.using(database).all()
    }
    joint = inquire_selected(database, [first["id"], second["id"]])
    assert len(joint["records"]) == 2
    assert all("planned_quantity" in row["result"] for row in joint["records"])
    assert {
        str(row.pk): row.quote_data
        for row in DeliveryQuote.objects.using(database).all()
    } == before_prices
    assert (
        fingerprint(connection) == baseline
    ), "Joint selected inquiry changed saved plans"
    from ccAPPSdb.quote.batch import selected_prices

    stored = selected_prices(database, [first["id"], second["id"]])
    assert stored["stored"] and stored["success_count"] == 2
    assert stored["quote_data"]["total_cost"] == 100
    assert fingerprint(connection) == baseline
    from ccAPPSdb.quote.batch import quote_selected

    selected_count = DeliveryQuote.objects.using(database).count()
    together = quote_selected(database, [first["id"], second["id"]], actor="validation")
    assert together["success_count"] == 2 and together["failed_count"] == 0
    assert together["quote_data"]["total_cost"] == 100
    assert {row["id"] for row in together["records"]} == {first["id"], second["id"]}
    assert DeliveryQuote.objects.using(database).count() == selected_count
    assert (
        fingerprint(connection) == baseline
    ), "Selected quotation changed orders or plans"
    from uuid import uuid4

    partial = quote_selected(database, [first["id"], second["id"], str(uuid4())])
    assert partial["success_count"] == 2 and partial["failed_count"] == 1
    assert (
        partial["quote_data"]["total_cost"] == 100
        and not partial["quote_data"]["cost_complete"]
    )
    snapshot = list(
        DeliveryQuote.objects.using(database)
        .order_by("id")
        .values("id", "quote_data", "updated")
    )
    from unittest.mock import patch

    with patch(
        "ccAPPSdb.quote.batch.aggregate_prices",
        side_effect=ValueError("aggregate unavailable"),
    ):
        try:
            quote_selected(database, [first["id"], second["id"]])
        except ValueError:
            pass
        else:
            raise AssertionError("Failed aggregation did not abort selected quotation")
    assert snapshot == list(
        DeliveryQuote.objects.using(database)
        .order_by("id")
        .values("id", "quote_data", "updated")
    )
    canceled = perform(database, "cancel", identifier=second["id"])
    assert canceled["status"] == "canceled" and fingerprint(connection) == baseline
    confirmed = perform(database, "confirm", identifier=first["id"])
    if confirmed.get("review_required"):
        confirmed = perform(database, "confirm", identifier=first["id"])
    assert confirmed["status"] == "confirmed"
    assert (
        confirmed["pricing_status"] == "confirmed"
    ), "Order confirmation did not approve its price snapshot"
    from ccAPPSdb.quote.history import history_action

    try:
        history_action(
            database,
            first["id"],
            confirmed["quote_data"]["cost_snapshot_id"],
            "history_status",
            "validation",
            "unconfirmed",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("A formal order's price approval was revoked")
    demand = Demand.objects.using(database).get(pk=first["demand"])
    assert demand.status == "open" and demand.quote["total_cost"] == 50
    assert (
        not OperationPlan.objects.using(database).filter(demand_id=demand.pk).exists()
    )
    assert OperationPlan.objects.using(database).count() == 0
    assert OperationPlanMaterial.objects.using(database).count() == 0
    assert OperationPlanResource.objects.using(database).count() == 0
    try:
        perform(database, "confirm", identifier=first["id"])
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate order confirmation accepted")
    missing = Resource.objects.using(database).get(pk=resource.pk)
    missing.cost = None
    missing.save(using=database, update_fields=["cost"])
    incomplete = perform(database, "quote", values)
    assert incomplete["quote_data"]["cost_complete"] is False
    try:
        perform(database, "confirm", identifier=incomplete["id"])
    except ValueError:
        pass
    else:
        raise AssertionError("Incomplete costing accepted for confirmation")
    from ccAPPSdb.quote.documents import quote_document
    from ccAPPSdb.quote.models import QuoteDocument

    missing.cost = 10
    missing.save(using=database, update_fields=["cost"])
    document_values = {
        "name": "Multi-line validation",
        "customer": customer.pk,
        "due": values["due"],
        "lines": [
            {"item": item.pk, "location": location.pk, "quantity": "5"},
            {"item": item.pk, "location": location.pk, "quantity": "10"},
        ],
    }
    plan_baseline = fingerprint(connection)
    document_values["lines"][0].update(
        priority=17, minshipment="1", description="Copied source row"
    )
    doc = quote_document(database, document_values)
    assert len(doc["lines"]) == 2 and doc["quote_data"]["total_cost"] == 140, doc
    assert doc["quote_data"]["cost_complete"]
    assert doc["lines"][0]["request_options"]["priority"] == 17
    assert float(doc["lines"][0]["request_options"]["minshipment"]) == 1
    assert doc["lines"][0]["request_options"]["description"] == "Copied source row"
    assert doc["due"] == document_values["due"]
    assert (
        fingerprint(connection) == plan_baseline
    ), "Multi-line quote changed plans or orders"
    doc_count = QuoteDocument.objects.using(database).count()
    line_count = DeliveryQuote.objects.using(database).count()
    bad = dict(
        document_values,
        lines=[
            {"item": item.pk, "location": location.pk, "quantity": "5"},
            {"item": "unknown-item", "location": location.pk, "quantity": "10"},
        ],
    )
    try:
        quote_document(database, bad)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid multi-line quotation accepted")
    assert QuoteDocument.objects.using(database).count() == doc_count
    assert DeliveryQuote.objects.using(database).count() == line_count
    negative = Item.objects.using(database).create(
        name="Quote-cost-validation-negative", cost=-1
    )
    broken = dict(
        document_values,
        lines=[
            document_values["lines"][0],
            {"item": negative.pk, "location": location.pk, "quantity": "1"},
        ],
    )
    try:
        quote_document(database, broken)
    except ValueError:
        pass
    else:
        raise AssertionError(
            "Native costing failure did not abort multi-line quotation"
        )
    assert QuoteDocument.objects.using(database).count() == doc_count
    assert DeliveryQuote.objects.using(database).count() == line_count
    repeated_doc = quote_document(database, document_values, doc["id"])
    assert repeated_doc["quote_data"]["total_cost"] == 140
    assert QuoteDocument.objects.using(database).count() == doc_count
    assert DeliveryQuote.objects.using(database).count() == line_count
    from ccAPPSdb.quote.documents import document_action

    try:
        perform(database, "cancel", identifier=repeated_doc["lines"][0]["id"])
    except ValueError:
        pass
    else:
        raise AssertionError("A group line was independently canceled")
    canceled_document = document_action(database, doc["id"], "cancel")
    assert not canceled_document["lines"] and not canceled_document["quote_data"]
    # Keep the engine snapshot date consistent in this disposable fixture.
    now = getCurrentDate(database)
    Parameter.objects.using(database).update_or_create(
        name="last_currentdate", defaults={"value": now.strftime("%Y-%m-%d %H:%M:%S")}
    )
    common_due = (now + timedelta(hours=1)).isoformat()
    group_values = {
        "name": "Joint-capacity validation",
        "customer": customer.pk,
        "due": common_due,
        "maxlateness_days": "1",
        "lines": [
            {"item": item.pk, "location": location.pk, "quantity": "1"},
            {"item": item.pk, "location": location.pk, "quantity": "1"},
        ],
    }
    group_doc = quote_document(database, group_values)
    group_values["lines"] = [
        {
            "id": line["id"],
            "item": line["item"],
            "location": line["location"],
            "quantity": line["quantity"],
            "due": line["due"],
        }
        for line in group_doc["lines"]
    ]
    standalone = perform(
        database, "inquiry", dict(values, quantity="1", due=common_due)
    )
    assert standalone["result"]["complete"]
    plan_baseline = fingerprint(connection)
    group_inquiry = quote_document(
        database, group_values, group_doc["id"], action="inquiry"
    )
    assert group_inquiry["result"]["policy"] == "alltogether", group_inquiry
    assert group_inquiry["result"]["complete"], group_inquiry
    from django.utils.dateparse import parse_datetime

    common_date = parse_datetime(group_inquiry["result"]["common_delivery_date"])
    assert common_date >= now + timedelta(hours=2), (common_date, now)
    assert (
        len(
            {
                delivery["end"]
                for line in group_inquiry["lines"]
                for delivery in line["result"]["deliveries"]
            }
        )
        == 1
    )
    assert (
        group_inquiry["quote_data"] == group_doc["quote_data"]
    ), "Group inquiry repriced the document"
    assert fingerprint(connection) == plan_baseline, "Group inquiry changed saved plans"
    # Each line needs two raw units; three units cannot cover the group of two.
    Buffer.objects.using(database).filter(item=raw, location=location).update(onhand=3)
    shortage = quote_document(database, group_values, group_doc["id"], action="inquiry")
    assert not shortage["result"]["complete"], shortage
    assert all(
        line["result"]["planned_quantity"] == 0 for line in shortage["lines"]
    ), shortage
    Buffer.objects.using(database).filter(item=raw, location=location).update(
        onhand=100
    )
    reviewed = document_action(database, group_doc["id"], "confirm")
    assert all(line["status"] == "quoted" for line in reviewed["lines"]), reviewed
    confirmed_group = document_action(database, group_doc["id"], "confirm")
    assert all(
        line["status"] == "confirmed" for line in confirmed_group["lines"]
    ), confirmed_group
    group_orders = list(
        Demand.objects.using(database).filter(
            name__in=[line["demand"] for line in confirmed_group["lines"]]
        )
    )
    assert len(group_orders) == 2 and all(
        order.status == "open"
        and order.policy == "alltogether"
        and order.owner == "QD-" + group_doc["id"].replace("-", "")
        for order in group_orders
    )
    assert (
        OperationPlan.objects.using(database).count() == 0
    ), "Confirmation reserved resources"
    try:
        quote_document(database, group_values, group_doc["id"])
    except ValueError:
        pass
    else:
        raise AssertionError("Confirmed multi-line quote overwritten")
    # Ordinary checkbox selection shares one native trial, without same-day binding.
    independent_rows = [
        perform(
            database,
            "quote",
            dict(
                values,
                name="Independent-%d" % index,
                quantity="1",
                due=(now + timedelta(hours=1 + index * 24)).isoformat(),
            ),
        )
        for index in range(2)
    ]
    independent = inquire_selected(database, [row["id"] for row in independent_rows])
    assert independent["result"]["policy"] == "independent"
    assert independent["result"]["complete"], independent
    assert (
        len(
            {
                delivery["end"]
                for row in independent["records"]
                for delivery in row["result"]["deliveries"]
            }
        )
        == 2
    )
    assert OperationPlan.objects.using(database).count() == 0

    Buffer.objects.using(database).filter(item=raw, location=location).update(onhand=3)
    independent_short = inquire_selected(
        database, [row["id"] for row in independent_rows]
    )
    assert not independent_short["result"]["complete"]
    assert (
        sum(row["result"]["planned_quantity"] for row in independent_short["records"])
        <= 1
    )
    Buffer.objects.using(database).filter(item=raw, location=location).update(
        onhand=100
    )

    # Confirm must reject commercial invalidity and require review of a new promise.
    from django.utils import timezone
    from ccAPPSdb.quote.models import QuoteCostSnapshot

    candidate = independent_rows[0]
    model = DeliveryQuote.objects.using(database).get(pk=candidate["id"])
    base_price = dict(model.quote_data)
    for invalid in (
        {"quote_status": "rejected"},
        {"quote_status": "expired"},
        {"quote_valid_until": (timezone.now() - timedelta(days=1)).date().isoformat()},
    ):
        model.quote_data = {**base_price, **invalid}
        model.save(using=database)
        try:
            perform(database, "confirm", identifier=candidate["id"])
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid commercial quote was confirmed")
    model.quote_data = base_price
    model.result = {}
    model.save(using=database)
    reviewed_single = perform(database, "confirm", identifier=candidate["id"])
    assert reviewed_single["review_required"] and reviewed_single["status"] == "quoted"
    assert not Demand.objects.using(database).filter(pk=candidate["demand"]).exists()
    accepted_single = perform(database, "confirm", identifier=candidate["id"])
    assert accepted_single["status"] == "confirmed"

    # Editing an existing inquiry updates its identity and invalidates its price.
    editable = independent_rows[1]
    old_count = DeliveryQuote.objects.using(database).count()
    snapshots_before = list(
        QuoteCostSnapshot.objects.using(database)
        .filter(quote_id=editable["id"])
        .values()
    )
    edited = perform(
        database, "inquiry", dict(values, quantity="2"), identifier=editable["id"]
    )
    assert edited["id"] == editable["id"] and not edited["quote_data"]
    assert DeliveryQuote.objects.using(database).count() == old_count
    assert (
        list(
            QuoteCostSnapshot.objects.using(database)
            .filter(quote_id=editable["id"])
            .values()
        )
        == snapshots_before
    )
    repriced = perform(
        database, "quote", identifier=editable["id"], actor="cost-snapshot-validation"
    )
    saved_snapshot = QuoteCostSnapshot.objects.using(database).get(
        pk=repriced["quote_data"]["cost_snapshot_id"]
    )
    assert saved_snapshot.input_data["quantity"] == "2.00000000"
    assert saved_snapshot.actor == "cost-snapshot-validation"
    assert saved_snapshot.result["total_cost"] == repriced["quote_data"]["total_cost"]
    assert (
        QuoteCostSnapshot.objects.using(database)
        .filter(quote_id=editable["id"])
        .count()
        == len(snapshots_before) + 1
    )

    # Search and paging must include records beyond the old 100-row client cap.
    from ccAPPSdb.quote.listing import quote_page

    DeliveryQuote.objects.using(database).bulk_create(
        [
            DeliveryQuote(
                name="Paging-%03d" % index,
                item=item,
                location=location,
                customer=customer,
                quantity=index + 1,
                due=now,
                demand_name="Paging-%03d" % index,
            )
            for index in range(105)
        ]
    )
    paged = quote_page(database, {"q": "Paging-", "page": "14", "page_size": "8"})
    assert paged["count"] == 105 and paged["pages"] == 14 and len(paged["records"]) == 1
    found = quote_page(database, {"q": "Paging-000"})
    assert found["count"] == 1 and found["records"][0]["name"] == "Paging-000"
    ordered = quote_page(
        database, {"q": "Paging-", "sort": "quantity", "direction": "desc"}
    )
    assert ordered["records"][0]["name"] == "Paging-104"
    for sort in [
        "quote_total_cost",
        "quote_quote_status",
        "inquiry_status",
        "maxlateness_days",
    ]:
        assert quote_page(database, {"sort": sort})["records"]
    # Only approved frozen versions may be referenced; quotation math is unchanged.
    from ccAPPSdb.quote.history import history_action

    original_snapshot_id = str(saved_snapshot.pk)
    try:
        history_action(
            database,
            editable["id"],
            original_snapshot_id,
            "reference_history",
            "validation",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Unconfirmed history was referenced")
    approved = history_action(
        database,
        editable["id"],
        original_snapshot_id,
        "history_status",
        "approver",
        "confirmed",
    )
    assert approved["pricing_status"] == "confirmed"
    saved_snapshot.refresh_from_db(using=database)
    assert saved_snapshot.confirmed_by == "approver" and saved_snapshot.confirmed_at
    frozen = dict(saved_snapshot.result)
    referenced = history_action(
        database,
        editable["id"],
        original_snapshot_id,
        "reference_history",
        "reference-user",
    )
    assert referenced["pricing_status"] == "unconfirmed" and not referenced["result"]
    assert referenced["quote_data"]["total_cost"] == frozen["total_cost"]
    assert referenced["quote_data"]["referenced_snapshot_id"] == original_snapshot_id
    assert referenced["quote_data"]["cost_snapshot_id"] != original_snapshot_id
    saved_snapshot.refresh_from_db(using=database)
    assert saved_snapshot.status == "confirmed" and saved_snapshot.result == frozen
    # Reject a different quantity instead of copying or scaling a total.
    mismatch = perform(database, "quote", dict(values, quantity="3"))
    try:
        history_action(
            database,
            mismatch["id"],
            original_snapshot_id,
            "reference_history",
            "validation",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Mismatched quantity inherited a frozen price")
    # Revoke approval with an audit trail, retaining the immutable amount.
    history_action(
        database,
        editable["id"],
        original_snapshot_id,
        "history_status",
        "approver",
        "unconfirmed",
    )
    saved_snapshot.refresh_from_db(using=database)
    assert (
        saved_snapshot.status == "unconfirmed"
        and len(saved_snapshot.status_history) == 2
    )
    assert saved_snapshot.result == frozen
    # Use a fresh native price for the existing report assertions below.
    repriced = perform(
        database, "quote", identifier=editable["id"], actor="cost-snapshot-validation"
    )
    saved_snapshot = QuoteCostSnapshot.objects.using(database).get(
        pk=repriced["quote_data"]["cost_snapshot_id"]
    )
    snapshots_before = list(
        QuoteCostSnapshot.objects.using(database)
        .filter(quote_id=editable["id"])
        .exclude(pk=saved_snapshot.pk)
        .values()
    )
    # Main report and historical export expose persisted quotation audit data.
    from ccAPPSdb.quote.listing import quote_query
    from ccAPPSdb.quote.ctp import public_result
    from ccAPPSdb.quote.history import history_export, history_record
    import csv
    import io

    reported = public_result(quote_query(database, {}).get(pk=editable["id"]))
    assert reported["latest_quote_by"] == "cost-snapshot-validation"
    assert reported["history_count"] == len(snapshots_before) + 1
    assert reported["latest_quote_at"]
    assert reported["latest_cost_source"] == saved_snapshot.source
    historic = history_record(saved_snapshot)
    assert historic["quantity"] == "2.00000000" and historic["name"]
    export = history_export(database, editable["id"])
    exported = b"".join(export.streaming_content).decode("utf-8-sig")
    exported_rows = list(csv.reader(io.StringIO(exported)))
    assert "操作人" in exported_rows[0] and "资源成本" in exported_rows[0]
    assert len(exported_rows) == reported["history_count"] + 1
    assert "cost-snapshot-validation" in exported_rows[1]
    # IDs from one scenario cannot be read or modified through another scenario.
    from types import SimpleNamespace
    from rest_framework.test import APIRequestFactory, force_authenticate
    from ccAPPSdb.quote.ctp_views import api as quote_api

    boundary_user = SimpleNamespace(
        is_authenticated=True,
        has_perm=lambda permission: True,
        get_username=lambda: "boundary-validation",
    )
    boundary_request = APIRequestFactory().get(
        "/api/quote/ctp/", {"history": editable["id"]}
    )
    boundary_request.database = "default"
    force_authenticate(boundary_request, user=boundary_user)
    assert quote_api(boundary_request).status_code == 404
    boundary_request = APIRequestFactory().post(
        "/api/quote/ctp/",
        {
            "action": "history_status",
            "id": editable["id"],
            "snapshot_id": str(saved_snapshot.pk),
            "status": "confirmed",
        },
        format="json",
    )
    boundary_request.database = "default"
    force_authenticate(boundary_request, user=boundary_user)
    assert quote_api(boundary_request).status_code == 404

    # Similar-order calibration: native scoring, preview-only reads, stale guards and audit.
    from ccAPPSdb.quote.similarity import preview_adjustment, apply_adjustment

    original_values = values
    similarity_item = Item.objects.using(database).create(
        name="Similarity-isolated-product", cost=10, scrap_rate=0
    )
    similarity_values = dict(values, item=similarity_item.pk)
    values = similarity_values
    customer.margin_rate = 30
    customer.save(using=database, update_fields=["margin_rate"])
    similar_sources = []
    for index, quantity in enumerate([4, 5, 6]):
        historical = perform(
            database,
            "quote",
            dict(values, name="Similar-source-%d" % index, quantity=str(quantity)),
        )
        history_action(
            database,
            historical["id"],
            historical["quote_data"]["cost_snapshot_id"],
            "history_status",
            "approver",
            "confirmed",
        )
        similar_sources.append(historical)
    customer.margin_rate = 20
    customer.save(using=database, update_fields=["margin_rate"])
    target = perform(
        database, "quote", dict(values, name="Similarity-target", quantity="5")
    )
    assert target["quote_data"]["total_cost"] == 60
    current_count = QuoteCostSnapshot.objects.using(database).count()
    before_native_adjustment = fingerprint(connection)
    proposal = preview_adjustment(database, target["id"])
    assert proposal["available"] and proposal["sample_count"] == 3, proposal
    assert (
        proposal["suggested_total"] == 65 and proposal["price"]["cost_total"] == 50
    ), proposal
    assert QuoteCostSnapshot.objects.using(database).count() == current_count
    assert (
        DeliveryQuote.objects.using(database).get(pk=target["id"]).quote_data
        == target["quote_data"]
    )
    try:
        apply_adjustment(
            database, target["id"], proposal["token"] + "tampered", "validation"
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Tampered calibration proposal accepted")
    revoked = similar_sources[0]
    history_action(
        database,
        revoked["id"],
        revoked["quote_data"]["cost_snapshot_id"],
        "history_status",
        "approver",
        "unconfirmed",
    )
    try:
        apply_adjustment(database, target["id"], proposal["token"], "validation")
    except ValueError:
        pass
    else:
        raise AssertionError("Stale sample approval accepted")
    assert not preview_adjustment(database, target["id"])["available"]
    history_action(
        database,
        revoked["id"],
        revoked["quote_data"]["cost_snapshot_id"],
        "history_status",
        "approver",
        "confirmed",
    )
    proposal = preview_adjustment(database, target["id"])
    adjusted = apply_adjustment(
        database, target["id"], proposal["token"], "similarity-reviewer"
    )
    assert (
        adjusted["quote_data"]["total_cost"] == 65
        and adjusted["pricing_status"] == "unconfirmed"
    )
    assert (
        adjusted["quote_data"]["material_cost"] == target["quote_data"]["material_cost"]
    )
    assert adjusted["quote_data"]["similarity_adjustment"]["sample_count"] == 3
    audit = QuoteCostSnapshot.objects.using(database).get(
        pk=adjusted["quote_data"]["cost_snapshot_id"]
    )
    assert (
        audit.actor == "similarity-reviewer"
        and len(audit.input_data["similarity_evidence"]["samples"]) == 3
    )
    assert QuoteCostSnapshot.objects.using(database).count() == current_count + 1
    again = preview_adjustment(database, target["id"])
    assert again["suggested_total"] == 65 and again["adjustment_amount"] == 0
    apply_adjustment(database, target["id"], again["token"], "validation")
    assert (
        QuoteCostSnapshot.objects.using(database).count() == current_count + 1
    ), "Repeated calibration created duplicate history"
    assert (
        fingerprint(connection) == before_native_adjustment
    ), "Calibration modified the saved plan"
    from ccAPPSdb.quote.ctp import DeliveryQuoteForm

    incompatible = DeliveryQuoteForm(
        dict(original_values, item=raw.pk, operation=operation.pk)
    )
    assert incompatible.is_valid() and not incompatible.validate_relations(database)
    assert "operation" in incompatible.errors
    other_site = Location.objects.using(database).create(name="Unrelated-delivery-site")
    incompatible = DeliveryQuoteForm(
        dict(original_values, location=other_site.pk, operation=operation.pk)
    )
    assert incompatible.is_valid() and not incompatible.validate_relations(database)
    assert "operation" in incompatible.errors

    # A stale browser cannot approve or overwrite a newer price/request version.
    versioned = perform(
        database, "quote", dict(similarity_values, name="Version-guard", quantity="5")
    )
    observed_version = versioned["version"]
    perform(
        database, "inquiry", {"version": observed_version}, identifier=versioned["id"]
    )
    count_before_conflict = QuoteCostSnapshot.objects.using(database).count()
    stale = APIRequestFactory().post(
        "/api/quote/ctp/",
        {"action": "confirm", "id": versioned["id"], "version": observed_version},
        format="json",
    )
    stale.database = database
    force_authenticate(stale, user=boundary_user)
    assert quote_api(stale).status_code == 409
    assert not Demand.objects.using(database).filter(pk=versioned["demand"]).exists()
    stale = APIRequestFactory().post(
        "/api/quote/ctp/",
        {
            **similarity_values,
            "quantity": "6",
            "action": "quote",
            "id": versioned["id"],
            "version": observed_version,
        },
        format="json",
    )
    stale.database = database
    force_authenticate(stale, user=boundary_user)
    assert quote_api(stale).status_code == 409
    assert DeliveryQuote.objects.using(database).get(pk=versioned["id"]).quantity == 5
    assert QuoteCostSnapshot.objects.using(database).count() == count_before_conflict

    # Existing accepted orders must be netted even when no supply plan was saved yet.
    Demand.objects.using(database).filter(status="open").update(status="closed")
    Buffer.objects.using(database).filter(item=raw, location=location).update(onhand=2)
    pending_values = dict(
        original_values, quantity="1", due=(now + timedelta(days=1)).isoformat()
    )
    without_open = perform(database, "inquiry", pending_values)
    assert without_open["result"]["complete"], without_open
    pending = Demand.objects.using(database).create(
        name="Accepted-unplanned-order",
        item=item,
        location=location,
        customer=customer,
        quantity=1,
        due=now + timedelta(hours=1),
        priority=1,
        minshipment=1,
        maxlateness=timedelta(days=1),
        status="open",
    )
    pending_before = fingerprint(connection)
    with_open = perform(database, "inquiry", pending_values)
    assert (
        not with_open["result"]["complete"]
        and with_open["result"]["planned_quantity"] == 0
    ), with_open
    assert with_open["result"]["pending_open_orders_considered"] == 1
    assert not with_open["result"].get("plans") and not with_open["result"].get(
        "resources"
    )
    assert (
        fingerprint(connection) == pending_before
    ), "Inquiry exported pending formal order plans"
    tiny = perform(database, "inquiry", dict(pending_values, quantity="0.00000001"))
    assert not (
        tiny["result"]["planned_quantity"] == 0 and tiny["result"]["complete"]
    ), "Zero delivery was marked complete"
    print(
        json.dumps(
            {
                "delivery_operation_item_and_location_validated": True,
                "stale_browser_confirmation_and_edit_rejected": True,
                "unplanned_formal_orders_netted_before_inquiry": True,
                "scenario_read_write_isolation": True,
                "formal_confirmation_locks_approved_price": True,
                "native_similar_orders_preview_apply_staleness_and_idempotency": True,
                "confirmed_history_reference_and_status_audit": True,
                "quotation_report_metadata_and_full_history_export": True,
                "selected_inquiry_independent_dates": True,
                "confirmation_commercial_validity_and_fresh_review": True,
                "editing_preserves_identity_and_cost_history": True,
                "server_paging_search_over_100_records": True,
                "inquiry_no_business_changes": True,
                "cpp_bom_amount": 50,
                "quotation_no_resource_reservation": True,
                "inquiry_does_not_reprice": True,
                "multi_line_cpp_total": 140,
                "selected_quote_cpp_total": 100,
                "selected_quote_partial_failure_excluded": True,
                "selected_quote_aggregate_failure_rolls_back": True,
                "multi_line_no_plan_changes": True,
                "multi_line_validation_and_reprice": True,
                "joint_capacity_pushes_common_date": True,
                "joint_material_shortage_rolls_back_all_lines": True,
                "group_confirmation_preserves_alltogether_policy": True,
                "repeated_quote_updates_same_record": True,
                "batch_quotes_no_resource_conflicts": True,
                "cancel_no_plan_changes": True,
                "confirm_creates_open_order_only": True,
                "duplicate_confirmation_rejected": True,
                "incomplete_cost_confirmation_rejected": True,
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )


def main():
    scenario = "scenario1" if "--scenario1" in sys.argv else "scenario2"
    directory = ROOT / "artifacts" / f"ctp_validation_{os.getpid()}"
    directory.mkdir(parents=True)
    prefix = f"ccapps_ctp_{os.getpid()}_"
    manager = connect("default", admin=True)
    created = []
    originals = {alias: connect(alias) for alias in ("default", scenario)}
    before = {alias: fingerprint(connection) for alias, connection in originals.items()}
    try:
        with tempfile.TemporaryDirectory() as temporary:
            for alias, index in (("default", 0), (scenario, int(scenario[-1]))):
                cfg = settings.DATABASES[alias]
                target = prefix + str(index)
                pg = dict(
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
                        cfg["NAME"],
                    ],
                    env=pg,
                    check=True,
                    capture_output=True,
                )
                with manager.cursor() as cursor:
                    cursor.execute(
                        sql.SQL("create database {}").format(sql.Identifier(target))
                    )
                created.append(target)
                subprocess.run(
                    ["pg_restore", "--no-owner", "--no-acl", "-d", target, str(dump)],
                    env=pg,
                    check=True,
                    capture_output=True,
                )
            env = dict(
                os.environ,
                POSTGRES_DBNAME=prefix,
                CCAPPS_WEBSERVICE="false",
                CCAPPS_CTP_VALIDATION_SCENARIO=scenario,
            )
            with (directory / "validation.log").open("w") as log:
                result = subprocess.run(
                    [sys.executable, __file__, "--child"],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=240,
                )
            print((directory / "validation.log").read_text()[-7000:])
            assert result.returncode == 0, "CTP validation failed"
            assert all(
                fingerprint(connection) == before[alias]
                for alias, connection in originals.items()
            )
            print("Original business data unchanged. Report:", directory)
    finally:
        connections.close_all()
        with manager.cursor() as cursor:
            for target in created:
                cursor.execute(
                    "select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()",
                    [target],
                )
                cursor.execute(
                    sql.SQL("drop database {}").format(sql.Identifier(target))
                )
        for connection in originals.values():
            connection.close()
        manager.close()


if __name__ == "__main__":
    child() if "--child" in sys.argv else main()
