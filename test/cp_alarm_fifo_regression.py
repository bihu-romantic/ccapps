"""One real CP-SAT solve per process. Exercise overdue alarm reservations."""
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
item = ccAPPS.item(name="part", category="自制")
buffer = ccAPPS.buffer(name="part @ factory", item=item, location=location)
machine = ccAPPS.resource(name="machine", maximum=1)
op = ccAPPS.operation_time_per(name="make", location=location, item=item, duration_per=3600)
ccAPPS.flow(operation=op, item=item, quantity=1, type="flow_end")
ccAPPS.load(operation=op, resource=machine, quantity=1)
ship = ccAPPS.operation_delivery(name="ship", buffer=buffer)
# The first order cannot possibly be ready at hour 1. The later order
# is smaller and sorts first by name. 8 hours complete both, 4 only one.
hours = {"short":4, "catchup":8, "missing":8, "three":10}[case]
ccAPPS.readXMLdata(f'''<plan><calendars><calendar name="available" default="0">
<buckets><bucket start="{origin.isoformat()}" end="{(origin+timedelta(hours=hours)).isoformat()}" value="1"/>
</buckets></calendar></calendars></plan>''',False,False)
machine.maximum_calendar = ccAPPS.calendar(name="available")
orders = [("Z",6,1), ("A",2,24)]
if case == "three":
    orders.append(("B",2,48))
elapsed = 0
for name, q, due in orders:
    demand = ccAPPS.demand(name="FC_ALARM_"+name, item=item, location=location,
                           quantity=q, due=origin+timedelta(hours=due), operation=ship,
                           priority=1, status="open", maxlateness=30*86400)
    if name == "Z" and case=="missing":
        continue
    ccAPPS.operationplan(reference="work_"+name, operation=op, quantity=q,
                         start=origin+timedelta(hours=elapsed))
    elapsed += q
    ccAPPS.operationplan(reference="delivery_"+name, operation=ship, demand=demand,
                         quantity=q, end=origin+timedelta(hours=max(due,elapsed)))
os.environ.update(CP_OBJECTIVE_METHOD="throughput", CP_PLANNING_MODE="throughput",
                  CP_THROUGHPUT_OBJECTIVE="on_time_orders", CP_MATERIAL_MODE="all",
                  CP_HORIZON_DAYS="3", CP_TIME_LIMIT_SECONDS="5", CP_WORKERS="1",
                  CP_LOT_SPLIT="0", CP_ABORT_ON_CONFLICT="1", CP_PROGRESS_TRACE="0")
ccAPPS.run_cp()
flows = [(p.demand.name, p.end, p.quantity) for p in ccAPPS.operationplans()
         if p.demand and isinstance(p.operation,ccAPPS.operation_delivery)]
def shipped(name, end):
    return sum(q for k,d,q in flows if k=="FC_ALARM_"+name and d<=end)
for i,(name,q,due) in enumerate(orders):
    for k,d,amount in flows:
        if k=="FC_ALARM_"+name:
            assert all(shipped(old,d)>=need for old,need,_ in orders[:i]), flows
    if i and case in ("catchup","three"):
        assert shipped(name,origin+timedelta(hours=due))==q, flows
assert all(f.onhand >= -1e-6 for f in buffer.flowplans)
print("PASS",case,flows)
