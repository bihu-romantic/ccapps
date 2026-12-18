"""Alternate processes must honour duration and their auxiliary load capacity."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

mode = sys.argv[1] if len(sys.argv) > 1 else 'one-person'
assert mode in ('one-person', 'two-people', 'calendar-increase')
people_capacity = '2' if mode == 'two-people' else '1'
calendar = '''<calendars><calendar name="staffing" default="1"><buckets>
<bucket start="2026-10-16T08:30:00" end="2026-10-17T00:00:00" value="2"/>
</buckets></calendar></calendars>''' if mode == 'calendar-increase' else ''
maximum_calendar = '<maximum_calendar name="staffing"/>' if calendar else ''
ccAPPS.readXMLdata(f"""<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-10-16T08:00:00</current>
{calendar}
<resources><resource name="H01" maximum="1"/>
<resource name="PERSON" maximum="{people_capacity}">{maximum_calendar}</resource></resources>
<operations>
<operation name="A_SLOW" xsi:type="operation_time_per" duration_per="PT6M">
<loads><load><resource name="H01"/></load>
<load quantity="1"><resource name="PERSON"/></load></loads></operation>
<operation name="B_FAST" xsi:type="operation_time_per" duration_per="PT1M">
<loads><load><resource name="H01"/></load>
<load quantity="2"><resource name="PERSON"/></load></loads></operation>
<operation name="ALT" xsi:type="operation_alternate"><suboperations>
<suboperation priority="1"><operation name="A_SLOW"/></suboperation>
<suboperation priority="2"><operation name="B_FAST"/></suboperation>
</suboperations></operation></operations></plan>""", False, False)
ccAPPS.operationplan(reference="batch", operation=ccAPPS.operation(name="ALT"),
                     quantity=12, start="2026-10-16T08:00:00")
ccAPPS.operationplan(reference="batch2", operation=ccAPPS.operation(name="ALT"),
                     quantity=12, start="2026-10-16T08:00:00")
before = {p.reference: float(p.quantity) for p in ccAPPS.operationplans()}
os.environ.update(GA_POPULATION="20", GA_GENERATIONS="3",
                  GA_TIME_LIMIT_SECONDS="2", GA_SEED="123456")
ccAPPS.run_ga()
assert before.keys() == {p.reference for p in ccAPPS.operationplans()}
selected_fast = False
for plan in ccAPPS.operationplans():
    assert abs(plan.quantity - before[plan.reference]) < 1e-6, (
        plan.reference, before[plan.reference], plan.quantity)
    if plan.operation.name == "A_SLOW":
        assert (plan.end - plan.start).total_seconds() >= 12 * 360
    if plan.operation.name == 'B_FAST':
        selected_fast = True
        assert mode != 'one-person', 'Two-person process selected with only one person'
        if calendar:
            assert plan.start.isoformat() >= '2026-10-16T08:30:00'

# Independently check actual exported load intervals, including simultaneous
# loads and the staffing calendar boundary, rather than decoder feasibility.
for resource in ccAPPS.resources():
    events = {}
    for lp in resource.loadplans:
        if lp.quantity <= 0:
            continue
        plan = lp.operationplan
        amount = abs(float(lp.quantity))
        events[plan.start] = events.get(plan.start, 0) + amount
        events[plan.end] = events.get(plan.end, 0) - amount
    used = 0
    for date, change in sorted(events.items()):
        used += change
        capacity = float(resource.maximum)
        if resource.name == 'PERSON' and calendar:
            capacity = 2 if date.isoformat() >= '2026-10-16T08:30:00' else 1
        assert used <= capacity + 1e-6, (resource.name, date, used, capacity)
if mode in ('two-people', 'calendar-increase'):
    assert selected_fast, 'Feasible faster process should remain selectable'
print('PASS:', mode, 'capacity, candidate duration and batch quantity preserved')
