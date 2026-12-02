from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("input", "0090_fas_lot_split"),
    ]

    operations = [
        migrations.CreateModel(
            name="BufferPushPolicy",
            fields=[
                (
                    "source",
                    models.CharField(
                        blank=True, db_index=True, null=True, verbose_name="source"
                    ),
                ),
                (
                    "lastmodified",
                    models.DateTimeField(
                        db_index=True,
                        default=django.utils.timezone.now,
                        editable=False,
                        verbose_name="last modified",
                    ),
                ),
                (
                    "buffer",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="distribution_push_policy",
                        serialize=False,
                        to="input.buffer",
                    ),
                ),
                (
                    "push_mode",
                    models.BooleanField(
                        default=False,
                        help_text="Push excess inventory downstream even without local demand",
                        verbose_name="push mode",
                    ),
                ),
            ],
            options={
                "verbose_name": "buffer push policy",
                "verbose_name_plural": "buffer push policies",
                "db_table": "distribution_buffer_push_policy",
            },
        ),
        migrations.CreateModel(
            name="ItemNetworkPolicy",
            fields=[
                (
                    "source",
                    models.CharField(
                        blank=True, db_index=True, null=True, verbose_name="source"
                    ),
                ),
                (
                    "lastmodified",
                    models.DateTimeField(
                        db_index=True,
                        default=django.utils.timezone.now,
                        editable=False,
                        verbose_name="last modified",
                    ),
                ),
                (
                    "item",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="distribution_network_policy",
                        serialize=False,
                        to="input.item",
                    ),
                ),
                (
                    "global_purchase",
                    models.BooleanField(
                        default=False,
                        help_text="Prefer consuming excess inventory elsewhere in the network before purchasing",
                        verbose_name="global purchase",
                    ),
                ),
            ],
            options={
                "verbose_name": "item network policy",
                "verbose_name_plural": "item network policies",
                "db_table": "distribution_item_network_policy",
            },
        ),
        migrations.CreateModel(
            name="RoutePushPolicy",
            fields=[
                (
                    "source",
                    models.CharField(
                        blank=True, db_index=True, null=True, verbose_name="source"
                    ),
                ),
                (
                    "lastmodified",
                    models.DateTimeField(
                        db_index=True,
                        default=django.utils.timezone.now,
                        editable=False,
                        verbose_name="last modified",
                    ),
                ),
                (
                    "route",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="distribution_push_policy",
                        serialize=False,
                        to="input.itemdistribution",
                    ),
                ),
                (
                    "push_priority",
                    models.FloatField(
                        default=1.0,
                        help_text="Relative weight when pushing excess to this destination",
                        verbose_name="push priority",
                    ),
                ),
            ],
            options={
                "verbose_name": "route push policy",
                "verbose_name_plural": "route push policies",
                "db_table": "distribution_route_push_policy",
            },
        ),
    ]
