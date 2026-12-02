from django.db import migrations


def add_parameter(apps, schema_editor):
    apps.get_model('common', 'Parameter').objects.using(schema_editor.connection.alias).get_or_create(
        name='inventoryplanning.plan_horizon_days',
        defaults={'value':'30','description':'库存计划按日展示的未来天数，范围1至365，默认30；可设为7、15、30、60、90等，不改变补货算法或库存状态保护期。'},
    )


class Migration(migrations.Migration):
    dependencies=[('safetystock','0004_replenishment_strategy_constraints')]
    operations=[migrations.RunPython(add_parameter,migrations.RunPython.noop)]
