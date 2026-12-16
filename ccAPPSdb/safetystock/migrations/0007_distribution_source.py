from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("safetystock", "0006_demand_selection"),
    ]

    operations = [
        migrations.AlterField(
            model_name="businessrule",
            name="rule",
            field=models.CharField(
                choices=[
                    ("replenishment_mode", "replenishment_mode"),
                    ("distribution_source", "distribution_source"),
                    ("order_minimum", "order_minimum"),
                    ("order_multiple", "order_multiple"),
                    ("storage_capacity", "storage_capacity"),
                    ("service_level", "service_level"),
                    ("leadtime_days", "leadtime_days"),
                    ("leadtime_deviation", "leadtime_deviation"),
                    ("demand_deviation", "demand_deviation"),
                    ("ss_min_qty", "ss_min_qty"),
                    ("ss_max_qty", "ss_max_qty"),
                    ("ss_min_poc", "ss_min_poc"),
                    ("ss_max_poc", "ss_max_poc"),
                    ("roq_min_qty", "roq_min_qty"),
                    ("roq_max_qty", "roq_max_qty"),
                    ("roq_min_poc", "roq_min_poc"),
                    ("roq_max_poc", "roq_max_poc"),
                    ("fixed_order_cost", "fixed_order_cost"),
                    ("holding_cost", "holding_cost"),
                    ("do_not_stock", "do_not_stock"),
                ],
                max_length=40,
            ),
        ),
    ]
