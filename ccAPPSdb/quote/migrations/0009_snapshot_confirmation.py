from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("quote", "0008_cost_snapshot")]
    operations = [
        migrations.AddField(
            model_name="quotecostsnapshot",
            name="status",
            field=models.CharField(
                max_length=20,
                default="unconfirmed",
                choices=[("unconfirmed", "未确认"), ("confirmed", "已确认")],
            ),
        ),
        migrations.AddField(
            model_name="quotecostsnapshot",
            name="confirmed_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name="quotecostsnapshot",
            name="confirmed_by",
            field=models.CharField(max_length=150, blank=True, default=""),
        ),
        migrations.AddField(
            model_name="quotecostsnapshot",
            name="status_history",
            field=models.JSONField(default=list, blank=True),
        ),
    ]
