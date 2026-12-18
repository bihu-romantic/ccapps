"""A deleted nested routing restores all descendants and demand links on undo."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS
ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-10-16T08:00:00</current>
<locations><location name="factory"/></locations><items><item name="raw"/><item name="fg"/></items>
<buffers><buffer name="raw @ factory" onhand="100"><item name="raw"/><location name="factory"/></buffer></buffers>
<resources><resource name="machine" maximum="1"/></resources>
<operations>
<operation name="make" xsi:type="operation_time_per" duration_per="PT1M"><location name="factory"/><item name="fg"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow><flow xsi:type="flow_end" quantity="1"><item name="fg"/></flow></flows>
<loads><load><resource name="machine"/></load></loads></operation>
<operation name="inner" xsi:type="operation_routing"><suboperations><suboperation priority="1"><operation name="make"/></suboperation></suboperations></operation>
<operation name="outer" xsi:type="operation_routing"><suboperations><suboperation priority="1"><operation name="inner"/></suboperation></suboperations></operation>
</operations>
<demands><demand name="order" quantity="8" due="2026-10-20T08:00:00" status="open"><item name="fg"/><location name="factory"/><operation name="outer"/></demand></demands>
<operationplans><operationplan reference="loaded" ordertype="MO" quantity="6" start="2026-10-18T08:00:00"><operation name="outer"/><demand name="order"/></operationplan></operationplans></plan>''',False,False)
def snapshot():
    return sorted((p.reference,p.operation.name,p.owner.reference if p.owner else '',p.demand.name if p.demand else '',p.quantity,p.start,p.end,tuple((l.resource.name,l.quantity) for l in p.loadplans)) for p in ccAPPS.operationplans())
before=snapshot()
assert len(before)>=4,before
solver=ccAPPS.solverFAS(plantype=1,constraints=52,loglevel=0)
for _ in range(2):
    solver.solve();solver.rollback()
    assert snapshot()==before,(before,snapshot())
print('PASS: nested routing, original child identities, dates, resources and demand restored twice')
