import unittest
from unittest.mock import patch
from django.test import RequestFactory
from types import SimpleNamespace
from ccAPPSdb.common.business_dashboards import dashboard_context
from .workspace import workspace_catalog,PAGES


class BusinessDashboardTests(unittest.TestCase):
    def test_all_workspaces_share_one_layout_key(self):
        contexts=[dashboard_context(scope) for scope in [None,'overview','supply','schedule']]
        self.assertEqual(len({c['dashboard_preference_key'] for c in contexts}),1)
        self.assertTrue(all(c['dashboard_defaults']==contexts[0]['dashboard_defaults'] for c in contexts))

    def test_unified_board_has_path_then_metrics_without_duplicate_widgets(self):
        rows=dashboard_context(None)['dashboard_defaults']
        self.assertEqual([r['rowname'] for r in rows],['产品路径','指标'])
        widgets=[w[0] for r in rows for col in r['cols'] for w in col['widgets']]
        self.assertEqual(len(widgets),len(set(widgets)))
        self.assertIn('material_alerts',widgets);self.assertIn('capacity_alerts',widgets)
        self.assertIn('resource_queue',widgets);self.assertIn('purchase_orders',widgets)

    def test_workspace_menus_reuse_business_board(self):
        r=RequestFactory().get('/scenario1/assistant/workspace/')
        r.database='scenario1';r.user=SimpleNamespace(has_perm=lambda p:True)
        with patch('ccAPPSdb.assistant.scenario_features.enabled_features',return_value=['supply','schedule']):
            pages,groups=workspace_catalog(r)
        self.assertEqual(groups['supply']['pages'][0],'home')
        self.assertEqual(groups['schedule']['pages'][0],'home')
        self.assertNotIn('supply_dashboard',pages);self.assertNotIn('schedule_dashboard',pages)

    def test_layout_defaults_are_not_mutated_across_requests(self):
        dashboard_context('supply')['dashboard_defaults'][0]['rowname']='修改测试'
        self.assertEqual(dashboard_context('schedule')['dashboard_defaults'][0]['rowname'],'产品路径')

    def test_retired_widgets_are_not_available_for_customization(self):
        from ccAPPSdb.common.business_dashboards import available_dashboard_widgets,REMOVED_DASHBOARD_WIDGETS
        registry={key:object() for key in REMOVED_DASHBOARD_WIDGETS}
        registry['resource_queue']=object()
        self.assertEqual(set(available_dashboard_widgets(registry)),{'resource_queue'})

    def test_old_saved_layout_drops_retired_widgets_and_empty_groups(self):
        from copy import deepcopy
        from ccAPPSdb.common.business_dashboards import clean_dashboard_layout
        old=[{'rowname':'欢迎','cols':[{'width':12,'widgets':[['wizard',{}],['welcome',{}]]}]},
             {'rowname':'指标','cols':[{'width':12,'widgets':[['quote',{}],['resource_queue',{'limit':7}],['news',{}]]}]}]
        before=deepcopy(old)
        cleaned=clean_dashboard_layout(old)
        self.assertEqual(old,before)
        self.assertEqual(cleaned,[{'rowname':'指标','cols':[{'width':12,'widgets':[['resource_queue',{'limit':7}]]}]}])

    def test_default_settings_cannot_restore_retired_widgets(self):
        from django.conf import settings
        from ccAPPSdb.common.business_dashboards import REMOVED_DASHBOARD_WIDGETS
        widgets={w[0] for row in settings.DEFAULT_DASHBOARD for col in row['cols'] for w in col['widgets']}
        self.assertFalse(widgets & REMOVED_DASHBOARD_WIDGETS)

    def test_unknown_dashboard_rejected(self):
        with self.assertRaises(ValueError):dashboard_context('invalid')
