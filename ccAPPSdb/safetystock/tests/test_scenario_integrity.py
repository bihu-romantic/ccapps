"""Real scenario2 edge checks. Always run with the disposable-copy validator."""
import unittest
from datetime import timedelta
from django.db import connections, transaction
from ccAPPSdb.common.report import getCurrentDate
from ccAPPSdb.input.models import Buffer, Calendar, Item, Location, Customer, Demand, OperationPlan, OperationPlanMaterial
from ccAPPSdb.safetystock.inventory import compute_inventory
from ccAPPSdb.safetystock.models import InventoryResult, InventoryPolicy, ReplenishmentAssignment
from ccAPPSdb.safetystock.replenishment import save_calendar
from ccAPPSdb.safetystock.views import inventory_position_states, inventory_uncovered_demand_events
from ccAPPSdb.safetystock.balance import build_balance


def disposable():
    return connections['scenario2'].settings_dict['NAME'].startswith('ccapps_validation_')


@unittest.skipUnless(disposable(), 'These data changes require a disposable validation copy')
class ScenarioTargetIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.atomic = transaction.atomic(using='scenario2')
        self.atomic.__enter__()
        item = '全场地网球四只装' if Item.objects.using('scenario2').filter(pk='全场地网球四只装').exists() else 'All-surface tennis ball pack'
        hub = '区域配送中心' if item.startswith('全') else 'RDC'
        self.buffer = Buffer.objects.using('scenario2').get(item_id=item, location_id=hub)

    def tearDown(self):
        transaction.set_rollback(True, using='scenario2')
        self.atomic.__exit__(None, None, None)

    def test_distribution_targets_do_not_overwrite_mrp_buffer_fields(self):
        before = {b.pk:(b.minimum,b.maximum) for b in Buffer.objects.using('scenario2')}
        compute_inventory('scenario2', apply=True)
        results = InventoryResult.objects.using('scenario2').select_related('buffer')
        self.assertEqual(results.count(), 33)
        for result in results:
            self.assertEqual(result.details['replenishment_strategy'],'distribution')
            self.assertFalse(result.details['applied'])
            self.assertEqual((result.buffer.minimum,result.buffer.maximum),before[result.buffer_id])
            self.assertAlmostEqual(result.details['minimum_stock'], result.ss, places=5)
            self.assertAlmostEqual(result.details['target_stock'], result.ss+result.roq, places=5)

    def test_weekly_calendar_increases_protection_without_changing_demand(self):
        compute_inventory('scenario2', apply=False)
        daily = InventoryResult.objects.using('scenario2').get(buffer=self.buffer)
        calendar = save_calendar('scenario2', 'TEST_周一补货', ['monday'])
        ReplenishmentAssignment.objects.using('scenario2').update_or_create(buffer=self.buffer, defaults={'calendar':calendar})
        compute_inventory('scenario2', apply=False)
        weekly = InventoryResult.objects.using('scenario2').get(buffer=self.buffer)
        self.assertEqual(weekly.details['review_days'], 7)
        self.assertEqual(daily.mean, weekly.mean)
        self.assertEqual(daily.deviation, weekly.deviation)
        self.assertGreater(weekly.ss, daily.ss)
        self.assertEqual(daily.roq, weekly.roq)

    def test_existing_stock_calendars_are_preserved(self):
        calendar = Calendar.objects.using('scenario2').create(name='TEST_人工库存边界',defaultvalue=123)
        self.buffer.minimum=123;self.buffer.maximum=456;self.buffer.minimum_calendar=calendar
        self.buffer.save(using='scenario2')
        compute_inventory('scenario2', apply=True)
        self.buffer.refresh_from_db(using='scenario2')
        self.assertEqual(float(self.buffer.minimum),123)
        self.assertEqual(float(self.buffer.maximum),456)
        self.assertEqual(self.buffer.minimum_calendar_id,calendar.pk)
        self.assertFalse(InventoryResult.objects.using('scenario2').get(buffer=self.buffer).details['applied'])

    def test_capacity_minimum_batch_and_case_size_are_applied_together(self):
        InventoryPolicy.objects.using('scenario2').update_or_create(buffer=self.buffer, defaults={'overrides':{
            'ss_min_qty':17,'ss_max_qty':17,'roq_min_poc':0,'roq_min_qty':0,
            'order_minimum':12,'order_multiple':6,'storage_capacity':35}})
        compute_inventory('scenario2', apply=True)
        result=InventoryResult.objects.using('scenario2').get(buffer=self.buffer)
        self.assertEqual(result.ss,17);self.assertEqual(result.roq,18)
        self.assertEqual(result.details['target_stock'],35)


@unittest.skipUnless(disposable(), 'Native database reads require a disposable validation copy')
class NativeInventoryPositionTests(unittest.TestCase):
    """Commit tiny synthetic rows so the C++ libpq reader sees the actual data."""
    def setUp(self):
        self.item=Item.objects.using('scenario2').create(name='TEST_在途口径',cost=1)
        self.location=Location.objects.using('scenario2').create(name='TEST_在途地点')
        self.customer=Customer.objects.using('scenario2').create(name='TEST_在途客户')
        self.buffer=Buffer.objects.using('scenario2').create(item=self.item,location=self.location,onhand=20,minimum=10,maximum=50)
        self.current=getCurrentDate('scenario2')
        InventoryResult.objects.using('scenario2').create(buffer=self.buffer,asof=self.current,mean=2,deviation=0,leadtime_days=5,ss=10,roq=40,details={
            'little_s':10,'big_s':50,'review_days':1,'params':{'replenishment_mode':2,'service_level':95,'ss_min_qty':10,'ss_max_qty':10,'roq_min_qty':40,'roq_max_qty':40,'fixed_order_cost':20,'holding_cost':.05}})

    def tearDown(self):
        OperationPlan.objects.using('scenario2').filter(item=self.item).delete()
        Demand.objects.using('scenario2').filter(item=self.item).delete()
        with connections['scenario2'].cursor() as cursor:
            cursor.execute('delete from forecastplan where item_id=%s',[self.item.pk])
            cursor.execute('delete from forecast where item_id=%s',[self.item.pk])
        Buffer.objects.using('scenario2').filter(pk=self.buffer.pk).delete()
        self.item.delete(using='scenario2');self.location.delete(using='scenario2');self.customer.delete(using='scenario2')

    def position(self):
        state=inventory_position_states('scenario2',self.current)[(self.item.pk,self.location.pk)]
        self.assertEqual(state['little_s'],10)
        self.assertEqual(state['big_s'],50)
        return state

    def receipt(self,status,days):
        return OperationPlan.objects.using('scenario2').create(reference='TEST_在途采购',type='PO',status=status,item=self.item,location=self.location,quantity=30,startdate=self.current,enddate=self.current+timedelta(days=days))

    def sale(self):
        return Demand.objects.using('scenario2').create(name='TEST_在途销售',item=self.item,location=self.location,customer=self.customer,quantity=25,due=self.current+timedelta(days=2),status='open')

    def requirement_projection(self, flows=()):
        payload=inventory_uncovered_demand_events('scenario2',self.current,self.current+timedelta(days=7)).get((self.item.pk,self.location.pk),{})
        balance=build_balance(20,10,list(flows),[],[],self.current,days=7,requirements=payload.get('events',[]))
        return balance,payload

    def delivery(self, quantity, day, sale=None, forecast=None):
        when=self.current+timedelta(days=day)
        order=OperationPlan.objects.using('scenario2').create(reference='TEST_需求交付',type='DLVR',status='proposed',item=self.item,location=self.location,demand=sale,
            forecast=forecast,quantity=quantity,startdate=when,enddate=when,due=self.current+timedelta(days=2))
        OperationPlanMaterial.objects.using('scenario2').create(operationplan=order,item=self.item,location=self.location,quantity=-quantity,flowdate=when)
        return {'date':when.isoformat(),'quantity':-quantity,'type':'DLVR','status':'proposed'}

    def test_unplanned_order_is_consumed_on_its_due_date(self):
        self.sale()
        balance,_=self.requirement_projection()
        self.assertEqual([d['ending'] for d in balance['days'][:3]],[20,20,-5])
        self.assertEqual(balance['days'][2]['sales'],25)

    def test_early_partial_delivery_is_not_consumed_twice(self):
        flow=self.delivery(10,1,sale=self.sale())
        balance,_=self.requirement_projection([flow])
        self.assertEqual([d['ending'] for d in balance['days'][:3]],[20,10,-5])
        self.assertEqual(balance['days'][2]['sales'],15)

    def test_late_delivery_keeps_due_date_shortage_without_double_consumption(self):
        flow=self.delivery(25,4,sale=self.sale())
        balance,_=self.requirement_projection([flow])
        self.assertEqual(balance['days'][2]['ending'],-5)
        self.assertEqual(balance['days'][4]['ending'],-5)
        self.assertEqual(balance['days'][4]['coverage_credit'],25)

    def test_forecast_is_consumed_daily_and_matches_delivery_by_bucket(self):
        from ccAPPSdb.forecast.models import Forecast
        header=Forecast.objects.using('scenario2').create(name='TEST_日预测',item=self.item,location=self.location,customer=self.customer,method='manual',planned=True)
        with connections['scenario2'].cursor() as cursor:
            for day in range(3):
                cursor.execute('insert into forecastplan(item_id,location_id,customer_id,startdate,enddate,forecastnet) values (%s,%s,%s,%s,%s,2)',
                    [self.item.pk,self.location.pk,self.customer.pk,self.current+timedelta(days=day),self.current+timedelta(days=day+1)])
        flow=self.delivery(1,2,forecast=header.name)
        balance,_=self.requirement_projection([flow])
        self.assertEqual([d['ending'] for d in balance['days'][:3]],[18,16,14])
        self.assertEqual(balance['days'][2]['forecast'],1)

    def test_confirmed_receipt_is_included_but_proposed_is_not(self):
        order=self.receipt('proposed',1)
        self.assertEqual(self.position()['inventory_position'],20)
        order.status='confirmed';order.save(using='scenario2')
        self.assertEqual(self.position()['inventory_position'],50)

    def test_late_receipt_does_not_hide_a_dated_shortage(self):
        self.receipt('confirmed',5);self.sale()
        state=self.position();self.assertEqual(state['inventory_position'],50)
        self.assertEqual(state['assessed_inventory'],-5)
        self.assertEqual(state['timing_shortage'],15)

    def test_early_receipt_covers_the_same_sales_order(self):
        self.receipt('confirmed',1);self.sale()
        state=self.position();self.assertEqual(state['inventory_position'],50)
        self.assertEqual(state['assessed_inventory'],20)
        self.assertEqual(state['timing_shortage'],0)

    def test_far_future_demand_does_not_color_current_protection_window(self):
        sale=self.sale();sale.due=self.current+timedelta(days=100)
        sale.save(using='scenario2')
        state=self.position()
        self.assertEqual(state['protection_days'],6)
        self.assertEqual(state['assessed_inventory'],20)
        self.assertEqual(state['risk'],'healthy')
        self.assertEqual(state['assessed_date'],self.current.strftime('%Y-%m-%d'))

    def test_status_distinguishes_shortage_safety_buffer_and_target_boundaries(self):
        for quantity,expected in [(-1,'critical'),(0,'attention'),(2,'attention'),
                                  (9,'attention'),(10,'healthy'),(50,'healthy'),(51,'excess')]:
            with self.subTest(quantity=quantity):
                self.buffer.onhand=quantity;self.buffer.save(using='scenario2')
                self.assertEqual(self.position()['risk'],expected)

    def test_negative_stock_is_shortage_even_with_zero_safety_stock(self):
        result=InventoryResult.objects.using('scenario2').get(buffer=self.buffer)
        result.ss=0
        result.details.update(little_s=0,big_s=40)
        result.details['params'].update(ss_min_qty=0,ss_max_qty=0)
        result.save(using='scenario2')
        for quantity,expected in [(0,'healthy'),(-1,'critical')]:
            with self.subTest(quantity=quantity):
                self.buffer.onhand=quantity;self.buffer.save(using='scenario2')
                state=inventory_position_states('scenario2',self.current)[(self.item.pk,self.location.pk)]
                self.assertEqual(state['risk'],expected)

    def test_protection_end_is_exclusive_and_minimum_date_is_in_window(self):
        sale=self.sale();sale.due=self.current+timedelta(days=6)
        sale.save(using='scenario2')
        self.assertEqual(self.position()['assessed_inventory'],20)
        sale.due-=timedelta(seconds=1);sale.save(using='scenario2')
        state=self.position()
        self.assertEqual(state['assessed_inventory'],-5)
        self.assertEqual(state['assessed_date'],sale.due.strftime('%Y-%m-%d'))
        self.assertEqual(state['assessment_end'],(self.current+timedelta(days=6)).strftime('%Y-%m-%d %H:%M:%S'))

    def test_supply_after_window_does_not_hide_shortage_inside_window(self):
        self.receipt('confirmed',100);self.sale()
        state=self.position()
        self.assertEqual(state['inventory_position'],50)
        self.assertEqual(state['assessed_inventory'],-5)
        self.assertEqual(state['timing_shortage'],15)

    def test_mrp_assessment_is_unchanged(self):
        result=InventoryResult.objects.using('scenario2').get(buffer=self.buffer)
        result.details['params']['replenishment_mode']=1
        result.details['replenishment_strategy']='mrp'
        result.save(using='scenario2')
        sale=self.sale();sale.due=self.current+timedelta(days=100)
        sale.save(using='scenario2')
        state=self.position()
        # MRP 预计库存固定为 currentdate 结存，远期需求只体现在 timing_shortage。
        self.assertEqual(state['assessed_inventory'],20)
        self.assertEqual(state['assessed_date'],self.current.strftime('%Y-%m-%d'))
        self.assertEqual(state['assessment_end'],'')
        self.assertGreater(state['timing_shortage'],0)

    def test_weekly_review_extends_window_using_calendar_not_saved_daily_gap(self):
        sale=self.sale();sale.due=self.current+timedelta(days=10)
        sale.save(using='scenario2')
        self.assertEqual(self.position()['assessed_inventory'],20)
        calendar=save_calendar('scenario2','TEST_原生状态周一审查',['monday'])
        assignment=ReplenishmentAssignment.objects.using('scenario2').create(buffer=self.buffer,calendar=calendar)
        try:
            state=self.position()
            self.assertEqual(state['protection_days'],12)
            self.assertEqual(state['assessed_inventory'],-5)
        finally:
            assignment.delete(using='scenario2')
            calendar.calendar.delete(using='scenario2')
