"""Monthly forecast plan in the same measures as the forecast editor.

Stored forecast rows win. When a scenario has none, a plan is projected from
monthly sales: total orders, open orders, baseline, and forecast total.
"""

from datetime import date, datetime


MEASURES = (
    "orderstotal",
    "ordersopen",
    "ordersadjustment",
    "forecastbaseline",
    "forecastoverride",
    "forecasttotal",
    "forecastnet",
)


def month_start(value):
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.replace(day=1)
    year, month = str(value)[:7].split("-")
    return date(int(year), int(month), 1)


def add_months(month, count):
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)


def _quantities(monthly):
    return {month_start(key): float(value or 0) for key, value in (monthly or {}).items()}


def _fit(history):
    """Return calculated method, one-step fitted values, and future levels."""
    count = len(history)
    if not count:
        return "constant", [], []
    positives = [value for value in history if value > 0]
    if positives and (count - len(positives)) / count >= 0.33:
        level = sum(history) / count
        return "intermittent", [level] * count, None
    if count >= 12:
        early = sum(history[:6]) / 6
        late = sum(history[-6:]) / 6
        base = max(abs(early), 1)
        if abs(late - early) / base >= 0.25:
            xs = range(count)
            xbar = (count - 1) / 2
            ybar = sum(history) / count
            varx = sum((x - xbar) ** 2 for x in xs)
            slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, history)) / varx
            intercept = ybar - slope * xbar
            fitted = [max(0, intercept + slope * x) for x in xs]
            return "trend", fitted, (intercept, slope, count)
    alpha = 0.2
    level = history[0]
    fitted = []
    for value in history:
        fitted.append(level)
        level = alpha * value + (1 - alpha) * level
    return "single exponential", fitted, level


def _smape(history, fitted):
    terms = []
    for actual, estimate in zip(history, fitted):
        denom = abs(actual) + abs(estimate)
        if denom:
            terms.append(2 * abs(actual - estimate) / denom)
    if not terms:
        return None
    return 100 * sum(terms) / len(terms)


def _future_value(method, state, step):
    if method == "trend":
        intercept, slope, count = state
        return max(0, intercept + slope * (count + step))
    if method == "seasonal":
        cycle = state[-12:]
        return max(0, cycle[step % 12] if cycle else 0)
    return max(0, state or 0)


def project_series(monthly, asof, horizon=12, history_months=36, orders_open=None):
    """Build editor buckets from one item-location sales history."""
    quantities = _quantities(monthly)
    opened = _quantities(orders_open)
    if not quantities and not opened:
        return [], {}
    current = month_start(asof)
    first = min(list(quantities) + list(opened) + [current])
    window = add_months(current, -history_months)
    start = max(first, window)
    history = []
    cursor = start
    while cursor < current:
        history.append(quantities.get(cursor, 0))
        cursor = add_months(cursor, 1)
    method, fitted, state = _fit(history)
    if method == "intermittent":
        state = sum(history) / len(history) if history else 0
    elif not history:
        method, state = "constant", 0
    elif len(history) >= 24:
        seasonal = [history[i - 12] if i >= 12 else history[i] for i in range(len(history))]
        chosen = _smape(history, fitted)
        alternate = _smape(history, seasonal)
        if chosen is not None and alternate is not None and alternate + 1 < chosen:
            method, fitted, state = "seasonal", seasonal, history
    buckets = []
    for index, value in enumerate(history):
        month = add_months(start, index)
        buckets.append(_bucket(month, value, opened.get(month), None))
    for step in range(horizon):
        month = add_months(current, step)
        baseline = _future_value(method, state, step)
        if method == "single exponential":
            baseline = max(0, state)
        buckets.append(
            _bucket(month, quantities.get(month), opened.get(month), baseline)
        )
    return buckets, {
        "method": "automatic",
        "calculated_method": method,
        "error": _smape(history, fitted),
        "planned": True,
        "source": "sales",
    }


def _bucket(month, orders, open_orders, baseline):
    net = None if baseline is None else baseline - (orders or 0)
    return {
        "start": month.isoformat(),
        "end": add_months(month, 1).isoformat(),
        "orderstotal": orders,
        "ordersopen": open_orders,
        "ordersadjustment": None,
        "forecastbaseline": baseline,
        "forecastoverride": None,
        "forecasttotal": baseline,
        "forecastnet": net,
    }


def _add_measure(left, right):
    if left is None and right is None:
        return None
    return (left or 0) + (right or 0)


def _add_bucket(left, right):
    merged = dict(left)
    for measure in MEASURES:
        merged[measure] = _add_measure(left.get(measure), right.get(measure))
    return merged


def sum_buckets(groups):
    by_start = {}
    for buckets in groups:
        for bucket in buckets:
            current = by_start.get(bucket["start"])
            by_start[bucket["start"]] = bucket if current is None else _add_bucket(current, bucket)
    return [by_start[key] for key in sorted(by_start)]


def rollup_plans(series, parent):
    """Add each location's plan onto distribution ancestors that have no plan of their own."""
    rolled = dict(series)
    incoming = {}
    for key, payload in series.items():
        node, seen = parent(key), {key}
        while node and node not in seen:
            if node in series:
                break
            seen.add(node)
            incoming.setdefault(node, []).append(payload)
            node = parent(node)
    for node, payloads in incoming.items():
        rolled[node] = {
            "forecast_plan": sum_buckets(item["forecast_plan"] for item in payloads),
            "forecasts": [
                {
                    "name": "%s @ %s" % node,
                    "method": "automatic",
                    "calculated_method": "aggregate",
                    "customer": "",
                    "planned": True,
                    "error": None,
                    "source": "sales",
                }
            ],
        }
    return rolled
