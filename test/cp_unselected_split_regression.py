"""Unselected whole-lot XOR alternatives must release their real capacity."""
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ccAPPS

os.environ.update(CP_OBJECTIVE_METHOD='throughput',CP_PLANNING_MODE='throughput',
                  CP_MATERIAL_MODE='all',CP_HORIZON_DAYS='3',CP_TIME_LIMIT_SECONDS='5',
                  CP_WORKERS='1',CP_LOT_SPLIT='1',CP_ABORT_ON_CONFLICT='1')
if '--approved-baseline' in sys.argv:os.environ['CP_BASELINE_VARIABLE']='1'
ccAPPS.erase(True)
origin=datetime(2026,12,1,8);ccAPPS.settings.current=origin
location=ccAPPS.location(name='factory')
machine=ccAPPS.resource(name='machine',maximum=1)
items=[]
retained=[]
for i in range(2):
    item=ccAPPS.item(name='product'+str(i));items.append(item)
    operation=ccAPPS.operation_time_per(name='FC_UNIN_TEST_'+str(i),location=location,item=item,duration_per=3600)
    operation.fc_snp=1.0
    operation.fc_economic_batch=1.0
    operation.fc_exact_quantity=True
    ccAPPS.flow(operation=operation,item=item,quantity=1,type='flow_end')
    ccAPPS.load(operation=operation,resource=machine,quantity=1)
    demand=ccAPPS.demand(name='order'+str(i),item=item,location=location,quantity=72,due=origin+timedelta(days=3),operation=operation)
    plan=ccAPPS.operationplan(reference='work'+str(i),operation=operation,demand=demand,quantity=72,start=origin+timedelta(days=3*i))
    if '--approved-baseline' in sys.argv:plan.status='approved'
    if '--retain-references' in sys.argv:retained.append(plan)
firm_machine=ccAPPS.resource(name='firm_machine',maximum=1)
firm_operation=ccAPPS.operation_fixed_time(name='firm_work',duration=3600)
ccAPPS.load(operation=firm_operation,resource=firm_machine,quantity=1)
firm=ccAPPS.operationplan(reference='firm',operation=firm_operation,quantity=1,start=origin)
firm.status='confirmed';firm_before=(firm.reference,firm.quantity,firm.start,firm.end)
ccAPPS.run_cp()
plans=[p for p in ccAPPS.operationplans() if p.operation.name.startswith('FC_UNIN_TEST_') and p.quantity>1e-6]
quantity=sum(p.quantity for p in plans)
assert 0<quantity<=72+1e-6,[(p.reference,p.quantity,p.start,p.end) for p in plans]
assert all(origin<=p.start<p.end<=origin+timedelta(days=3) for p in plans)
events=[]
for p in plans:events.extend([(p.start,1),(p.end,-1)])
used=0
for date,delta in sorted(events):
    used+=delta;assert used<=1,('overload',date,used)
assert (firm.reference,firm.quantity,firm.start,firm.end)==firm_before
print('PASS: unselected XOR whole removed; positive manufacturing quantity',quantity)
