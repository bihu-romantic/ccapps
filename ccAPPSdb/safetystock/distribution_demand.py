"""Daily local demand for distribution, independent of upstream SS statistics."""

from collections import defaultdict
from datetime import timedelta

AUTO, HISTORY, ORDERS, FORECAST = range(4)


def resolve_mode(params, legacy_choice=None, legacy_mode=0):
    mode = int(params.get("distribution_source", AUTO))
    if mode == AUTO and legacy_mode in (ORDERS, FORECAST):
        return int(legacy_mode)
    if mode == AUTO and legacy_choice is not None:
        return FORECAST if legacy_choice["use_forecast"] else ORDERS
    return mode


def daily_plan(
    start, horizon, mode, mean, orders, covered, order_driven=False, upstream=False
):
    """A valid zero forecast consumes its date. Real orders always survive."""
    use_forecast = mode in (AUTO, FORECAST)
    history = {}
    if mean > 0 and (mode == HISTORY or (mode == AUTO and not order_driven)):
        for offset in range(horizon):
            day = start + timedelta(days=offset)
            if use_forecast and (covered is True or day in covered):
                continue
            extra = mean - orders.get(day, 0)
            if extra > 1e-8:
                history[day.isoformat()] = extra
    sources = ["实际订单"]
    if use_forecast and covered:
        sources.append("净预测")
    if history:
        sources.append("历史日均扣除同日订单后的余量")
    if upstream:
        sources.append("下游调拨需求")
    warning = ""
    if mode == FORECAST and not covered:
        warning = "未找到有效预测，仅使用实际订单"
    elif mode == HISTORY and not mean:
        warning = "缺少本地历史销量，仅使用实际订单"
    elif mode == AUTO and not covered and not history and not orders and not upstream:
        warning = "缺少可用需求数据，请核对手工库存目标"
    return dict(
        mode=mode,
        use_forecast=use_forecast,
        history=history,
        basis=" + ".join(sources),
        warning=warning,
    )


def populate_plans(database, current, points):
    """Resolve once per run so solver, position and balance share the same dates."""
    from django.db import connections
    from ccAPPSdb.common.models import Parameter

    start = current.date()
    horizon = int(Parameter.getValue("forecast.Horizon_future", database, "365"))
    if horizon <= 0:
        horizon = int(
            Parameter.getValue("inventoryplanning.horizon_end", database, "365")
        )
    end = start + timedelta(days=horizon)
    orders = defaultdict(dict)
    coverage = defaultdict(set)
    with connections[database].cursor() as cursor:
        cursor.execute(
            """
            select item_id,location_id,due::date,sum(quantity) from demand
            where status='open' and due >= %s and due < %s
            group by item_id,location_id,due::date
            """,
            [start, end],
        )
        for item, location, day, qty in cursor:
            orders[item, location][day] = float(qty)
        if Parameter.getValue("forecast.calendar", database, None) and (
            {"forecast", "forecastplan"}
            <= set(connections[database].introspection.table_names(cursor))
        ):
            # Statistical forecasts are sparse in storage. A calculated model
            # covers zero days too. Manual inputs cover only explicit buckets.
            cursor.execute("""
                select distinct item_id,location_id from forecast
                where planned and coalesce(method,'automatic') not in ('manual','aggregate')
                and coalesce(out_method,'') not in ('','manual','aggregate','none')
                """)
            for key in cursor:
                coverage[key] = True
            cursor.execute(
                """
                select distinct f.item_id,f.location_id,p.startdate::date,p.enddate::date
                from forecast f join forecastplan p using(item_id,location_id,customer_id)
                where f.planned and coalesce(f.method,'automatic') <> 'aggregate'
                  and (f.method='manual' or coalesce(f.out_method,'') in ('','manual','none'))
                  and p.startdate < %s and p.enddate > %s
                  and (p.forecastoverride is not null or p.forecastbaseline is not null
                       or p.forecasttotal is not null or p.forecastnet is not null)
                """,
                [end, start],
            )
            for item, location, first, last in cursor:
                days = coverage[item, location]
                if days is True:
                    continue
                day = max(first, start)
                while day < min(last, end):
                    days.add(day)
                    day += timedelta(days=1)
    for key, details in points.items():
        source = details["distribution_input"]
        details["distribution_demand"] = daily_plan(
            start, horizon, orders=orders[key], covered=coverage[key], **source
        )


def refresh_after_forecast(database, current):
    """A combined forecast + supply run can have its first model at step 171."""
    from .models import InventoryResult

    results = list(
        InventoryResult.objects.using(database)
        .filter(asof=current, details__has_key="distribution_input")
        .select_related("buffer")
    )
    if not results:
        return
    populate_plans(
        database,
        current,
        {(row.buffer.item_id, row.buffer.location_id): row.details for row in results},
    )
    InventoryResult.objects.using(database).bulk_update(
        results, ["details"], batch_size=200
    )
