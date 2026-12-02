"""Thin native inventory balance and coverage adapters."""

from datetime import date, datetime

WEEKS = 9
PLAN_HORIZON_PARAMETER = "inventoryplanning.plan_horizon_days"
DEFAULT_PLAN_HORIZON = 30


def plan_horizon_days(value):
    """Validate a display horizon; planning algorithms have their own horizon."""
    if value is None or str(value).strip() in ("", "default"):
        return DEFAULT_PLAN_HORIZON
    text = str(value).strip()
    if not text.isdecimal() or not 1 <= int(text) <= 365:
        raise ValueError("库存计划展望天数必须为1至365的整数，例如7、15、30、60、90。")
    return int(text)


def cover_days(onhand, buckets, mean, asof, sales=None, flows=None, horizon=366):
    """Native on-hand coverage; preserves forecast/order/shipment display basis."""
    import ccAPPS
    try:
        return ccAPPS.inventory_coverage(
            float(onhand or 0), buckets or [], float(mean or 0), _iso(asof),
            sales or [], flows or [], horizon,
        )
    except ccAPPS.DataException as exc:
        raise ValueError(str(exc)) from exc


def _iso(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat() + "T00:00:00"
    text = str(value)
    return text + "T00:00:00" if len(text) == 10 else text


def build_balance(
    onhand,
    safety,
    flows,
    forecast_buckets,
    sales,
    asof,
    weeks=None,
    use_forecast=True,
    days=None,
    requirements=None,
):
    """Native projection of material flows plus resolved uncovered requirements.

    Matching orders/forecasts to delivery flows is performed by native code;
    the legacy bucket/sales arguments are retained for caller compatibility.
    """
    import ccAPPS

    material = [dict(flow, date=_iso(flow["date"])) for flow in flows or []]
    window = {"weeks": weeks} if weeks is not None and days is None else {"days": plan_horizon_days(days)}
    if requirements is not None:
        window["requirements"] = requirements
    try:
        return ccAPPS.inventory_balance(
            float(onhand or 0), float(safety or 0), material, _iso(asof), **window
        )
    except ccAPPS.DataException as exc:
        raise ValueError(str(exc)) from exc
