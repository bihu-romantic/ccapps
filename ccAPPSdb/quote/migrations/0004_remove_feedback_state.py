from django.db import migrations


def remove_feedback(apps, schema_editor):
    # Only change the retired state; retain amounts and audit history unchanged.
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""update quote_deliveryquote
            set quote_data=jsonb_set(quote_data, '{quote_status}', '"draft"'::jsonb)
            where quote_data->>'quote_status'='sent'""")
        cursor.execute("""update demand
            set quote=jsonb_set(quote, '{quote_status}', '"draft"'::jsonb)
            where quote->>'quote_status'='sent'""")


class Migration(migrations.Migration):
    dependencies = [("quote", "0003_import_legacy_quotes")]
    operations = [migrations.RunPython(remove_feedback, migrations.RunPython.noop)]
