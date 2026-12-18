"""Scenario data and persistence for the native similar-order calibrator.

Python neither scores samples nor computes monetary corrections.
"""

import copy
import hashlib
import json
import subprocess
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from django.core import signing
from django.db import connections, transaction
from django.db.models import Subquery
from django.utils import timezone
from ccAPPSdb.common.models import Parameter
from .models import DeliveryQuote, QuoteCostSnapshot
from .ctp import validate_confirmation, public_result
from .listing import quote_query


def _request(database, quote, lock=False):
    if quote.status not in ("inquiry", "quoted") or quote.document_id:
        raise ValueError("请选择待处理的独立询价进行历史修正")
    validate_confirmation(quote)
    if quote.quote_data.get("referenced_snapshot_id"):
        raise ValueError("当前金额来自历史直接引用，请先点击报价生成当前BOM成本")
    identifier = quote.quote_data.get(
        "similarity_base_snapshot_id"
    ) or quote.quote_data.get("cost_snapshot_id")
    if not identifier:
        raise ValueError("请先点击报价生成当前BOM成本，再进行历史修正")
    try:
        base = QuoteCostSnapshot.objects.using(database).get(
            pk=identifier, quote_id=quote.pk
        )
    except QuoteCostSnapshot.DoesNotExist:
        raise ValueError("缺少基础成本快照，请先重新报价")
    inputs = copy.deepcopy(base.input_data)
    context = inputs.setdefault("quote_context", {})
    # Early snapshots can lack context, but a price must match the current request.
    if (
        inputs.get("item") != quote.item_id
        or inputs.get("location") != quote.location_id
        or (inputs.get("operation") or "") != (quote.operation_id or "")
        or Decimal(str(inputs.get("quantity", 0))) != quote.quantity
        or context.get("customer", quote.customer_id) != quote.customer_id
    ):
        raise ValueError("订单信息已变化，请先重新报价")
    context.setdefault("customer", quote.customer_id)
    policy = {
        key: Parameter.getValue("quote.similarity_" + key, database, default)
        for key, default in {
            "min_samples": "3",
            "max_samples": "20",
            "max_age_days": "730",
            "max_quantity_ratio": "4",
            "max_adjustment_pct": "15",
        }.items()
    }
    try:
        window = int(policy["max_age_days"])
        if not 1 <= window <= 3650:
            raise ValueError()
    except (ValueError, TypeError):
        raise ValueError("quote.similarity_max_age_days 必须为1至3650天")
    now = timezone.now()
    eligible = (
        QuoteCostSnapshot.objects.using(database)
        .filter(
            status="confirmed",
            result__cost_complete=True,
            input_data__item=quote.item_id,
            created__gte=now - timedelta(days=window),
        )
        .exclude(quote_id=quote.pk)
        .exclude(
            quote_id__in=DeliveryQuote.objects.using(database)
            .filter(status="canceled")
            .values("pk")
        )
        .exclude(input_data__has_key="referenced_snapshot_id")
        .exclude(result__has_key="adjustment_method")
        .exclude(result__has_key="referenced_snapshot_id")
    )
    # One latest confirmed original version per independent order, not one vote per revision.
    latest = (
        eligible.order_by("quote_id", "-created", "-id")
        .distinct("quote_id")
        .values("pk")
    )
    candidates = (
        QuoteCostSnapshot.objects.using(database)
        .filter(pk__in=Subquery(latest))
        .order_by("-created", "-id")
    )
    if lock:
        candidates = candidates.select_for_update()
    # Project comparison features only; do not load/copy hundreds of full BOM models.
    input_keys = [
        "item",
        "location",
        "operation",
        "quantity",
        "settings",
        "quote_context",
    ]
    price_keys = ["total_cost", "cost_total", "cost_complete", "calculation_method"]
    candidates = candidates.values(
        "pk",
        "quote_id",
        "created",
        "confirmed_at",
        "status",
        "source",
        *["input_data__" + key for key in input_keys],
        *["result__" + key for key in price_keys],
    )
    samples = []
    for row in candidates[:500]:
        features = {key: row["input_data__" + key] for key in input_keys}
        samples.append(
            {
                "id": str(row["pk"]),
                "quote_id": str(row["quote_id"]),
                "name": (features.get("quote_context") or {}).get("name", "历史订单"),
                "at": row["created"].isoformat(),
                "confirmed_at": (
                    row["confirmed_at"].isoformat() if row["confirmed_at"] else None
                ),
                "status": row["status"],
                "source": row["source"],
                "price": {key: row["result__" + key] for key in price_keys},
                "input": features,
            }
        )
    return {
        "action": "similar_orders",
        "as_of": now.date().isoformat(),
        "policy": policy,
        "current_version": quote.updated.isoformat(),
        "base": {
            "quote_id": str(quote.pk),
            "snapshot_id": str(base.pk),
            "source": base.source,
            "price": base.result,
            "input": {key: inputs.get(key) for key in input_keys},
            "current_total": quote.quote_data.get("total_cost"),
        },
        "samples": samples,
    }


def _digest(payload):
    return hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


def _compute(payload):
    try:
        process = subprocess.run(
            [str(Path(__file__).resolve().parents[2] / "bin/ccapps-quote-cost")],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("相似订单计算超时，当前报价未修改")
    if process.returncode:
        raise ValueError("历史修正计算失败：" + process.stderr.strip()[:500])
    return json.loads(process.stdout)


def preview_adjustment(database, identifier):
    quote = DeliveryQuote.objects.using(database).get(pk=identifier)
    payload = _request(database, quote)
    result = _compute(payload)
    if result["available"]:
        result["token"] = signing.dumps(
            {
                "database": database,
                "quote_id": str(quote.pk),
                "digest": _digest(payload),
            },
            salt="quote.similarity",
        )
    return result


def apply_adjustment(database, identifier, token, actor):
    try:
        approval = signing.loads(token or "", salt="quote.similarity", max_age=900)
    except (signing.BadSignature, TypeError):
        raise ValueError("修正预览已失效，请重新计算")
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        quote = (
            DeliveryQuote.objects.using(database).select_for_update().get(pk=identifier)
        )
        payload = _request(database, quote, lock=True)
        if approval != {
            "database": database,
            "quote_id": str(quote.pk),
            "digest": _digest(payload),
        }:
            raise ValueError("当前报价、参数或历史样本已变化，请重新预览修正")
        proposal = _compute(payload)
        if not proposal["available"]:
            raise ValueError(proposal["reason"])
        stable = copy.deepcopy(payload)
        stable.pop("current_version")
        stable["base"].pop("current_total", None)
        signature = _digest(stable)
        if quote.quote_data.get("similarity_signature") == signature:
            result = public_result(quote_query(database, {}).get(pk=quote.pk))
            result["message"] = "相同历史样本的修正已应用，未重复生成版本。"
            return result
        price = proposal.pop("price")
        now = timezone.now()
        price.update(
            pricing_status="unconfirmed",
            quote_status="draft",
            quote_generated_at=now.isoformat(),
            quote_generated_by=actor,
            similarity_base_snapshot_id=payload["base"]["snapshot_id"],
            similarity_signature=signature,
            similarity_adjustment=proposal,
        )
        snapshot_inputs = copy.deepcopy(
            QuoteCostSnapshot.objects.using(database)
            .get(pk=payload["base"]["snapshot_id"], quote_id=quote.pk)
            .input_data
        )
        snapshot_inputs["quote_context"] = {
            "name": quote.name,
            "customer": quote.customer_id,
            "due": quote.due.isoformat(),
        }
        snapshot_inputs["similarity_evidence"] = payload
        snapshot = QuoteCostSnapshot.objects.using(database).create(
            quote_id=quote.pk,
            actor=actor,
            source=payload["base"]["source"],
            input_data=snapshot_inputs,
            result=price,
        )
        price["cost_snapshot_id"] = str(snapshot.pk)
        quote.quote_data = price
        quote.status = "quoted"
        quote.save(using=database)
        result = public_result(quote_query(database, {}).get(pk=quote.pk))
        result["message"] = (
            "相似订单修正已应用，已保存样本及权重，新报价为未确认。交期试算结果未改变。"
        )
        return result
