"""An existing safety-stock shortfall must not block quantity-preserving repair."""
import os
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

ccAPPS.readXMLdata("""
<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <current>2026-12-08T08:00:00</current>
  <locations><location name="工厂"/></locations>
  <items><item name="成品"/></items>
  <buffers><buffer name="成品 @ 工厂" minimum="10">
    <item name="成品"/><location name="工厂"/>
  </buffer></buffers>
  <calendars><calendar name="停机" default="1"><buckets>
    <bucket start="2026-12-08T08:00:00" end="2026-12-08T12:00:00" value="0"/>
  </buckets></calendar></calendars>
  <resources><resource name="设备" maximum="1">
    <maximum_calendar name="停机"/>
  </resource></resources>
  <operations><operation name="制造" xsi:type="operation_fixed_time" duration="PT1H">
    <location name="工厂"/><item name="成品"/>
    <flows><flow xsi:type="flow_end" quantity="1"><item name="成品"/></flow></flows>
    <loads><load><resource name="设备"/></load></loads>
  </operation></operations>
  <demands><demand name="订单" quantity="1" due="2026-12-08T16:00:00" status="open">
    <item name="成品"/><location name="工厂"/>
  </demand></demands>
  <operationplans>
    <operationplan reference="制造单" ordertype="MO" quantity="1" start="2026-12-08T08:00:00">
      <operation name="制造"/>
    </operationplan>
    <operationplan reference="交付单" ordertype="DLVR" quantity="1" start="2026-12-08T09:00:00">
      <item name="成品"/><location name="工厂"/><demand name="订单"/>
    </operationplan>
  </operationplans>
</plan>
""", False, False)
before = {p.reference: p.quantity for p in ccAPPS.operationplans()}
os.environ.update(
    LOCAL_RESCHEDULE="1", LOCAL_RESCHEDULE_TYPE="resource",
    LOCAL_CHANGED_RESOURCES="设备", LOCAL_SUPPLY_REGEN="0",
    LOCAL_SUPPLY_REBUILD="0",
)
ccAPPS.run_fas()
assert ccAPPS.cp_last_local_ok(), ccAPPS.cp_last_local_outcome()
after = {p.reference: p.quantity for p in ccAPPS.operationplans()}
assert before == after, (before, after)
for plan in ccAPPS.operationplans():
    if plan.operation.name == "制造":
        assert plan.start.hour >= 12, plan.start
for buffer in ccAPPS.buffers():
    events = defaultdict(float)
    for flow in buffer.flowplans:
        events[flow.date] += flow.quantity
    onhand = 0.0
    for date, quantity in sorted(events.items()):
        onhand += quantity
        assert onhand >= -1e-6, (buffer.name, date, onhand)
print("PASS: existing reserve shortfall preserved, outage cleared, quantities unchanged")
