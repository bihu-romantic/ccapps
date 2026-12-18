from django.urls import re_path

from .views import distribution_inventory_redirect

autodiscover = True
urlpatterns = [
    re_path(
        r"^distribution/plan/$",
        distribution_inventory_redirect,
        name="distribution_plan",
    ),
]
