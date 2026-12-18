from datetime import timedelta
import json
import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("quote", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="deliveryquote",
            name="description",
            field=models.TextField(blank=True, default=""),
        ),
        *[
            migrations.AddField(
                model_name="deliveryquote",
                name=name,
                field=models.CharField(max_length=300, blank=True, default=""),
            )
            for name in ("category", "subcategory", "owner")
        ],
        migrations.AddField(
            model_name="deliveryquote",
            name="priority",
            field=models.IntegerField(default=1000),
        ),
        migrations.AddField(
            model_name="deliveryquote",
            name="operation",
            field=models.ForeignKey(
                to="input.operation",
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.SET_NULL,
            ),
        ),
        migrations.AddField(
            model_name="deliveryquote",
            name="minshipment",
            field=models.DecimalField(
                max_digits=20, decimal_places=8, null=True, blank=True
            ),
        ),
        migrations.AddField(
            model_name="deliveryquote",
            name="maxlateness",
            field=models.DurationField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name="deliveryquote",
            name="quote_enabled",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="deliveryquote",
            name="quote_data",
            field=models.JSONField(default=dict, blank=True),
        ),
    ]
