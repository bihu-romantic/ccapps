"""ALT parent material must gate GA's executable children, including shortages."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-12-02T08:00:00</current>
<locations><location name="factory"/></locations><items><item name="raw"/></items>
<buffers><buffer name="raw @ factory"><item name="raw"/><location name="factory"/></buffer></buffers>
<resources><resource name="machine" maximum="1"/></resources>
<operations>
<operation name="receipt" xsi:type="operation_fixed_time" duration="PT0S">
<location name="factory"/><flows><flow xsi:type="flow_end" quantity="1"><item name="raw"/></flow></flows></operation>
<operation name="leaf" xsi:type="operation_fixed_time" duration="PT1H">
<location name="factory"/><loads><load><resource name="machine"/></load></loads></operation>
<operation name="alternate" xsi:type="operation_alternate"><location name="factory"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow></flows>
<suboperations><suboperation priority="1"><operation name="leaf"/></suboperation></suboperations></operation>
</operations></plan>''', False, False)
if '--shortage' not in sys.argv:
    receipt = ccAPPS.operationplan(reference='firm-receipt',operation=ccAPPS.operation(name='receipt'),
                                  quantity=2,end='2026-12-03T08:00:00',status='confirmed')
for i in range(2):
    ccAPPS.operationplan(reference=f'batch-{i}',operation=ccAPPS.operation(name='alternate'),
                        quantity=1,start='2026-12-02T08:00:00')
before = {p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
os.environ.update(GA_POPULATION='10',GA_GENERATIONS='2',GA_TIME_LIMIT_SECONDS='2',
                  GA_SEED='123456',GA_MATERIAL_MODE='precheck',GA_ENABLE_VNS='false',GA_STAGE2_SOLUTIONS='0')
try:
    ccAPPS.run_ga()
except Exception:
    if '--shortage' not in sys.argv:
        raise
else:
    assert '--shortage' not in sys.argv, 'GA accepted missing raw material on ALT parent'
    for p in ccAPPS.operationplans():
        if p.operation.name in ('alternate','leaf'):
            assert p.start>=receipt.end, (p.reference,p.start,receipt.end)
    assert all(f.onhand>=-1e-6 for f in ccAPPS.buffer(name='raw @ factory').flowplans)
assert before=={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
print('PASS: alternate parent raw-material arrival/shortage and quantities')
