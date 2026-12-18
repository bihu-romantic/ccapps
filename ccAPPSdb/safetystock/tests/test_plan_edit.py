"""Supply suggestion editing: persistence tested only in disposable DB copies."""
from decimal import Decimal
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from django.db import transaction,connections
from django.test import RequestFactory
from ccAPPSdb.input.models import Buffer,OperationPlan,OperationPlanMaterial
from ccAPPSdb.safetystock.plan_edit import save_quantities,create_quantity,token,_quantity,inventory_plan_quantity


class QuantityInputTests(unittest.TestCase):
    def test_refresh_failure_does_not_report_committed_save_as_failure(self):
        request=RequestFactory().post('/scenario2/inventory/plan-quantity/',data='{}',content_type='application/json')
        request.database='scenario2';request.user=SimpleNamespace(is_active=True,is_staff=True)
        with patch('ccAPPSdb.safetystock.plan_edit.save_quantities',return_value={'1':30}), \
             patch('ccAPPSdb.safetystock.models.InventoryResult.objects') as manager, \
             patch('ccAPPSdb.safetystock.views.dashboard_data',side_effect=ValueError('unavailable')), \
             self.assertLogs('ccAPPSdb.safetystock.plan_edit',level='ERROR'):
            manager.using.return_value.select_related.return_value=[]
            response=inventory_plan_quantity(request)
        body=json.loads(response.content)
        self.assertEqual(response.status_code,200)
        self.assertTrue(body['ok'])
        self.assertEqual(body['quantities'],{'1':30})
        self.assertIsNone(body['dashboard'])
        self.assertTrue(body['refresh_warning'])

    def test_other_dates_are_rejected_before_native_work(self):
        from datetime import datetime
        user=SimpleNamespace(has_perm=lambda permission:True)
        with patch('ccAPPSdb.safetystock.plan_edit.getCurrentDate',return_value=datetime(2026,11,26)), patch('ccAPPSdb.safetystock.plan_edit._resize') as native:
            for day in ['2026-11-25','2026-11-27']:
                with self.assertRaisesRegex(ValueError,'计划当天'):
                    save_quantities('scenario2',user,{'day':day,'buffer_id':1,'updates':[]})
            native.assert_not_called()

    def test_quantity_validation(self):
        self.assertEqual(_quantity('0'),Decimal(0))
        self.assertEqual(_quantity('1.12345678'),Decimal('1.12345678'))
        for value in ['-1','NaN','Infinity','1.123456789','1000000000000',None]:
            with self.subTest(value=value),self.assertRaises(ValueError):_quantity(value)


def disposable():return connections['scenario2'].settings_dict['NAME'].startswith('ccapps_validation_')


@unittest.skipUnless(disposable(),'Native edits require a disposable scenario copy')
class SuggestionEditTests(unittest.TestCase):
    def setUp(self):
        self.atomic=transaction.atomic(using='scenario2');self.atomic.__enter__()
        self.user=SimpleNamespace(pk=1,has_perm=lambda permission:True)
        self.plan=OperationPlan.objects.using('scenario2').filter(type='DO',status='proposed',item_id='全场地网球四只装',destination_id='巴黎网球门店').order_by('enddate').first()
        self.buffer=Buffer.objects.using('scenario2').get(item_id=self.plan.item_id,location_id=self.plan.destination_id)

    def tearDown(self):
        transaction.set_rollback(True,using='scenario2');self.atomic.__exit__(None,None,None)

    def body(self,quantity='270'):
        clock=patch('ccAPPSdb.safetystock.plan_edit.getCurrentDate',return_value=self.plan.enddate)
        clock.start();self.addCleanup(clock.stop)
        return {'buffer_id':self.buffer.pk,'day':self.plan.enddate.date().isoformat(),'direction':'in',
                'updates':[{'reference':self.plan.reference,'quantity':quantity,'token':token(self.plan)}]}

    def test_create_zero_route_transfer_and_reject_duplicate(self):
        from ccAPPSdb.safetystock.flow_routes import configured_flow_routes
        from ccAPPSdb.common.report import getCurrentDate
        current=getCurrentDate('scenario2')
        buffer=Buffer.objects.using('scenario2').get(item_id='全场地网球四只装',location_id='区域配送中心')
        route=next(p for p in configured_flow_routes('scenario2',[buffer],current)[buffer.pk]
                   if p['type']=='DO' and p['destination']=='巴黎网球门店')
        body={'buffer_id':buffer.pk,'day':current.date().isoformat(),'create':route,'quantity':'12'}
        OperationPlanMaterial.objects.using('scenario2').filter(operationplan__type='DO',item_id=buffer.item_id,
            operationplan__origin_id=route['origin'],operationplan__destination_id=route['destination'],flowdate__date=current.date()).delete()
        before=OperationPlan.objects.using('scenario2').count()
        quantities=create_quantity('scenario2',self.user,body)
        reference=next(iter(quantities))
        self.assertTrue(reference.isdigit())
        self.assertEqual(quantities[reference],12)
        plan=OperationPlan.objects.using('scenario2').get(reference=reference)
        self.assertEqual(plan.status,'proposed')
        self.assertEqual(plan.type,'DO')
        self.assertEqual(plan.startdate.date(),current.date())
        flows=dict(OperationPlanMaterial.objects.using('scenario2').filter(operationplan=plan).values_list('location_id','quantity'))
        self.assertEqual(flows,{'区域配送中心':Decimal(-12),'巴黎网球门店':Decimal(12)})
        with self.assertRaises(RuntimeError):create_quantity('scenario2',self.user,body)
        self.assertEqual(OperationPlan.objects.using('scenario2').count(),before+1)

    def test_create_purchase_applies_native_batch(self):
        from ccAPPSdb.safetystock.flow_routes import configured_flow_routes
        from ccAPPSdb.common.report import getCurrentDate
        current=getCurrentDate('scenario2')
        buffer=Buffer.objects.using('scenario2').get(item_id='全场地网球四只装',location_id='区域配送中心')
        route=next(p for p in configured_flow_routes('scenario2',[buffer],current)[buffer.pk] if p['type']=='PO')
        OperationPlanMaterial.objects.using('scenario2').filter(operationplan__type='PO',item_id=buffer.item_id,location_id=buffer.location_id,
            operationplan__supplier_id=route['origin'],flowdate__date=current.date()).delete()
        result=create_quantity('scenario2',self.user,{'buffer_id':buffer.pk,'day':current.date().isoformat(),'create':route,'quantity':'20'})
        reference=next(iter(result))
        self.assertEqual(result[reference],21)
        plan=OperationPlan.objects.using('scenario2').get(reference=reference)
        self.assertEqual(plan.enddate.date(),current.date())
        self.assertEqual(plan.supplier_id,route['origin'])

    def test_unconfigured_route_cannot_create_plan(self):
        from ccAPPSdb.common.report import getCurrentDate
        with patch('ccAPPSdb.safetystock.plan_edit._resize') as native:
            with self.assertRaisesRegex(ValueError,'未配置'):
                create_quantity('scenario2',self.user,{'buffer_id':self.buffer.pk,'day':getCurrentDate('scenario2').date().isoformat(),
                    'create':{'type':'DO','origin':'假路径'},'quantity':'10'})
            native.assert_not_called()

    def test_configured_distribution_routes_exist_without_today_flows(self):
        from ccAPPSdb.safetystock.flow_routes import configured_flow_routes
        from ccAPPSdb.common.report import getCurrentDate
        b=Buffer.objects.using('scenario2').get(item_id='全场地网球四只装',location_id='区域配送中心')
        routes=configured_flow_routes('scenario2',[b],getCurrentDate('scenario2'))[b.pk]
        self.assertEqual({(p['type'],p['destination']) for p in routes},
                         {('PO','区域配送中心'),('DO','巴黎网球门店'),('DO','布鲁塞尔网球门店')})
        self.assertFalse(any(p['type']=='MO' for p in routes))

    def test_transfer_quantity_updates_both_locations_without_other_plan_changes(self):
        before=list(OperationPlan.objects.using('scenario2').exclude(reference=self.plan.reference).order_by('reference').values_list('reference','quantity','startdate','enddate','lastmodified'))
        result=save_quantities('scenario2',self.user,self.body())
        self.assertEqual(result[self.plan.reference],270)
        self.plan.refresh_from_db(using='scenario2');self.assertEqual(self.plan.quantity,270)
        material=list(OperationPlanMaterial.objects.using('scenario2').filter(operationplan=self.plan).values_list('location_id','quantity'))
        self.assertEqual(dict(material),{'巴黎网球门店':Decimal(270),'区域配送中心':Decimal(-270)})
        after=list(OperationPlan.objects.using('scenario2').exclude(reference=self.plan.reference).order_by('reference').values_list('reference','quantity','startdate','enddate','lastmodified'))
        self.assertEqual(before,after)
        self.assertIsInstance(self.plan.plan,dict)

    def test_outbound_flow_edit_updates_both_transfer_sides(self):
        flow=OperationPlanMaterial.objects.using('scenario2').filter(operationplan=self.plan,quantity__lt=0).first()
        self.buffer=Buffer.objects.using('scenario2').get(item_id=flow.item_id,location_id=flow.location_id)
        body=self.body('270');body['day']=flow.flowdate.date().isoformat();body['direction']='out'
        body['updates'][0]['flow_id']=flow.pk
        with patch('ccAPPSdb.safetystock.plan_edit.getCurrentDate',return_value=flow.flowdate):
            result=save_quantities('scenario2',self.user,body)
        self.assertEqual(result[self.plan.reference],270)
        values=dict(OperationPlanMaterial.objects.using('scenario2').filter(operationplan=self.plan).values_list('location_id','quantity'))
        self.assertEqual(values,{'巴黎网球门店':Decimal(270),'区域配送中心':Decimal(-270)})

    def test_confirmed_flow_is_read_only(self):
        flow=OperationPlanMaterial.objects.using('scenario2').filter(operationplan=self.plan,quantity__gt=0).first()
        flow.status='confirmed';flow.save(using='scenario2')
        body=self.body();body['updates'][0]['flow_id']=flow.pk
        with patch('ccAPPSdb.safetystock.plan_edit._resize') as native:
            with self.assertRaisesRegex(ValueError,'已确认'):save_quantities('scenario2',self.user,body)
            native.assert_not_called()

    def test_delivery_outbound_can_be_resized(self):
        self.plan=OperationPlan.objects.using('scenario2').filter(type='DLVR',status='proposed',quantity__gt=1).order_by('enddate').first()
        self.assertIsNotNone(self.plan)
        flow=OperationPlanMaterial.objects.using('scenario2').filter(operationplan=self.plan,quantity__lt=0).first()
        self.buffer=Buffer.objects.using('scenario2').get(item_id=flow.item_id,location_id=flow.location_id)
        body=self.body('1');body['day']=flow.flowdate.date().isoformat();body['direction']='out'
        body['updates'][0]['flow_id']=flow.pk
        with patch('ccAPPSdb.safetystock.plan_edit.getCurrentDate',return_value=flow.flowdate):
            result=save_quantities('scenario2',self.user,body)
        self.assertEqual(result[self.plan.reference],1)
        self.plan.refresh_from_db(using='scenario2')
        self.assertEqual(self.plan.quantity,1)

    def test_purchase_rounds_using_native_batch_multiple(self):
        self.plan=OperationPlan.objects.using('scenario2').filter(type='PO',status='proposed',item_id='全场地网球四只装').order_by('enddate').first()
        self.buffer=Buffer.objects.using('scenario2').get(item_id=self.plan.item_id,location_id=self.plan.location_id)
        result=save_quantities('scenario2',self.user,self.body('20'))
        self.assertEqual(result[self.plan.reference],21)
        self.assertEqual(OperationPlanMaterial.objects.using('scenario2').get(operationplan=self.plan).quantity,21)

    def test_stale_edit_is_rejected_without_native_work(self):
        body=self.body();body['updates'][0]['token']='old'
        with patch('ccAPPSdb.safetystock.plan_edit._resize') as native:
            with self.assertRaises(RuntimeError):save_quantities('scenario2',self.user,body)
            native.assert_not_called()

    def test_confirmed_plan_is_read_only(self):
        self.plan.status='confirmed';self.plan.save(using='scenario2')
        with patch('ccAPPSdb.safetystock.plan_edit._resize') as native:
            with self.assertRaises(ValueError):save_quantities('scenario2',self.user,self.body())
            native.assert_not_called()

    def test_supply_permission_is_required(self):
        self.user.has_perm=lambda permission:permission=='safetystock.view_inventoryresult'
        with patch('ccAPPSdb.safetystock.plan_edit._resize') as native:
            with self.assertRaises(PermissionError):save_quantities('scenario2',self.user,self.body())
            native.assert_not_called()

    def test_zero_removes_suggestion_flows(self):
        save_quantities('scenario2',self.user,self.body('0'))
        self.plan.refresh_from_db(using='scenario2');self.assertEqual(self.plan.quantity,0)
        self.assertFalse(OperationPlanMaterial.objects.using('scenario2').filter(operationplan=self.plan).exists())
