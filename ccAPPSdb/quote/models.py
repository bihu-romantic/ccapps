import uuid
from django.db import models


class DeliveryQuote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        "quote.QuoteDocument",
        null=True,
        blank=True,
        related_name="lines",
        on_delete=models.PROTECT,
    )
    name = models.CharField(max_length=200)
    item = models.ForeignKey("input.Item", on_delete=models.PROTECT)
    location = models.ForeignKey("input.Location", on_delete=models.PROTECT)
    customer = models.ForeignKey("input.Customer", on_delete=models.PROTECT)
    description = models.TextField(blank=True, default="")
    category = models.CharField(max_length=300, blank=True, default="")
    subcategory = models.CharField(max_length=300, blank=True, default="")
    owner = models.CharField(max_length=300, blank=True, default="")
    priority = models.IntegerField(default=1000)
    operation = models.ForeignKey(
        "input.Operation", null=True, blank=True, on_delete=models.SET_NULL
    )
    minshipment = models.DecimalField(
        max_digits=20, decimal_places=8, null=True, blank=True
    )
    maxlateness = models.DurationField(null=True, blank=True)
    quote_enabled = models.BooleanField(default=True)
    quote_data = models.JSONField(default=dict, blank=True)
    quantity = models.DecimalField(max_digits=20, decimal_places=8)
    due = models.DateTimeField()
    status = models.CharField(max_length=20, default="inquiry")
    demand_name = models.CharField(max_length=300, blank=True)
    result = models.JSONField(default=dict)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "quote_deliveryquote"


class QuoteDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150)
    customer = models.ForeignKey("input.Customer", on_delete=models.PROTECT)
    due = models.DateTimeField(null=True, blank=True)
    result = models.JSONField(default=dict, blank=True)
    quote_data = models.JSONField(default=dict, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "quote_document"


class QuoteCostSnapshot(models.Model):
    """Append-only cost inputs and result for a quotation version."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quote_id = models.UUIDField(db_index=True)
    created = models.DateTimeField(auto_now_add=True)
    actor = models.CharField(max_length=150, blank=True, default="")
    source = models.CharField(max_length=20, default="unspecified")
    status = models.CharField(
        max_length=20,
        default="unconfirmed",
        choices=[("unconfirmed", "未确认"), ("confirmed", "已确认")],
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.CharField(max_length=150, blank=True, default="")
    status_history = models.JSONField(default=list, blank=True)
    input_data = models.JSONField(default=dict)
    result = models.JSONField(default=dict)

    class Meta:
        db_table = "quote_costsnapshot"
        ordering = ["-created", "-id"]
