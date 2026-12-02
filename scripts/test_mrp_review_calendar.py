#!/usr/bin/env python3
"""Native review-date checks; uses in-memory data only, never a scenario DB."""
from datetime import datetime, timedelta
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ccAPPS as c
from ccAPPSdb.safetystock.replenishment import attach_calendar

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
c.solver_mrp(constraints=0, plantype=1, loglevel=0).solve()
purchases = [p for p in c.operationplans() if p.operation == mrp_buffer.producing]
check('MRP creates supply on review day', bool(purchases) and all(p.start.weekday() == 0 for p in purchases))
check('MRP meets demand without stretching leadtime', demand.planned_quantity == 10 and all(p.end <= demand.due for p in purchases))
print('All native review calendar checks passed')
