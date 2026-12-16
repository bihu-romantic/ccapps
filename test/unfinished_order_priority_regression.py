"""Exercise CP priority tiers on one machine, one case per process."""
from datetime import datetime, timedelta
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

case = sys.argv[1]
origin = datetime(2026, 10, 16, 8)
ccAPPS.settings.current = origin
loc = ccAPPS.location(name="factory")
machine = ccAPPS.resource(name="machine", maximum=1)
def add(name, tier, qty, start, due=8):
    item = ccAPPS.item(name=name, category="自制")
    buf = ccAPPS.buffer(name=name+" @ factory", item=item, location=loc)
    op = ccAPPS.operation_time_per(name="make_"+name, item=item, location=loc, duration_per=3600)
    ccAPPS.flow(operation=op, item=item, type="flow_end", quantity=1)
    ccAPPS.load(operation=op, resource=machine, quantity=1)
    ship = ccAPPS.operation_delivery(name="ship_"+name, buffer=buf) if tier==1 else op
    d = ccAPPS.demand(name=name, item=item, location=loc, quantity=qty, operation=ship,
                      due=origin+timedelta(hours=due if tier==1 else 240), priority=tier, status="open")
    if tier!=1:
        d.fc_unfinished_priority=float(tier)
    args = dict(demand=d) if tier!=1 else {}
    ccAPPS.operationplan(reference=name,operation=op,quantity=qty,start=origin+timedelta(hours=start),**args)
    if tier==1:
        ccAPPS.operationplan(reference="delivery",operation=ship,demand=d,quantity=qty,end=d.due)

mixed = case.startswith("mixed")
if case in ("mixed-first", "mixed-floor", "mixed-infeasible"):
    # Completing the warning by hour 8 precludes a 70-hour unfinished lot.
    add("first", 10, 70, 0)
    add("warning", 1, 5, 70)
    expected = {"warning"}
elif case in ("mixed", "mixed_delivery"):
    # A 23-hour lot and a day-two warning compete for a limited shift.
    # A third-day release constraint limits the shared resource.
    add("first", 10, 23, 0)
    add("warning", 1, 40, 23, due=41)
    block = ccAPPS.operation_fixed_time(name="reserved",location=loc,duration=12*3600)
    ccAPPS.load(operation=block,resource=machine,quantity=1)
    ccAPPS.operationplan(reference="reserved",operation=block,quantity=1,
                         start=origin+timedelta(hours=60),status="confirmed")
    expected = {"warning"} if case == "mixed_delivery" else {"first"}
elif case == "mixed-early":
    add("later", 20, 45, 0)
    add("first", 10, 23, 45)
    expected = {"first", "later"}
else:
    add("later", 20, 24, 0)
    add("first", 10, 23, 24)
    if case == "alarm":
        add("warning", 1, 5, 47)
    expected = {"warning"} if case == "alarm" else {"first"}
objective = "mixed_delivery" if case == "mixed_delivery" else "mixed" if mixed else "on_time_orders"
os.environ.update(CP_OBJECTIVE_METHOD="throughput", CP_PLANNING_MODE="throughput",
    CP_THROUGHPUT_OBJECTIVE=objective,CP_MATERIAL_MODE="all", CP_HORIZON_DAYS="3" if mixed else "1",
    CP_TIME_LIMIT_SECONDS="6",CP_WORKERS="1",CP_LOT_SPLIT="0",CP_ABORT_ON_CONFLICT="1")
os.environ["CP_FIRST_DAY_MIN_ORDERS"] = {"mixed-floor":"1", "mixed-infeasible":"2"}.get(case,"0")
if case == "mixed-infeasible":
    try:
        ccAPPS.run_cp()
    except Exception as error:
        assert "混合排程未找到可行方案" in str(error), error
        sys.exit(0)
    raise AssertionError("Infeasible minimum must not silently retain the baseline")
ccAPPS.run_cp()
chosen={p.reference for p in ccAPPS.operationplans() if p.quantity>0 and p.reference in ("first","later","warning")}
assert chosen == expected, chosen
if case == "mixed-early":
    assert next(p.end for p in ccAPPS.operationplans() if p.reference == "first") <= origin + timedelta(days=1)
print(case,chosen)
