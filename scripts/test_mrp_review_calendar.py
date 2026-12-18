#!/usr/bin/env python3
"""Native review-date checks; uses in-memory data only, never a scenario DB."""
from datetime import datetime, timedelta
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ccAPPS as c
from types import SimpleNamespace
from ccAPPSdb.safetystock.replenishment import WEEKDAY_KEYS as WEEKDAYS_ALL, attach_calendar, attach_mrp_targets

monday = datetime(2026, 11, 23)
location = c.location(name='REVIEW_TEST_LOCATION')
item = c.item(name='REVIEW_TEST_ITEM')
supplier = c.supplier(name='REVIEW_TEST_SUPPLIER')
c.itemsupplier(item=item, supplier=supplier, location=location, leadtime=2*86400)
buffer = c.buffer(name='REVIEW_TEST_ITEM @ REVIEW_TEST_LOCATION', item=item, location=location)
operation = buffer.producing
review = c.calendar(name='REVIEW_TEST_MONDAY')

def check(name, condition):
    assert condition, name
    print('PASS', name)

plain = c.operationplan(operation=operation, quantity=1, end=monday+timedelta(days=4))
check('unassigned behavior', plain.start == monday+timedelta(days=2))
attach_calendar(operation, review, ['monday'])
p = c.operationplan(operation=operation, quantity=1, end=monday+timedelta(days=4))
check('backward release on previous Monday', p.start == monday)
check('leadtime remains two days', p.end == monday+timedelta(days=2))
p = c.operationplan(operation=operation, quantity=1, start=monday+timedelta(days=1))
check('forward release on next Monday', p.start == monday+timedelta(days=7))
check('forward leadtime remains two days', p.end == monday+timedelta(days=9))
work = c.calendar(name='REVIEW_TEST_WORK', default=0)
c.bucket(calendar=work, start=datetime(2020,1,1), end=datetime(2035,1,1), value=1, days=62)
operation.available = work
attach_calendar(operation, review, ['monday'])
check('original availability retained', operation.available == work)
p = c.operationplan(operation=operation, quantity=1, end=monday+timedelta(days=4))
check('work calendar and review both apply', p.start == monday and p.end == monday+timedelta(days=2))
# Multiweek duration must not accumulate only on review days.
operation.duration = 7*86400
p = c.operationplan(operation=operation, quantity=1, start=monday)
check('working leadtime spans weekend, not seven Mondays', p.start == monday and p.end < monday+timedelta(days=14))
# Resource manufacturing operations must not acquire a replenishment constraint.
manufacturing = c.operation_fixed_time(name='REVIEW_TEST_MAKE', duration=86400)
attach_calendar(manufacturing, review, ['monday'])
p = c.operationplan(operation=manufacturing, quantity=1, start=monday+timedelta(days=1))
check('manufacturing unchanged', p.start == monday+timedelta(days=1))
# Transfers use the same release-only contract as purchases.
origin = c.location(name='REVIEW_TEST_ORIGIN')
transfer_item = c.item(name='REVIEW_TEST_TRANSFER_ITEM')
c.itemdistribution(item=transfer_item, origin=origin, destination=location, leadtime=2*86400)
transfer_buffer = c.buffer(name='REVIEW_TEST_TRANSFER_ITEM @ REVIEW_TEST_LOCATION', item=transfer_item, location=location)
transfer = transfer_buffer.producing
attach_calendar(transfer, review, ['monday'])
p = c.operationplan(operation=transfer, quantity=1, end=monday+timedelta(days=4))
check('transfer review release', p.start == monday and p.end == monday+timedelta(days=2))
# An impossible intersection must fail instead of silently ignoring review days.
closed = c.calendar(name='REVIEW_TEST_TUESDAY_WORK', default=0)
c.bucket(calendar=closed, start=datetime(2020,1,1), end=datetime(2035,1,1), value=1, days=4)
transfer.available = closed
try:
    c.operationplan(operation=transfer, quantity=1, start=monday)
except Exception as exc:
    check('incompatible calendars rejected', isinstance(exc, c.DataException))
else:
    raise AssertionError('incompatible calendars were accepted')
# End-to-end MRP must use the same calendar-aware operation scheduling.
c.settings.current = monday
mrp_item = c.item(name='REVIEW_TEST_MRP_ITEM')
c.itemsupplier(item=mrp_item, supplier=supplier, location=location, leadtime=2*86400)
mrp_buffer = c.buffer(name='REVIEW_TEST_MRP_ITEM @ REVIEW_TEST_LOCATION', item=mrp_item, location=location)
attach_calendar(mrp_buffer.producing, review, ['monday'])
customer = c.customer(name='REVIEW_TEST_CUSTOMER')
demand = c.demand(name='REVIEW_TEST_DEMAND', item=mrp_item, location=location,
                  customer=customer, quantity=10, due=monday+timedelta(days=4), status='open')
# Stock of 21 covers Monday's 3-day interval but not Thursday's 4-day
# interval. With no demand at all, only the target change can trigger a PO.
stock_item = c.item(name='REVIEW_STOCK')
c.itemsupplier(item=stock_item, supplier=supplier, location=location,
               leadtime=2*86400, batchwindow=0)
stock = c.buffer(name='REVIEW_STOCK @ REVIEW_TEST_LOCATION', item=stock_item,
                 location=location, onhand=21)
weekdays = ['monday', 'thursday']
attach_calendar(stock.producing, review, weekdays)
result = SimpleNamespace(
    buffer_id=1, buffer=stock, asof=monday, mean=10, deviation=4, leadtime_days=7,
    details={'applied': True, 'replenishment_strategy': 'mrp', 'mrp_target_days': 15,
             'params': {'replenishment_mode': 1, 'roq_min_qty': 10, 'roq_max_qty': 10}},
)
attach_mrp_targets(stock, result, weekdays, monday)
lower = dict(stock.minimum_calendar.events())
upper = dict(stock.maximum_calendar.events())
for offset, expected in [(0, 20.805935), (3, 21.821449), (7, 20.805935)]:
    day = monday + timedelta(days=offset)
    check(f'MRP day {offset} safety stock', abs(lower[day] - expected) < 1e-5)
    check(f'MRP day {offset} target', abs(upper[day] - expected - 10) < 1e-5)
manual = SimpleNamespace(minimum_calendar=review, maximum_calendar=None)
attach_mrp_targets(manual, result, weekdays, monday)
check('manual stock calendar retained', manual.minimum_calendar == review and manual.maximum_calendar is None)
c.solver_mrp(constraints=0, plantype=1, loglevel=0).solve()
stock_orders = [p for p in c.operationplans() if p.operation == stock.producing]
check('longer interval triggers one replenishment', len(stock_orders) == 1
      and stock_orders[0].start == monday and stock_orders[0].quantity == 10)
purchases = [p for p in c.operationplans() if p.operation == mrp_buffer.producing]
check('MRP creates supply on review day', bool(purchases) and all(p.start.weekday() == 0 for p in purchases))
check('MRP meets demand without stretching leadtime', demand.planned_quantity == 10 and all(p.end <= demand.due for p in purchases))
# Forecast months change the in-memory targets without touching master data.
from ccAPPSdb.safetystock.replenishment import attach_inventory_targets
phased_item = c.item(name='REVIEW_PHASED')
c.itemsupplier(item=phased_item, supplier=supplier, location=location, leadtime=2*86400)
phased = c.buffer(name='REVIEW_PHASED @ REVIEW_TEST_LOCATION', item=phased_item, location=location)
december = datetime(2026, 12, 1)
phased_result = SimpleNamespace(
    buffer_id=2, buffer=phased, asof=monday, mean=10, deviation=4, leadtime_days=7,
    details={'applied': True, 'replenishment_strategy': 'mrp', 'mrp_target_days': 30,
             'little_s': 21, 'big_s': 31,
             'mean_profile': [{'start': december.isoformat(), 'mean': 20, 'deviation': 8}],
             'params': {'replenishment_mode': 1, 'roq_min_qty': 10, 'roq_max_qty': 10}},
)
check('in-memory targets installed', attach_inventory_targets(phased, phased_result, list(WEEKDAYS_ALL), monday))
check('scalar targets from the policy', phased.minimum == 21 and phased.maximum == 31)
from ccAPPSdb.safetystock.policy import calculate
lower = dict(phased.minimum_calendar.events())
params = phased_result.details['params']
check('November uses the historical rate',
      abs(lower[monday] - calculate(10, 4, 7, 0, params, review_days=1)['little_s']) < 1e-6)
check('December follows the forecast',
      abs(lower[december] - calculate(20, 8, 7, 0, params, review_days=1)['little_s']) < 1e-6)
# Rounding up to a case multiple must not overshoot the maximum.
case_item = c.item(name='REVIEW_CASE')
c.itemsupplier(item=case_item, supplier=supplier, location=location,
               leadtime=2*86400, size_multiple=12, batchwindow=0)
case = c.buffer(name='REVIEW_CASE @ REVIEW_TEST_LOCATION', item=case_item,
                location=location, onhand=10, minimum=20, maximum=50)
c.solver_mrp(constraints=0, plantype=1, loglevel=0).solve()
case_orders = [p for p in c.operationplans() if p.operation == case.producing]
check('case multiple stays within maximum', [p.quantity for p in case_orders] == [36])
print('All native review calendar checks passed')
