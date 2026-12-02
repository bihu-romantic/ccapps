"""Multi-line quote persistence. All costing and totals are performed in C++."""

import json
import subprocess
from pathlib import Path
from datetime import timedelta
from django.utils import timezone
from django.db.models import Q
from ccAPPSdb.execute.models import Task
from django import forms
from django.db import transaction, connections
from ccAPPSdb.common.models import Parameter
from .models import QuoteDocument, DeliveryQuote
from .ctp import (
    DeliveryQuoteForm,
    public_result,
    request_options,
    run_native_request,
    perform,
    refresh_running_cache,
    validate_delivery_operation,
)
from .pricing import calculate_price


class DocumentForm(forms.Form):
    name = forms.CharField(max_length=150)
    customer = forms.CharField()
    due = forms.DateTimeField()


def aggregate_prices(database, rows):
    payload = {
        "action": "aggregate",
        "rounding_precision": Parameter.getValue(
            "quote.rounding_precision", database, "2"
        ),
        "lines": [{"name": row.name, "price": row.quote_data} for row in rows],
    }
    try:
        result = subprocess.run(
            [str(Path(__file__).resolve().parents[2] / "bin/ccapps-quote-cost")],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("整单金额汇总超时")
    if result.returncode:
        raise ValueError("整单金额汇总失败：" + result.stderr.strip()[:500])
    pricing = json.loads(result.stdout)
    sources = {row.quote_data.get("cost_source", "unspecified") for row in rows}
    pricing["cost_source"] = next(iter(sources)) if len(sources) == 1 else "mixed"
    for row in rows:
        if row.quote_data.get("cost_complete") is not True and not row.quote_data.get(
            "quote_warnings"
        ):
            pricing.setdefault("quote_warnings", []).append(
                row.name + "：成本完整性未核验，请重新报价"
            )
    return pricing


def refresh_document(database, document):
    rows = list(
        document.lines.using(database)
        .exclude(status="canceled")
        .order_by("created", "id")
    )
    document.quote_data = (
        aggregate_prices(database, rows)
        if rows and all(row.quote_data.get("total_cost") is not None for row in rows)
        else {}
    )
    document.save(using=database, update_fields=["quote_data", "updated"])


def document_result(document, detail=True):
    result = {
        "id": str(document.pk),
        "name": document.name,
        "customer": document.customer_id,
        "due": document.due.isoformat() if document.due else None,
        "quote_data": document.quote_data,
        "result": document.result,
    }
    if detail:
        result["lines"] = [
            public_result(row)
            for row in document.lines.exclude(status="canceled").order_by(
                "created", "id"
            )
        ]
    else:
        result["line_count"] = document.lines.exclude(status="canceled").count()
    if detail:
        result["status"] = (
            "confirmed"
            if result["lines"]
            and all(row["status"] == "confirmed" for row in result["lines"])
            else (
                "quoted"
                if result["lines"]
                and all(row["status"] == "quoted" for row in result["lines"])
                else "inquiry"
            )
        )
        result["maxlateness_days"] = (
            result["lines"][0]["request_options"].get("maxlateness_days")
            if result["lines"]
            else None
        )
    return result


def _lock_plan(database):
    with connections[database].cursor() as cursor:
        cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        if (
            Task.objects.using(database)
            .filter(name="runplan", finished__isnull=True)
            .filter(Q(status="Waiting") | Q(processid__isnull=False))
            .exists()
        ):
            raise ValueError("计划正在运行，请稍后进行整单询期")
        cursor.execute(
            "LOCK TABLE operationplan,operationplanmaterial,operationplanresource,demand,buffer IN SHARE ROW EXCLUSIVE MODE"
        )


def _inquire(database, document, rows, policy="alltogether"):
    for row in rows:
        validate_delivery_operation(
            database, row.item_id, row.location_id, row.operation_id
        )
    payload = {
        "database": database,
        "action": "group_inquiry",
        "policy": policy,
        "demand_name": "QD-" + document.pk.hex,
        "lines": [
            {
                "id": str(row.pk),
                "demand_name": row.demand_name,
                "item": row.item_id,
                "location": row.location_id,
                "customer": row.customer_id,
                "quantity": str(row.quantity),
                "due": row.due.isoformat(),
                "request_options": request_options(row),
            }
            for row in rows
        ],
    }
    result = run_native_request(database, payload)
    line_results = result.pop("lines")
    result["checked_at"] = timezone.now().isoformat()
    document.result = result
    for row in rows:
        row.result = {
            **line_results[str(row.pk)],
            "request_options": request_options(row),
            "group_id": str(document.pk),
            "joint_complete": result["complete"],
            "common_delivery_date": result["common_delivery_date"],
        }
    return result


def quote_document(database, values, identifier=None, action="quote", actor=None):
    if action not in ("quote", "inquiry"):
        raise ValueError("无效的整单操作")
    form = DocumentForm(values)
    if not form.is_valid():
        raise ValueError(form.errors.as_text())
    lines = values.get("lines")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 50:
        raise ValueError("请添加1至50条报价明细")
    delay = forms.DecimalField(
        max_digits=8, decimal_places=3, min_value=0, required=False
    ).clean(values.get("maxlateness_days"))
    clean = []
    for index, line in enumerate(lines, 1):
        if not isinstance(line, dict):
            raise ValueError("报价明细格式无效")
        row_form = DeliveryQuoteForm(
            {
                **line,
                "name": form.cleaned_data["name"] + "-%02d" % index,
                "customer": form.cleaned_data["customer"],
                "due": line.get("due") or form.cleaned_data["due"],
            }
        )
        if not row_form.is_valid() or not row_form.validate_relations(database):
            raise ValueError("第%d行：%s" % (index, row_form.errors.as_text()))
        clean.append((line.get("id"), row_form.cleaned_data))
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        if action == "inquiry":
            _lock_plan(database)
        document = (
            QuoteDocument.objects.using(database).select_for_update().get(pk=identifier)
            if identifier
            else QuoteDocument()
        )
        old = (
            {str(row.pk): row for row in document.lines.using(database).all()}
            if identifier
            else {}
        )
        if any(
            row.status in ("confirmed", "linked", "reserved") for row in old.values()
        ):
            raise ValueError("此报价单已有确认订单或旧预留，不能覆盖，请新建报价单")
        if old and all(row.status == "canceled" for row in old.values()):
            raise ValueError("已取消的报价单不能重新处理，请新建报价单")
        document.name = form.cleaned_data["name"]
        document.customer_id = form.cleaned_data["customer"]
        document.due = form.cleaned_data["due"]
        document.save(using=database)
        rows = []
        changed = False
        seen = set()
        for row_id, data in clean:
            if row_id and (str(row_id) not in old or str(row_id) in seen):
                raise ValueError("报价明细编号无效或重复")
            seen.add(str(row_id))
            row = old.get(str(row_id)) or DeliveryQuote(document=document)
            fields = {
                "name": data["name"],
                "item_id": data["item"],
                "location_id": data["location"],
                "customer_id": data["customer"],
                "quantity": data["quantity"],
                "due": data["due"],
                "description": data.get("description", ""),
                "category": data.get("category", ""),
                "subcategory": data.get("subcategory", ""),
                "owner": data.get("owner", ""),
                "priority": (
                    data.get("priority") if data.get("priority") is not None else 1000
                ),
                "operation_id": data.get("operation") or None,
                "minshipment": data.get("minshipment"),
                "maxlateness": (
                    timedelta(days=float(delay)) if delay is not None else None
                ),
            }
            different = not row_id or any(
                getattr(row, key) != value
                for key, value in fields.items()
                if key != "name"
            )
            changed = changed or different
            for key, value in fields.items():
                setattr(row, key, value)
            if not row.demand_name:
                row.demand_name = "CTP-" + row.pk.hex
            if different:
                row.result = {"request_options": request_options(row)}
                row.quote_data = {}
                row.status = "inquiry"
            if action == "quote":
                row.quote_data = calculate_price(database, row, actor=actor)
                row.status = "quoted"
            rows.append(row)
        changed = changed or len(rows) != len(old)
        if changed:
            document.result = {}
        if action == "inquiry":
            _inquire(database, document, rows)
        totals = (
            aggregate_prices(database, rows)
            if all(row.quote_data.get("total_cost") is not None for row in rows)
            else {}
        )
        for row in rows:
            row.save(using=database)
        if identifier:
            document.lines.using(database).exclude(
                pk__in=[row.pk for row in rows]
            ).delete()
        document.quote_data = totals
        document.save(using=database, update_fields=["quote_data", "result", "updated"])
        result = document_result(document)
        result["operation"] = action
        result["message"] = (
            "整单询期已完成，所有明细共享物料和产能约束；未计算金额、未预留资源。"
            if action == "inquiry"
            else "整单金额报价已生成，未预留资源。"
        )
        return result


def document_action(database, identifier, action, actor=None):
    if action not in ("confirm", "cancel"):
        raise ValueError("无效的整单操作")
    with transaction.atomic(using=database):
        _lock_plan(database)
        document = (
            QuoteDocument.objects.using(database).select_for_update().get(pk=identifier)
        )
        rows = list(
            document.lines.using(database)
            .exclude(status="canceled")
            .order_by("created", "id")
        )
        if not rows:
            raise ValueError("此报价单已取消或没有有效明细")
        if any(row.status == "confirmed" for row in rows):
            raise ValueError("整单已有正式订单，不能重复处理")
        if action == "confirm":
            if any(
                row.status != "quoted"
                or row.quote_data.get("cost_complete") is not True
                for row in rows
            ):
                raise ValueError("请先完成所有明细的金额报价，并补齐成本数据")
            previous = document.result.get("common_delivery_date")
            result = _inquire(database, document, rows)
            for row in rows:
                row.save(using=database, update_fields=["result", "updated"])
            document.save(using=database, update_fields=["result", "updated"])
            if (
                not result["complete"]
                or not previous
                or previous != result["common_delivery_date"]
            ):
                response = document_result(document)
                response["message"] = (
                    "当前无法整单交付，未生成正式订单。"
                    if not result["complete"]
                    else "已更新共同交付日期，请核对后再次整单确认。"
                )
                return response
        for row in rows:
            perform(
                database,
                action,
                identifier=str(row.pk),
                actor=actor,
                document_action=True,
            )
        if action == "confirm":
            transaction.on_commit(
                lambda: refresh_running_cache(database), using=database
            )
        document.refresh_from_db(using=database)
        if action == "cancel":
            document.result = {}
            document.save(using=database, update_fields=["result", "updated"])
        response = document_result(document)
        response["message"] = (
            "已整单转为正式订单，后续MRP按整单交付策略安排。"
            if action == "confirm"
            else "整单已取消。"
        )
        return response
