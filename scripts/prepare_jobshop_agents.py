#!/usr/bin/env python3
"""补齐机加工案例的五智能体输入配置，不伪造预测或计划结果。"""
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST','127.0.0.1')
import django
django.setup()
from django.db import transaction
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.forecast.models import Forecast
from ccAPPSdb.input.models import Demand
from ccAPPSdb.safetystock.models import Segment


def prepare(database='scenario3'):
    values={
        'assistant.workspace.enabled_features':(json.dumps(['quote','forecast','inventory','supply','schedule']),'机加工案例启用五个业务智能体。'),
        'forecast.calendar':('day','按日汇总历史销量并生成需求预测。'),
        'forecast.Horizon_history':('730','预测历史窗口为两年（按日桶）。'),
        'forecast.Horizon_future':('365','预测未来一年的需求（按日桶）。'),
        'forecast.runnetting':('true','实际订单消耗同期预测，避免重复补货。'),
        'inventoryplanning.history_days':('365','库存计算使用的历史需求天数。'),
        'inventoryplanning.demand_mode':('1','0沿用现有计划；1自动判断；2仅实际订单；3实际订单加冲抵后的净预测。'),
        'inventoryplanning.order_coverage_days':('90','自动判断时实际订单需要连续达标的未来天数。'),
        'inventoryplanning.order_volume_ratio':('80','各检查区间的实际订单量至少达到历史日均需求折算量的百分之八十。'),
        'inventoryplanning.order_check_days':('30','按连续的三十天区间分别检查订单量，避免只看全年总量。'),
        'inventoryplanning.bom_horizon_days':('90','原料物料清单需求序列统计天数。'),
        'inventoryplanning.service_level':('95','库存周期服务水平目标百分比。'),
        'inventoryplanning.leadtime_days':('7','供货路径未维护提前期时使用的默认天数。'),
        'inventoryplanning.plan_horizon_days':('30','库存计划按日展示的展望天数。'),
    }
    with transaction.atomic(using=database):
        Parameter.objects.using(database).update_or_create(name='plan.solver',defaults={'value':'fas','description':'机加工案例按物料清单生成采购及生产供应计划。'})
        Parameter.objects.using(database).update_or_create(name='plan.scheduler',defaults={'value':'ga','description':'机加工案例使用遗传算法优化已有供应计划的资源排程。'})
        for key,(value,description) in {
            'ga.population':('6','每代保留的候选排程数量；数值越大，搜索范围和计算量越大。'),
            'ga.generations':('8','遗传算法最多迭代的代数；也会按求解时限或停滞条件提前停止。'),
            'ga.time_limit_seconds':('8','遗传算法搜索时限，单位为秒；完成当前一代及最终校验后停止，实际耗时可能略长。'),
            'ga.enable_vns':('false','是否追加邻域搜索；完整案例默认关闭，优先保证大规模排程的响应速度。'),
            'ga.stage2_solutions':('0','追加精修的候选排程数量；零表示关闭额外精修，仍保留物料、工序和资源可行性校验。'),
        }.items():
            Parameter.objects.using(database).update_or_create(name=key,defaults={'value':value,'description':description})
        for name,(value,description) in values.items():
            Parameter.objects.using(database).update_or_create(name=name,defaults={'value':value,'description':description})
        # Explicit segment selects raw-material inventory, leaving shop WIP boundaries alone.
        Segment.objects.using(database).update_or_create(name='机加工原料库',defaults={
            'description':'原材料、定尺毛坯和标准件的库存目标；车间中间件不自动设置库存边界。',
            'query':"item.category = '原材料'",
        })
        pairs=Demand.objects.using(database).filter(status='closed').values_list('item_id','location_id','customer_id').distinct()
        count=0
        for item,location,customer in pairs:
            _,added=Forecast.objects.using(database).update_or_create(
                item_id=item,location_id=location,customer_id=customer,
                defaults={
                    'name':f'{item} @ {location} @ {customer}',
                    'description':'基于机加工案例两年历史订单的日度预测。',
                    # Eligibility is retained; the native coverage selector
                    # decides whether this run actually needs the forecast.
                    'method':'automatic','planned':True,'discrete':True,
                },
            )
            count+=int(added)
    print('机加工智能体配置完成，新增预测模型',count)

if __name__=='__main__':
    prepare(sys.argv[1] if len(sys.argv)>1 else 'scenario3')
