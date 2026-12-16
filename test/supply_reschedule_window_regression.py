"""FAS/MRP ignore local time windows; GA/CP keep unrelated tasks frozen."""
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS

mode=sys.argv[1]
ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<current>2026-10-16T08:00:00</current>
<calendars><calendar name="down" default="1"><buckets><bucket start="2026-10-16T08:00:00" end="2026-10-16T12:00:00" value="0"/></buckets></calendar></calendars>
<resources><resource name="changed" maximum="1"><maximum_calendar name="down"/></resource><resource name="unrelated" maximum="1"/><resource name="history" maximum="1"/><resource name="firm" maximum="1"/></resources>
<operations>
<operation name="a" xsi:type="operation_fixed_time" duration="PT1H"><loads><load><resource name="changed"/></load></loads></operation>
<operation name="b" xsi:type="operation_fixed_time" duration="PT1H"><loads><load><resource name="unrelated"/></load></loads></operation>
<operation name="past" xsi:type="operation_fixed_time" duration="PT1H"><loads><load><resource name="history"/></load></loads></operation>
<operation name="locked" xsi:type="operation_fixed_time" duration="PT1H"><loads><load><resource name="firm"/></load></loads></operation>
</operations>
<demands><demand name="da" quantity="2" due="2026-10-16T16:00:00" status="open"><operation name="a"/></demand>
<demand name="db" quantity="1" due="2026-10-16T16:00:00" status="open"><operation name="b"/></demand></demands>
<operationplans>
<operationplan ordertype="MO" reference="a-plan" quantity="1" start="2026-10-16T08:00:00"><operation name="a"/><demand name="da"/></operationplan>
<operationplan ordertype="MO" reference="a-plan-2" quantity="1" start="2026-10-16T10:00:00"><operation name="a"/><demand name="da"/></operationplan>
<operationplan ordertype="MO" reference="b-plan" quantity="1" start="2026-10-17T08:00:00"><operation name="b"/><demand name="db"/></operationplan>
<operationplan ordertype="MO" reference="history-plan" quantity="1" start="2026-10-15T08:00:00"><operation name="past"/></operationplan>
<operationplan ordertype="MO" reference="firm-plan" quantity="1" start="2026-10-17T08:00:00" status="confirmed"><operation name="locked"/></operationplan>
</operationplans></plan>''',False,False)
before={p.reference:(p.start,p.end,p.quantity,p.status) for p in ccAPPS.operationplans()}
os.environ.update(LOCAL_RESCHEDULE='1',LOCAL_RESCHEDULE_TYPE='resource',LOCAL_RESCHEDULE_LEVEL=os.environ.get('TEST_LOCAL_LEVEL','1'),
    LOCAL_CHANGED_RESOURCES='changed',CP_HORIZON_DAYS='3',LOCAL_SUPPLY_REGEN='1' if mode in ('fas','mrp') else '0',
    CP_TIME_LIMIT_SECONDS='2',CP_PREFLIGHT_MODEL='0',
    GA_POPULATION='3',GA_GENERATIONS='1',GA_TIME_LIMIT_SECONDS='1',GA_ENABLE_VNS='false',GA_STAGE2_SOLUTIONS='0')
if os.environ.get('TEST_STALE_SCOPE')=='1' and mode in ('fas','mrp'):
    os.environ.update(LOCAL_RESCHEDULE_LEVEL='custom',LOCAL_SCOPE_BASE='invalid',
                      LOCAL_SCOPE_RELAX='personnel',CP_HORIZON_DAYS='invalid',CP_PARTITION_GROUP='7')
    for key in ('CP_LOCAL_L2_INCLUDE_PERSONNEL','CP_CHANGE_RATE_ENABLED','CP_ANCHOR_SEED'):
        os.environ.pop(key,None)
if mode=='fas':ccAPPS.run_fas()
elif mode=='mrp':
    solver=ccAPPS.solver_mrp(plantype=1,constraints=20,loglevel=1)
    solver.solve();solver.commit()
elif mode=='ga':ccAPPS.run_ga()
elif mode=='cp':ccAPPS.run_cp()
else:raise ValueError(mode)
plans=list(ccAPPS.operationplans())
for reference in ['history-plan','firm-plan']:
    p=next(p for p in plans if p.reference==reference)
    assert before[reference]==(p.start,p.end,p.quantity,p.status),(mode,reference)
b=next(p for p in plans if p.operation.name=='b')
if mode in ('ga','cp'):assert b.start==before['b-plan'][0],(mode,'must retain its L1 frozen task',b.start)
else:
    assert b.start<before['b-plan'][0],(mode,'unrelated future work was frozen by the CP/GA window',b.start)
    assert ccAPPS.cp_last_local_outcome()['level_used']==0
    if os.environ.get('TEST_STALE_SCOPE')=='1':
        assert all(key not in os.environ for key in
                   ('CP_LOCAL_L2_INCLUDE_PERSONNEL','CP_CHANGE_RATE_ENABLED','CP_ANCHOR_SEED'))
assert ccAPPS.cp_last_local_ok(),ccAPPS.cp_last_local_outcome()
print('PASS',mode,'window restriction',mode in ('ga','cp'),'firm/history preserved')
