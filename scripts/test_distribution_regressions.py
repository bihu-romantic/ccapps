#!/usr/bin/env python3
"""Isolated engine regressions; no application database is read or written."""

import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run_case(name):
    import ccAPPS as c

    current = datetime(2026, 11, 12)
    c.settings.current = current
    item = c.item_mts(name="R_ITEM")
    dc = c.location_default(name="R_DC")
    shop = c.location_default(name="R_SHOP")
    supplier = c.supplier_default(name="R_SUP")

    def buffer(loc, qty=0, minimum=0, maximum=0):
        return c.buffer_default(
            name=f"R_ITEM @ {loc.name}",
            item=item,
            location=loc,
            onhand=qty,
            minimum=minimum,
            maximum=maximum,
        )

    def route(a, b, days=0, **kw):
        return c.itemdistribution(
            item=item, origin=a, destination=b, leadtime=days * 86400, priority=1, **kw
        )

    def demand(loc, qty=10, days=3):
        return c.demand_default(
            name="R_DEMAND",
            item=item,
            location=loc,
            quantity=qty,
            due=current + timedelta(days=days),
        )

    def solve(**kw):
        c.solver_distribution(loglevel=0, **kw).solve()

    def purchases():
        return [
            p
            for p in c.operationplans()
            if p.operation and "Purchase" in p.operation.name and p.status == "proposed"
        ]

    def transfers():
        return [
            p
            for p in c.operationplans()
            if p.operation
            and " from " in p.operation.name
            and " to " in p.operation.name
        ]

    if name in ("manufacturing_chain", "disabled_manufacturing", "expired_manufacturing"):
        factory = c.location_default(name="R_FACTORY")
        buffer(factory)
        buffer(dc, 3)
        buffer(shop, 2)
        route(factory, dc, days=1)
        route(dc, shop, days=1)
        order = demand(shop, days=10)
        make = c.operation_fixed_time(
            name="R_MAKE", item=item, location=factory, duration=86400
        )
        c.flow(operation=make, item=item, type="flow_end", quantity=1)
        if name == "disabled_manufacturing":
            make.priority = 0
        if name == "expired_manufacturing":
            make.effective_end = current - timedelta(days=1)
        solver = c.solver_distribution(loglevel=0)
        if name != "manufacturing_chain":
            assert not solver.requires_mrp()
            return
        assert solver.requires_mrp()
        solver.solve()
        assert order.planned_quantity == 10
        assert sorted(p.quantity for p in transfers()) == [5, 8]
        assert [p.quantity for p in c.operationplans() if p.operation == make] == [5]
        return

    if name == "pure_network":
        buffer(dc)
        buffer(shop)
        route(dc, shop, days=1)
        c.itemsupplier(item=item, supplier=supplier, location=dc, leadtime=86400)
        order = demand(shop)
        solver = c.solver_distribution(loglevel=0)
        assert not solver.requires_mrp()
        solver.solve()
        assert order.planned_quantity == 10
        assert not solver.requires_mrp()  # Generated PO, DO and delivery
        return

    if (
        name.startswith("rebalance_timeline_")
        or name.startswith("rebalance_cost_")
        or name == "rebalance_lot_protection"
    ):
        rich = c.location_default(name="R_RICH")
        buffer(dc)
        buffer(shop)
        buffer(rich, 100, minimum=10, maximum=10)
        back = route(dc, rich, 1)
        if name == "rebalance_timeline_downstream":
            route(rich, shop, 1)
            d = demand(shop, 80, days=5)
        elif (
            name.startswith("rebalance_timeline_") or name == "rebalance_lot_protection"
        ):
            d = demand(rich, 85 if name == "rebalance_lot_protection" else 80, days=5)
            if name in ("rebalance_timeline_early", "rebalance_timeline_late"):
                c.operationplan(
                    ordertype="PO",
                    item=item,
                    location=rich,
                    supplier=supplier,
                    quantity=50,
                    end=current + timedelta(days=3 if name.endswith("early") else 10),
                    status="confirmed",
                )
        if name == "rebalance_lot_protection":
            back.size_minimum = 10
        item.cost = 10
        kw = {}
        if name == "rebalance_cost_unit_block":
            kw["rebalancePartCost"] = 11
        if name == "rebalance_cost_total_block":
            kw["rebalanceTotalCost"] = 901
        if name == "rebalance_cost_boundary":
            kw.update(rebalancePartCost=10, rebalanceTotalCost=900)
        solve(rebalance=True, pushexcess=False, **kw)
        reverse = [p for p in transfers() if "R_RICH to R_DC" in p.operation.name]
        expected = (
            60
            if name == "rebalance_timeline_early"
            else (
                0
                if name.endswith("_block") or name == "rebalance_lot_protection"
                else 90 if name.startswith("rebalance_cost_") else 10
            )
        )
        assert abs(sum(p.quantity for p in reverse) - expected) < 1e-5, (
            name,
            [(p.operation.name, p.quantity) for p in transfers()],
        )
        if name.startswith("rebalance_timeline_") or name == "rebalance_lot_protection":
            assert d.planned_quantity == d.quantity
    elif name == "partial_stock_purchase":
        buffer(dc, 5)
        c.itemsupplier(item=item, supplier=supplier, location=dc, priority=1)
        d = demand(dc)
        solve(rebalance=False)
        assert sum(p.quantity for p in purchases()) == 5
        assert d.planned_quantity == 10
    elif name == "purchase_lot_carry":
        buffer(dc)
        c.itemsupplier(
            item=item,
            supplier=supplier,
            location=dc,
            priority=1,
            size_minimum=10,
            size_multiple=10,
        )
        demand(dc, 3)
        c.demand_default(
            name="R_LATER",
            item=item,
            location=dc,
            quantity=4,
            due=current + timedelta(days=5),
        )
        solve(rebalance=False)
        assert sum(p.quantity for p in purchases()) == 10
    elif name == "late_multihop":
        middle = c.location_default(name="R_MIDDLE")
        for loc in (dc, middle, shop):
            buffer(loc)
        route(dc, middle, 2)
        route(middle, shop, 3)
        c.itemsupplier(
            item=item, supplier=supplier, location=dc, priority=1, leadtime=5 * 86400
        )
        d = demand(shop, days=1)
        solve(rebalance=False)
        po = purchases()[0]
        first = next(p for p in transfers() if "R_DC" in p.operation.name)
        second = next(p for p in transfers() if "R_SHOP" in p.operation.name)
        delivery = next(
            p for p in c.operationplans() if p.demand and p.demand.name == d.name
        )
        assert first.start >= po.end, (po.end, first.start)
        assert second.start >= first.end, (first.end, second.start)
        assert delivery.start >= second.end, (second.end, delivery.start)
        assert d.planned_quantity == 10
    elif name == "future_confirmed_supply":
        buffer(dc)
        buffer(shop)
        route(dc, shop, 2)
        c.itemsupplier(item=item, supplier=supplier, location=dc, priority=1)
        arrival = current + timedelta(days=10)
        c.operationplan(
            ordertype="PO",
            item=item,
            location=dc,
            supplier=supplier,
            quantity=10,
            end=arrival,
            status="confirmed",
        )
        # Disable buying another PO, leaving only the committed future receipt.
        for r in item.itemsuppliers:
            r.priority = 0
        d = demand(shop, days=1)
        solve(rebalance=False)
        assert d.planned_quantity == 10
        assert all(p.start >= arrival for p in transfers())
        delivery = next(
            p for p in c.operationplans() if p.demand and p.demand.name == d.name
        )
        assert delivery.start >= arrival + timedelta(days=2)
    elif name == "rebalance_not_double_counted":
        buffer(dc, 20, minimum=5, maximum=5)
        buffer(shop, 0, minimum=5)
        route(dc, shop)
        d = demand(shop, 20)
        solve(rebalance=True)
        assert d.planned_quantity <= 20
        assert sum(p.quantity for p in transfers()) <= 20
    elif name == "zero_push_weight":
        other = c.location_default(name="R_OTHER")
        b = buffer(dc, 20, maximum=10)
        b.push_mode = True
        buffer(shop)
        buffer(other)
        a = route(dc, shop)
        a.push_priority = 0
        b = route(dc, other)
        b.push_priority = 1
        solve(rebalance=False)
        assert all("R_SHOP" not in p.operation.name for p in transfers())
        assert sum(p.quantity for p in transfers()) == 10
    elif name == "network_purchase_without_rebalance":
        rich = c.location_default(name="R_RICH")
        buffer(dc)
        buffer(shop)
        buffer(rich, 30, maximum=10)
        route(dc, rich, 1)
        route(dc, shop, 1)
        item.global_purchase = True
        c.itemsupplier(item=item, supplier=supplier, location=dc, priority=1)
        d = demand(shop, 10, days=4)
        solve(rebalance=False)
        assert d.planned_quantity == 10
        assert not purchases()
        assert any("R_RICH to R_DC" in p.operation.name for p in transfers())
    elif name == "partial_now_and_later":
        buffer(dc, 5)
        c.itemsupplier(item=item, supplier=supplier, location=dc, priority=1)
        c.operationplan(
            ordertype="PO",
            item=item,
            location=dc,
            supplier=supplier,
            quantity=5,
            end=current + timedelta(days=10),
            status="confirmed",
        )
        for r in item.itemsuppliers:
            r.priority = 0
        d = demand(dc, 10, days=1)
        solve(rebalance=False)
        assert d.planned_quantity == 10
        deliveries = [
            p for p in c.operationplans() if p.demand and p.demand.name == d.name
        ]
        assert (
            sum(
                p.quantity for p in deliveries if p.start < current + timedelta(days=10)
            )
            == 5
        )
    elif name == "dated_local_reservation":
        buffer(dc)
        buffer(shop)
        route(dc, shop)
        c.itemsupplier(item=item, supplier=supplier, location=dc, priority=1)
        demand(dc, 5, days=10)
        d = c.demand_default(
            name="R_DOWNSTREAM",
            item=item,
            location=shop,
            quantity=10,
            due=current + timedelta(days=2),
        )
        solve(rebalance=False)
        assert d.planned_quantity == 10
        assert sum(p.quantity for p in transfers() if p.end <= d.due) == 10
    elif name == "cycle_rejected":
        buffer(dc)
        buffer(shop)
        route(dc, shop)
        route(shop, dc)
        demand(shop)
        try:
            solve(rebalance=False)
        except Exception as e:
            assert "cycle" in str(e).lower()
        else:
            raise AssertionError("cyclic network accepted")
    elif name == "local_demand_not_exported_twice":
        buffer(dc, 10)
        buffer(shop)
        route(dc, shop)
        d = demand(dc, 8)
        c.demand_default(
            name="R_DOWNSTREAM",
            item=item,
            location=shop,
            quantity=8,
            due=current + timedelta(days=3),
        )
        solve(rebalance=False)
        assert d.planned_quantity + sum(p.quantity for p in transfers()) <= 10
    else:
        raise ValueError(name)


CASES = [
    "manufacturing_chain",
    "disabled_manufacturing",
    "expired_manufacturing",
    "pure_network",
    "rebalance_timeline_early",
    "rebalance_timeline_late",
    "rebalance_timeline_downstream",
    "rebalance_lot_protection",
    "rebalance_cost_unit_block",
    "rebalance_cost_total_block",
    "rebalance_cost_boundary",
    "partial_stock_purchase",
    "purchase_lot_carry",
    "late_multihop",
    "future_confirmed_supply",
    "rebalance_not_double_counted",
    "zero_push_weight",
    "cycle_rejected",
    "local_demand_not_exported_twice",
    "network_purchase_without_rebalance",
    "partial_now_and_later",
    "dated_local_reservation",
]
if __name__ == "__main__":
    if len(sys.argv) > 1:
        run_case(sys.argv[1])
        print("PASS", sys.argv[1])
    else:
        failed = 0
        for case in CASES:
            result = subprocess.run([sys.executable, __file__, case], cwd=ROOT)
            failed += result.returncode != 0
        print(f"{len(CASES)-failed} passed, {failed} failed")
        sys.exit(bool(failed))
