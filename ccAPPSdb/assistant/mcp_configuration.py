from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from deploy.workbuddy.tool_policy import TOOLS, enabled_tools, save_tools


@staff_member_required
def configuration(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    notice, error = "", ""
    if request.method == "POST":
        try:
            save_tools(request.POST.getlist("enabled_tools"))
            notice = (
                "工具配置已保存。停用立即阻止调用；WorkBuddy 重新连接后刷新工具列表。"
            )
        except (ValueError, OSError):
            error = "保存失败，请检查工具配置及服务器文件权限。"
    try:
        selected = enabled_tools()
    except ValueError as exc:
        selected = set()
        error = str(exc)
    return render(
        request,
        "assistant/mcp_configuration.html",
        {
            "tools": [
                {
                    "key": key,
                    "name": name,
                    "group": group,
                    "description": description,
                    "enabled": key in selected,
                }
                for key, name, group, description in TOOLS
            ],
            "notice": notice,
            "error": error,
        },
    )
