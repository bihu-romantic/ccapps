from django.db import migrations


def add_parameters(apps, schema_editor):
    model = apps.get_model('common', 'Parameter')
    for name, value, description in (
        ('inventoryplanning.demand_mode', '0', '0：沿用现有计划；1：自动判断订单是否充足；2：仅实际订单；3：实际订单加冲抵后的净预测。按物料和地点分别判断。显式模式会重新展开物料清单，不复用旧的建议生产计划；预测记录仍须启用参与计划。'),
        ('inventoryplanning.order_coverage_days', '90', '自动判断实际订单是否充足时，需要连续覆盖的未来天数，范围1至3650。每个检查区间都必须达标，不能只看最远订单日期。'),
        ('inventoryplanning.order_volume_ratio', '80', '自动判断的订单量达标比例，单位为百分比。每个检查区间的订单量需达到历史日均需求乘以区间天数再乘以本比例；80表示至少达到历史水平的百分之八十。历史基准使用历史需求统计天数内已完成订单，缺少历史时使用订单加净预测。'),
        ('inventoryplanning.order_check_days', '30', '自动判断中每个检查区间的天数，范围1至3650。例如覆盖90天、每30天检查一次，则三个区间都需满足订单量比例。末尾不足一个区间时按实际天数计算。'),
    ):
        model.objects.using(schema_editor.connection.alias).get_or_create(
            name=name, defaults={'value': value, 'description': description})


class Migration(migrations.Migration):
    dependencies = [('safetystock', '0005_inventory_plan_horizon')]
    operations = [migrations.RunPython(add_parameters, migrations.RunPython.noop)]
