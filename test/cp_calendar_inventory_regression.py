"""Native CP calendars, shared stock, firm reservations and hard rejection."""
import os
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS

case=sys.argv[1]
os.environ.update(CP_OBJECTIVE_METHOD='weighted',CP_MATERIAL_MODE='all',CP_HORIZON_DAYS='7',
                  CP_TIME_LIMIT_SECONDS='5',CP_LOT_SPLIT='0')
if case in ('closed','capacity','lunch','weekend','maintenance','operation'):
    current='2026-12-07T11:00:00'
    duration='PT3H'
    extra=''
    if case in ('closed','capacity'):
        current='2026-12-01T08:00:00';duration='PT1H'
        calendar='<calendar name="shift" default="1"><buckets><bucket start="2026-12-01T08:00:00" end="2026-12-01T12:00:00" value="0"/></buckets></calendar>'
    else:
        if case=='weekend':current='2026-12-04T16:00:00'
        if case=='maintenance':
            current='2026-12-07T08:00:00';duration='PT12H'
            extra='<bucket start="2026-12-08T00:00:00" end="2026-12-09T00:00:00" value="0" priority="0"/>'
        calendar=f'''<calendar name="shift" default="0"><buckets>
          <bucket start="2026-01-01T00:00:00" end="2028-01-01T00:00:00" days="62" starttime="PT8H" endtime="PT17H" value="1" priority="10"/>
          <bucket start="2026-01-01T00:00:00" end="2028-01-01T00:00:00" days="62" starttime="PT12H" endtime="PT13H" value="0" priority="9"/>
          {extra}</buckets></calendar>'''
    extra_calendar=''
    op_available=''
    if case=='operation':
        extra_calendar='<calendar name="operation" default="1"><buckets><bucket start="2026-12-07T13:00:00" end="2026-12-07T17:01:00" value="0"/></buckets></calendar>'
        op_available='<available name="operation"/>'
    resource_calendar='maximum_calendar' if case=='capacity' else 'available'
    ccAPPS.readXMLdata(f'''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><current>{current}</current>
      <calendars>{calendar}{extra_calendar}</calendars>
      <resources><resource name="machine" maximum="1"><{resource_calendar} name="shift"/></resource></resources>
      <operations><operation name="work" xsi:type="operation_fixed_time" duration="{duration}">{op_available}
      <loads><load><resource name="machine"/></load></loads></operation></operations></plan>''',False,False)
    plan=ccAPPS.operationplan(reference='work',operation=ccAPPS.operation(name='work'),quantity=1,start='2026-12-09T08:00:00')
    if case=='capacity':
        plan.start='2026-12-01T08:00:00'
        os.environ.update(LOCAL_RESCHEDULE='1',LOCAL_RESCHEDULE_TYPE='resource',
                          LOCAL_RESCHEDULE_LEVEL='3',LOCAL_CHANGED_RESOURCES='machine')
    ccAPPS.run_cp()
    print('DATES',case,plan.start,plan.end,flush=True)
    assert ccAPPS.cp_last_run_applied()==1
    assert plan.quantity==1
    if case=='capacity':assert ccAPPS.cp_last_local_ok()==1
    if case in ('closed','capacity'):assert plan.start>=datetime(2026,12,1,12)
    if case=='lunch':assert plan.start==datetime(2026,12,7,11) and plan.end>=datetime(2026,12,7,14,59,55)
    if case=='weekend':assert plan.end.date()==datetime(2026,12,7).date()
    if case=='maintenance':assert plan.start.date()==datetime(2026,12,7).date() and plan.end.date()==datetime(2026,12,9).date()
    if case=='operation':assert plan.end.date()==datetime(2026,12,8).date()
else:
    ccAPPS.readXMLdata('''<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <current>2026-12-01T08:00:00</current><locations><location name="factory"/></locations>
    <items><item name="finished"/></items><buffers><buffer name="finished @ factory">
    <item name="finished"/><location name="factory"/><onhand>5</onhand></buffer></buffers>
    <resources><resource name="machine" maximum="1"/></resources>
    <operations><operation name="make" xsi:type="operation_fixed_time" duration="PT1H">
    <location name="factory"/><flows><flow xsi:type="flow_end" quantity="1"><item name="finished"/></flow></flows>
    <loads><load><resource name="machine"/></load></loads></operation></operations></plan>''',False,False)
    buffer=ccAPPS.buffer(name='finished @ factory')
    production=ccAPPS.operationplan(reference='make',operation=ccAPPS.operation(name='make'),quantity=5,start='2026-12-02T08:00:00')
    shipment=ccAPPS.operation_delivery(name='ship',buffer=buffer)
    for name,end in [('a','2026-12-01T08:00:00'),('b','2026-12-02T09:00:00')]:
        demand=ccAPPS.demand(name=name,item=ccAPPS.item(name='finished'),location=ccAPPS.location(name='factory'),
                             quantity=5,due='2026-12-01T08:00:00',operation=shipment)
        plan=ccAPPS.operationplan(reference=name,operation=shipment,demand=demand,quantity=5,end=end)
        if case=='firm' and name=='a':
            plan.end='2026-12-01T08:30:00';plan.status='confirmed';firm=plan;dates=(plan.start,plan.end)
    if case=='guard':
        buffer.onhand=0
        production.quantity=1
        os.environ['CP_MATERIAL_MODE']='off'
        try:ccAPPS.run_cp()
        except Exception as exc:assert '库存' in str(exc),str(exc)
        else:raise AssertionError('Invalid inventory was reported as success')
        print('PASS',case);raise SystemExit(0)
    if case in ('material','combined','combined-safety','combined-safety-new','combined-safety-calendar'):
        ccAPPS.demand(name='previously-uncovered',item=ccAPPS.item(name='finished'),
                      location=ccAPPS.location(name='factory'),quantity=1,
                      due='2026-12-03T08:00:00',operation=shipment)
        os.environ.update(LOCAL_RESCHEDULE='1',LOCAL_RESCHEDULE_TYPE='material' if case=='material' else 'all',
                          LOCAL_RESCHEDULE_LEVEL='3',LOCAL_CHANGED_MATERIALS='finished @ factory',
                          LOCAL_SUPPLY_REGEN='0')
        if case!='material':os.environ['LOCAL_CHANGED_RESOURCES']='machine'
        if case=='combined-safety':buffer.minimum=1
        if case=='combined-safety-new':
            buffer.onhand=7
            buffer.minimum=2
            for p in ccAPPS.operationplans():
                if p.reference in ('a','b'):
                    p.quantity=6 if p.reference=='a' else 4
                    p.end='2026-12-02T09:00:00'
        if case=='combined-safety-calendar':
            ccAPPS.readXMLdata('''<plan><calendars><calendar name="reserve" default="2"><buckets>
            <bucket start="2026-12-01T10:00:00" end="2030-01-01T00:00:00" value="3"/>
            </buckets></calendar></calendars><buffers><buffer name="finished @ factory">
            <minimum_calendar name="reserve"/></buffer></buffers></plan>''',False,False)
            buffer.onhand=8
            for p in ccAPPS.operationplans():
                if p.reference in ('a','b'):
                    p.quantity=7 if p.reference=='a' else 3
                    p.end='2026-12-02T09:00:00'
    before={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
    ccAPPS.run_cp()
    assert before=={p.reference:float(p.quantity) for p in ccAPPS.operationplans()}
    assert all(f.onhand>=-1e-6 for f in buffer.flowplans)
    if case=='firm':assert dates==(firm.start,firm.end)
    if case in ('material','combined','combined-safety'):assert ccAPPS.cp_last_local_ok()==1
    if case=='combined-safety-new':
        assert ccAPPS.cp_last_local_ok()==1
        assert all(f.onhand>=2-1e-6 for f in buffer.flowplans if f.date>=ccAPPS.settings.current)
    if case=='combined-safety-calendar':
        assert ccAPPS.cp_last_local_ok()==1
        assert all(f.onhand>=(2 if f.date<datetime(2026,12,1,10) else 3)-1e-6
                   for f in buffer.flowplans if f.date>=ccAPPS.settings.current)
print('PASS',case)
