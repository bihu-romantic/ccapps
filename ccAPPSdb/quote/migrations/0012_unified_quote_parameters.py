from django.db import migrations


def remove_source_switch(apps, schema_editor):
    apps.get_model('common', 'Parameter').objects.using(
        schema_editor.connection.alias
    ).filter(name='quote.cost_source').delete()


class Migration(migrations.Migration):
    dependencies = [('quote', '0011_quote_parameter_defaults')]
    operations = [migrations.RunPython(remove_source_switch, migrations.RunPython.noop)]
