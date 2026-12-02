from django.urls import re_path
from .views import inventory_comment, inventory_view
from .management_api import inventory_manage
from .plan_edit import inventory_plan_quantity

autodiscover = True
urlpatterns = [
    re_path(r"^inventory/plan-quantity/$", inventory_plan_quantity, name="inventory_plan_quantity"),
    re_path(r"^inventory/manage/$", inventory_manage, name="inventory_manage"),
    re_path(r"^inventory/comment/$", inventory_comment, name="inventory_comment"),
    re_path(r"^inventory/policies/$", inventory_view, name="inventory_policies"),
]
