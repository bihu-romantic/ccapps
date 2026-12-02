"""CTP orchestration and atomic persistence. Planning is performed by C++."""

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from django import forms
from django.core.exceptions import ValidationError
from django.db import connections, transaction
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from ccAPPSdb.input.models import (
    Demand,
    Item,
    Location,
    Customer,
    Operation,
    OperationPlan,
    OperationPlanMaterial,
    OperationPlanResource,
)
from ccAPPSdb.execute.models import Task
from .models import DeliveryQuote


def validate_delivery_operation(database, item, location, name):
    if not name:
        return
    operation = (
        Operation.objects.using(database)
        .filter(pk=name)
        .values("item_id", "location_id")
        .first()
    )
    if not operation:
        raise ValueError("请选择存在的交付操作")
    if operation["item_id"] and operation["item_id"] != item:
        raise ValueError("交付操作的产出物料与订单物料不一致")
    if operation["location_id"] and operation["location_id"] != location:
        raise ValueError("交付操作的地点与订单地点不一致，请留空以自动选择供货路径")


class DeliveryQuoteForm(forms.Form):
    name = forms.CharField(max_length=200, required=False)
    item = forms.CharField()
    location = forms.CharField()
    customer = forms.CharField()
    quantity = forms.DecimalField(
        max_digits=20, decimal_places=8, min_value=Decimal("0.00000001")
    )
    due = forms.DateTimeField()
    description = forms.CharField(max_length=2000, required=False)
    minshipment = forms.DecimalField(
        max_digits=20, decimal_places=8, min_value=0, required=False
    )
    maxlateness_days = forms.DecimalField(
        max_digits=8, decimal_places=3, min_value=0, required=False
    )

    category = forms.CharField(max_length=300, required=False)
    subcategory = forms.CharField(max_length=300, required=False)
    owner = forms.CharField(max_length=300, required=False)
    operation = forms.CharField(required=False)
    priority = forms.IntegerField(min_value=0, required=False)

    def clean(self):
        data = super().clean()
        if (
            data.get("minshipment") is not None
            and data.get("quantity") is not None
            and data["minshipment"] > data["quantity"]
        ):
            self.add_error("minshipment", "最小交付量不能超过订单数量")
        return data

    def validate_relations(self, database):
        for field, model in (
            ("item", Item),
            ("location", Location),
            ("customer", Customer),
        ):
            if (
                not model.objects.using(database)
                .filter(pk=self.cleaned_data[field])
                .exists()
            ):
                self.add_error(field, "请选择存在的物料、地点和客户")
        if self.errors:
            return False
        try:
            validate_delivery_operation(
                database,
                self.cleaned_data["item"],
                self.cleaned_data["location"],
                self.cleaned_data.get("operation"),
            )
        except ValueError as exc:
            self.add_error("operation", str(exc))
        return not self.errors


def native_calculate(database, quote, action):
    if action != "cancel":
        validate_delivery_operation(
            database, quote.item_id, quote.location_id, quote.operation_id
        )
    root = Path(__file__).resolve().parents[2]
    payload = {
        "database": database,
        "action": action,
        "demand_name": quote.demand_name,
        "item": quote.item_id,
        "location": quote.location_id,
        "customer": quote.customer_id,
        "quantity": str(quote.quantity),
        "due": quote.due.isoformat(),
        "reserved_references": quote.result.get("reserved_references", []),
        "request_options": request_options(quote),
    }
    return run_native_request(database, payload)


def run_native_request(database, payload):
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="ccapps-ctp-") as folder:
        source = Path(folder) / "request.json"
        target = Path(folder) / "result.json"
        log = Path(folder) / "engine.log"
        source.write_text(json.dumps(payload))
        source.chmod(0o600)
        env = dict(os.environ, CCAPPS_WEBSERVICE="false", CCAPPS_DATABASE=database)
        with log.open("w") as output:
            try:
                process = subprocess.run(
                    [
                        sys.executable,
                        str(root / "scripts/quote_ctp_worker.py"),
                        str(source),
                        str(target),
                    ],
                    cwd=root,
                    env=env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    timeout=90,
                )
            except subprocess.TimeoutExpired:
                raise ValueError("交期试算超时，正式计划未修改")
        if process.returncode or not target.exists():
            import logging

            logging.getLogger(__name__).error(
                "CTP native worker failed: %s", log.read_text()[-5000:]
            )
            raise ValueError("交期试算失败，正式计划未修改，请检查供货路径和引擎日志")
        return json.loads(target.read_text())


COLUMNS = "name type status quantity startdate enddate criticality delay plan source lastmodified operation_id owner_id item_id destination_id origin_id location_id supplier_id demand_id due color reference batch remark quantity_completed".split()


def unescape(value):
    if value == "\\N":
        return None
    if isinstance(value, str):
        return (
            value.replace("\\v", "\v")
            .replace("\\n", "\n")
            .replace("\\r", "\r")
            .replace("\\t", "\t")
            .replace("\\\\", "\\")
        )
    return value


def persist_plan(database, result):
    fields = {field.attname for field in OperationPlan._meta.fields}
    records = []
    for row in result["plans"]:
        values = {
            key: unescape(value) for key, value in zip(COLUMNS, row) if key in fields
        }
        if values.get("plan"):
            values["plan"] = json.loads(values["plan"])
        if values.get("delay") is not None:
            values["delay"] = timedelta(seconds=float(values["delay"]))
        # MO/WO point to master operations; generated supply/delivery operations
        # are engine-only names and have a null operation FK in the exporter.
        records.append(OperationPlan(**values))
    refs = [record.reference for record in records]
    OperationPlanMaterial.objects.using(database).filter(
        operationplan_id__in=refs
    ).delete()
    OperationPlanResource.objects.using(database).filter(
        operationplan_id__in=refs
    ).delete()
    if records:
        update = [key for key in fields if key not in ("reference", "id")]
        OperationPlan.objects.using(database).bulk_create(
            records,
            update_conflicts=True,
            unique_fields=["reference"],
            update_fields=update,
        )
    for model, key in (
        (OperationPlanMaterial, "materials"),
        (OperationPlanResource, "resources"),
    ):
        model.objects.using(database).bulk_create([model(**row) for row in result[key]])
    if result["deleted"]:
        OperationPlan.objects.using(database).filter(
            reference__in=result["deleted"]
        ).delete()


def refresh_running_cache(database):
    if os.environ.get("CCAPPS_WEBSERVICE", "true").lower() == "false":
        return
    try:
        from ccAPPSdb.webservice.utils import checkRunning
        from ccAPPSdb.execute.management.commands.runplan import reload_webservice

        if checkRunning(database):
            reload_webservice(database)
    except Exception:
        import logging

        logging.getLogger(__name__).exception(
            "Quote committed but planning cache refresh failed"
        )


def request_options(quote):
    return {
        "description": quote.description,
        "category": quote.category,
        "subcategory": quote.subcategory,
        "owner": quote.owner,
        "operation": quote.operation_id or "",
        "priority": quote.priority,
        "minshipment": (
            str(quote.minshipment) if quote.minshipment is not None else None
        ),
        "maxlateness_days": (
            str(Decimal(str(quote.maxlateness.total_seconds())) / Decimal(86400))
            if quote.maxlateness is not None
            else None
        ),
    }


def change_commercial_state(pricing, state, actor=None):
    updated = dict(pricing or {})
    previous = updated.get("quote_status", "draft")
    updated["quote_status"] = state
    if previous != state:
        now = timezone.now().isoformat()
        operator = actor or "系统"
        history = list(updated.get("quote_status_history") or [])
        history.append({"from": previous, "to": state, "at": now, "by": operator})
        updated["quote_status_history"] = history
        if state == "sent":
            updated["submitted_at"] = now
            updated["submitted_by"] = operator
    return updated


def public_result(quote):
    from .identity import quote_number

    return {
        "id": str(quote.pk),
        "number": quote_number(quote.pk),
        "version": (
            quote.updated.isoformat() if getattr(quote, "updated", None) else None
        ),
        "name": quote.name,
        "item": quote.item_id,
        "location": quote.location_id,
        "customer": quote.customer_id,
        "quantity": str(quote.quantity),
        "due": quote.due.isoformat(),
        "status": quote.status,
        "document": (
            str(quote.document_id) if getattr(quote, "document_id", None) else None
        ),
        "inquiry_status": (
            "inquired" if "planned_quantity" in (quote.result or {}) else "pending"
        ),
        "request_options": request_options(quote),
        "quote_data": quote.quote_data,
        "quote_enabled": quote.quote_enabled,
        "is_quoted": (quote.quote_data or {}).get("total_cost") is not None and not bool((quote.quote_data or {}).get("demo")),
        "latest_quote_at": (
            getattr(quote, "latest_quote_at", None).isoformat()
            if getattr(quote, "latest_quote_at", None)
            else (quote.quote_data or {}).get("quote_generated_at")
        ),
        "latest_quote_by": getattr(quote, "latest_quote_by", None)
        or (quote.quote_data or {}).get("quote_generated_by"),
        "latest_cost_source": getattr(quote, "latest_cost_source", None)
        or (quote.quote_data or {}).get("cost_source"),
        "history_count": getattr(quote, "history_count", None),
        "pricing_status": getattr(quote, "pricing_status", None)
        or (quote.quote_data or {}).get("pricing_status", "unconfirmed"),
        "demand": quote.demand_name,
        "result": {
            key: value
            for key, value in quote.result.items()
            if key
            not in ("plans", "materials", "resources", "deleted", "reserved_references")
        },
    }


class QuoteConflict(ValueError):
    pass


def check_quote_version(quote, expected):
    if expected is not None and expected != quote.updated.isoformat():
        raise QuoteConflict("该报价已被其他操作更新，请刷新核对金额和交期后再提交")


def delivery_signature(result):
    """Compare customer-visible promises, excluding native temporary references."""
    return (
        bool(result.get("complete")),
        str(result.get("planned_quantity", "")),
        sorted(
            (str(row.get("quantity")), str(row.get("end")))
            for row in result.get("deliveries", [])
        ),
    )


def validate_confirmation(quote):
    if not quote.quote_enabled:
        raise ValueError("此订单已停用报价，不能确认")
    if quote.quote_data.get("quote_status") in ("expired", "rejected"):
        raise ValueError("报价已失效或已拒绝，请重新报价后确认")
    expiry = quote.quote_data.get("quote_valid_until")
    if expiry:
        try:
            expired = (
                datetime.strptime(expiry, "%Y-%m-%d").date() < timezone.now().date()
            )
        except (TypeError, ValueError):
            raise ValueError("报价有效期无效，请重新报价")
        if expired:
            raise ValueError("报价已超过有效期，请重新报价后确认")


def perform(
    database, action, values=None, identifier=None, actor=None, document_action=False
):
    if action not in ("save", "inquiry", "quote", "confirm", "cancel", "save_terms"):
        raise ValueError("无效操作")
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
            if (
                Task.objects.using(database)
                .filter(name="runplan", finished__isnull=True)
                .filter(Q(status="Waiting") | Q(processid__isnull=False))
                .exists()
            ):
                raise ValueError("计划任务正在等待或运行，请完成后再询期或报价")
            cursor.execute(
                "LOCK TABLE operationplan, operationplanmaterial, operationplanresource, demand, buffer IN SHARE ROW EXCLUSIVE MODE"
            )
        if identifier:
            quote = (
                DeliveryQuote.objects.using(database)
                .select_for_update()
                .get(pk=identifier)
            )
        else:
            if action in ("confirm", "cancel", "save_terms"):
                raise ValueError("请选择询期或报价记录")
            form = DeliveryQuoteForm(values)
            if not form.is_valid() or not form.validate_relations(database):
                raise ValueError(str(form.errors.as_text()))
            data = form.cleaned_data
            quote = DeliveryQuote(
                name=data["name"] or "订单交期询价",
                item_id=data["item"],
                location_id=data["location"],
                customer_id=data["customer"],
                quantity=data["quantity"],
                due=data["due"],
                description=data.get("description", ""),
                category=data.get("category", ""),
                subcategory=data.get("subcategory", ""),
                owner=data.get("owner", ""),
                priority=(
                    data.get("priority") if data.get("priority") is not None else 1000
                ),
                operation_id=data.get("operation") or None,
                minshipment=data.get("minshipment"),
                maxlateness=(
                    timedelta(days=float(data["maxlateness_days"]))
                    if data.get("maxlateness_days") is not None
                    else None
                ),
            )
            quote.demand_name = "CTP-" + quote.pk.hex
            quote.result = {"request_options": request_options(quote)}

        if identifier:
            check_quote_version(quote, (values or {}).get("version"))

        if (
            identifier
            and action in ("save", "inquiry", "quote")
            and values
            and "item" in values
        ):
            if quote.status not in ("inquiry", "quoted") or quote.document_id:
                raise ValueError("当前记录不能修改，请选择待处理的独立询价")
            form = DeliveryQuoteForm(values)
            if not form.is_valid() or not form.validate_relations(database):
                raise ValueError(form.errors.as_text())
            data = form.cleaned_data
            edits = {
                key: data.get(key, "")
                for key in ("name", "description", "category", "subcategory", "owner")
            }
            edits.update(
                item_id=data["item"],
                customer_id=data["customer"],
                location_id=data["location"],
                quantity=data["quantity"],
                due=data["due"],
                operation_id=data.get("operation") or None,
                priority=(
                    data.get("priority") if data.get("priority") is not None else 1000
                ),
                minshipment=data.get("minshipment"),
                maxlateness=(
                    timedelta(days=float(data["maxlateness_days"]))
                    if data.get("maxlateness_days") is not None
                    else None
                ),
            )
            edits["name"] = edits["name"] or quote.name
            changed = any(
                getattr(quote, key) != value
                for key, value in edits.items()
                if key != "name"
            )
            for key, value in edits.items():
                setattr(quote, key, value)
            if changed:
                quote.result = {}
                quote.quote_data = {}
                quote.status = "inquiry"

        if (
            quote.document_id
            and action in ("inquiry", "confirm", "cancel")
            and not document_action
        ):
            raise ValueError("此记录属于多行报价，请使用整单询期、整单确认或整单取消")

        def response_data():
            if quote.document_id and action != "inquiry":
                from .documents import refresh_document
                from .models import QuoteDocument

                document = (
                    QuoteDocument.objects.using(database)
                    .select_for_update()
                    .get(pk=quote.document_id)
                )
                refresh_document(database, document)
            from .listing import quote_query

            reported = quote_query(database, {}).filter(pk=quote.pk).first()
            return public_result(reported or quote)

        if action == "save":
            if quote.status not in ("inquiry", "quoted") or quote.document_id:
                raise ValueError("只能保存待处理的独立询价")
            quote.save(using=database)
            response = response_data()
            response["operation"] = "save"
            response["message"] = "询价已保存；尚未执行新的询期或报价。"
            return response

        if action == "save_terms":
            if quote.status in ("confirmed", "linked", "canceled"):
                raise ValueError("当前记录已结束或关联正式订单，不能修改报价条款")
            state = values.get("quote_status", "draft")
            if state not in ("draft", "confirmed", "expired", "rejected"):
                raise ValueError("无效报价状态")
            expiry = values.get("quote_valid_until", "")
            if expiry:
                try:
                    datetime.strptime(expiry, "%Y-%m-%d")
                except ValueError:
                    raise ValueError("报价有效期格式无效")
            enabled = values.get("quote_enabled", True)
            if not isinstance(enabled, bool):
                raise ValueError("启用报价必须为布尔值")
            quote.quote_enabled = enabled
            quote.quote_data = change_commercial_state(quote.quote_data, state, actor)
            quote.quote_data["quote_valid_until"] = expiry
            quote.save(using=database)
            if quote.demand_name:
                linked = (
                    Demand.objects.using(database)
                    .select_for_update()
                    .filter(pk=quote.demand_name)
                    .first()
                )
                if linked:
                    linked.quote = {
                        **(linked.quote or {}),
                        **{
                            key: quote.quote_data[key]
                            for key in (
                                "quote_status",
                                "quote_valid_until",
                                "submitted_at",
                                "submitted_by",
                                "quote_status_history",
                            )
                            if key in quote.quote_data
                        },
                    }
                    linked.quote_enabled = enabled
                    linked.save(
                        using=database, update_fields=["quote", "quote_enabled"]
                    )
            return response_data()
        if action == "quote":
            if quote.status in ("confirmed", "linked", "canceled"):
                raise ValueError(
                    "已确认、关联正式订单或取消的记录不能重复报价，请新建报价"
                )
            # Release a reservation made by the former CTP workflow before pricing.
            if quote.status == "reserved":
                released = native_calculate(database, quote, "cancel")
                persist_plan(database, released)
                Demand.objects.using(database).filter(
                    pk=quote.demand_name, status="quote"
                ).update(status="canceled")
                if (
                    quote.demand_name == "CTP-" + quote.pk.hex
                    and not OperationPlan.objects.using(database)
                    .filter(demand_id=quote.demand_name)
                    .exists()
                ):
                    Demand.objects.using(database).filter(
                        pk=quote.demand_name, status="canceled"
                    ).delete()
                quote.result.pop("reserved_references", None)
                transaction.on_commit(
                    lambda: refresh_running_cache(database), using=database
                )
            from .pricing import calculate_price

            priced = calculate_price(database, quote, actor=actor)
            for key in ("submitted_at", "submitted_by", "quote_status_history"):
                if key in (quote.quote_data or {}):
                    priced[key] = quote.quote_data[key]
            priced["quote_status"] = (quote.quote_data or {}).get(
                "quote_status", "draft"
            )
            quote.quote_data = change_commercial_state(priced, "draft", actor)
            if quote.status != "linked":
                quote.status = "quoted"
            quote.save(using=database)
            response = response_data()
            response["message"] = "金额报价已生成，未预留物料和产能。" + (
                "部分成本数据缺失，请检查报价明细中的提示。"
                if not quote.quote_data.get("cost_complete")
                else ""
            )
            return response
        if quote.status == "linked":
            raise ValueError("此记录关联已有销售订单，请在销售订单中处理履约状态")
        if quote.status == "confirmed":
            raise ValueError(
                "已确认的正式订单不能在此取消或重复询期，请使用销售订单管理"
            )
        if quote.status == "canceled":
            raise ValueError("已取消的记录不能再次执行")
        if action == "confirm":
            if quote.status != "quoted" or quote.quote_data.get("total_cost") is None:
                raise ValueError("请先生成金额报价，再确认转为正式订单")
            if quote.quote_data.get("cost_complete") is not True:
                raise ValueError("成本数据不完整，请补齐成本后重新报价再确认")
            validate_confirmation(quote)
            if not document_action:
                previous = quote.result or {}
                fresh = native_calculate(database, quote, "inquiry")
                fresh["checked_at"] = timezone.now().isoformat()
                fresh["request_options"] = request_options(quote)
                quote.result = fresh
                quote.save(using=database, update_fields=["result", "updated"])
                if not fresh.get("complete") or delivery_signature(
                    previous
                ) != delivery_signature(fresh):
                    response = response_data()
                    response["operation"] = "inquiry"
                    response["review_required"] = True
                    response["message"] = (
                        "确认前复核发现当前无法完整交付，请查看交期分析；尚未生成正式订单。"
                        if not fresh.get("complete")
                        else "确认前复核的交付结果已更新，请查看交期分析；核对后再次点击确认当前订单。"
                    )
                    return response
            from .models import QuoteCostSnapshot
            from .history import update_snapshot_status

            try:
                snapshot = (
                    QuoteCostSnapshot.objects.using(database)
                    .select_for_update()
                    .get(pk=quote.quote_data.get("cost_snapshot_id"), quote_id=quote.pk)
                )
            except (QuoteCostSnapshot.DoesNotExist, ValidationError):
                raise ValueError("缺少当前报价成本快照，请重新报价后再确认")
            update_snapshot_status(database, snapshot, "confirmed", actor)
            quote.quote_data = {**quote.quote_data, "pricing_status": "confirmed"}
            fields = dict(
                description=quote.description,
                category=quote.category or None,
                subcategory=quote.subcategory or None,
                owner=(
                    ("QD-" + quote.document_id.hex)
                    if quote.document_id
                    else (quote.owner or None)
                ),
                policy="alltogether" if quote.document_id else "independent",
                operation_id=quote.operation_id,
                minshipment=quote.minshipment,
                maxlateness=quote.maxlateness,
                item_id=quote.item_id,
                location_id=quote.location_id,
                customer_id=quote.customer_id,
                quantity=quote.quantity,
                due=quote.due,
                status="open",
                quote_enabled=quote.quote_enabled,
                priority=quote.priority,
                quote={**quote.quote_data, "quote_status": "confirmed"},
            )
            existing = (
                Demand.objects.using(database)
                .select_for_update()
                .filter(pk=quote.demand_name)
                .first()
            )
            if existing and existing.status != "canceled":
                raise ValueError("关联订单已存在，请刷新核对，不能重复创建")
            if existing:
                for key, value in fields.items():
                    setattr(existing, key, value)
                existing.save(using=database)
            else:
                Demand.objects.using(database).create(name=quote.demand_name, **fields)
            quote.quote_data = change_commercial_state(
                quote.quote_data, "confirmed", actor
            )
            quote.status = "confirmed"
            quote.save(using=database)
            if not document_action:
                transaction.on_commit(
                    lambda: refresh_running_cache(database), using=database
                )
            response = response_data()
            response["message"] = (
                "已转为正式销售订单；请通过生成供应计划和排产处理，不自动预留资源。"
            )
            return response
        if action == "cancel":
            if quote.status == "reserved":
                result = native_calculate(database, quote, "cancel")
                persist_plan(database, result)
                transaction.on_commit(
                    lambda: refresh_running_cache(database), using=database
                )
                Demand.objects.using(database).filter(
                    pk=quote.demand_name, status="quote"
                ).update(status="canceled")
            quote.status = "canceled"
            quote.save(using=database)
            return response_data()
        if quote.status == "reserved":
            raise ValueError("旧预留记录请先重新报价以释放资源")
        result = native_calculate(database, quote, "inquiry")
        result["request_options"] = request_options(quote)
        result["checked_at"] = timezone.now().isoformat()
        quote.result = result
        if quote.status != "quoted":
            quote.status = "inquiry"
        quote.save(using=database)
        response = response_data()
        response["operation"] = "inquiry"
        response["message"] = (
            "询期已完成：本次仅更新交期试算结果，未计算或修改报价金额，未预留物料和产能。"
        )
        return response
