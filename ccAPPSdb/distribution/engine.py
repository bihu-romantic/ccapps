"""Apply distribution-pack configuration onto the in-memory C++ plan."""

from __future__ import annotations

import logging

from django.db import DEFAULT_DB_ALIAS

logger = logging.getLogger(__name__)


def apply_to_engine(database=DEFAULT_DB_ALIAS, solver=None):
    """
    Sync pack settings into the loaded ccAPPS model / solver.

    - distribution.fair_share -> solver.fairshare
    - distribution.rebalance -> solver.rebalance
    - BufferPushPolicy -> buffer bool property push_mode
    - RoutePushPolicy -> itemdistribution double property push_priority
    - ItemNetworkPolicy.global_purchase -> item bool property global_purchase
    - distribution.bom_mode -> solver.bomMode (optional parameter)

    Forecast demand materialization is handled inside SolverDistribution (C++).
    """
    import ccAPPS

    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.distribution.models import (
        BufferPushPolicy,
        ItemNetworkPolicy,
        RoutePushPolicy,
    )
    from ccAPPSdb.distribution.settings import (
        PARAM_BOM_MODE,
        PARAM_FAIR_SHARE,
        PARAM_REBALANCE,
        PARAM_REBALANCE_PART_COST,
        PARAM_REBALANCE_TOTAL_COST,
        ensure_parameters,
        get_bool,
    )

    ensure_parameters(database)

    if solver is not None:
        fair = get_bool(database, PARAM_FAIR_SHARE, True)
        try:
            solver.fairshare = fair
        except Exception:
            try:
                setattr(solver, "fairShare", fair)
            except Exception:
                logger.warning("Could not set solver.fairshare=%s", fair)
        reb = get_bool(database, PARAM_REBALANCE, True)
        try:
            solver.rebalance = reb
        except Exception:
            logger.warning("Could not set solver.rebalance=%s", reb)
        # Native setters validate the numbers; the algorithm also reads these
        # from its own scenario connection before changing a plan.
        solver.rebalancePartCost = float(
            Parameter.getValue(PARAM_REBALANCE_PART_COST, database, "0")
        )
        solver.rebalanceTotalCost = float(
            Parameter.getValue(PARAM_REBALANCE_TOTAL_COST, database, "0")
        )
        bom_mode = (
            Parameter.getValue(PARAM_BOM_MODE, database, "mrp_fallback").strip().lower()
        )
        if bom_mode in ("skip", "mrp_fallback", "forbid"):
            try:
                solver.bomMode = bom_mode
            except Exception:
                try:
                    setattr(solver, "bommode", bom_mode)
                except Exception:
                    logger.warning("Could not set solver.bomMode=%s", bom_mode)

    buffers = {}
    for buf in ccAPPS.buffers():
        item = getattr(buf, "item", None)
        location = getattr(buf, "location", None)
        if not item or not location:
            continue
        buffers[(item.name, location.name)] = buf

    push_count = 0
    for row in BufferPushPolicy.objects.using(database).select_related(
        "buffer__item", "buffer__location"
    ):
        key = (row.buffer.item_id, row.buffer.location_id)
        buf = buffers.get(key)
        if not buf:
            continue
        # Bindings expose custom props as attributes (set*Property is absent).
        buf.push_mode = bool(row.push_mode)
        push_count += 1

    route_map = {}
    for item in ccAPPS.items():
        try:
            item_routes = item.itemdistributions
        except Exception:
            continue
        for route in item_routes:
            origin = getattr(route, "origin", None)
            destination = getattr(route, "destination", None) or getattr(
                route, "location", None
            )
            if not origin or not destination:
                continue
            route_map[(item.name, origin.name, destination.name)] = route

    route_count = 0
    for row in RoutePushPolicy.objects.using(database).select_related(
        "route__item", "route__origin", "route__location"
    ):
        key = (
            row.route.item_id,
            row.route.origin_id,
            row.route.location_id,
        )
        route = route_map.get(key)
        if not route:
            continue
        weight = float(row.push_priority or 0)
        route.push_priority = weight
        route_count += 1

    gp_count = 0
    items = {item.name: item for item in ccAPPS.items()}
    for row in ItemNetworkPolicy.objects.using(database).all():
        item = items.get(row.item_id)
        if not item:
            continue
        item.global_purchase = bool(row.global_purchase)
        gp_count += 1

    logger.info(
        "Distribution engine sync: fair_share=%s rebalance=%s push_buffers=%s "
        "push_routes=%s global_purchase=%s",
        get_bool(database, PARAM_FAIR_SHARE, True),
        get_bool(database, PARAM_REBALANCE, True),
        push_count,
        route_count,
        gp_count,
    )
    return {
        "fair_share": get_bool(database, PARAM_FAIR_SHARE, True),
        "rebalance": get_bool(database, PARAM_REBALANCE, True),
        "push_buffers": push_count,
        "push_routes": route_count,
        "global_purchase": gp_count,
    }
