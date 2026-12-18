from django.db import migrations


def add_parameters(apps, schema_editor):
    model = apps.get_model("common", "Parameter")
    for name, value, description in (
        (
            "inventoryplanning.override",
            "1",
            "库存策略是否覆盖主数据的最低/最高库存。1：覆盖（默认）；0：使用主数据。",
        ),
        (
            "inventoryplanning.time_phased",
            "1",
            "是否按月分段计算目标库存。1：开启（默认），有预测时按月根据未来预测日均需求与历史变异系数动态调整s/S；0：关闭，全计划期使用静态s/S。",
        ),
    ):
        model.objects.using(schema_editor.connection.alias).get_or_create(
            name=name, defaults={"value": value, "description": description}
        )


class Migration(migrations.Migration):
    dependencies = [("safetystock", "0007_distribution_source")]
    operations = [migrations.RunPython(add_parameters, migrations.RunPython.noop)]
