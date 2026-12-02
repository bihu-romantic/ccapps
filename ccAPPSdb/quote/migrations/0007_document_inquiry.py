from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("quote", "0006_document_due")]
    operations = [
        migrations.AddField(
            model_name="quotedocument",
            name="result",
            field=models.JSONField(default=dict, blank=True),
        )
    ]
