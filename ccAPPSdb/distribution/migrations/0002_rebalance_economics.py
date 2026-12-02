from django.db import migrations


def configure(apps, schema_editor):
    Parameter = apps.get_model("common", "Parameter")
    alias = schema_editor.connection.alias
    for name, description in (
        (
            "distribution.rebalancing_part_cost_threshold",
            "再平衡最低物料单价，0表示不限制",
        ),
        (
            "distribution.rebalancing_total_cost_threshold",
            "再平衡单次调拨最低货值（实际数量×物料单价），0表示不限制",
        ),
    ):
        Parameter.objects.using(alias).get_or_create(
            name=name, defaults={"value": "0", "description": description}
        )
        Parameter.objects.using(alias).filter(name=name).update(description=description)
    Parameter.objects.using(alias).filter(
        name="distribution.rebalancing_burnout_threshold"
    ).update(
        description="已停用：不再使用固定覆盖天数筛选再平衡；主算法按订单、净预测、在途和安全库存的日期时间线保护库存。"
    )


class Migration(migrations.Migration):
    dependencies = [("distribution", "0001_initial")]
    operations = [migrations.RunPython(configure, migrations.RunPython.noop)]
