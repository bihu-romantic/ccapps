"""Native FAS inserts must create supply even before a repair root exists."""
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS

ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-10-16T08:00:00</current>
<locations><location name="factory"/></locations><items><item name="raw"/><item name="fg"/></items>
<buffers><buffer name="raw @ factory" onhand="10"><item name="raw"/><location name="factory"/></buffer></buffers>
<resources><resource name="machine" maximum="1"/><resource name="idle" maximum="1"/></resources>
<operations><operation name="make" xsi:type="operation_time_per" duration_per="PT1H">
<location name="factory"/><item name="fg"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow><flow xsi:type="flow_end" quantity="1"><item name="fg"/></flow></flows>
<loads><load><resource name="machine"/></load></loads></operation></operations>
<demands><demand name="old" quantity="2" due="2026-10-17T08:00:00" status="open"><item name="fg"/><location name="factory"/></demand></demands>
</plan>''',False,False)
solver=ccAPPS.solverFAS(plantype=1,constraints=52,loglevel=0)
solver.solve();solver.commit()
before={p.reference:(p.quantity,p.start,p.end) for p in ccAPPS.operationplans()}
for p in ccAPPS.operationplans():
    if p.status=='proposed':p.status='confirmed'
new=ccAPPS.demand(name='new',quantity=3,due='2026-10-17T08:00:00',status='open',item=ccAPPS.item(name='fg'),location=ccAPPS.location(name='factory'))
os.environ.update(LOCAL_RESCHEDULE='1',LOCAL_RESCHEDULE_TYPE='order',LOCAL_RESCHEDULE_LEVEL='1',LOCAL_NEW_DEMANDS='new',LOCAL_DELETED_DEMANDS='',LOCAL_SUPPLY_REGEN='1')
ccAPPS.run_fas()
assert ccAPPS.cp_last_local_ok(),ccAPPS.cp_last_local_outcome()
assert sum(p.quantity for p in ccAPPS.operationplans() if p.demand==new and not p.owner)>=3-1e-6
assert all(before[p.reference]==(p.quantity,p.start,p.end) for p in ccAPPS.operationplans() if p.reference in before)
assert all(f.onhand>=-1e-6 for b in ccAPPS.buffers() for f in b.flowplans)
os.environ.update(LOCAL_RESCHEDULE_TYPE='resource',LOCAL_NEW_DEMANDS='',LOCAL_CHANGED_RESOURCES='idle')
ccAPPS.resource(name='idle').maximum=0
snapshot={p.reference:(p.quantity,p.start,p.end) for p in ccAPPS.operationplans()}
ccAPPS.run_fas()
assert ccAPPS.cp_last_local_ok(),ccAPPS.cp_last_local_outcome()
assert snapshot=={p.reference:(p.quantity,p.start,p.end) for p in ccAPPS.operationplans()}
print('PASS: insert-only creates supply; idle resource change is a verified no-op')
