"""Validated jqGrid filter expressions for the quotation list."""

import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from django.db.models import Q, TextField, Value
from django.db.models.functions import Cast, Concat, Replace, Upper

FIELDS = {
    "number": ("_number", "text"),
    "name": ("name", "text"),
    "item": ("item_id", "text"),
    "customer": ("customer_id", "text"),
    "location": ("location_id", "text"),
    "owner": ("owner", "text"),
    "description": ("description", "text"),
    "category": ("category", "text"),
    "quantity": ("quantity", "number"),
    "priority": ("priority", "number"),
    "due": ("due", "date"),
    "pricing_status": ("pricing_status", "text"),
    "quote_total_cost": ("_net", "number"),
    "quote_total_with_tax": ("_gross", "number"),
}


def filter_expression(raw):
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        raise ValueError("筛选条件格式无效")
    count = 0

    def group(node, depth=0):
        nonlocal count
        if (
            depth > 4
            or not isinstance(node, dict)
            or node.get("groupOp", "AND") not in ("AND", "OR")
        ):
            raise ValueError("筛选条件分组无效或层级过多")
        rules, groups = node.get("rules", []), node.get("groups", [])
        if not isinstance(rules, list) or not isinstance(groups, list):
            raise ValueError("筛选条件格式无效")
        parts = []
        for rule in rules:
            count += 1
            if (
                count > 30
                or not isinstance(rule, dict)
                or not isinstance(rule.get("field"), str)
                or rule.get("field") not in FIELDS
            ):
                raise ValueError("筛选字段无效或条件超过30条")
            field, kind = FIELDS[rule["field"]]
            op, data = rule.get("op"), rule.get("data", "")
            if not isinstance(data, (str, int, float)) or len(str(data)) > 300:
                raise ValueError("筛选值无效")
            data = str(data)
            if op in ("nu", "nn"):
                part = Q(**{field + "__isnull": op == "nu"})
            else:
                if kind == "number":
                    try:
                        data = Decimal(data)
                        if not data.is_finite():
                            raise InvalidOperation
                    except InvalidOperation:
                        raise ValueError("数量和金额筛选值必须为有效数字")
                elif kind == "date":
                    try:
                        date_only = len(data) == 10
                        data = datetime.fromisoformat(data)
                        if date_only:
                            field += "__date"
                            data = data.date()
                    except ValueError:
                        raise ValueError(
                            "日期筛选值格式无效，请使用 YYYY-MM-DD 或日期时间"
                        )
                lookups = {
                    "eq": "iexact" if kind == "text" else "exact",
                    "ne": "iexact" if kind == "text" else "exact",
                    "lt": "lt",
                    "le": "lte",
                    "gt": "gt",
                    "ge": "gte",
                }
                if kind == "text":
                    lookups.update(
                        cn="icontains",
                        nc="icontains",
                        bw="istartswith",
                        bn="istartswith",
                        ew="iendswith",
                        en="iendswith",
                    )
                if op not in lookups:
                    raise ValueError("该字段不支持所选筛选条件")
                part = Q(**{field + "__" + lookups[op]: data})
                if op in ("ne", "nc", "bn", "en"):
                    part = ~part
            parts.append(part)
        if len(groups) > 30:
            raise ValueError("筛选分组过多")
        for child in groups:
            if not isinstance(child, dict):
                raise ValueError("筛选分组格式无效")
            part = group(child, depth + 1)
            if part:
                parts.append(part)
        result = parts[0] if parts else Q()
        for part in parts[1:]:
            result = result | part if node.get("groupOp") == "OR" else result & part
        return result

    return group(value)


def apply_filters(query, raw):
    if not raw:
        return query
    if len(raw) > 20000:
        raise ValueError("筛选条件过长")
    from django.db.models import DecimalField
    from django.db.models.fields.json import KeyTextTransform

    return query.annotate(
        _number=Concat(
            Value("Q-"),
            Upper(
                Replace(
                    Cast("id", TextField()),
                    Value("-"),
                    Value(""),
                    output_field=TextField(),
                )
            ),
            output_field=TextField(),
        ),
        _net=Cast(
            KeyTextTransform("total_cost", "quote_data"),
            DecimalField(max_digits=30, decimal_places=8),
        ),
        _gross=Cast(
            KeyTextTransform("total_with_tax", "quote_data"),
            DecimalField(max_digits=30, decimal_places=8),
        ),
    ).filter(filter_expression(raw))
