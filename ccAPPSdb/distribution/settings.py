"""Distribution pack parameters and configuration helpers."""

from django.db import DEFAULT_DB_ALIAS

from ccAPPSdb.common.models import Attribute, Parameter

PARAM_FAIR_SHARE = "distribution.fair_share"
PARAM_REBALANCE = "distribution.rebalance"
PARAM_BOM_MODE = "distribution.bom_mode"
PARAM_PLAN_SOLVER = "plan.solver"
PARAM_REBALANCE_PART_COST = "distribution.rebalancing_part_cost_threshold"
PARAM_REBALANCE_TOTAL_COST = "distribution.rebalancing_total_cost_threshold"
PARAM_REBALANCE_BURNOUT = "distribution.rebalancing_burnout_threshold"

# Practical pack defaults.
DEFAULTS = {
    PARAM_FAIR_SHARE: "true",
    PARAM_REBALANCE: "true",
    PARAM_BOM_MODE: "mrp_fallback",
    PARAM_REBALANCE_PART_COST: "0",
    PARAM_REBALANCE_TOTAL_COST: "0",
}

PARAM_DESCRIPTIONS = {
    PARAM_FAIR_SHARE: "短缺时按需求比例公平分配上游供应",
    PARAM_REBALANCE: "超储点向缺口点再平衡（含反向退回上游）",
    PARAM_REBALANCE_PART_COST: "再平衡最低物料单价（经济性），0表示不限制",
    PARAM_REBALANCE_TOTAL_COST: "再平衡单次调拨最低货值=数量×单价（经济性），0表示不限制",
    PARAM_BOM_MODE: "分销求解器遇到制造/BOM节点时: mrp_fallback | skip | forbid",
    PARAM_REBALANCE_BURNOUT: "已停用：不再用固定覆盖天数筛选再平衡；"
    "主算法按订单、净预测、在途与安全库存的日期时间线保护库存",
}


def ensure_parameters(database=DEFAULT_DB_ALIAS):
    """Initialize missing defaults without changing an existing solver choice."""
    for name, value in DEFAULTS.items():
        Parameter.objects.using(database).get_or_create(
            name=name,
            defaults={
                "value": value,
                "description": PARAM_DESCRIPTIONS.get(name, ""),
            },
        )
        Parameter.objects.using(database).filter(name=name).update(
            description=PARAM_DESCRIPTIONS.get(name, "")
        )
    # Use distribution as the initial default; preserve explicit solver choices.
    Parameter.objects.using(database).get_or_create(
        name=PARAM_PLAN_SOLVER,
        defaults={
            "value": "distribution",
            "description": "供应计划求解器：distribution（分销层级算法）",
        },
    )
    # Keep the old cover-days parameter visible but marked inactive.
    Parameter.objects.using(database).filter(name=PARAM_REBALANCE_BURNOUT).update(
        description=PARAM_DESCRIPTIONS[PARAM_REBALANCE_BURNOUT]
    )


def get_float(database, name, default):
    raw = Parameter.getValue(name, database, default)
    try:
        return float(raw)
    except (TypeError, ValueError):
        return float(default)


def get_bool(database, name, default=True):
    raw = str(Parameter.getValue(name, database, "true" if default else "false") or "")
    return raw.strip().lower() in ("1", "true", "yes", "y", "t")


def load_config(database=DEFAULT_DB_ALIAS):
    ensure_parameters(database)
    from .models import BufferPushPolicy, ItemNetworkPolicy, RoutePushPolicy

    bom_mode = (
        Parameter.getValue(PARAM_BOM_MODE, database, "mrp_fallback").strip().lower()
        or "mrp_fallback"
    )
    if bom_mode not in ("mrp_fallback", "skip", "forbid"):
        bom_mode = "mrp_fallback"

    return {
        "part_cost_threshold": get_float(database, PARAM_REBALANCE_PART_COST, 0),
        "total_cost_threshold": get_float(database, PARAM_REBALANCE_TOTAL_COST, 0),
        # Surplus is capped by future dated demand + SS (not mean*cover-days).
        "surplus_basis": "dated_demand_and_safety_stock",
        "burnout_threshold_active": False,
        "fair_share": get_bool(database, PARAM_FAIR_SHARE, True),
        "rebalance": get_bool(database, PARAM_REBALANCE, True),
        "bom_mode": bom_mode,
        "plan_solver": Parameter.getValue(PARAM_PLAN_SOLVER, database, "distribution"),
        "push_buffers": [
            {"buffer_id": row.buffer_id, "push_mode": bool(row.push_mode)}
            for row in BufferPushPolicy.objects.using(database).all()
        ],
        "push_routes": [
            {
                "route_id": row.route_id,
                "push_priority": float(row.push_priority or 0),
            }
            for row in RoutePushPolicy.objects.using(database).all()
        ],
        "global_purchase": [
            {"item": row.item_id, "global_purchase": bool(row.global_purchase)}
            for row in ItemNetworkPolicy.objects.using(database).all()
        ],
        "global_purchase_attribute": Attribute.objects.using(DEFAULT_DB_ALIAS)
        .filter(model="item", name="global_purchase")
        .exists(),
    }


def save_thresholds(database, payload):
    ensure_parameters(database)
    if "fair_share" in payload:
        Parameter.objects.using(database).filter(pk=PARAM_FAIR_SHARE).update(
            value="true" if payload["fair_share"] else "false"
        )
    if "rebalance" in payload:
        Parameter.objects.using(database).filter(pk=PARAM_REBALANCE).update(
            value="true" if payload["rebalance"] else "false"
        )
    if "bom_mode" in payload:
        mode = str(payload["bom_mode"] or "").strip().lower()
        if mode not in ("mrp_fallback", "skip", "forbid"):
            raise ValueError("bom_mode 必须是 mrp_fallback / skip / forbid")
        Parameter.objects.using(database).filter(pk=PARAM_BOM_MODE).update(value=mode)


def ensure_global_purchase_attribute():
    """Create the item.global_purchase attribute once on the main database."""
    attr, created = Attribute.objects.using(DEFAULT_DB_ALIAS).get_or_create(
        model="item",
        name="global_purchase",
        defaults={
            "label": "全网采购",
            "type": "boolean",
            "editable": True,
            "initially_hidden": False,
        },
    )
    return created, attr
