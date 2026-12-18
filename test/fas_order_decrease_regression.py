"""Native quantity reduction: net supply, shared raw stock, firm protection and lots."""
import os
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

case = sys.argv[1]
solver_name = sys.argv[2] if len(sys.argv) > 2 else 'fas'
locked = case in ('firm', 'firm_exact', 'conflict', 'approved')
status = 'approved' if case == 'approved' else 'confirmed'
minimum = 3 if case == 'lot' else 1
xml = f'''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-10-16T08:00:00</current>
<locations><location name="factory"/></locations>
<items><item name="raw"/><item name="fg"/></items>
<buffers><buffer name="raw @ factory" onhand="100"><item name="raw"/><location name="factory"/></buffer></buffers>
<resources><resource name="machine" maximum="1"/></resources>
<operations><operation name="make" xsi:type="operation_time_per" duration_per="PT1M">
<location name="factory"/><item name="fg"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow><flow xsi:type="flow_end" quantity="1"><item name="fg"/></flow></flows>
<loads><load><resource name="machine"/></load></loads></operation></operations>
<demands><demand name="changed" quantity="8" due="2026-10-20T08:00:00" status="open"><item name="fg"/><location name="factory"/><operation name="make"/></demand>
<demand name="other" quantity="3" due="2026-10-21T08:00:00" status="open"><item name="fg"/><location name="factory"/><operation name="make"/></demand></demands>
<operationplans>
{('<operationplan reference="firm" ordertype="MO" quantity="2" start="2026-10-17T08:00:00" status="'+status+'"><operation name="make"/><demand name="changed"/></operationplan>') if locked else ''}
<operationplan reference="free" ordertype="MO" quantity="{6 if locked else 9 if case=='lot' else 8}" start="2026-10-18T08:00:00"><operation name="make"/><demand name="changed"/></operationplan>
<operationplan reference="other-plan" ordertype="MO" quantity="3" start="2026-10-19T08:00:00"><operation name="make"/><demand name="other"/></operationplan>
</operationplans></plan>'''
if case == 'lot':
    xml = xml[:xml.index('<operationplans>')] + '</plan>'
    start = xml.index('<demands>')
    xml = xml[:start] + xml[start:].replace('<operation name="make"/>', '')
ccAPPS.readXMLdata(xml, False, False)

def snapshot():
    return {p.reference: (p.quantity, p.start, p.end, p.status) for p in ccAPPS.operationplans()}

ccAPPS.operation(name='make').size_minimum = minimum
ccAPPS.operation(name='make').size_multiple = minimum
if case == 'lot':
    solver = ccAPPS.solverFAS(plantype=1, constraints=52, loglevel=0)
    solver.solve(); solver.commit()
before = snapshot()
demand = ccAPPS.demand(name='changed')
demand.quantity = {'conflict': 1, 'firm_exact': 2, 'zero': 0}.get(case, 4)
os.environ.update(LOCAL_RESCHEDULE='1', LOCAL_RESCHEDULE_TYPE='order',
                  LOCAL_RESCHEDULE_LEVEL='1', LOCAL_NEW_DEMANDS='changed',
                  LOCAL_DELETED_DEMANDS='changed', LOCAL_SUPPLY_REGEN='1')
if solver_name == 'mrp':
    solver = ccAPPS.solver_mrp(plantype=1, constraints=52, loglevel=0)
    solver.solve(); solver.commit()
else:
    ccAPPS.run_fas()
if case == 'conflict':
    assert not ccAPPS.cp_last_local_ok(), ccAPPS.cp_last_local_outcome()
    assert snapshot() == before, (snapshot(), before)
    assert '小于已锁定供应数量' in str(ccAPPS.cp_last_local_outcome())
else:
    assert ccAPPS.cp_last_local_ok(), ccAPPS.cp_last_local_outcome()
    roots = [p for p in ccAPPS.operationplans() if p.demand == demand and not p.owner]
    expected = demand.quantity
    assert abs(sum(p.quantity for p in roots) - expected) < 1e-6, [(p.reference,p.quantity) for p in roots]
    assert sum(p.quantity for p in ccAPPS.operationplans() if p.demand and p.demand.name=='other' and not p.owner) == 3
    if locked:
        assert snapshot()['firm'] == before['firm'], (snapshot()['firm'], before['firm'])
    consumed = sum(-f.quantity for b in ccAPPS.buffers() if b.item.name=='raw' for f in b.flowplans if f.quantity<0)
    assert abs(consumed - (9 if case == 'lot' else expected + 3)) < 1e-6, consumed
    if case == 'lot':
        assert all(abs(p.quantity / minimum - round(p.quantity / minimum)) < 1e-6 for p in ccAPPS.operationplans() if p.operation.name == 'make')
    assert all(f.onhand >= -1e-6 for b in ccAPPS.buffers() for f in b.flowplans)
print('PASS:', case)
