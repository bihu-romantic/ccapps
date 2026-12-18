import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("quote", "0004_remove_feedback_state")]
    operations = [
        migrations.CreateModel(
            name="QuoteDocument",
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
                ("name", models.CharField(max_length=150)),
                ("quote_data", models.JSONField(default=dict, blank=True)),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                (
                    "customer",
                    models.ForeignKey(
                        to="input.customer", on_delete=django.db.models.deletion.PROTECT
                    ),
                ),
            ],
            options={"db_table": "quote_document"},
        ),
        migrations.AddField(
            model_name="deliveryquote",
            name="document",
            field=models.ForeignKey(
                to="quote.quotedocument",
                null=True,
                blank=True,
                related_name="lines",
                on_delete=django.db.models.deletion.PROTECT,
            ),
        ),
    ]
