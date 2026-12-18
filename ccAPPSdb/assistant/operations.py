"""Shared business operations for the web workspace and MCP adapters."""

from datetime import datetime
from urllib.parse import quote

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.execute.models import Task
from ccAPPSdb.execute.management.commands.runworker import launchWorker
from .workspace import snapshot, PAGES, AGENTS, workspace_catalog
from .scenario_features import enabled_features


def workspace_path(prefix, workspace, page=None):
    """Entry path used by browser agents: /assistant/workspace/?workspace=…"""
    path = f"{prefix}/assistant/workspace/?workspace={workspace}"
    if page:
        path += f"&page={page}"
    return path


def browser_login_url(public_base, path):
    """Same pattern as quote: /data/login/?next=/assistant/workspace/%3Fworkspace%3D…"""
    base = (public_base or "").rstrip("/")
    if not base:
        return path
    if path.startswith("http://") or path.startswith("https://"):
        from urllib.parse import urlparse

        parsed = urlparse(path)
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    return f"{base}/data/login/?next={quote(path, safe='/')}"

OPERATIONS = {
    "forecast": {"name": "生成预测", "page": "forecast", "env": "fcst", "upstream": []},
    "inventory": {
        "name": "生成目标库存",
        "page": "inventory",
        "env": "inventorypolicy",
        "upstream": ["forecast"],
    },
    "distribution": {
        "name": "生成供应链计划",
        "page": "distribution",
        "env": "supply",
        "upstream": ["forecast", "inventory"],
    },
    "supply": {
        "name": "生成供应计划",
        "page": "supply",
        "env": "supply",
        "upstream": ["forecast", "inventory"],
    },
    "schedule": {
        "name": "生成排产调度",
        "page": "schedule",
        "env": "supply",
        "upstream": ["supply"],
    },
    "quote": {
        "name": "生成报价",
        "page": "quote",
        "env": "quote",
        "upstream": ["supply", "schedule"],
    },
}


def operation(key):
    if key not in OPERATIONS:
        raise ValueError("未知业务功能")
    return OPERATIONS[key]


def catalog(request):
    selected=set(enabled_features(request.database))
    pages,_=workspace_catalog(request)
    return {
        "scenario": request.database,
        "operations": [
            {
                "key": key,
                "agent_name": AGENTS[key]["name"],
                "responsibility": AGENTS[key]["focus"],
                "dashboards": [
                    {
                        "key": page,
                        "name": PAGES[page]["name"],
                        "dashboard_url": workspace_path(
                            request.prefix, key, page
                        ),
                    }
                    for page in AGENTS[key]["related_pages"]
                    if page in pages
                ],
                **value,
                "dashboard_url": workspace_path(request.prefix, key),
            }
            for key, value in OPERATIONS.items()
            if key in selected and request.user.has_perm(PAGES[value["page"]]["permission"])
        ],
        "upstream_policy": "使用上游最近一次有效结果，不自动重算上游；实际订单可独立拉动供应计划。",
    }


def read_results(request, key):
    info = operation(key)
    if key not in enabled_features(request.database):
        raise PermissionDenied("当前场景未启用此功能")
    page = info["page"]
    if key == "supply":
        solver = Parameter.getValue("plan.solver", request.database, "mrp")
        if solver == "distribution":
            page = "distribution"
    result = snapshot(request, page, require_experiment=False)
    result["operation"] = key
    result["dashboard_url"] = workspace_path(request.prefix, key, page)
    result["result_scope"] = "当前有效业务结果；尚未提供按任务保存的历史结果版本。"
    return result


def read_inputs(request, key):
    info = operation(key)
    # Permissions apply to every returned dataset, including upstream data.
    own = read_results(request, key)
    upstream = []
    for parent in info["upstream"]:
        page = OPERATIONS[parent]["page"]
        if parent in enabled_features(request.database) and request.user.has_perm(PAGES[page]["permission"]):
            upstream.append(read_results(request, parent))
    return {
        "scenario": request.database,
        "operation": key,
        "current": own,
        "upstream": upstream,
    }


def submit(request, key, options=None):
    info = operation(key)
    if key not in enabled_features(request.database):
        raise PermissionDenied("当前场景未启用此功能")
    if not request.user.has_perm(
        "auth.auth.generate_plan"
    ) or not request.user.has_perm(PAGES[info["page"]]["permission"]):
        raise PermissionDenied
    if key == "inventory" and not request.user.has_perm("input.change_buffer"):
        raise PermissionDenied
    if options is not None and not isinstance(options, dict):
        raise ValueError("执行选项必须为对象")
    options = options or {}
    if set(options) - {"plantype", "constraints", "solver"}:
        raise ValueError("包含不支持的执行选项")
    if options and key not in ("supply", "schedule", "distribution"):
        raise ValueError("当前业务不使用计划类型、约束条件或求解器选项")
    plantype = str(options.get("plantype", "1"))
    if plantype not in ("1", "2"):
        raise ValueError("计划类型必须为约束计划或无约束计划")
    constraints = options.get("constraints", ["capa", "mfg_lt", "po_lt", "fence"])
    if not isinstance(constraints, list) or any(not isinstance(flag, str) or flag not in {"capa", "mfg_lt", "po_lt", "fence"} for flag in constraints):
        raise ValueError("约束条件无效")
    constraint_value = ",".join(dict.fromkeys(constraints)) or "0"
    alias = request.database
    arguments = "--constraint=" + constraint_value + " --plantype=" + plantype + " --env=" + info["env"]
    if key == "distribution":
        raw_solver = options.get("solver")
        if raw_solver is not None and str(raw_solver).strip():
            solver = str(raw_solver).lower().strip()
            if solver not in ("distribution", "mrp", "fas"):
                raise ValueError("solver 必须为 distribution、mrp 或 fas")
        else:
            solver = "distribution"
        arguments += " --solver=" + solver
    if key == "supply":
        raw_solver = options.get("solver")
        if raw_solver is not None and str(raw_solver).strip():
            solver = str(raw_solver).lower().strip()
            if solver == "heuristic":
                solver = "mrp"
            if solver not in ("mrp", "fas", "distribution"):
                raise ValueError("solver 必须为 mrp、fas 或 distribution")
        else:
            solver = Parameter.getValue("plan.solver", alias, "mrp").lower().strip()
            if solver in ("cp", "ga"):
                solver = Parameter.getValue(solver + ".baseline", alias, "mrp")
            if solver == "heuristic":
                solver = "mrp"
            if solver not in ("mrp", "fas", "distribution"):
                raise ValueError("plan.solver 必须配置为 mrp、fas 或 distribution")
        arguments += " --solver=" + solver
    if key == "schedule":
        raw_solver = options.get("solver")
        if raw_solver is not None and str(raw_solver).strip():
            solver = str(raw_solver).lower().strip()
            if solver not in ("cp", "ga"):
                raise ValueError("solver 必须为 cp 或 ga")
        else:
            solver = Parameter.getValue("plan.scheduler", alias, "cp").lower().strip()
            if solver not in ("cp", "ga"):
                raise ValueError("plan.scheduler 必须配置为 cp 或 ga")
        arguments += " --solver=" + solver + " --schedule-only"
    with transaction.atomic(using=alias):
        from django.db import connections

        with connections[alias].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        if (
            Task.objects.using(alias)
            .filter(name="runplan", finished__isnull=True)
            .filter(Q(status="Waiting") | Q(processid__isnull=False))
            .exists()
        ):
            raise ValueError("当前场景已有计划任务等待或运行，请完成后再提交")
        task = Task.objects.using(alias).create(
            name="runplan",
            submitted=datetime.now(),
            status="Waiting",
            arguments=arguments,
            user=request.user,
            message="business_operation=" + key,
        )
        transaction.on_commit(lambda: launchWorker(alias), using=alias)
    return {
        "scenario": alias,
        "operation": key,
        "task_id": task.id,
        "status": task.status,
        "dashboard_url": workspace_path(request.prefix, key),
    }


def task_status(request, task_id):
    if not request.user.has_perm("execute.view_task"):
        raise PermissionDenied
    task = Task.objects.using(request.database).get(pk=task_id)
    return {
        name: getattr(task, name)
        for name in (
            "id",
            "name",
            "status",
            "submitted",
            "started",
            "finished",
            "message",
            "arguments",
        )
    }
