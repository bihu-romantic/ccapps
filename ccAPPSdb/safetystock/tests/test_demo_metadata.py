"""Case documentation stays out of runtime parameters and rule imports."""
import json
from pathlib import Path
import tempfile
import unittest
from django.core.exceptions import ValidationError
from django.db import connections, transaction
from ccAPPSdb.safetystock.models import Segment, BusinessRule
from ccAPPSdb.safetystock.management.commands.inventoryplan import load_demo_rules, DEFAULT_RULES_FILE

ROOT=Path(__file__).resolve().parents[3]


class DemoMetadataTests(unittest.TestCase):
    def test_case_import_contains_typed_rules_without_archival_parameters(self):
        records=json.loads(DEFAULT_RULES_FILE.read_text())
        self.assertFalse(any(r['model']=='common.parameter' and str(r['pk']).startswith('demo.inventory.') for r in records))
        self.assertEqual(sum(r['model']=='safetystock.segment' for r in records),4)
        self.assertEqual(sum(r['model']=='safetystock.businessrule' for r in records),3)

    def test_original_metadata_is_preserved_in_case_file(self):
        data=json.loads((ROOT/'demo_data/distribution_demo/inventory_metadata.json').read_text())
        self.assertEqual(len(data['历史资料']),9)
        self.assertTrue(all(r['name'].startswith('demo.inventory.') for r in data['历史资料']))
        self.assertTrue(data['来源链接'].startswith('https://'))


@unittest.skipUnless(connections['scenario2'].settings_dict['NAME'].startswith('ccapps_validation_'),
                     'Rule imports require a disposable scenario copy')
class DemoRuleImportTests(unittest.TestCase):
    def setUp(self):
        self.atomic=transaction.atomic(using='scenario2');self.atomic.__enter__()

    def tearDown(self):
        transaction.set_rollback(True,using='scenario2');self.atomic.__exit__(None,None,None)

    def test_file_import_is_idempotent_and_does_not_add_english_legacy_groups(self):
        before=(Segment.objects.using('scenario2').count(),BusinessRule.objects.using('scenario2').count())
        names=set(Segment.objects.using('scenario2').values_list('name',flat=True))
        load_demo_rules('scenario2',DEFAULT_RULES_FILE)
        load_demo_rules('scenario2',DEFAULT_RULES_FILE)
        self.assertEqual(before,(Segment.objects.using('scenario2').count(),BusinessRule.objects.using('scenario2').count()))
        self.assertEqual(names,set(Segment.objects.using('scenario2').values_list('name',flat=True)))

    def test_invalid_rule_rolls_back_its_new_group(self):
        name='仅用于规则导入回滚测试'
        records=[
            {'model':'safetystock.segment','pk':name,'fields':{'query':"item.cost > 0"}},
            {'model':'safetystock.businessrule','pk':1,'fields':{'segment':name,'rule':'invalid_parameter','value':1}},
        ]
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'rules.json';path.write_text(json.dumps(records))
            with self.assertRaises(ValidationError):load_demo_rules('scenario2',path)
        self.assertFalse(Segment.objects.using('scenario2').filter(pk=name).exists())
