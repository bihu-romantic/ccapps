import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connections,transaction
from django.test import RequestFactory
from ccAPPSdb.common.models import Parameter
from . import scenario_features as features
from .workspace import workspace_catalog
from . import operations


def request(body=None):
    r=RequestFactory().post('/scenario2/assistant/workspace/features/',data=json.dumps(body or {}),content_type='application/json')
    r.database='scenario2';r.prefix='/scenario2'
    r.user=SimpleNamespace(is_active=True,is_staff=True,has_perm=lambda p:True)
    return r


class FeatureValidationTests(unittest.TestCase):
    def test_missing_configuration_keeps_current_features(self):
        with patch.object(Parameter,'getValue',return_value=None):
            self.assertEqual(features.enabled_features('scenario2'),list(features.FEATURES))

    def test_invalid_features_rejected(self):
        for value in [None,{},'forecast',['forecast','forecast'],['shell'],[1]]:
            with self.subTest(value=value),self.assertRaises(ValueError):features.validate_features(value)

    def test_empty_configuration_is_supported(self):
        self.assertEqual(features.validate_features([]),[])

    def test_parameter_editor_validates_the_same_values(self):
        for value in ['not json','["unknown"]','["inventory","inventory"]']:
            with self.subTest(value=value),self.assertRaises(ValidationError):
                Parameter(name=features.PARAMETER,value=value).clean()

    def test_catalog_filters_modules_pages_and_parameter_pages(self):
        with patch('ccAPPSdb.assistant.scenario_features.enabled_features',return_value=['forecast','inventory']):
            pages,groups=workspace_catalog(request())
        self.assertEqual(set(groups),{'forecast','inventory'})
        self.assertIn('forecast_parameters',pages);self.assertIn('inventory_parameters',pages)
        for key in ['quotation','supply','schedule','plan_editor','quote_parameters','supply_parameters','schedule_parameters']:
            self.assertNotIn(key,pages)
        self.assertIn('home',pages);self.assertIn('purchase',pages)

    def test_disabled_features_do_not_grant_user_permissions(self):
        r=request();r.user.has_perm=lambda p:p=='input.view_demand'
        with patch('ccAPPSdb.assistant.scenario_features.enabled_features',return_value=['inventory']):
            pages,groups=workspace_catalog(r)
        self.assertEqual(pages,{});self.assertEqual(groups,{})

    def test_disabled_operation_cannot_be_submitted(self):
        with patch.object(operations,'enabled_features',return_value=['inventory']),patch.object(operations,'launchWorker') as worker:
            with self.assertRaises(PermissionDenied):operations.submit(request(),'schedule')
            worker.assert_not_called()

    def test_configuration_requires_change_permission(self):
        r=request();r.user.has_perm=lambda p:False
        self.assertEqual(features.configuration(r).status_code,403)


@unittest.skipUnless(connections['scenario2'].settings_dict['NAME'].startswith('ccapps_validation_'),
                     'Scenario settings tests require disposable databases')
class FeaturePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.atomic=transaction.atomic(using='scenario2');self.atomic.__enter__()
        Parameter.objects.using('scenario2').filter(pk=features.PARAMETER).delete()

    def tearDown(self):
        transaction.set_rollback(True,using='scenario2');self.atomic.__exit__(None,None,None)

    def test_scenario_setting_is_persisted_with_stale_update_protection(self):
        other=features.enabled_features('default')
        response=features.configuration(request({'enabled':['forecast','inventory'],'revision':None}))
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(features.enabled_features('scenario2'),['forecast','inventory'])
        self.assertEqual(features.enabled_features('default'),other)
        stale=features.configuration(request({'enabled':['quote'],'revision':None}))
        self.assertEqual(stale.status_code,409)
        self.assertEqual(features.enabled_features('scenario2'),['forecast','inventory'])

    def test_disabled_operation_disappears_from_mcp_catalog(self):
        Parameter.objects.using('scenario2').update_or_create(name=features.PARAMETER,defaults={'value':'["forecast","inventory"]'})
        catalog=operations.catalog(request())
        self.assertEqual({o['key'] for o in catalog['operations']},{'forecast','inventory'})
        self.assertTrue(all('quotation' not in [p['key'] for p in o['dashboards']] for o in catalog['operations']))
