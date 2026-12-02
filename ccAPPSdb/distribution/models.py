from django.db import models
from django.utils.translation import gettext_lazy as _

from ccAPPSdb.common.models import AuditModel
from ccAPPSdb.input.models import Buffer, Item, ItemDistribution


class BufferPushPolicy(AuditModel):
    """Push-mode flag for one item-location (buffer)."""

    buffer = models.OneToOneField(
        Buffer,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="distribution_push_policy",
    )
    push_mode = models.BooleanField(
        _("push mode"),
        default=False,
        help_text=_("Push excess inventory downstream even without local demand"),
    )

    class Meta:
        db_table = "distribution_buffer_push_policy"
        verbose_name = _("buffer push policy")
        verbose_name_plural = _("buffer push policies")


class RoutePushPolicy(AuditModel):
    """Relative push weight on one item-distribution route."""

    route = models.OneToOneField(
        ItemDistribution,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="distribution_push_policy",
    )
    push_priority = models.FloatField(
        _("push priority"),
        default=1.0,
        help_text=_("Relative weight when pushing excess to this destination"),
    )

    class Meta:
        db_table = "distribution_route_push_policy"
        verbose_name = _("route push policy")
        verbose_name_plural = _("route push policies")


class ItemNetworkPolicy(AuditModel):
    """Network-level item flags used by distribution planning."""

    item = models.OneToOneField(
        Item,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="distribution_network_policy",
    )
    global_purchase = models.BooleanField(
        _("global purchase"),
        default=False,
        help_text=_(
            "Prefer consuming excess inventory elsewhere in the network before purchasing"
        ),
    )

    class Meta:
        db_table = "distribution_item_network_policy"
        verbose_name = _("item network policy")
        verbose_name_plural = _("item network policies")
