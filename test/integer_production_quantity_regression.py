"""Native quantity, duration and dated material integrity regressions.

Each case is run in its own process. Python builds input and asserts the
result; all quantity/scheduling calculations are performed by C++.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ccAPPS

case = sys.argv[1]
start = datetime(2026, 10, 16, 8)
ccAPPS.settings.current = start
location = ccAPPS.location(name='factory')
product = ccAPPS.item(name='piece')
raw = ccAPPS.item(name='raw')
part = ccAPPS.item(name='component')
raw_buffer = ccAPPS.buffer(name='raw @ factory', item=raw, location=location, onhand=1000)
ccAPPS.buffer(name='component @ factory', item=part, location=location, onhand=1000)
finished = ccAPPS.buffer(name='piece @ factory', item=product, location=location)
machine = ccAPPS.resource(name='machine', maximum=1)
per = 2.5 if case == 'continuous' else 10.25 if case in ('duration', 'fas', 'cp', 'cp-invalid') else 260
operation = ccAPPS.operation_time_per(name='make_piece', item=product,
                                     location=location, duration_per=per)
operation.fc_batch_policy = True
operation.fc_lot_split = False
operation.fc_snp = 6
operation.fc_exact_quantity = case == 'exact'
if case in ('continuous', 'cp-invalid'): operation.fc_quantity_unit = 0.0
ccAPPS.flow(operation=operation, item=product, quantity=1, type='flow_end')
ccAPPS.flow(operation=operation, item=raw, quantity=-0.23, type='flow_start')
ccAPPS.flow(operation=operation, item=part, quantity=-3, type='flow_start')
ccAPPS.load(operation=operation, resource=machine, quantity=1)

if case in ('window', 'exact'):
    plan = ccAPPS.operationplan(reference='first', operation=operation, quantity=248,
                               start=start, end=start + timedelta(seconds=57599))
    assert plan.quantity == 221, plan.quantity
    tail = ccAPPS.operationplan(reference='tail', operation=operation, quantity=248-plan.quantity,
                               start=plan.end)
    assert tail.quantity == 27 and plan.quantity + tail.quantity == 248
    assert sum(f.quantity for f in plan.flowplans if f.buffer.item.name=='piece') == 221
    assert sum(f.quantity for f in plan.flowplans if f.buffer.item.name=='component') == -663
    assert abs(sum(f.quantity for f in plan.flowplans if f.buffer.item.name=='raw') + 50.83) < 1e-8
elif case == 'cap':
    finished.fc_production_limit = 9.8
    plan = ccAPPS.operationplan(reference='capped', operation=operation, quantity=10, start=start)
    assert plan.quantity == 9, plan.quantity
elif case == 'continuous':
    plan = ccAPPS.operationplan(reference='weight', operation=operation, quantity=1.25, start=start)
    assert plan.quantity == 1.25, plan.quantity
    assert (plan.end-plan.start).total_seconds() >= 3.125
    assert abs(sum(f.quantity for f in plan.flowplans if f.buffer.item.name=='raw') + .2875) < 1e-9
elif case == 'mrp':
    ship = ccAPPS.operation_delivery(name='ship', buffer=finished)
    ccAPPS.demand(name='order', item=product, location=location, quantity=248,
                  due=start+timedelta(days=3), operation=ship, status='open')
    solver = ccAPPS.solver_mrp(constraints=52, plantype=1, loglevel=0)
    solver.solve(); solver.commit()
    lots = [p for p in ccAPPS.operationplans() if p.operation == operation]
    assert lots and sum(p.quantity for p in lots) == 248
    assert all(p.quantity == round(p.quantity) for p in lots)
    plan = lots[0]
elif case in ('duration', 'fas', 'cp', 'cp-invalid'):
    make_start = start if case == 'duration' else start + timedelta(hours=10)
    quantity = 17.5 if case == 'cp-invalid' else 17
    plan = ccAPPS.operationplan(reference='work', operation=operation, quantity=quantity, start=make_start)
    assert plan.quantity == quantity
    assert (plan.end-plan.start).total_seconds() == (180 if case == 'cp-invalid' else 175)
    if case != 'duration':
        ship = ccAPPS.operation_delivery(name='ship', buffer=finished)
        demand = ccAPPS.demand(name='order', item=product, location=location, quantity=quantity,
                               due=start+timedelta(hours=12), operation=ship, status='open')
        ccAPPS.operationplan(reference='delivery', operation=ship, demand=demand,
                             quantity=quantity, end=demand.due)
        before = {p.reference: p.quantity for p in ccAPPS.operationplans()}
        if case == 'fas':
            os.environ['FAS_IMPROVE_SECONDS']='0'
            solver = ccAPPS.solverFAS(constraints=52, plantype=1, loglevel=0)
            solver.solve(); solver.commit()
        else:
            os.environ.update(CP_OBJECTIVE_METHOD='weighted', CP_MATERIAL_MODE='all',
                CP_HORIZON_DAYS='3', CP_TIME_LIMIT_SECONDS='5', CP_WORKERS='1',
                CP_LOT_SPLIT='0', CP_PREFLIGHT_MODEL='0', CP_PROGRESS_TRACE='0')
            if case == 'cp-invalid':
                operation.fc_quantity_unit = 1.0
                try: ccAPPS.run_cp()
                except Exception as exc: assert '按件工单数量不是整数' in str(exc),str(exc)
                else: raise AssertionError('Fractional piece work was reported as successful')
                print('PASS',case,'invalid existing quantity rejected')
                raise SystemExit(0)
            ccAPPS.run_cp()
        assert {p.reference:p.quantity for p in ccAPPS.operationplans()} == before
        assert plan.start == start, plan.start
        assert (plan.end-plan.start).total_seconds() >= 174.25
        assert abs(sum(f.quantity for f in plan.flowplans if f.buffer.item.name=='raw') + 3.91) < 1e-8
else:
    raise ValueError(case)
for buffer in ccAPPS.buffers():
    assert all(f.onhand >= -1e-6 for f in buffer.flowplans), buffer.name
print('PASS', case, 'quantity',plan.quantity,'start',plan.start,'end',plan.end)
