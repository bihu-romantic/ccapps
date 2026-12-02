from django.db import migrations


def configure_scheduler(apps, schema_editor):
    Parameter = apps.get_model("common", "Parameter")
    parameters = Parameter.objects.using(schema_editor.connection.alias)
    legacy = parameters.filter(pk="plan.solver").values_list("value", flat=True).first()
    parameters.get_or_create(
        name="plan.scheduler",
        defaults={
            "value": legacy if legacy in ("cp", "ga") else "cp",
            "description": "排产调度算法：cp（约束规划）或 ga（遗传算法）。执行页面勾选排产调度时使用。",
        },
    )


class Migration(migrations.Migration):
    dependencies = [("execute", "0014_varchar_max_length")]
    operations = [migrations.RunPython(configure_scheduler, migrations.RunPython.noop)]
