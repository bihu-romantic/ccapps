"""Inventory policy helpers.

Core SS / ROQ / demand-stat math lives in the C++ extension
(`ccAPPS.inventory_policy_calculate`, `ccAPPS.inventory_demand_stats`).
This module keeps segment DSL validation and a thin Python facade.
"""

import math
import operator
import re

DEFAULTS = {
    "replenishment_mode": 0.0,
    "distribution_source": 0.0,
    "order_minimum": 0.0,
    "order_multiple": 0.0,
    "storage_capacity": 0.0,
    "service_level": 95.0,
    "leadtime_days": None,
    "leadtime_deviation": 0.0,
    "demand_deviation": None,
    "ss_min_qty": None,
    "ss_max_qty": None,
    "ss_min_poc": None,
    "ss_max_poc": None,
    "roq_min_qty": None,
    "roq_max_qty": None,
    "roq_min_poc": None,
    "roq_max_poc": None,
    "fixed_order_cost": 20.0,
    "holding_cost": 0.05,
    "do_not_stock": 0.0,
}
FIELDS = {
    f"{entity}.{field}"
    for entity in ("item", "location")
    for field in ("name", "category", "subcategory", "cost", "description")
}
FIELDS.remove("location.cost")
CLAUSE = re.compile(
    r"\s*(item|location)\.(\w+)\s*(<=|>=|!=|<>|=|<|>|like\b)\s*"
    r"('(?:[^']|'')*'|[-+]?\d+(?:\.\d+)?)\s*",
    re.I,
)


def compile_segment(query):
    """Restricted SQL-like AND predicates. Never execute user-provided SQL."""
    clauses, pos = [], 0
    while pos < len(query):
        match = CLAUSE.match(query, pos)
        if not match:
            raise ValueError("分组仅支持白名单字段比较、LIKE及AND连接")
        entity, field, op, raw = match.groups()
        key = f"{entity.lower()}.{field.lower()}"
        if key not in FIELDS:
            raise ValueError(f"分组字段不支持：{key}")
        value = raw[1:-1].replace("''", "'") if raw.startswith("'") else float(raw)
        clauses.append((key, op.lower(), value))
        pos = match.end()
        if pos == len(query):
            break
        conjunction = re.match(r"and\s+", query[pos:], re.I)
        if not conjunction:
            raise ValueError("分组仅支持AND连接，禁止SQL函数或其他表达式")
        pos += conjunction.end()
        if pos == len(query):
            raise ValueError("AND之后缺少条件")
    if not clauses:
        raise ValueError("分组条件不能为空")
    return clauses


def matches(clauses, attributes):
    comparisons = {
        "=": operator.eq,
        "!=": operator.ne,
        "<>": operator.ne,
        "<": operator.lt,
        ">": operator.gt,
        "<=": operator.le,
        ">=": operator.ge,
    }
    for key, op, expected in clauses:
        actual = attributes.get(key)
        if actual is None:
            return False
        if op == "like":
            pattern = "".join(
                ".*" if c == "%" else "." if c == "_" else re.escape(c)
                for c in str(expected)
            )
            valid = re.fullmatch(pattern, str(actual), re.S) is not None
        else:
            if isinstance(expected, float):
                try:
                    actual = float(actual)
                except (ValueError, TypeError):
                    return False
            valid = comparisons[op](actual, expected)
        if not valid:
            return False
    return True


def validate_parameters(values):
    if not isinstance(values, dict):
        raise ValueError("单品覆盖必须是JSON对象")
    for key, raw in values.items():
        if key not in DEFAULTS:
            raise ValueError(f"未知库存参数：{key}")
        if raw is None:
            continue
        value = float(raw)
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{key}必须是非负有限数")
        if key == "service_level" and not 50 <= value < 100:
            raise ValueError("周期服务水平必须在50（含）至100（不含）之间")
        if key == "replenishment_mode" and value not in (0, 1, 2):
            raise ValueError("replenishment_mode必须为0自动、1 MRP或2分销")
        if key == "distribution_source" and value not in (0, 1, 2, 3):
            raise ValueError("分销需求来源必须为0自动、1历史、2订单或3预测")
        if key == "do_not_stock" and value not in (0, 1):
            raise ValueError("do_not_stock必须为0或1")


def _engine():
    import ccAPPS

    if not hasattr(ccAPPS, "inventory_policy_calculate"):
        raise RuntimeError("ccAPPS C++ inventory policy bindings are missing")
    return ccAPPS


def demand_stats(quantities, first_day, window_start, window_end):
    """Mean and sample deviation for the days that actually have history."""
    mean, deviation, days = _engine().inventory_demand_stats(
        dict(quantities), first_day, window_start, window_end
    )
    return float(mean), float(deviation), int(days)


def calculate(mean, deviation, leadtime, cost, params, review_days=0):
    validate_parameters(params)
    if (
        isinstance(review_days, bool)
        or not isinstance(review_days, (int, float))
        or not math.isfinite(review_days)
        or review_days < 0
    ):
        raise ValueError("审查期必须为非负有限数")
    if any(not math.isfinite(v) or v < 0 for v in (mean, deviation, leadtime, cost)):
        raise ValueError("需求、波动、提前期和成本必须为非负有限数")
    review_days = float(review_days)
    shown_review = int(review_days) if review_days == int(review_days) else review_days
    cleaned = {
        key: float(value)
        for key, value in {**DEFAULTS, **params}.items()
        if value is not None
    }
    engine = _engine()
    try:
        result = engine.inventory_policy_calculate(
            float(mean),
            float(deviation),
            float(leadtime),
            float(cost),
            cleaned,
            review_days,
        )
    except engine.DataException as exc:
        # The page handles input errors as ValueError; native validation must
        # follow the same path rather than becoming an HTTP 500 response.
        raise ValueError(str(exc)) from exc
    result["review_days"] = shown_review
    result["ss"] = float(result["ss"])
    result["roq"] = float(result["roq"])
    result["little_s"] = float(result["little_s"])
    result["big_s"] = float(result["big_s"])
    result["warnings"] = list(result.get("warnings") or [])
    return result
