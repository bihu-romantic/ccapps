from django.db import migrations


def add_parameters(apps, schema_editor):
    Parameter = apps.get_model("common", "Parameter")
    defaults = (
        (
            "inventoryplanning.raw_demand_source",
            "auto",
            "原料需求来源：auto 优先生产计划；production_plan 仅用生产计划BOM领料；forecast_bom 用订单及净预测展开估算；history 保留历史需求统计。",
        ),
        (
            "inventoryplanning.bom_horizon_days",
            "90",
            "原料BOM需求统计窗口，单位为天，范围2至730；包含窗口内无需求的日期。",
        ),
    )
    for name, value, description in defaults:
        Parameter.objects.using(schema_editor.connection.alias).get_or_create(
            name=name, defaults={"value": value, "description": description}
        )


class Migration(migrations.Migration):
    dependencies = [("safetystock", "0002_replenishment_calendar")]
    operations = [migrations.RunPython(add_parameters, migrations.RunPython.noop)]
