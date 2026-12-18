"""Read scenario master data and invoke the pure C++ commercial cost engine."""

import json
import subprocess
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from django.db.models import Q
from django.utils import timezone
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.input.models import (
    Item,
    Resource,
    ItemSupplier,
    ItemDistribution,
    Customer,
)
from ccAPPSdb.input.models.operation import (
    Operation,
    OperationMaterial,
    OperationResource,
    SubOperation,
)


def calculate_price(database, quote, actor=None):
    from .ctp import validate_delivery_operation

    validate_delivery_operation(
        database, quote.item_id, quote.location_id, quote.operation_id
    )
    date = quote.due
    effective = (Q(effective_start__isnull=True) | Q(effective_start__lte=date)) & (
        Q(effective_end__isnull=True) | Q(effective_end__gt=date)
    )

    def rows(model, fields, active=False):
        query = model.objects.using(database)
        if active:
            query = query.filter(effective)
        return list(query.order_by("pk").values(*fields))

    customer = Customer.objects.using(database).get(pk=quote.customer_id)

    def parameter(key, default):
        return Parameter.getValue("quote." + key, database, default)

    def encode(value):
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, timedelta):
            return value.total_seconds()
        raise TypeError(type(value).__name__)

    payload = {
        "item": quote.item_id,
        "location": quote.location_id,
        "operation": quote.operation_id or "",
        "quantity": str(quote.quantity),
        "settings": {
            "supplier_selection": parameter("supplier_selection", "priority"),
            "batch_cost_allocation": parameter(
                "batch_cost_allocation", "inventory_credit"
            ),
            "scrap_rate": parameter("material_scrap_rate", "0"),
            "overhead_rate": parameter("overhead_rate", "0"),
            "margin_rate": (
                str(customer.margin_rate)
                if customer.margin_rate is not None
                else parameter("profit_margin", "0")
            ),
            "discount_rate": (
                str(customer.discount_rate)
                if customer.discount_rate is not None
                else "0"
            ),
            "tax_rate": parameter("tax_rate", "0"),
            "rounding_precision": parameter("rounding_precision", "2"),
            "rounding_increment": parameter("rounding_increment", "0.01"),
            "operation_cost_includes_resources": parameter(
                "operation_cost_includes_resources", "false"
            ).lower()
            == "true",
        },
        "items": rows(Item, ["name", "owner_id", "cost", "scrap_rate"]),
        "operations": rows(
            Operation,
            [
                "name",
                "item_id",
                "location_id",
                "owner_id",
                "type",
                "priority",
                "cost",
                "duration",
                "duration_per",
                "sizeminimum",
                "sizemultiple",
            ],
            True,
        ),
        "suboperations": rows(
            SubOperation, ["operation_id", "suboperation_id", "priority"], True
        ),
        "flows": rows(
            OperationMaterial,
            [
                "id",
                "name",
                "operation_id",
                "item_id",
                "quantity",
                "quantity_fixed",
                "priority",
            ],
            True,
        ),
        "loads": rows(
            OperationResource,
            ["id", "name", "operation_id", "resource_id", "quantity", "priority"],
            True,
        ),
        "resources": rows(Resource, ["name", "cost"]),
        "distributions": rows(
            ItemDistribution,
            [
                "item_id",
                "location_id",
                "origin_id",
                "cost",
                "priority",
                "sizeminimum",
                "sizemultiple",
            ],
            True,
        ),
        "suppliers": rows(
            ItemSupplier,
            [
                "item_id",
                "location_id",
                "supplier_id",
                "cost",
                "transport_cost_per_unit",
                "priority",
                "sizeminimum",
                "sizemultiple",
            ],
            True,
        ),
    }
    root = Path(__file__).resolve().parents[2]
    executable = root / "bin" / "ccapps-quote-cost"
    if not executable.is_file():
        raise ValueError("C++报价引擎尚未安装，请构建 quote-cost 目标")
    try:
        process = subprocess.run(
            [str(executable)],
            input=json.dumps(payload, default=encode),
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("金额报价计算超时，已有订单及计划未修改")
    if process.returncode:
        raise ValueError("金额报价计算失败：" + process.stderr.strip()[:500])
    result = json.loads(process.stdout)
    now = timezone.now()
    result.update(
        quote_status="draft",
        quote_generated_at=now.isoformat(),
        quote_valid_until=(now + timedelta(days=int(parameter("validity_days", "30"))))
        .date()
        .isoformat(),
    )
    from .models import QuoteCostSnapshot

    # 报价统一使用当前场景主数据和参数；来源字段仅兼容历史快照结构。
    source = "unspecified"
    result["pricing_status"] = "unconfirmed"
    result["cost_source"] = source
    result["quote_generated_by"] = actor or "系统"
    normalized = json.loads(json.dumps(payload, default=encode))
    normalized["quote_context"] = {
        "name": quote.name,
        "customer": quote.customer_id,
        "due": quote.due.isoformat(),
    }
    snapshot = QuoteCostSnapshot.objects.using(database).create(
        quote_id=quote.pk,
        actor=actor or "系统",
        source=source,
        input_data=normalized,
        result=result,
    )
    result["cost_snapshot_id"] = str(snapshot.pk)
    return result
