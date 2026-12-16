"""Exercise real native solvers when later orders compete with earlier dues.

Run one case per process: cp-day1, cp-day2, cp-boundary, fas-priority,
fas-improve. Python only builds fixtures and checks the C++ result.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

case = sys.argv[1]
origin = datetime(2026, 12, 1, 8)
ccAPPS.settings.current = origin
location = ccAPPS.location(name="factory")
machine = ccAPPS.resource(name="machine", maximum=1)
staff = ccAPPS.resource(name="staff", category="人员", maximum=1)
demands = []


def order(name, hours, due_hours, priority=1, baseline_start=0):
    if case.endswith("-alarm-cutoff"):
        name = "FC_ALARM_" + name
    item = ccAPPS.item(name=name, category="自制")
    buffer = ccAPPS.buffer(name=name + " @ factory", item=item, location=location)
    operation = ccAPPS.operation_time_per(
        name="make_" + name, location=location, item=item, duration_per=3600
    )
    ccAPPS.flow(operation=operation, item=item, quantity=1, type="flow_end")
    ccAPPS.load(operation=operation, resource=machine, quantity=1)
    ccAPPS.load(operation=operation, resource=staff, quantity=1)
    ship = ccAPPS.operation_delivery(name="ship_" + name, buffer=buffer)
    demand = ccAPPS.demand(
        name=name, item=item, location=location, quantity=hours,
        due=origin + timedelta(hours=due_hours), operation=ship, priority=priority,
        status="open", maxlateness=30 * 86400,
    )
    if case.startswith("cp-"):
        ccAPPS.operationplan(
            reference="work_" + name, operation=operation, quantity=hours,
            start=origin + timedelta(hours=baseline_start),
        )
        ccAPPS.operationplan(
            reference="delivery_" + name, operation=ship, demand=demand,
            quantity=hours, end=origin + timedelta(hours=max(due_hours, baseline_start + hours)),
        )
    demands.append(demand)
    return demand


if case.startswith("cp-"):
    # Exactly eight machine hours are available in the whole window.
    # Four later 2-hour orders compete with one earlier 7-hour order.
    # A flat three-day count would reject the earlier order to score four.
    ccAPPS.readXMLdata('''<plan><calendars><calendar name="machine_capacity" default="0">
      <buckets><bucket start="2026-12-01T08:00:00" end="2026-12-01T16:00:00" value="1"/>
      </buckets></calendar></calendars></plan>''', False, False)
    calendar = ccAPPS.calendar(name="machine_capacity")
    machine.maximum_calendar = calendar
    earlier_due, later_due = {"cp-day1": (8, 40), "cp-day2": (40, 64),
                              "cp-boundary": (23, 24), "cp-alarm-cutoff": (24, 25)}[case]
    early = order("earlier", 7, earlier_due, priority=99)
    for i in range(4):
        order("later" + str(i), 2, later_due, baseline_start=7 + i * 2)
    os.environ.update(
        CP_OBJECTIVE_METHOD="throughput", CP_PLANNING_MODE="throughput",
        CP_THROUGHPUT_OBJECTIVE="on_time_orders", CP_MATERIAL_MODE="all",
        CP_HORIZON_DAYS="3", CP_TIME_LIMIT_SECONDS="8", CP_WORKERS="1",
        CP_LOT_SPLIT="0", CP_ABORT_ON_CONFLICT="1", CP_PROGRESS_TRACE="0",
    )
    ccAPPS.run_cp()
else:
    if case in ("fas-priority","fas-alarm-cutoff"):
        early = order("earlier", 7, 24 if case.endswith("-alarm-cutoff") else 8, priority=99)
        for i in range(3):
            order("later" + str(i), 14, 25 if case.endswith("-alarm-cutoff") else 64, priority=1)
        os.environ.update(FAS_JOB_ORDER="spt", FAS_IMPROVE_SECONDS="0")
    elif case == "fas-improve":
        order("long", 7, 8)
        order("short1", 2, 8)
        order("short2", 2, 8)
        os.environ.update(FAS_JOB_ORDER="lpt", FAS_IMPROVE_SECONDS="1")
    else:
        raise ValueError(case)
    solver = ccAPPS.solverFAS(constraints=52, plantype=1, loglevel=0)
    solver.solve()
    solver.commit()

results = {}
for demand in demands:
    shipments = [p for p in ccAPPS.operationplans()
                 if p.demand and p.demand.name == demand.name
                 and isinstance(p.operation, ccAPPS.operation_delivery)]
    ontime = sum(p.quantity for p in shipments if p.end <= demand.due)
    results[demand.name] = (ontime + 1e-6 >= demand.quantity,
                           [(p.quantity, str(p.end)) for p in shipments])
if case == "fas-improve":
    assert results["short1"][0] and results["short2"][0], results
    assert not results["long"][0], results
else:
    assert results[early.name][0], results
    if case.startswith("cp-"):
        assert sum(value[0] for value in results.values()) == 1, results
for buffer in ccAPPS.buffers():
    assert all(f.onhand >= -1e-6 for f in buffer.flowplans), buffer.name
print("PASS", case, results)
