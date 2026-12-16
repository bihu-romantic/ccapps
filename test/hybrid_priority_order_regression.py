"""FAS hybrid order: D1 alarm → unfinished-10 → D2 alarm → unfinished-20 → D3.

One scarce machine hour forces a single winner. Each case stamps unfinished
tiers and checks that the higher hybrid rank keeps the machine.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

case = sys.argv[1]
origin = datetime(2026, 10, 16, 8)
ccAPPS.settings.current = origin
location = ccAPPS.location(name="factory")
machine = ccAPPS.resource(name="machine", maximum=1)


def add(name, hours, due_hours, *, category, priority, unfinished=None):
    item = ccAPPS.item(name=name, category="自制")
    buffer = ccAPPS.buffer(name=name + " @ factory", item=item, location=location)
    operation = ccAPPS.operation_time_per(
        name="make_" + name, location=location, item=item, duration_per=3600
    )
    ccAPPS.flow(operation=operation, item=item, quantity=1, type="flow_end")
    ccAPPS.load(operation=operation, resource=machine, quantity=1)
    ship = ccAPPS.operation_delivery(name="ship_" + name, buffer=buffer)
    demand = ccAPPS.demand(
        name=name,
        item=item,
        location=location,
        quantity=hours,
        due=origin + timedelta(hours=due_hours),
        operation=ship,
        priority=priority,
        status="open",
        category=category,
        maxlateness=30 * 86400,
    )
    if unfinished is not None:
        demand.fc_unfinished_priority = float(unfinished)
    return demand


# Eight hours on day 1; each competing lot needs eight hours, so only one fits.
ccAPPS.readXMLdata(
    '''<plan><calendars><calendar name="machine_capacity" default="0">
      <buckets><bucket start="2026-10-16T08:00:00" end="2026-10-16T16:00:00" value="1"/>
      </buckets></calendar></calendars></plan>''',
    False,
    False,
)
machine.maximum_calendar = ccAPPS.calendar(name="machine_capacity")

expected = None
if case == "fas-unin10-beats-d2":
    # Unfinished-10 must beat a day-2 alarm even when the alarm has better
    # numeric priority (1 < 10 would win under classic day→priority sort).
    add("FC_UNIN_first", 8, 240, category="未入库", priority=10, unfinished=10)
    add("FC_ALARM_d2", 8, 40, category="预警", priority=1)
    expected = "FC_UNIN_first"
elif case == "fas-d2-beats-unin20":
    add("FC_ALARM_d2", 8, 40, category="预警", priority=1)
    add("FC_UNIN_later", 8, 240, category="未入库", priority=20, unfinished=20)
    expected = "FC_ALARM_d2"
elif case == "fas-d1-beats-unin10":
    add("FC_ALARM_d1", 8, 8, category="预警", priority=1)
    add("FC_UNIN_first", 8, 240, category="未入库", priority=10, unfinished=10)
    expected = "FC_ALARM_d1"
elif case == "fas-unin10-beats-unin20":
    add("FC_UNIN_first", 8, 240, category="未入库", priority=10, unfinished=10)
    add("FC_UNIN_later", 8, 240, category="未入库", priority=20, unfinished=20)
    expected = "FC_UNIN_first"
else:
    raise ValueError(case)

os.environ.update(FAS_JOB_ORDER="spt", FAS_IMPROVE_SECONDS="0")
solver = ccAPPS.solverFAS(constraints=52, plantype=1, loglevel=0)
solver.solve()
solver.commit()

# Unfinished dues sit after the window; judge the scarce machine by which
# manufacturing root kept capacity, not by in-window delivery dates.
covered = {}
for demand in ccAPPS.demands():
    if demand.status != "open":
        continue
    mfg = [
        p
        for p in ccAPPS.operationplans()
        if p.quantity > 0
        and isinstance(p.operation, ccAPPS.operation_time_per)
        and p.operation.name == "make_" + demand.name
    ]
    covered[demand.name] = bool(mfg)

assert covered.get(expected), (case, expected, covered)
losers = [name for name, ok in covered.items() if name != expected and ok]
assert not losers, (case, expected, covered)
print("PASS", case, expected)
