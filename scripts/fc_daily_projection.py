"""Report-only dated inventory balances for daily-plan review."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

ZERO = Decimal("0")


def number(value):
    return value if isinstance(value, Decimal) else Decimal(str(value or 0))


def inventory_events(flows, demands, start):
    """Keep real planned movements; replace open-order shipments by due demand."""
    selected = {
        d["name"]: d
        for d in demands
        if d.get("status") == "open" and number(d.get("quantity")) > 0
    }
    result = defaultdict(list)
    for f in flows:
        q = number(f.get("quantity"))
        date = f["flowdate"]
        if f.get("type") == "STCK" or date < start or not q:
            continue
        if f.get("type") == "DLVR" and q < 0 and f.get("demand_id") in selected:
            continue
        key = (f["item_id"], f["location_id"])
        result[key].append(
            (date, q, "receipt" if q > 0 else "movement", str(f.get("operationplan_id") or ""))
        )
    for d in selected.values():
        if not d.get("item_id") or not d.get("location_id"):
            continue
        result[(d["item_id"], d["location_id"])].append(
            (max(start, d["due"]), -number(d["quantity"]), "demand", d["name"])
        )
    return result


def fulfillment_events(flows, demands, start, categories=("预警",)):
    """已有库存 + 生产入库 − 到期应交；默认只扣到期预警净需求，不计领用/调拨。"""
    selected = {
        d["name"]: d
        for d in demands
        if d.get("status") == "open"
        and number(d.get("quantity")) > 0
        and (categories is None or d.get("category") in categories)
    }
    result = defaultdict(list)
    for f in flows:
        q = number(f.get("quantity"))
        date = f["flowdate"]
        if date < start or not q:
            continue
        if f.get("type") == "MO" and q > 0:
            result[(f["item_id"], f["location_id"])].append(
                (date, q, "receipt", str(f.get("operationplan_id") or ""))
            )
    for d in selected.values():
        if not d.get("item_id") or not d.get("location_id"):
            continue
        result[(d["item_id"], d["location_id"])].append(
            (max(start, d["due"]), -number(d["quantity"]), "demand", d["name"])
        )
    return result


def project_days(opening, events, start, days=3):
    """A production day is [08:00,next 08:00); include the final endpoint.

    due_gap: worst balance right after a due-demand event that day.
    If the day has no due, due_gap equals closing (stock + production), so a
    zero opening with same-day output is not shown as 0.
    """
    opening = number(opening)
    grouped = defaultdict(lambda: defaultdict(lambda: ZERO))
    for date, quantity, kind, _reference in events:
        when = max(start, date)
        # Keep the real timestamp. At a shift boundary settle production and
        # delivery together before counting the next shift's opening issues.
        closing = kind in ("shift_demand", "shift_receipt")
        if kind == "shift_issue" and when == start + timedelta(days=days):
            continue
        if kind.startswith("shift_"):
            kind = "movement" if kind == "shift_issue" else kind[6:]
        phase = 0 if closing and when > start and (when-start).seconds == 0 and not when.microsecond else 1
        grouped[when, phase][kind] += number(quantity)
    moments = sorted(grouped)
    pos = 0
    balance = opening
    result = []
    for i in range(days):
        a, b = start + timedelta(days=i), start + timedelta(days=i + 1)
        day_open = balance
        minimum = balance
        due_gap = None
        totals = defaultdict(lambda: ZERO)
        while pos < len(moments) and (moments[pos] <= (b, 0) or i == days - 1 and moments[pos][0] == b):
            row = grouped[moments[pos]]
            for kind, quantity in row.items():
                totals[kind] += quantity
            # All events at the same timestamp settle together.
            balance += sum(row.values(), ZERO)
            minimum = min(minimum, balance)
            if row.get("demand", ZERO):
                due_gap = balance if due_gap is None else min(due_gap, balance)
            pos += 1
        if due_gap is None:
            due_gap = balance
        result.append(
            dict(
                start=a,
                end=b,
                opening=day_open,
                receipts=totals["receipt"],
                movement_out=-totals["movement"],
                due_demand=-totals["demand"],
                closing=balance,
                minimum=minimum,
                due_gap=due_gap,
            )
        )
    return result


def raw_workshop_projection(inventory, alarms, flows, start, location):
    """Raw stock and factory ledger; reserved shipments are separate orders."""
    components = defaultdict(Counter)
    for code, _org, immediate, finished, pending in inventory:
        if not code:
            continue
        totals = components[str(code).strip(), location]
        totals["immediate"] += number(immediate)
        totals["finished"] += number(finished)
        totals["reserved"] += number(pending)

    events = defaultdict(list)
    for line, (code, _org, due, quantity) in enumerate(alarms, 2):
        if not code or number(quantity) <= ZERO:
            continue
        if not isinstance(due, datetime):
            text = str(due).strip().replace("-", "/")
            due = datetime.strptime(text, "%Y/%m/%d %H:%M:%S" if ":" in text else "%Y/%m/%d")
        if due.time() == datetime.min.time():
            due = due.replace(hour=8) + timedelta(days=1)
        events[str(code).strip(), location].append(
            (max(start, due), -number(quantity), "shift_demand", str(line))
        )

    for flow in flows:
        # The material ledger already contains co-products and BOM issues.
        # Do not count headers, demand shipments or unfinished orders again.
        if flow["type"] != "MO" or flow["flowdate"] < start:
            continue
        qty = number(flow["quantity"])
        key = flow["item_id"], flow["location_id"]
        when = flow["flowdate"]
        kind = "shift_receipt" if qty > 0 else "shift_issue"
        events[key].append((when, qty, kind, str(flow.get("operationplan_id") or "")))
    return components, events
