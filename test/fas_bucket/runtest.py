"""Regression test for FAS forward allocation on a bucketized resource.

The XML command runner currently has an unrelated embedded-Python startup
failure.  Run the same engine model through the Python extension instead and
assert the scheduled load dates directly.
"""

from pathlib import Path

import ccAPPS


ccAPPS.readXMLfile(str(Path(__file__).with_name("fas_bucket.xmltest")), False, False)
solver = ccAPPS.solverFAS(plantype=1, constraints=20, loglevel=0)
solver.solve()
solver.commit()

bucket_loads = sorted(
    (load.resource.name, str(load.date), -load.quantity)
    for operationplan in ccAPPS.operationplans()
    for load in operationplan.loadplans
    if load.resource.name.endswith("bucket") or load.resource.name.startswith("daily bucket")
)

# ResourceBuckets resets capacity at calendar value transitions. A constant
# multi-year value is one bucket, not a daily calendar. The fixture supplies
# explicit daily boundaries (alternating capacities 10 and 11).
from collections import defaultdict
from datetime import datetime
used = defaultdict(float)
for resource, date, quantity in bucket_loads:
    day = datetime.fromisoformat(date).replace(hour=0, minute=0, second=0)
    used[resource, day] += quantity
for (resource, day), quantity in used.items():
    capacity = 10 + ((day - datetime(2020, 1, 1)).days % 2)
    assert quantity <= capacity + 1e-6, (resource, day, quantity, capacity)

assert len(bucket_loads) == 15, bucket_loads
assert not [p for p in ccAPPS.problems() if p.name == 'overload']
for demand in ccAPPS.demands():
    planned = sum(p.quantity for p in ccAPPS.operationplans() if p.demand == demand and not p.owner)
    assert planned + 1e-6 >= demand.quantity, (demand.name, planned, demand.quantity)

# Both capacity types must hold together, including the zero-capacity machine
# interval. Equipment stays assigned across an operation pause.
machine_loads = sorted(
    (load.operationplan.start, load.operationplan.end)
    for operationplan in ccAPPS.operationplans()
    for load in operationplan.loadplans
    if load.resource.name == "combined machine" and load.quantity < 0
)
assert len(machine_loads) == 2, machine_loads
for index, (start, end) in enumerate(machine_loads):
    assert end <= datetime(2020, 1, 1, 12) or start >= datetime(2020, 1, 2), (start, end)
    if index: assert machine_loads[index - 1][1] <= start, machine_loads
print('PASS: actual bucket capacity, all demand coverage and mixed continuous calendars')
