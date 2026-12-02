"""Rollback restores loaded proposed work after full regeneration and reduction."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS
mode=sys.argv[1]
ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-10-16T08:00:00</current>
<locations><location name="factory"/></locations><items><item name="raw"/><item name="fg"/></items>
<buffers><buffer name="raw @ factory" onhand="100"><item name="raw"/><location name="factory"/></buffer></buffers>
<resources><resource name="machine" maximum="1"/></resources>
<operations><operation name="make" xsi:type="operation_time_per" duration_per="PT1M"><location name="factory"/><item name="fg"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow><flow xsi:type="flow_end" quantity="1"><item name="fg"/></flow></flows>
<loads><load><resource name="machine"/></load></loads></operation></operations>
<demands><demand name="order" quantity="8" due="2026-10-20T08:00:00" status="open"><item name="fg"/><location name="factory"/><operation name="make"/></demand></demands>
<operationplans><operationplan reference="loaded" ordertype="MO" quantity="6" start="2026-10-18T08:00:00"><operation name="make"/><demand name="order"/></operationplan></operationplans></plan>''',False,False)
if mode=='local':
    ccAPPS.demand(name='order').quantity=4
    os.environ.update(LOCAL_RESCHEDULE='1',LOCAL_RESCHEDULE_TYPE='order',LOCAL_NEW_DEMANDS='order',LOCAL_DELETED_DEMANDS='order',LOCAL_SUPPLY_REGEN='1')
def snapshot():
    return sorted((p.reference,p.quantity,p.start,p.end,p.status,p.demand.name if p.demand else '',tuple(sorted((l.resource.name,l.quantity) for l in p.loadplans))) for p in ccAPPS.operationplans())
before=snapshot()
solver=ccAPPS.solverFAS(plantype=1,constraints=52,loglevel=0)
solver.solve()
assert snapshot()!=before
solver.rollback()
assert snapshot()==before,(before,snapshot())
# A second transaction must also leave the same loaded work on rollback.
solver.solve();solver.rollback()
assert snapshot()==before,(before,snapshot())
print('PASS:',mode,'loaded plans, quantities, dates and resources restored twice')
