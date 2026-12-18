from django.db import migrations


def remove_unused_parameters(apps, schema_editor):
    apps.get_model("common", "Parameter").objects.using(
        schema_editor.connection.alias
    ).filter(name__in=["quote.calculation_mode", "quote.history_calibration"]).delete()


class Migration(migrations.Migration):
    dependencies = [("quote", "0009_snapshot_confirmation")]
    operations = [
        migrations.RunPython(remove_unused_parameters, migrations.RunPython.noop)
    ]
