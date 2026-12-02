from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("quote", "0005_quote_document")]
    operations = [
        migrations.AddField(
            model_name="quotedocument",
            name="due",
            field=models.DateTimeField(null=True, blank=True),
        )
    ]
