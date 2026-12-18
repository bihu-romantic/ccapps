import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from ccAPPSdb.safetystock.inventory import compute_inventory
from ccAPPSdb.safetystock.models import Segment, BusinessRule

DEFAULT_RULES_FILE = Path(__file__).resolve().parents[4] / 'demo_data/distribution_demo/input.json'


def load_demo_rules(database, filename):
    """Load only typed business configuration, never archived parameter blobs."""
    try:
        records = json.loads(Path(filename).read_text())
    except (OSError, ValueError) as exc:
        raise CommandError('无法读取案例规则文件') from exc
    if not isinstance(records, list):
        raise CommandError('案例规则文件必须为标准业务数据列表')
    segments = [r for r in records if r.get('model') == 'safetystock.segment']
    rules = [r for r in records if r.get('model') == 'safetystock.businessrule']
    if not segments or not rules:
        raise CommandError('案例文件缺少物料分组或业务规则')
    with transaction.atomic(using=database):
        for record in segments:
            fields = record['fields']
            segment = Segment(name=record['pk'],query=fields['query'],description=fields.get('description') or '')
            segment.clean()
            Segment.objects.using(database).update_or_create(
                name=segment.name,defaults={'query':segment.query,'description':segment.description})
        for record in rules:
            fields = record['fields']
            rule = BusinessRule(segment_id=fields['segment'],rule=fields['rule'],value=fields['value'],
                                priority=fields.get('priority',10),description=fields.get('description') or '')
            rule.clean()
            BusinessRule.objects.using(database).update_or_create(
                segment_id=rule.segment_id,rule=rule.rule,priority=rule.priority,
                defaults={'value':rule.value,'description':rule.description})


class Command(BaseCommand):
    help = '计算目标库存；使用 --apply 将结果写入库存点'

    def add_arguments(self, parser):
        parser.add_argument('--database',default='default')
        parser.add_argument('--apply',action='store_true')
        parser.add_argument('--load-demo-rules',action='store_true',help='从案例文件导入物料分组和业务规则')
        parser.add_argument('--demo-rules-file',default=str(DEFAULT_RULES_FILE),help='案例业务数据文件路径')

    def handle(self, **options):
        if options['load_demo_rules']:
            load_demo_rules(options['database'],options['demo_rules_file'])
        self.stdout.write(json.dumps(compute_inventory(options['database'],options['apply'])))
