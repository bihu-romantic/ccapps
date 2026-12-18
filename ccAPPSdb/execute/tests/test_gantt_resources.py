"""Gantt rows follow actual resource allocations, without personnel-specific gates."""
import json
import unittest
from django.db import connections,transaction
from django.test import RequestFactory
from ccAPPSdb.common.models import User
from ccAPPSdb.input.models import OperationPlan,OperationPlanResource,OperationResource
from ccAPPSdb.execute.views import PlanEdit


@unittest.skipUnless(connections['scenario1'].settings_dict['NAME'].startswith('ccapps_validation_'),
                     'Gantt resource checks require a disposable scenario copy')
class GanttResourceTests(unittest.TestCase):
    def setUp(self):
        self.atomic=transaction.atomic(using='scenario1');self.atomic.__enter__()
        self.user=User.objects.using('default').get(username='admin')

    def tearDown(self):
        transaction.set_rollback(True,using='scenario1');self.atomic.__exit__(None,None,None)

    def rows(self):
        r=RequestFactory().get('/scenario1/execute/planningboard/?format=gantt&board=resource&compact=1')
        r.user=self.user;r.database='scenario1';r.prefix='/scenario1';r.session={};r.LANGUAGE_CODE='zh-hans';r.rows=PlanEdit.rows
        return json.loads(''.join(PlanEdit._generate_gantt_data(r)))['rows']

    def test_equipment_only_and_legacy_personnel_allocations_are_visible(self):
        rows=self.rows()
        assigned=[r for r in rows if r['resource']]
        expected=OperationPlanResource.objects.using('scenario1').filter(operationplan__startdate__year__gte=2000,
            operationplan__enddate__isnull=False).count()
        self.assertEqual(len(assigned),expected)
        resources={r['resource'] for r in assigned}
        self.assertIn('锯切设备',resources);self.assertIn('安东尼奥',resources)
        allocated={r['operationplan__reference'] for r in assigned}
        self.assertFalse(any(r['operationplan__reference'] in allocated for r in rows if not r['resource']))

    def test_people_follow_their_personnel_pool(self):
        people=[r for r in self.rows() if r['resource'] in ['安东尼奥','卡尔','菲利普']]
        self.assertTrue(people)
        self.assertTrue(all(r['hierarchy'][0]=='人员' for r in people))

    def test_drying_steps_are_not_reported_as_missing_resource_assignments(self):
        drying=[r for r in self.rows() if r['operation_name']=='椅子漆面干燥']
        self.assertTrue(drying)
        self.assertTrue(all(r['hierarchy']==['无资源工序'] for r in drying))

    def test_required_but_missing_resource_assignment_is_still_flagged(self):
        plan=None
        for p in OperationPlan.objects.using('scenario1').filter(type__in=['MO','WO'],status='proposed',
                operation__type__in=['fixed_time','time_per'],resources__isnull=False).distinct():
            if OperationResource.objects.using('scenario1').filter(operation_id=p.operation_id).exists():
                plan=p;break
        self.assertIsNotNone(plan)
        OperationPlanResource.objects.using('scenario1').filter(operationplan=plan).delete()
        rows=[r for r in self.rows() if r['operationplan__reference']==plan.reference]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['hierarchy'],['未分配资源'])
