from django.urls import re_path
from ccAPPSdb.assistant import views
from ccAPPSdb.assistant import workspace, connectors
from ccAPPSdb.assistant.scenario_features import configuration as scenario_features
from ccAPPSdb.assistant.mcp_configuration import configuration as mcp_configuration
from ccAPPSdb.assistant.operation_api import business_operation
from ccAPPSdb.assistant.workspace_summary import summary as workspace_summary

autodiscover = True

urlpatterns = [
    re_path(r"^assistant/connectors/$", connectors.configuration),
    re_path(r"^assistant/connectors/confirm/$", connectors.confirm),
    re_path(r"^assistant/mcp/configuration/$", mcp_configuration),
    re_path(r"^assistant/operations/$", business_operation),
    re_path(r"^assistant/operations/tasks/(?P<task_id>\d+)/$", business_operation),
    re_path(
        r"^assistant/operations/(?P<operation>forecast|inventory|distribution|supply|schedule|quote)/(?P<action>inputs|results|submit)/$",
        business_operation,
    ),
    re_path(r"^assistant/workspace/$", workspace.workspace),
    re_path(r"^assistant/workspace/features/$", scenario_features, name="workspace_features"),
    re_path(r"^assistant/workspace/summary/$", workspace_summary),
    re_path(r"^assistant/workspace/context/$", workspace.context),
    re_path(r"^assistant/workspace/analyze/$", workspace.analyze),
    re_path(
        r"^assistant/configuration/$",
        views.configuration,
        name="assistant_configuration",
    ),
    re_path(r"^assistant/chat/$", views.chat, name="assistant_chat"),
    re_path(r"^assistant/confirm/$", views.confirm, name="assistant_confirm"),
    re_path(r"^assistant/context/$", views.page_context, name="assistant_context"),
]
