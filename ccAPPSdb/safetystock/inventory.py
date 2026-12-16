"""Inventory policy service. Computes targets, never invents sales forecasts."""

import math
import os
from collections import defaultdict
from datetime import timedelta

from django.db import connections, transaction
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.common.report import getCurrentDate
from ccAPPSdb.input.models import Buffer, ItemSupplier, ItemDistribution
from .models import Segment, BusinessRule, InventoryPolicy, InventoryResult
from .replenishment import (
    ensure_default_calendar,
    review_gaps,
    review_interval_on,
    review_intervals,
)
from .policy import (
    DEFAULTS,
    calculate,
    compile_segment,
    demand_stats,
    matches,
    validate_parameters,
)


def replenishment_routes(database, moment):
    """Highest-priority effective route for each item and location.

    A purchase route wins a tie with distribution, matching the lead-time path.
    route_for((item, location)) returns ("purchase"|"distribution", route) or None.
    """
    paths = {}
    for model, method in (
        (ItemSupplier, "purchase"),
        (ItemDistribution, "distribution"),
    ):
        for route in (
            model.objects.using(database)
            .filter(priority__gt=0)
            .order_by("priority", "id")
        ):
            if route.effective_start and route.effective_start > moment:
                continue
            if route.effective_end and route.effective_end <= moment:
                continue
            key = (route.item_id, route.location_id)
            previous = paths.get(key)
            if previous is None or (route.priority, method, route.pk) < (
                previous[1].priority,
                previous[0],
                previous[1].pk,
            ):
                paths[key] = (method, route)

    def route_for(key):
        return paths.get(key) or paths.get((key[0], None))

    return route_for


def distribution_parent(route_for):
    def parent(key):
        route = route_for(key)
        if route and route[0] == "distribution":
            return key[0], route[1].origin_id
        return None

    return parent


def rollup_history(monthly, parent):
    """Add each location's quantities to its distribution ancestors.

    monthly maps (item, location) to {month: quantity}. One customer sale is
    counted once at the selling location and once at each upstream stocking
    point on the single replenishment path.
    """
    rolled = defaultdict(lambda: defaultdict(float))
    for key, months in monthly.items():
        node, seen = key, set()
        while node and node not in seen:
            seen.add(node)
            for month, qty in months.items():
                rolled[node][month] += qty
            node = parent(node)
    return rolled


def replenishment_setup(database):
    """Calendar and batching window of the route that actually replenishes a buffer.

    Purchase orders follow the supplier availability calendar. Distribution
    orders follow the destination location calendar, which is the calendar the
    solver places on the shipping operation. An empty calendar means every day
    is open. Proposed orders inside the batching window are grouped into one.
    """
    current = getCurrentDate(database)
    chosen = {}
    for model, method in (
        (ItemSupplier, "purchase"),
        (ItemDistribution, "distribution"),
    ):
        related = "supplier" if method == "purchase" else "location"
        for route in (
            model.objects.using(database)
            .filter(priority__gt=0)
            .select_related(related)
            .order_by("priority", "id")
        ):
            if route.effective_start and route.effective_start > current:
                continue
            if route.effective_end and route.effective_end <= current:
                continue
            key = (route.item_id, route.location_id)
            previous = chosen.get(key)
            if previous is None or (route.priority, method, route.pk) < (
                previous[0],
                previous[1],
                previous[2],
            ):
                chosen[key] = (route.priority, method, route.pk, route)
    setup = {}
    for key, (_, method, _, route) in chosen.items():
        if method == "purchase":
            calendar = route.supplier.available_id if route.supplier_id else ""
        else:
            calendar = route.location.available_id if route.location_id else ""
        window = route.batchwindow.total_seconds() / 86400 if route.batchwindow else 7
        setup[key] = {"method": method, "calendar": calendar, "batch_days": window}
    return setup


def bom_demand_data(database, asof):
    """Data adapter only; BOM, dates, netting and statistics are native C++."""
    import ccAPPS
    from psycopg2.extensions import make_dsn

    config = connections[database].settings_dict
    mapping = {
        "NAME": "dbname",
        "USER": "user",
        "PASSWORD": "password",
        "HOST": "host",
        "PORT": "port",
    }
    options = {
        target: config[source]
        for source, target in mapping.items()
        if config.get(source)
    }
    try:
        return ccAPPS.inventory_bom_demand(
            make_dsn(connect_timeout=10, **options), asof.strftime("%Y-%m-%dT%H:%M:%S")
        )
    except ccAPPS.DataException as exc:
        raise ValueError(str(exc)) from exc


def compute_inventory(database, apply=False, raw_only=None):
    """Recompute targets; manufacturing defaults to raw or explicitly configured points."""
    current = getCurrentDate(database)
    history = int(Parameter.getValue("inventoryplanning.history_days", database, "365"))
    if history < 2 or history > 3650:
        raise ValueError("历史窗口必须为2至3650天")
    default_lt = float(
        Parameter.getValue("inventoryplanning.leadtime_days", database, "7")
    )
    if not math.isfinite(default_lt) or default_lt < 0:
        raise ValueError("默认提前期必须为非负有限数")
    global_params = {
        "fixed_order_cost": float(
            Parameter.getValue("inventoryplanning.fixed_order_cost", database, "20")
        ),
        "holding_cost": float(
            Parameter.getValue("inventoryplanning.holding_cost", database, "0.05")
        ),
        "service_level": float(
            Parameter.getValue("inventoryplanning.service_level", database, "95")
        ),
    }
    validate_parameters(global_params)
    buffers = list(
        Buffer.objects.using(database)
        .exclude(type="infinite")
        .select_related("item", "location")
        .order_by("id")
    )
    segments = list(Segment.objects.using(database).order_by("name"))
    compiled = {s.pk: compile_segment(s.query) for s in segments}
    counts = defaultdict(int)
    overrides = {
        p.buffer_id: p.overrides for p in InventoryPolicy.objects.using(database).all()
    }
    rules = list(BusinessRule.objects.using(database).order_by("priority", "id"))
    for rule in rules:
        validate_parameters({rule.rule: rule.value})
    configs, protected = {}, set()
    for buffer in buffers:
        attrs = {}
        for entity in ("item", "location"):
            obj = getattr(buffer, entity)
            for field in ("name", "category", "subcategory", "cost", "description"):
                attrs[f"{entity}.{field}"] = getattr(obj, field, None)
        groups = {name for name, clauses in compiled.items() if matches(clauses, attrs)}
        for name in groups:
            counts[name] += 1
        params, sources = dict(global_params), {}
        selected = set()
        for rule in rules:
            if rule.segment_id in groups and rule.rule not in selected:
                params[rule.rule] = rule.value
                sources[rule.rule] = f"分组:{rule.segment_id} / 规则:{rule.pk}"
                selected.add(rule.rule)
        specific = overrides.get(buffer.pk, {})
        validate_parameters(specific)
        for key, value in specific.items():
            if value is not None:
                params[key], sources[key] = value, "单品覆盖"
        if (selected | set(specific)) - {"distribution_source"} and not float(params.get("do_not_stock", 0)):
            protected.add((buffer.item_id, buffer.location_id))
        configs[buffer.pk] = (params, sources, groups)

    # Prefer the highest-priority effective route; alternate routes are not
    # summed, otherwise a single customer demand would be counted twice.
    route_for = replenishment_routes(database, current)
    parent = distribution_parent(route_for)
    raw_demand = bom_demand_data(database, current)
    auto_raw_scope = raw_only is None and bool(raw_demand)
    limited_scope = bool(raw_only) or auto_raw_scope
    if limited_scope:
        buffers = [
            b
            for b in buffers
            if (b.item_id, b.location_id) in raw_demand
            or (auto_raw_scope and (b.pk in overrides or bool(configs[b.pk][1])))
        ]

    # Daily local sales plus downstream demand on one path. Zero-sale days
    # inside the observed span stay in the denominator. Days before the first
    # recorded demand of that item-location do not.
    end = current.replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = (end - timedelta(days=history)).date()
    end_date = end.date()
    series = defaultdict(lambda: defaultdict(float))
    first_day = {}
    local_first = {}
    local_sales = defaultdict(dict)
    with connections[database].cursor() as cursor:
        cursor.execute(
            """
            select item_id, location_id, min(due::date), min(due::date) filter (where status='closed')
            from demand
            where due < %s
              and coalesce(status, 'open') not in ('canceled', 'quote')
            group by item_id, location_id
            """,
            [end],
        )
        for item, location, day, closed_day in cursor.fetchall():
            local_first[item, location] = closed_day
            key, visited = (item, location), set()
            while key:
                if key in visited:
                    raise ValueError(f"调拨路径存在循环：{key}")
                visited.add(key)
                if key not in first_day or day < first_day[key]:
                    first_day[key] = day
                key = parent(key)
        cursor.execute(
            """
            select item_id,location_id,due::date,sum(quantity),sum(quantity) filter (where status='closed')
            from demand where due >= %s and due < %s
              and coalesce(status,'open') not in ('canceled','quote')
            group by item_id,location_id,due::date
        """,
            [end - timedelta(days=history), end],
        )
        for item, location, day, qty, sold in cursor.fetchall():
            if sold is not None:
                local_sales[item, location][day] = float(sold)
            key, visited = (item, location), set()
            while key:
                if key in visited:
                    raise ValueError(f"调拨路径存在循环：{key}")
                visited.add(key)
                series[key][day] += float(qty)
                key = parent(key)

    def leadtime(key, visited=None):
        visited = set() if visited is None else set(visited)
        if key in visited:
            raise ValueError(f"提前期路径存在循环：{key}")
        visited.add(key)
        found = route_for(key)
        if not found:
            return default_lt, [
                "未找到采购/调拨补货路径，使用默认提前期；该库存点未自动推算制造提前期"
            ]
        method, route = found
        days = (route.leadtime or timedelta()).total_seconds() / 86400
        if method == "distribution" and parent(key) not in protected:
            extra, warnings = leadtime(parent(key), visited)
            return days + extra, warnings
        return days, []

    default_calendar = ensure_default_calendar(database)
    default_gaps = review_gaps(default_calendar.weekdays)
    default_review = review_interval_on(default_calendar.weekdays, current)
    intervals = review_intervals(database, current)
    solver_mode = os.environ.get("CCAPPS_SOLVER", Parameter.getValue("plan.solver", database, "heuristic"))
    from .distribution_demand import populate_plans, resolve_mode
    from .demand_selection import select_demand

    legacy = {}
    legacy_mode = float(Parameter.getValue("inventoryplanning.demand_mode", database, "0"))
    if solver_mode == "distribution" and legacy_mode:
        legacy = {(v["item"], v["location"]): v for v in select_demand(database, current)}
    upstream = {parent((b.item_id, b.location_id)) for b in buffers}
    points = {}
    results = []
    for buffer in buffers:
        params, sources, groups = configs[buffer.pk]
        key = (buffer.item_id, buffer.location_id)
        mean, deviation, observed = demand_stats(
            series[key], first_day.get(key), window_start, end_date
        )
        bom = raw_demand.get(key)
        if bom is not None:
            mean, deviation, observed = bom["mean"], bom["deviation"], bom["days"]
        lt, warnings = leadtime(key)
        if params.get("leadtime_days") is not None:
            lt, warnings = float(params["leadtime_days"]), []
        if bom is not None:
            warnings += bom["warnings"]
        elif 0 < observed < history:
            warnings.append(
                f"可用历史为{observed}天，早于首笔需求的日期不计入日均和波动"
            )
        review_days, gaps = intervals.get(buffer.pk, (default_review, default_gaps))
        if buffer.pk in intervals:
            sequence = "、".join(str(gap) for gap in gaps)
            warnings.append(
                f"审查期 T 为{review_days}天，是业务日期所在的上一个补货日到下一个补货日，日历间隔依次为{sequence}天"
            )
        # Route properties are inputs only; numerical lot/target math stays native.
        params = dict(params)
        requested_mode = int(params.get("replenishment_mode", 0))
        mrp = requested_mode == 1 or (
            requested_mode == 0 and (bom is not None or solver_mode != "distribution")
        )
        if bom is not None and requested_mode == 2:
            raise ValueError(f"原料库存点 {buffer} 应使用 MRP，不能同时使用分销策略")
        params["replenishment_mode"] = 1 if mrp else 2
        route = route_for(key)
        if route:
            for field in ("minimum", "multiple"):
                if not params.get(f"order_{field}"):
                    params[f"order_{field}"] = float(
                        getattr(route[1], f"size{field}", 0) or 0
                    )
        computed = calculate(
            mean,
            deviation,
            lt,
            float(buffer.item.cost or 0),
            params,
            review_days=review_days,
        )
        warnings += computed.pop("warnings")
        levels = {
            "minimum_stock": computed["little_s"],
            "target_stock": computed["big_s"],
            "review_days": computed.pop("review_days"),
            "review_gaps": gaps,
            "little_s": computed.pop("little_s"),
            "big_s": computed.pop("big_s"),
        }
        if buffer.batch:
            warnings.append("批次库存仅展示统计，不自动写入备货目标")
        if buffer.minimum_calendar_id or buffer.maximum_calendar_id:
            warnings.append("已有库存目标日历，仅展示统计，不覆盖日历")
        result = {
            "buffer_id": buffer.pk,
            "asof": current,
            "mean": mean,
            "deviation": deviation,
            "leadtime_days": lt,
            **computed,
            "details": {
                "history_days": observed or history,
                "history_days_configured": history,
                "method": "MRP" if mrp else "分销：安全库存＋按日期需求",
                "target_basis": "projected_inventory",
                "replenishment_strategy": "mrp" if mrp else "distribution",
                **levels,
                "params": {**DEFAULTS, **params},
                "sources": sources,
                "segments": sorted(groups),
                "warnings": warnings,
                "apply_mode": (
                    "MRP：最低库存=安全库存，目标库存=安全库存+补货批量"
                    if mrp
                    else "分销：订单与净预测按日期净算；最低库存=安全库存，目标库存=安全库存+补货批量"
                ),
                "applied": False,
                "demand_source": bom["source"] if bom is not None else "sales_history",
                "bom_demand": bom,
            },
        }
        if not mrp and not buffer.batch and solver_mode == "distribution":
            local_mean, _, _ = demand_stats(
                local_sales[key], local_first.get(key), window_start, end_date
            )
            details = result["details"]
            details["distribution_input"] = dict(
                mode=resolve_mode(params, legacy.get(key), legacy_mode), mean=local_mean,
                order_driven=bool(float(params.get("do_not_stock", 0))) or buffer.item.type == "make to order",
                upstream=key in upstream,
            )
            details["apply_mode"] = (
                "分销按日净算需求，最低库存为安全库存，目标库存为安全库存加补货批量"
            )
            points[key] = details
        results.append((buffer, result))

    if points:
        populate_plans(database, current, points)

    # All validation is completed before publishing any result or target.
    with transaction.atomic(using=database):
        if not limited_scope:
            InventoryResult.objects.using(database).exclude(
                buffer_id__in=[b.pk for b, _ in results]
            ).delete()
        for buffer, result in results:
            if (
                apply
                and result["details"]["replenishment_strategy"] == "mrp"
                and not buffer.batch
                and not buffer.minimum_calendar_id
                and not buffer.maximum_calendar_id
            ):
                Buffer.objects.using(database).filter(pk=buffer.pk).update(
                    minimum=result["details"]["little_s"],
                    maximum=result["details"]["big_s"],
                )
                result["details"]["applied"] = True
            key = result.pop("buffer_id")
            InventoryResult.objects.using(database).update_or_create(
                buffer_id=key, defaults=result
            )
        for segment in segments:
            Segment.objects.using(database).filter(pk=segment.pk).update(
                sku_count=counts[segment.pk]
            )
    return {
        "buffers": len(results),
        "applied": sum(r["details"]["applied"] for _, r in results),
    }
