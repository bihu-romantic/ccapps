"""Compatibility redirect for the retired distribution planning page."""

from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_GET


@require_GET
def distribution_inventory_redirect(request):
    """Keep bookmarks in their original scenario while using inventory management."""
    prefix = getattr(request, "prefix", "")
    return redirect(f"{prefix}{reverse('inventory_policies')}")
