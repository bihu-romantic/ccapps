#!/usr/bin/env python3
"""Acceptance checks for plan.solver=distribution."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta

# Ensure local lib is used
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.environ.setdefault("ccAPPS_HOME", os.path.join(ROOT, "bin"))
os.environ["LD_LIBRARY_PATH"] = (
    os.path.join(ROOT, "bin")
    + ":"
    + os.path.join(ROOT, "third_party", "or-tools", "lib")
    + ":"
    + os.environ.get("LD_LIBRARY_PATH", "")
)

import ccAPPS  # noqa: E402


RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    mark = "PASS" if cond else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))


def wipe():
    # Fresh interpreter state isn't available; delete entities we created by name prefix.
    # Safer: only use unique prefixes per case and erase proposed plans.
    for op in list(ccAPPS.operationplans()):
        try:
            op.delete()
        except Exception:
            pass


def dos():
    out = []
    for op in ccAPPS.operationplans():
        name = op.operation.name if op.operation else ""
        if " from " in name and " to " in name and op.status != "closed":
            out.append(op)
    return out


def planned(name):
    for d in ccAPPS.demands():
        if d.name == name:
            return float(d.planned_quantity or 0)
    return 0.0


def case_fair_share_scarce():
    wipe()
    item = ccAPPS.item_mts(name="T_FS_ITEM")
    dc = ccAPPS.location_default(name="T_FS_DC")
    a = ccAPPS.location_default(name="T_FS_A")
    b = ccAPPS.location_default(name="T_FS_B")
    ccAPPS.itemdistribution(item=item, origin=dc, destination=a, leadtime=86400, priority=1)
    ccAPPS.itemdistribution(item=item, origin=dc, destination=b, leadtime=86400, priority=1)
    ccAPPS.buffer_default(name="T_FS_ITEM @ T_FS_DC", item=item, location=dc, onhand=6)
    ccAPPS.buffer_default(name="T_FS_ITEM @ T_FS_A", item=item, location=a, onhand=0)
    ccAPPS.buffer_default(name="T_FS_ITEM @ T_FS_B", item=item, location=b, onhand=0)
    due = datetime(2026, 11, 20)
    ccAPPS.demand_default(name="T_FS_A", item=item, location=a, quantity=10, due=due)
    ccAPPS.demand_default(name="T_FS_B", item=item, location=b, quantity=10, due=due)
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    qty = sorted(float(op.quantity) for op in dos() if "T_FS_DC" in (op.operation.name or ""))
    check(
        "fair share scarce 6 -> 3+3",
        qty == [3.0, 3.0],
        f"DO qtys={qty}, planned A/B={planned('T_FS_A')}/{planned('T_FS_B')}",
    )


def case_enough_supply():
    wipe()
    item = ccAPPS.item_mts(name="T_OK_ITEM")
    dc = ccAPPS.location_default(name="T_OK_DC")
    a = ccAPPS.location_default(name="T_OK_A")
    b = ccAPPS.location_default(name="T_OK_B")
    ccAPPS.itemdistribution(item=item, origin=dc, destination=a, leadtime=0, priority=1)
    ccAPPS.itemdistribution(item=item, origin=dc, destination=b, leadtime=0, priority=1)
    ccAPPS.buffer_default(name="T_OK_ITEM @ T_OK_DC", item=item, location=dc, onhand=30)
    ccAPPS.buffer_default(name="T_OK_ITEM @ T_OK_A", item=item, location=a, onhand=0)
    ccAPPS.buffer_default(name="T_OK_ITEM @ T_OK_B", item=item, location=b, onhand=0)
    due = datetime(2026, 11, 20)
    ccAPPS.demand_default(name="T_OK_A", item=item, location=a, quantity=10, due=due)
    ccAPPS.demand_default(name="T_OK_B", item=item, location=b, quantity=10, due=due)
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    check(
        "enough supply fully fills both",
        planned("T_OK_A") == 10 and planned("T_OK_B") == 10,
        f"planned A/B={planned('T_OK_A')}/{planned('T_OK_B')}",
    )


def case_priority_without_fairshare():
    wipe()
    item = ccAPPS.item_mts(name="T_PR_ITEM")
    dc = ccAPPS.location_default(name="T_PR_DC")
    a = ccAPPS.location_default(name="T_PR_A")
    b = ccAPPS.location_default(name="T_PR_B")
    # Lower priority number on route A = preferred under non-fair-share?
    # Allocation without fair share uses edge priority then earliest due.
    ccAPPS.itemdistribution(
        item=item, origin=dc, destination=a, leadtime=0, priority=1
    )
    ccAPPS.itemdistribution(
        item=item, origin=dc, destination=b, leadtime=0, priority=2
    )
    ccAPPS.buffer_default(name="T_PR_ITEM @ T_PR_DC", item=item, location=dc, onhand=6)
    ccAPPS.buffer_default(name="T_PR_ITEM @ T_PR_A", item=item, location=a, onhand=0)
    ccAPPS.buffer_default(name="T_PR_ITEM @ T_PR_B", item=item, location=b, onhand=0)
    due = datetime(2026, 11, 20)
    ccAPPS.demand_default(name="T_PR_A", item=item, location=a, quantity=10, due=due)
    ccAPPS.demand_default(name="T_PR_B", item=item, location=b, quantity=10, due=due)
    ccAPPS.solver_distribution(loglevel=0, fairshare=False, bomMode="skip").solve()
    # Without fair share, priority path A should get all 6 first.
    check(
        "fairshare=off prefers higher-priority path",
        planned("T_PR_A") == 6 and planned("T_PR_B") == 0,
        f"planned A/B={planned('T_PR_A')}/{planned('T_PR_B')}",
    )


def case_purchase_then_ship():
    wipe()
    item = ccAPPS.item_mts(name="T_PO_ITEM")
    dc = ccAPPS.location_default(name="T_PO_DC")
    store = ccAPPS.location_default(name="T_PO_STORE")
    ccAPPS.itemdistribution(
        item=item, origin=dc, destination=store, leadtime=86400, priority=1
    )
    sup = ccAPPS.supplier_default(name="T_PO_SUP")
    ccAPPS.itemsupplier(
        item=item, supplier=sup, location=dc, leadtime=2 * 86400, priority=1
    )
    ccAPPS.buffer_default(name="T_PO_ITEM @ T_PO_DC", item=item, location=dc, onhand=0)
    ccAPPS.buffer_default(
        name="T_PO_ITEM @ T_PO_STORE", item=item, location=store, onhand=0
    )
    due = datetime(2026, 12, 1)
    ccAPPS.demand_default(
        name="T_PO_D", item=item, location=store, quantity=12, due=due
    )
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    pos = [
        op
        for op in ccAPPS.operationplans()
        if op.status != "closed"
        and op.operation
        and "Purchase" in op.operation.name
        and "T_PO_ITEM" in op.operation.name
    ]
    ship = [
        op
        for op in dos()
        if "T_PO_DC" in (op.operation.name or "")
        and "T_PO_STORE" in (op.operation.name or "")
    ]
    check(
        "purchase at DC then ship to store",
        len(pos) >= 1
        and abs(sum(float(p.quantity) for p in pos) - 12) < 1e-6
        and len(ship) >= 1
        and planned("T_PO_D") == 12,
        f"PO={[p.quantity for p in pos]} DO={[s.quantity for s in ship]} planned={planned('T_PO_D')}",
    )


def case_lot_fit():
    wipe()
    item = ccAPPS.item_mts(name="T_LOT_ITEM")
    dc = ccAPPS.location_default(name="T_LOT_DC")
    a = ccAPPS.location_default(name="T_LOT_A")
    ccAPPS.itemdistribution(
        item=item,
        origin=dc,
        destination=a,
        leadtime=0,
        priority=1,
        size_minimum=5,
        size_multiple=5,
    )
    ccAPPS.buffer_default(name="T_LOT_ITEM @ T_LOT_DC", item=item, location=dc, onhand=6)
    ccAPPS.buffer_default(name="T_LOT_ITEM @ T_LOT_A", item=item, location=a, onhand=0)
    ccAPPS.demand_default(
        name="T_LOT_D",
        item=item,
        location=a,
        quantity=10,
        due=datetime(2026, 11, 20),
    )
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    ship = [op for op in dos() if "T_LOT_DC" in (op.operation.name or "")]
    qty = float(ship[0].quantity) if ship else -1
    check(
        "scarce lot fit rounds down to multiple",
        qty == 5 and planned("T_LOT_D") == 5,
        f"DO={qty} planned={planned('T_LOT_D')}",
    )


def case_multidue():
    wipe()
    item = ccAPPS.item_mts(name="T_MD_ITEM")
    dc = ccAPPS.location_default(name="T_MD_DC")
    a = ccAPPS.location_default(name="T_MD_A")
    b = ccAPPS.location_default(name="T_MD_B")
    ccAPPS.itemdistribution(item=item, origin=dc, destination=a, leadtime=0, priority=1)
    ccAPPS.itemdistribution(item=item, origin=dc, destination=b, leadtime=0, priority=1)
    ccAPPS.buffer_default(name="T_MD_ITEM @ T_MD_DC", item=item, location=dc, onhand=6)
    ccAPPS.buffer_default(name="T_MD_ITEM @ T_MD_A", item=item, location=a, onhand=0)
    ccAPPS.buffer_default(name="T_MD_ITEM @ T_MD_B", item=item, location=b, onhand=0)
    d1 = datetime(2026, 11, 15)
    d2 = datetime(2026, 11, 25)
    ccAPPS.demand_default(name="T_MD_A1", item=item, location=a, quantity=4, due=d1)
    ccAPPS.demand_default(name="T_MD_B1", item=item, location=b, quantity=4, due=d1)
    ccAPPS.demand_default(name="T_MD_A2", item=item, location=a, quantity=2, due=d2)
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    check(
        "multi-due: early fair share, late unmet",
        planned("T_MD_A1") == 3
        and planned("T_MD_B1") == 3
        and planned("T_MD_A2") == 0,
        f"A1/B1/A2={planned('T_MD_A1')}/{planned('T_MD_B1')}/{planned('T_MD_A2')}",
    )


def case_safety_stock_pull():
    wipe()
    item = ccAPPS.item_mts(name="T_SS_ITEM")
    dc = ccAPPS.location_default(name="T_SS_DC")
    store = ccAPPS.location_default(name="T_SS_STORE")
    ccAPPS.itemdistribution(
        item=item, origin=dc, destination=store, leadtime=86400, priority=1
    )
    ccAPPS.buffer_default(
        name="T_SS_ITEM @ T_SS_DC", item=item, location=dc, onhand=50, minimum=0
    )
    ccAPPS.buffer_default(
        name="T_SS_ITEM @ T_SS_STORE", item=item, location=store, onhand=2, minimum=10
    )
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    ship = [
        op
        for op in dos()
        if "T_SS_DC" in (op.operation.name or "")
        and "T_SS_STORE" in (op.operation.name or "")
    ]
    qty = sum(float(op.quantity) for op in ship)
    check(
        "safety stock gap pulls DO from DC",
        abs(qty - 8) < 1e-6,
        f"DO total={qty}",
    )


def case_forecast_demand_pull():
    """Downstream forecast Demand pulls DO from DC (normal distribution case)."""
    wipe()
    item = ccAPPS.item_mts(name="T_FC_ITEM")
    dc = ccAPPS.location_default(name="T_FC_DC")
    shop = ccAPPS.location_default(name="T_FC_SHOP")
    ccAPPS.itemdistribution(
        item=item, origin=dc, destination=shop, leadtime=0, priority=1
    )
    ccAPPS.buffer_default(
        name="T_FC_ITEM @ T_FC_DC", item=item, location=dc, onhand=20, minimum=0
    )
    ccAPPS.buffer_default(
        name="T_FC_ITEM @ T_FC_SHOP", item=item, location=shop, onhand=0, minimum=0
    )
    due = datetime.now() + timedelta(days=7)
    # Forecast is represented as an open Demand at the shop (forecastnet bucket).
    ccAPPS.demand_default(
        name="T_FC_FORECAST", item=item, location=shop, quantity=12, due=due
    )
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    total = sum(
        float(op.quantity)
        for op in dos()
        if op.operation and "T_FC_ITEM" in (op.operation.name or "")
    )
    check(
        "forecast Demand at shop pulls DO from DC",
        abs(total - 12.0) < 1e-6 and abs(planned("T_FC_FORECAST") - 12.0) < 1e-6,
        f"DO={total} planned={planned('T_FC_FORECAST')}",
    )


def case_rebalance_reverse():
    """Overstocked shop returns excess to DC; sibling gap uses that stock."""
    wipe()
    item = ccAPPS.item_mts(name="T_RB_ITEM")
    dc = ccAPPS.location_default(name="T_RB_DC")
    rich = ccAPPS.location_default(name="T_RB_RICH")
    poor = ccAPPS.location_default(name="T_RB_POOR")
    ccAPPS.itemdistribution(
        item=item,
        origin=dc,
        destination=rich,
        leadtime=0,
        priority=1,
        size_multiple=0,
    )
    ccAPPS.itemdistribution(
        item=item,
        origin=dc,
        destination=poor,
        leadtime=0,
        priority=1,
        size_multiple=0,
    )
    # Rich shop far above target; poor shop below SS; DC empty.
    ccAPPS.buffer_default(
        name="T_RB_ITEM @ T_RB_DC",
        item=item,
        location=dc,
        onhand=0,
        minimum=0,
        maximum=0,
    )
    ccAPPS.buffer_default(
        name="T_RB_ITEM @ T_RB_RICH",
        item=item,
        location=rich,
        onhand=40,
        minimum=5,
        maximum=10,
    )
    ccAPPS.buffer_default(
        name="T_RB_ITEM @ T_RB_POOR",
        item=item,
        location=poor,
        onhand=0,
        minimum=8,
        maximum=8,
    )
    ccAPPS.solver_distribution(
        loglevel=0, fairshare=True, rebalance=True, bomMode="skip"
    ).solve()
    reverse = sum(
        float(op.quantity)
        for op in dos()
        if op.operation
        and "T_RB_ITEM" in (op.operation.name or "")
        and " from T_RB_RICH" in (op.operation.name or "")
        and " to T_RB_DC" in (op.operation.name or "")
    )
    to_poor = sum(
        float(op.quantity)
        for op in dos()
        if op.operation
        and "T_RB_ITEM" in (op.operation.name or "")
        and " from T_RB_DC" in (op.operation.name or "")
        and " to T_RB_POOR" in (op.operation.name or "")
    )
    # Rich excess 40-10=30 returned; poor SS gap 8 filled from that return.
    check(
        "rebalance: rich shop returns excess, poor shop filled",
        abs(reverse - 30.0) < 1e-6 and abs(to_poor - 8.0) < 1e-6,
        f"reverse={reverse} to_poor={to_poor}",
    )


def case_rebalance_lateral():
    """Direct route from overstock shop to short shop moves min(excess, gap)."""
    wipe()
    item = ccAPPS.item_mts(name="T_RBL_ITEM")
    rich = ccAPPS.location_default(name="T_RBL_RICH")
    poor = ccAPPS.location_default(name="T_RBL_POOR")
    ccAPPS.itemdistribution(
        item=item,
        origin=rich,
        destination=poor,
        leadtime=0,
        priority=1,
        size_multiple=0,
    )
    ccAPPS.buffer_default(
        name="T_RBL_ITEM @ T_RBL_RICH",
        item=item,
        location=rich,
        onhand=40,
        minimum=5,
        maximum=10,
    )
    ccAPPS.buffer_default(
        name="T_RBL_ITEM @ T_RBL_POOR",
        item=item,
        location=poor,
        onhand=0,
        minimum=8,
        maximum=8,
    )
    ccAPPS.solver_distribution(
        loglevel=0, fairshare=True, rebalance=True, bomMode="skip"
    ).solve()
    lateral = sum(
        float(op.quantity)
        for op in dos()
        if op.operation
        and "T_RBL_ITEM" in (op.operation.name or "")
        and " from T_RBL_RICH" in (op.operation.name or "")
        and " to T_RBL_POOR" in (op.operation.name or "")
    )
    # Phase1: min(excess 30, gap 8) = 8. Remaining rich excess 22 has no upstream
    # reverse path in this toy network.
    check(
        "rebalance: lateral excess shop feeds short shop",
        abs(lateral - 8.0) < 1e-6,
        f"lateral={lateral}",
    )


def case_push_excess():
    wipe()
    item = ccAPPS.item_mts(name="T_PUSH_ITEM")
    dc = ccAPPS.location_default(name="T_PUSH_DC")
    a = ccAPPS.location_default(name="T_PUSH_A")
    b = ccAPPS.location_default(name="T_PUSH_B")
    r1 = ccAPPS.itemdistribution(
        item=item,
        origin=dc,
        destination=a,
        leadtime=0,
        priority=1,
        size_multiple=0,
    )
    r2 = ccAPPS.itemdistribution(
        item=item,
        origin=dc,
        destination=b,
        leadtime=0,
        priority=1,
        size_multiple=0,
    )
    r1.push_priority = 1.0
    r2.push_priority = 3.0
    buf = ccAPPS.buffer_default(
        name="T_PUSH_ITEM @ T_PUSH_DC",
        item=item,
        location=dc,
        onhand=40,
        minimum=0,
        maximum=10,
    )
    buf.push_mode = True
    ccAPPS.buffer_default(name="T_PUSH_ITEM @ T_PUSH_A", item=item, location=a, onhand=0)
    ccAPPS.buffer_default(name="T_PUSH_ITEM @ T_PUSH_B", item=item, location=b, onhand=0)
    ccAPPS.solver_distribution(
        loglevel=0, fairshare=True, pushexcess=True, bomMode="skip"
    ).solve()
    to_a = sum(
        float(op.quantity)
        for op in dos()
        if " to T_PUSH_A" in (op.operation.name or "")
    )
    to_b = sum(
        float(op.quantity)
        for op in dos()
        if " to T_PUSH_B" in (op.operation.name or "")
    )
    # excess = 40-10 = 30, weights 1:3 -> 7.5 and 22.5
    check(
        "push excess by push_priority weights 1:3",
        abs(to_a - 7.5) < 1e-6 and abs(to_b - 22.5) < 1e-6,
        f"to_a={to_a} to_b={to_b}",
    )


def case_scenario2_network():
    """Load tennis network + forecastplan from scenario2; plan forecast & SS."""
    import psycopg2

    wipe()
    conn = psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        user=os.environ.get("POSTGRES_USER", "ccapps"),
        password=os.environ.get("POSTGRES_PASSWORD", "ccapps"),
        dbname=os.environ.get("POSTGRES_DBNAME", "ccapps") + "2",
    )
    cur = conn.cursor()
    cur.execute(
        "select value from common_parameter where name='currentdate' limit 1"
    )
    row = cur.fetchone()
    current = datetime.fromisoformat(str(row[0]).replace("Z", "")) if row else datetime(2021, 2, 1)
    # Align plan current with scenario2 so forecast due dates are in horizon.
    try:
        ccAPPS.settings.current = current
    except Exception:
        pass

    cur.execute(
        """
        select distinct i.name
        from itemdistribution d
        join item i on i.name=d.item_id
        where coalesce(d.priority,1)>0
        """
    )
    items = {}
    for (name,) in cur.fetchall():
        items[name] = ccAPPS.item_mts(name=f"S2_{name}")

    cur.execute(
        """
        select distinct loc
        from (
          select origin_id as loc from itemdistribution where coalesce(priority,1)>0
          union
          select location_id from itemdistribution where coalesce(priority,1)>0
        ) t
        """
    )
    locs = {}
    for (name,) in cur.fetchall():
        locs[name] = ccAPPS.location_default(name=f"S2_{name}")

    cur.execute(
        """
        select item_id, origin_id, location_id,
               extract(epoch from coalesce(leadtime,'0'))::bigint,
               coalesce(priority,1)
        from itemdistribution
        where coalesce(priority,1)>0
        """
    )
    route_count = 0
    for item, origin, dest, lt, prio in cur.fetchall():
        if item not in items or origin not in locs or dest not in locs:
            continue
        ccAPPS.itemdistribution(
            item=items[item],
            origin=locs[origin],
            destination=locs[dest],
            leadtime=int(lt or 0),
            priority=int(prio or 1),
        )
        route_count += 1

    cur.execute(
        """
        select b.item_id, b.location_id,
               coalesce(b.onhand,0), coalesce(b.minimum,0)
        from buffer b
        join itemdistribution d
          on d.item_id=b.item_id
         and (d.origin_id=b.location_id or d.location_id=b.location_id)
        where coalesce(d.priority,1)>0
        group by b.item_id, b.location_id, b.onhand, b.minimum
        """
    )
    buf_count = 0
    gaps = 0
    for item, loc, onhand, minimum in cur.fetchall():
        if item not in items or loc not in locs:
            continue
        oh = float(onhand or 0)
        ss = float(minimum or 0)
        if ss > oh + 1e-6:
            gaps += 1
        ccAPPS.buffer_default(
            name=f"S2_{item} @ S2_{loc}",
            item=items[item],
            location=locs[loc],
            onhand=oh,
            minimum=ss,
        )
        buf_count += 1

    # Purchases at RDC when present
    cur.execute(
        """
        select distinct s.item_id, s.location_id, s.supplier_id,
               extract(epoch from coalesce(s.leadtime,'0'))::bigint
        from itemsupplier s
        where coalesce(s.priority,1)>0 and s.location_id is not null
        """
    )
    suppliers = {}
    for item, loc, supplier, lt in cur.fetchall():
        if item not in items or loc not in locs:
            continue
        if supplier not in suppliers:
            suppliers[supplier] = ccAPPS.supplier_default(name=f"S2_{supplier}")
        ccAPPS.itemsupplier(
            item=items[item],
            supplier=suppliers[supplier],
            location=locs[loc],
            leadtime=int(lt or 0),
            priority=1,
        )

    # Materialize scenario2 forecastplan as open Demands at shop destinations.
    # Due = middle of bucket (matches forecast.DueWithinBucket=middle).
    horizon_end = current + timedelta(days=90)
    cur.execute(
        """
        select f.item_id, f.location_id, fp.startdate, fp.enddate, fp.forecastnet
        from forecast f
        join forecastplan fp
          on fp.item_id=f.item_id
         and fp.location_id=f.location_id
         and fp.customer_id=f.customer_id
        join itemdistribution d
          on d.item_id=f.item_id
         and d.location_id=f.location_id
         and coalesce(d.priority,1)>0
        where f.planned
          and coalesce(fp.forecastnet,0) > 0
          and fp.enddate > %s
          and fp.startdate < %s
        order by fp.startdate, f.name
        """,
        (current, horizon_end),
    )
    fcst_count = 0
    fcst_qty = 0.0
    for item, loc, start, end, net in cur.fetchall():
        if item not in items or loc not in locs:
            continue
        qty = float(net or 0)
        if qty <= 1e-6:
            continue
        st = start.replace(tzinfo=None) if getattr(start, "tzinfo", None) else start
        ed = end.replace(tzinfo=None) if getattr(end, "tzinfo", None) else end
        due = st + (ed - st) / 2
        ccAPPS.demand_default(
            name=f"S2_FCST_{fcst_count}_{item}_{loc}",
            item=items[item],
            location=locs[loc],
            quantity=qty,
            due=due,
        )
        fcst_count += 1
        fcst_qty += qty

    conn.close()
    ccAPPS.solver_distribution(loglevel=0, fairshare=True, bomMode="skip").solve()
    s2_dos = [
        op
        for op in dos()
        if op.operation and "S2_" in op.operation.name and " from " in op.operation.name
    ]
    total = sum(float(op.quantity) for op in s2_dos)
    planned_fcst = 0.0
    for d in ccAPPS.demands():
        if d.name and str(d.name).startswith("S2_FCST_"):
            pq = getattr(d, "planned_quantity", None)
            if pq is None:
                pq = getattr(d, "plannedQuantity", 0)
            planned_fcst += float(pq or 0)
    check(
        "scenario2 network: forecast + SS generate distribution orders",
        fcst_count > 0
        and gaps > 0
        and len(s2_dos) > 0
        and total > 0
        and planned_fcst > 0,
        f"routes={route_count} buffers={buf_count} ss_gaps={gaps} "
        f"fcst_buckets={fcst_count} fcst_qty={fcst_qty:.1f} "
        f"planned_fcst={planned_fcst:.1f} dos={len(s2_dos)} qty={total:.1f}",
    )


def main():
    print("=== distribution solver acceptance ===")
    print("has solver_distribution:", hasattr(ccAPPS, "solver_distribution"))
    case_fair_share_scarce()
    case_enough_supply()
    case_priority_without_fairshare()
    case_purchase_then_ship()
    case_lot_fit()
    case_multidue()
    case_safety_stock_pull()
    case_forecast_demand_pull()
    case_rebalance_reverse()
    case_rebalance_lateral()
    case_push_excess()
    try:
        case_scenario2_network()
    except Exception as exc:
        check("scenario2 network", False, str(exc))

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n=== summary: {passed} passed, {failed} failed / {len(RESULTS)} ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
