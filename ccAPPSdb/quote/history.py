"""Read-only cost history reports from immutable pricing snapshots."""

import csv
from django.http import StreamingHttpResponse
from .models import QuoteCostSnapshot
from .identity import quote_number

SOURCE_LABELS = {
    "demo": "演示费率",
    "actual": "实际成本",
    "unspecified": "未标注，请核对",
}


def history_record(snapshot):
    context = snapshot.input_data.get("quote_context", {})
    return {
        "id": str(snapshot.pk),
        "quote_id": str(snapshot.quote_id),
        "number": quote_number(snapshot.quote_id),
        "name": context.get("name", ""),
        "item": snapshot.input_data.get("item", ""),
        "customer": context.get("customer", ""),
        "location": snapshot.input_data.get("location", ""),
        "quantity": snapshot.input_data.get("quantity"),
        "due": context.get("due", ""),
        "at": snapshot.created.isoformat(),
        "by": snapshot.actor,
        "source": snapshot.source,
        "price": snapshot.result,
        "status": snapshot.status,
        "confirmed_at": (
            snapshot.confirmed_at.isoformat() if snapshot.confirmed_at else None
        ),
        "confirmed_by": snapshot.confirmed_by,
    }


def history_export(database, identifier):
    class Echo:
        def write(self, value):
            return value

    writer = csv.writer(Echo())
    fields = [
        "material_cost",
        "scrap_cost",
        "resource_cost",
        "operation_cost",
        "overhead_cost",
        "transport_cost",
        "profit_amount",
        "discount_amount",
        "tax_amount",
    ]
    headers = [
        "报价编号",
        "报价记录编号",
        "订单编号",
        "订单名称",
        "物料",
        "客户",
        "地点",
        "数量",
        "需求日期",
        "报价时间",
        "操作人",
        "成本来源",
        "未税报价金额",
        "含税报价金额",
        "材料成本",
        "损耗成本",
        "资源成本",
        "工艺成本",
        "间接费用",
        "运输成本",
        "利润",
        "折扣金额",
        "税额",
        "报价状态",
        "确认时间",
        "确认人",
    ]

    def safe(value):
        text = "" if value is None else str(value)
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text

    def generate():
        yield "\ufeff"
        yield writer.writerow(headers)
        for snapshot in (
            QuoteCostSnapshot.objects.using(database)
            .filter(quote_id=identifier)
            .iterator(chunk_size=100)
        ):
            row = history_record(snapshot)
            price = row["price"]
            values = [
                row[key]
                for key in (
                    "number",
                    "id",
                    "quote_id",
                    "name",
                    "item",
                    "customer",
                    "location",
                    "quantity",
                    "due",
                    "at",
                    "by",
                )
            ]
            values += [
                SOURCE_LABELS.get(row["source"], "未记录来源"),
                price.get("total_cost"),
                price.get("total_with_tax"),
            ]
            values += [price.get(key) for key in fields]
            values += [
                "已确认" if snapshot.status == "confirmed" else "未确认",
                row["confirmed_at"],
                row["confirmed_by"],
            ]
            yield writer.writerow([safe(value) for value in values])

    response = StreamingHttpResponse(generate(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="quote-history.csv"'
    return response


def update_snapshot_status(database, snapshot, state, actor):
    """Change approval metadata while keeping the numeric snapshot immutable."""
    from django.utils import timezone

    if snapshot.status == state:
        return
    now = timezone.now()
    snapshot.status_history = [
        *snapshot.status_history,
        {
            "from": snapshot.status,
            "to": state,
            "at": now.isoformat(),
            "by": actor or "系统",
        },
    ]
    snapshot.status = state
    snapshot.confirmed_at = now if state == "confirmed" else None
    snapshot.confirmed_by = (actor or "系统") if state == "confirmed" else ""
    snapshot.save(
        using=database,
        update_fields=["status", "status_history", "confirmed_at", "confirmed_by"],
    )


def history_action(
    database, identifier, snapshot_id, action, actor, state=None, version=None
):
    """Maintain version approval and reuse its exact frozen amounts; no costing."""
    import uuid
    import copy
    from decimal import Decimal, InvalidOperation
    from django.db import transaction, connections
    from django.utils import timezone
    from .models import DeliveryQuote
    from .ctp import public_result, validate_confirmation, check_quote_version
    from .listing import quote_query

    try:
        identifier, snapshot_id = uuid.UUID(str(identifier)), uuid.UUID(
            str(snapshot_id)
        )
    except (ValueError, TypeError, AttributeError):
        raise ValueError("订单或历史报价编号无效")
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        quote = (
            DeliveryQuote.objects.using(database).select_for_update().get(pk=identifier)
        )
        check_quote_version(quote, version)
        try:
            snapshot = (
                QuoteCostSnapshot.objects.using(database)
                .select_for_update()
                .get(pk=snapshot_id)
            )
        except QuoteCostSnapshot.DoesNotExist:
            raise ValueError("历史报价不存在")
        if action == "history_status":
            if snapshot.quote_id != quote.pk or state not in (
                "confirmed",
                "unconfirmed",
            ):
                raise ValueError("历史报价归属或状态无效")
            if state == "confirmed" and (
                snapshot.result.get("cost_complete") is not True
                or snapshot.result.get("total_cost") is None
            ):
                raise ValueError("成本数据不完整，请补齐并重新报价后确认")
            if quote.status == "canceled" and state == "confirmed":
                raise ValueError("已取消的询价不能再确认报价")
            if (
                quote.status in ("confirmed", "linked")
                and state == "unconfirmed"
                and quote.quote_data.get("cost_snapshot_id") == str(snapshot.pk)
            ):
                raise ValueError("正式订单采用的报价不能撤回确认，请在销售订单中处理")
            update_snapshot_status(database, snapshot, state, actor)
            if quote.quote_data.get("cost_snapshot_id") == str(snapshot.pk):
                quote.quote_data = {**quote.quote_data, "pricing_status": state}
                quote.save(using=database, update_fields=["quote_data", "updated"])
        elif action == "reference_history":
            if quote.status not in ("inquiry", "quoted") or quote.document_id:
                raise ValueError("只能为待处理的独立询价引用历史报价")
            if snapshot.status != "confirmed":
                raise ValueError("仅允许引用已确认的历史报价")
            if (
                snapshot.result.get("cost_complete") is not True
                or snapshot.result.get("total_cost") is None
            ):
                raise ValueError("历史报价成本不完整，不能引用")
            source = snapshot.input_data
            context = source.get("quote_context", {})
            try:
                same_quantity = Decimal(str(source.get("quantity"))) == quote.quantity
            except (InvalidOperation, TypeError, ValueError):
                same_quantity = False
            if (
                source.get("item") != quote.item_id
                or source.get("location") != quote.location_id
                or context.get("customer") != quote.customer_id
                or not same_quantity
                or (source.get("operation") or "") != (quote.operation_id or "")
            ):
                raise ValueError(
                    "历史报价的物料、客户、地点、数量或交付操作与当前询价不一致，请重新报价"
                )
            # Preserve validity instead of silently extending an old commercial offer.
            old_price = quote.quote_data
            quote.quote_data = snapshot.result
            validate_confirmation(quote)
            quote.quote_data = old_price
            now = timezone.now()
            price = copy.deepcopy(snapshot.result)
            price.update(
                pricing_status="unconfirmed",
                quote_status="draft",
                quote_generated_at=now.isoformat(),
                quote_generated_by=actor,
                referenced_snapshot_id=str(snapshot.pk),
                referenced_quote_id=str(snapshot.quote_id),
            )
            inputs = copy.deepcopy(source)
            inputs["quote_context"] = {
                "name": quote.name,
                "customer": quote.customer_id,
                "due": quote.due.isoformat(),
            }
            inputs["referenced_snapshot_id"] = str(snapshot.pk)
            copied = QuoteCostSnapshot.objects.using(database).create(
                quote_id=quote.pk,
                actor=actor,
                source=snapshot.source,
                input_data=inputs,
                result=price,
            )
            price["cost_snapshot_id"] = str(copied.pk)
            quote.quote_data = price
            quote.status = "quoted"
            quote.result = {}  # Financial reuse never reuses an old delivery promise.
            quote.save(using=database)
        else:
            raise ValueError("无效历史报价操作")
        return public_result(quote_query(database, {}).get(pk=quote.pk))


def reference_candidates(database, quote, include_own=False):
    """Approved matching offers from other orders; quantities must match exactly."""
    from django.db.models import DecimalField
    from django.db.models.fields.json import KeyTextTransform
    from django.db.models.functions import Cast

    matches = (
        QuoteCostSnapshot.objects.using(database)
        .filter(
            status="confirmed",
            result__cost_complete=True,
            input_data__item=quote.item_id,
            input_data__location=quote.location_id,
            input_data__quote_context__customer=quote.customer_id,
            input_data__operation=quote.operation_id or "",
        )
        .annotate(
            _quantity=Cast(
                KeyTextTransform("quantity", "input_data"),
                DecimalField(max_digits=20, decimal_places=8),
            )
        )
        .filter(_quantity=quote.quantity)
    )
    if not include_own:
        matches = matches.exclude(quote_id=quote.pk)
    return [history_record(snapshot) for snapshot in matches[:20]]
