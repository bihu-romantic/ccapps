import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("quote", "0007_document_inquiry")]
    operations = [
        migrations.CreateModel(
            name="QuoteCostSnapshot",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True,
                        default=uuid.uuid4,
                        editable=False,
                        serialize=False,
                    ),
                ),
                ("quote_id", models.UUIDField(db_index=True)),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("actor", models.CharField(max_length=150, blank=True, default="")),
                ("source", models.CharField(max_length=20, default="unspecified")),
                ("input_data", models.JSONField(default=dict)),
                ("result", models.JSONField(default=dict)),
            ],
            options={"db_table": "quote_costsnapshot", "ordering": ["-created", "-id"]},
        )
    ]
