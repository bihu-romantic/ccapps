"""Native GA must keep BOM flow timing when machine work calendars differ."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS
ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-11-30T00:00:00</current>
<calendars><calendar name="shift" default="0"><buckets>
<bucket start="2024-01-01T00:00:00" end="2030-01-01T00:00:00" value="1" priority="1" days="62" starttime="PT8H" endtime="PT12H"/>
<bucket start="2024-01-01T00:00:00" end="2030-01-01T00:00:00" value="1" priority="2" days="62" starttime="PT13H" endtime="PT17H"/>
</buckets></calendar>
<calendar name="maintenance" default="0"><buckets>
<bucket start="2024-01-01T00:00:00" end="2030-01-01T00:00:00" value="1" priority="1" days="62" starttime="PT8H" endtime="PT12H"/>
<bucket start="2024-01-01T00:00:00" end="2030-01-01T00:00:00" value="1" priority="2" days="62" starttime="PT13H" endtime="PT17H"/>
<bucket start="2026-12-02T00:00:00" end="2026-12-03T00:00:00" value="0" priority="-1"/>
</buckets></calendar></calendars>
<locations><location name="factory"/></locations>
<items><item name="raw"/><item name="wip"/><item name="finished"/></items>
<buffers><buffer name="raw @ factory" onhand="80"><item name="raw"/><location name="factory"/></buffer></buffers>
<resources><resource name="machine group"/>
<resource name="machine 1" maximum="1"><owner name="machine group"/><available name="shift"/></resource>
<resource name="machine 2" maximum="1"><owner name="machine group"/><available name="maintenance"/></resource>
<resource name="inspection" maximum="1"><available name="shift"/></resource></resources>
<operations><operation name="machine" xsi:type="operation_time_per" duration_per="PT30M"><location name="factory"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="raw"/></flow><flow xsi:type="flow_end" quantity="1"><item name="wip"/></flow></flows>
<loads><load><resource name="machine group"/></load></loads></operation>
<operation name="inspect" xsi:type="operation_time_per" duration_per="PT10M"><location name="factory"/>
<flows><flow xsi:type="flow_start" quantity="-1"><item name="wip"/></flow><flow xsi:type="flow_end" quantity="1"><item name="finished"/></flow></flows>
<loads><load><resource name="inspection"/></load></loads></operation></operations></plan>''',False,False)
for opname in ['machine','inspect']:
 for i in range(4):ccAPPS.operationplan(reference=f'{opname}-{i}',operation=ccAPPS.operation(name=opname),quantity=20,start='2026-11-30T08:00:00')
if '--firm' in sys.argv:
 ccAPPS.buffer(name='raw @ factory').onhand=86
 ccAPPS.operationplan(reference='machine-firm-supply',operation=ccAPPS.operation(name='machine'),quantity=6,start='2026-11-30T08:00:00')
 fixed=ccAPPS.operationplan(reference='fixed-inspect',operation=ccAPPS.operation(name='inspect'),quantity=6,start='2026-12-02T08:00:00',end='2026-12-02T09:00:00',status='confirmed')
 fixed_dates=(fixed.start,fixed.end)
before={p.reference:p.quantity for p in ccAPPS.operationplans()}
os.environ.update(GA_POPULATION='3',GA_GENERATIONS='1',GA_TIME_LIMIT_SECONDS='1',GA_MATERIAL_MODE='precheck',GA_ENABLE_VNS='false',GA_STAGE2_SOLUTIONS='0')
ccAPPS.run_ga()
if '--firm' in sys.argv:assert fixed_dates==(fixed.start,fixed.end)
assert before=={p.reference:p.quantity for p in ccAPPS.operationplans()}
for buf in ccAPPS.buffers():assert all(f.onhand>=-1e-6 for f in buf.flowplans),buf.name
for resource in ccAPPS.resources():
 if resource.name=='machine group':continue
 plans=sorted({l.operationplan for l in resource.loadplans if l.quantity>0},key=lambda p:p.start)
 assert all(a.end<=b.start for a,b in zip(plans,plans[1:])),resource.name
print('PASS working calendars, machine alternates, BOM flow order and unchanged quantities')
