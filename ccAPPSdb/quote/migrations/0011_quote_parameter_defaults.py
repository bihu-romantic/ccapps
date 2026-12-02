from django.db import migrations


def populate(apps, schema_editor):
    from ccAPPSdb.quote.parameter_defaults import ensure_parameters

    ensure_parameters(apps.get_model('common', 'Parameter'), schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [('quote', '0010_remove_legacy_quote_parameters')]
    operations = [migrations.RunPython(populate, migrations.RunPython.noop)]
