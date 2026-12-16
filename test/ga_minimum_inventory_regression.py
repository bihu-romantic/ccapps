"""GA cannot spend the minimum reserve already planned by MRP."""
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS

calendar = '--calendar' in sys.argv
minimum = ('<minimum_calendar name="reserve"/>' if calendar else '<minimum>8</minimum>')
ccAPPS.readXMLdata(f'''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-12-02T08:00:00</current>
<calendars><calendar name="reserve" default="8"><buckets>
<bucket start="2026-12-03T08:00:00" end="2030-01-01T00:00:00" value="9"/>
</buckets></calendar></calendars>
<locations><location name="factory"/></locations><items><item name="raw"/></items>
<buffers><buffer name="raw @ factory"><item name="raw"/><location name="factory"/>
<onhand>10</onhand>{minimum}</buffer></buffers>
<resources><resource name="machine" maximum="1"/></resources>
<operations><operation name="receipt" xsi:type="operation_fixed_time" duration="PT0S">
<location name="factory"/><flows><flow xsi:type="flow_end" quantity="1"><item name="raw"/></flow></flows></operation>
<operation name="make" xsi:type="operation_fixed_time" duration="PT1H"><location name="factory"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow></flows>
<loads><load><resource name="machine"/></load></loads></operation></operations></plan>''',False,False)
ccAPPS.operationplan(reference='receipt',operation=ccAPPS.operation(name='receipt'),
                     quantity=3 if calendar else 2,end='2026-12-03T08:00:00',status='confirmed')
for name in ['a','b']:
    ccAPPS.operationplan(reference=name,operation=ccAPPS.operation(name='make'),
                         quantity=2,start='2026-12-02T08:00:00')
before={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
os.environ.update(CCAPPS_SCHEDULER='ga',GA_MATERIAL_MODE='precheck',GA_POPULATION='10',
                  GA_GENERATIONS='2',GA_TIME_LIMIT_SECONDS='2',GA_SEED='123456',
                  GA_ENABLE_VNS='false',GA_STAGE2_SOLUTIONS='0')
ccAPPS.run_ga()
assert before=={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
starts=sorted(p.start for p in ccAPPS.operationplans() if p.operation.name=='make')
receipt=next(p.end for p in ccAPPS.operationplans() if p.reference=='receipt')
assert starts[0]<receipt<=starts[1], starts
for flow in ccAPPS.buffer(name='raw @ factory').flowplans:
    if flow.date<ccAPPS.settings.current:continue
    required=9 if calendar and flow.date>=receipt else 8
    assert flow.onhand>=required-1e-6,(flow.date,flow.onhand,required)
print('PASS: GA preserves minimum inventory and dated minimum calendar')
