"""GA preserves MRP purchase children and their replenishment parent statuses."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-12-01T08:00:00</current>
<locations><location name="factory"/></locations>
<items><item name="raw"/><item name="finished"/></items>
<resources><resource name="machine" maximum="1"/></resources>
<operations><operation name="make" xsi:type="operation_time_per" duration_per="PT1H">
<location name="factory"/><item name="finished"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow>
<flow xsi:type="flow_end" quantity="1"><item name="finished"/></flow></flows>
<loads><load><resource name="machine"/></load></loads></operation></operations>
<demands><demand name="one" quantity="2" due="2026-12-10T08:00:00" status="open">
<item name="finished"/><location name="factory"/><operation name="make"/></demand>
<demand name="two" quantity="3" due="2026-12-11T08:00:00" status="open">
<item name="finished"/><location name="factory"/><operation name="make"/></demand></demands>
</plan>''', False, False)
for index in range(2):
    ccAPPS.itemsupplier(item=ccAPPS.item(name='raw'),location=ccAPPS.location(name='factory'),
                       supplier=ccAPPS.supplier(name=f'supplier-{index}'),leadtime=86400,priority=index+1)
solver=ccAPPS.solver_mrp(plantype=1,constraints=52,loglevel=0)
solver.solve();solver.commit()
assert any(p.ordertype=='PO' and p.owner for p in ccAPPS.operationplans()), 'Fixture needs replenishment parent'
if '--shortage' in sys.argv:
    for plan in list(ccAPPS.operationplans()):
        if plan.ordertype=='PO':plan.quantity=0
def snapshot():
    return {p.reference:(float(p.quantity),p.status,p.operation.name,
                         p.owner.reference if p.owner else None) for p in ccAPPS.operationplans()}
before=snapshot()
purchases={p.reference:(p.start,p.end) for p in ccAPPS.operationplans() if p.ordertype=='PO'}
os.environ.update(CCAPPS_SCHEDULER='ga',GA_MATERIAL_MODE='precheck',GA_POPULATION='10',
                  GA_GENERATIONS='2',GA_TIME_LIMIT_SECONDS='2',GA_SEED='123456',
                  GA_ENABLE_VNS='false',GA_STAGE2_SOLUTIONS='0')
try:
    ccAPPS.run_ga()
except Exception:
    if '--shortage' not in sys.argv:raise
else:
    assert '--shortage' not in sys.argv, 'Expected material-shortage rejection'
assert before==snapshot(), (before,snapshot())
assert purchases=={p.reference:(p.start,p.end) for p in ccAPPS.operationplans() if p.ordertype=='PO'}
if '--shortage' not in sys.argv:
    assert all(f.onhand>=-1e-6 for b in ccAPPS.buffers() for f in b.flowplans)
print('PASS: MRP supply identities, quantities, parent/child statuses and PO dates preserved')
