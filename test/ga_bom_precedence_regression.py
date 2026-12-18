"""Native GA must schedule standalone BOM producers before their consumers."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-11-29T00:00:00</current>
<locations><location name="factory"/></locations>
<items><item name="raw"/><item name="wip" category="自制"/><item name="finished"/></items>
<buffers><buffer name="raw @ factory"><item name="raw"/><location name="factory"/><onhand>10</onhand></buffer>
<buffer name="wip @ factory"><item name="wip"/><location name="factory"/></buffer>
<buffer name="finished @ factory"><item name="finished"/><location name="factory"/></buffer></buffers>
<resources><resource name="A inspection" maximum="1"/><resource name="Z machining" maximum="1"/></resources>
<operations>
<operation name="A inspect" xsi:type="operation_time_per" duration_per="PT1H"><location name="factory"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="wip"/></flow><flow xsi:type="flow_end" quantity="1"><item name="finished"/></flow></flows>
<loads><load><resource name="A inspection"/></load></loads></operation>
<operation name="Z machine" xsi:type="operation_time_per" duration_per="PT1H"><location name="factory"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow><flow xsi:type="flow_end" quantity="1"><item name="wip"/></flow></flows>
<loads><load><resource name="Z machining"/></load></loads></operation>
</operations></plan>''', False, False)
if '--in-transit' in sys.argv:
    ccAPPS.buffer(name='raw @ factory').onhand=0
    ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><operations><operation name="receipt" xsi:type="operation_fixed_time" duration="PT0S"><location name="factory"/><flows><flow xsi:type="flow_end" quantity="10"><item name="raw"/></flow></flows></operation></operations></plan>''',False,False)
    receipt=ccAPPS.operationplan(reference='firm-receipt',operation=ccAPPS.operation(name='receipt'),quantity=1,end='2026-12-01T00:00:00',status='confirmed')
    receipt_date=receipt.end
if '--future-reservation' in sys.argv:
    ccAPPS.buffer(name='wip @ factory').onhand=1
    fixed_supply=ccAPPS.operationplan(reference='firm-wip-supply',operation=ccAPPS.operation(name='Z machine'),quantity=2,end='2026-12-04T00:00:00',status='confirmed')
    fixed_issue=ccAPPS.operationplan(reference='firm-wip-issue',operation=ccAPPS.operation(name='A inspect'),quantity=1,start='2026-12-01T00:00:00',status='confirmed')
    fixed_dates=(fixed_supply.start,fixed_supply.end,fixed_issue.start,fixed_issue.end)
for op in (['A inspect'] if '--future-reservation' in sys.argv else ['A inspect', 'Z machine']):
    for index in range(2):
        ccAPPS.operationplan(reference=f'{op}-{index}', operation=ccAPPS.operation(name=op), quantity=(2 if '--shortage' in sys.argv and op=='A inspect' else 1), start='2026-11-29T00:00:00')
if '--delivery' in sys.argv:
    shipment_operation=ccAPPS.operation_delivery(name='shipment',buffer=ccAPPS.buffer(name='finished @ factory'))
    order=ccAPPS.demand(name='order',item=ccAPPS.item(name='finished'),location=ccAPPS.location(name='factory'),quantity=2,due='2026-11-29T00:00:00',operation=shipment_operation)
    shipment=ccAPPS.operationplan(reference='proposed-shipment',operation=shipment_operation,demand=order,quantity=2,end='2026-11-29T00:00:00')
before={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
os.environ.update(GA_POPULATION='10',GA_GENERATIONS='2',GA_TIME_LIMIT_SECONDS='2',GA_SEED='123456',GA_MATERIAL_MODE='precheck')
try:
    ccAPPS.run_ga()
except Exception:
    if '--shortage' not in sys.argv:
        raise
    assert before=={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
    print('PASS: insufficient WIP is rejected, never reported as successful scheduling')
    raise SystemExit(0)
assert '--shortage' not in sys.argv, 'GA accepted an infeasible material network'
assert before=={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
for resource in ccAPPS.resources():
    plans=sorted({l.operationplan for l in resource.loadplans if l.quantity>0},key=lambda p:p.start)
    assert all(a.end<=b.start for a,b in zip(plans,plans[1:])),resource.name
for buffer in ccAPPS.buffers():
    assert all(f.onhand>=-1e-6 for f in buffer.flowplans),buffer.name
sources=sorted([p for p in ccAPPS.operationplans() if p.operation.name=='Z machine'],key=lambda p:p.end)
consumers=sorted([p for p in ccAPPS.operationplans() if p.operation.name=='A inspect'],key=lambda p:p.start)
if '--future-reservation' in sys.argv:
    assert all(p.start>=fixed_supply.end for p in consumers if p.status=='proposed')
    assert fixed_dates==(fixed_supply.start,fixed_supply.end,fixed_issue.start,fixed_issue.end)
else:
    assert all(p.end<=c.start for p,c in zip(sources,consumers))
if '--delivery' in sys.argv:
    assert shipment.start>=max(c.end for c in consumers)
    assert shipment.quantity==2
if '--in-transit' in sys.argv:
    assert all(p.start>=receipt_date for p in sources)
    assert receipt.end==receipt_date
print('PASS: standalone BOM dependencies, quantity, WIP and resource capacity')
