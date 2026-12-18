"""Scenario-scoped database paging, filtering and sorting for quotations."""

from django.db.models import (
    Q,
    F,
    Case,
    When,
    Value,
    IntegerField,
    DecimalField,
    TextField,
    OuterRef,
    Subquery,
    Count,
)
from django.db.models.functions import Cast, Coalesce
from django.db.models.fields.json import KeyTextTransform
from .models import DeliveryQuote, QuoteCostSnapshot
from .identity import parse_quote_number


def quote_query(database, params):
    snapshots = QuoteCostSnapshot.objects.using(database).filter(
        quote_id=OuterRef("pk")
    )
    counts = (
        snapshots.order_by()
        .values("quote_id")
        .annotate(total=Count("id"))
        .values("total")
    )
    current = snapshots.annotate(_text_id=Cast("id", TextField())).filter(
        _text_id=OuterRef("_current_snapshot_id")
    )
    query = (
        DeliveryQuote.objects.using(database)
        .annotate(
            _current_snapshot_id=KeyTextTransform("cost_snapshot_id", "quote_data")
        )
        .annotate(
            pricing_status=Coalesce(
                Subquery(current.values("status")[:1]),
                Value("unconfirmed"),
                output_field=TextField(),
            ),
            latest_quote_at=Subquery(snapshots.values("created")[:1]),
            latest_quote_by=Subquery(snapshots.values("actor")[:1]),
            latest_cost_source=Subquery(snapshots.values("source")[:1]),
            history_count=Coalesce(Subquery(counts), Value(0)),
        )
    )
    text = params.get("q", "").strip()[:300]
    from .filters import apply_filters

    query = apply_filters(query, params.get("filters"))
    if text:
        identifier = parse_quote_number(text)
        query = query.filter(
            Q(name__icontains=text)
            | Q(item__name__icontains=text)
            | Q(customer__name__icontains=text)
            | Q(description__icontains=text)
            | (Q(pk=identifier) if identifier else Q(pk__in=[]))
        )
    scope = params.get("scope", "all")
    if scope == "active":
        query = query.filter(status__in=["inquiry", "quoted"])
    elif scope in ("confirmed", "canceled"):
        query = query.filter(status=scope)
    elif scope != "all":
        raise ValueError("无效记录范围")
    key = params.get("sort", "name")
    direct = {
        "created",
        "name",
        "item",
        "customer",
        "location",
        "quantity",
        "due",
        "status",
        "owner",
        "description",
        "category",
        "subcategory",
        "priority",
        "operation",
        "minshipment",
        "quote_enabled",
        "pricing_status",
        "latest_quote_at",
        "latest_quote_by",
        "latest_cost_source",
        "history_count",
    }
    money = {
        "total_cost",
        "total_with_tax",
        "material_cost",
        "scrap_cost",
        "resource_cost",
        "operation_cost",
        "overhead_cost",
        "transport_cost",
        "profit_amount",
        "discount_amount",
    }
    if key == "number":
        field = "id"
    elif key in direct:
        field = (
            key + "_id" if key in ("item", "customer", "location", "operation") else key
        )
    elif key == "maxlateness_days":
        field = "maxlateness"
    elif key == "inquiry_status":
        query = query.annotate(
            _sort=Case(
                When(result__has_key="planned_quantity", then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        field = "_sort"
    elif key.startswith("quote_") and key[6:] in money:
        query = query.annotate(
            _sort=Cast(
                KeyTextTransform(key[6:], "quote_data"),
                DecimalField(max_digits=30, decimal_places=8),
            )
        )
        field = "_sort"
    elif key in ("quote_quote_status", "quote_quote_valid_until"):
        query = query.annotate(
            _sort=Coalesce(
                KeyTextTransform(key[6:], "quote_data"),
                Value("draft" if key == "quote_quote_status" else ""),
                output_field=TextField(),
            )
        )
        field = "_sort"
    else:
        raise ValueError("无效排序字段")
    direction = params.get("direction", "asc")
    if direction not in ("asc", "desc"):
        raise ValueError("无效排序方向")
    order = (
        F(field).asc(nulls_last=True)
        if direction == "asc"
        else F(field).desc(nulls_last=True)
    )
    return query.order_by(order, "id")


def quote_page(database, params):
    from .ctp import public_result

    query = quote_query(database, params)
    try:
        size = max(1, min(100, int(params.get("page_size", "8"))))
        page = max(1, int(params.get("page", "1")))
    except (ValueError, TypeError):
        raise ValueError("页码和每页数量必须是整数")
    count = query.count()
    pages = max(1, (count + size - 1) // size)
    page = min(page, pages)
    if params.get("select") == "1":
        return {"records": [public_result(row) for row in query[:50]], "count": count}
    return {
        "records": [
            public_result(row) for row in query[(page - 1) * size : page * size]
        ],
        "count": count,
        "page": page,
        "pages": pages,
    }
