"""WorkBuddy stdio MCP adapter. Business code stays in the ccAPPS server."""

import os
import re
import sys
import hmac
from starlette.responses import JSONResponse
from pathlib import Path
from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware
from tool_policy import enabled_tools
from agent_profiles import (
    normalize_profile,
    profile_allows_submit,
    profile_operations,
    PROFILES,
)
import domain_ops
import forecast_tools
import quote_tools
from workspace_urls import default_scenario, open_workspace_payload, workspace_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp"))
from ccapps_client import CcappsClient

_PROFILE = normalize_profile(os.environ.get("MCP_AGENT_PROFILE"))
_PROFILE_LABEL = PROFILES[_PROFILE]["label"] if _PROFILE else "全部业务"
_DEFAULT_SCENARIO = default_scenario()
_DASHBOARD_SCENARIO = os.environ.get("MCP_DASHBOARD_SCENARIO") or "scenario2"
_OPEN_BY_PROFILE = {
    "quote": "open_quote_workspace",
    "forecast": "open_forecast_workspace",
    "inventory": "open_inventory_workspace",
    "distribution": "open_distribution_workspace",
    "supply": "open_supply_workspace",
    "schedule": "open_schedule_workspace",
}
_AGENT_BY_PROFILE = {
    "quote": "quotation_agent",
    "forecast": "forecast_agent",
    "inventory": "inventory_agent",
    "distribution": "distribution_agent",
    "supply": "supply_agent",
    "schedule": "schedule_agent",
}

_DOMAIN_LAYERED = ("forecast", "inventory", "distribution", "supply", "schedule")


def _layered_instructions(profile: str) -> str:
    open_tool = _OPEN_BY_PROFILE[profile]
    agent_tool = _AGENT_BY_PROFILE[profile]
    return (
        f"当前智能体范围：{_PROFILE_LABEL}。"
        "工具分层："
        f"①导航 {open_tool}；"
        f"②概览 {agent_tool}；"
        f"③查询 get_{profile}_inputs / get_{profile}；"
        f"④执行 submit_{profile}（须用户明确同意后再传 confirmed=true）；"
        f"⑤进度 get_{profile}_task。"
        "只分析或打开页面时不要提交。"
        "打开页面后用返回的 url；没有浏览器能力则展示 markdown_link，不声称已打开。"
    )


def _domain_usage(op: str) -> str:
    return (
        f"打开页面→open_{op}_workspace；"
        f"读输入→get_{op}_inputs；"
        f"看结果→get_{op}；"
        f"用户同意后提交→submit_{op}(confirmed=true)；"
        f"查任务→get_{op}_task。"
    )


def _instructions_for(profile: str | None) -> str:
    if profile == "quote":
        return (
            "当前智能体范围：智能报价。"
            "工具分层："
            "①导航 open_quote_workspace；"
            "②概览 quotation_agent；"
            "③查询 list_quote_orders / get_quote；"
            "④执行 batch_quote / confirm_quote（须用户明确同意后再传 confirmed=true）；"
            "⑤进度 get_quote_task。"
            "只分析或打开页面时不要计价/确认。"
            "打开页面后用返回的 url；没有浏览器能力则展示 markdown_link，不声称已打开。"
        )
    if profile in _DOMAIN_LAYERED:
        return _layered_instructions(profile)
    if profile == "overview":
        return (
            "仅提供跨业务查询、任务进度和业务总览导航。不能提交任务、计价或确认报价。"
            "用 open_business_dashboard 只打开业务总览；各业务工作区由对应智能体打开。"
            "没有浏览器能力时展示 markdown_link，不声称已打开。"
        )
    if profile == "full":
        return (
            "当前智能体范围：综合业务。"
            "可使用五类业务工具。只查询、分析或打开页面时不要提交。"
            "submit_* 和 batch_quote 须用户明确同意，confirm_quote 须客户明确确认，"
            "之后才能传 confirmed=true。"
            "打开任意业务页面调用 open_business_dashboard；"
            "获得 url 后用客户端浏览器打开，否则展示 markdown_link，不声称已打开。"
        )
    return (
        f"当前智能体范围：{_PROFILE_LABEL}。"
        "用户要求打开页面时调用对应 open_*_workspace 或 open_business_dashboard，"
        "获得客户端可访问的 URL；没有浏览器能力则展示 Markdown 链接，不声称已打开。"
        "用户只要求打开或分析时，绝不提交计算任务。"
    )


mcp = FastMCP(
    "ccapps-business-agents",
    instructions=_instructions_for(_PROFILE),
)
# Local backend requests must bypass desktop proxy software.
backend_host = (
    __import__("urllib.parse", fromlist=["urlparse"])
    .urlparse(os.environ.get("CCAPPS_BASE_URL", ""))
    .hostname
)
if backend_host in ("127.0.0.1", "localhost", "::1"):
    bypass = os.environ.get("NO_PROXY", os.environ.get("no_proxy", ""))
    bypass = ",".join(filter(None, [bypass, "127.0.0.1", "localhost", "::1"]))
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = bypass
client = CcappsClient.from_env()


class ToolPolicyMiddleware(Middleware):
    async def on_list_tools(self, context, call_next):
        allowed = enabled_tools()
        return [tool for tool in await call_next(context) if tool.name in allowed]

    async def on_call_tool(self, context, call_next):
        if context.message.name not in enabled_tools():
            raise ValueError("该MCP工具已被管理员停用")
        return await call_next(context)


mcp.add_middleware(ToolPolicyMiddleware())


class TokenAuth:
    def __init__(self, app, token):
        self.app, self.token = app, token

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            supplied = headers.get(b"authorization", b"")
            expected = ("Bearer " + self.token).encode()
            # Desktop MCP clients commonly probe a loopback server without
            # forwarding configured headers first. Returning
            # WWW-Authenticate then leaves their UI stuck at "needs auth"
            # even though the authenticated tools were listed successfully.
            # Permit only an explicitly enabled, loopback-bound local server;
            # remote deployments continue to require the Bearer token.
            local_noauth = (
                os.environ.get("MCP_ALLOW_LOCAL_NOAUTH", "0") == "1"
                and os.environ.get("MCP_HOST") in ("127.0.0.1", "localhost", "::1")
            )
            if not local_noauth and not hmac.compare_digest(supplied, expected):
                response = JSONResponse(
                    {"error": "Unauthorized"},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                return await response(scope, receive, send)
        return await self.app(scope, receive, send)


@mcp.custom_route("/health", methods=["GET"])
async def health(request):
    return JSONResponse({"status": "ok", "service": "ccapps-business-agents"})


def public_links(result):
    base = os.environ.get("CCAPPS_PUBLIC_URL", client.base_url).rstrip("/")
    if isinstance(result, dict):
        return {
            key: (
                base + value
                if key == "dashboard_url"
                and isinstance(value, str)
                and value.startswith("/")
                else public_links(value)
            )
            for key, value in result.items()
        }
    if isinstance(result, list):
        return [public_links(value) for value in result]
    return result


def route(scenario, suffix=""):
    if scenario != "default" and not re.fullmatch(r"scenario(?:[1-9]|10)", scenario):
        raise ValueError("场景必须为 default 或 scenario1..10")
    prefix = "" if scenario == "default" else scenario + "/"
    return f"{prefix}assistant/operations/{suffix}"


def feature(operation):
    if operation not in ("forecast", "inventory", "distribution", "supply", "schedule", "quote"):
        raise ValueError("未知业务功能")
    allowed_ops = profile_operations(os.environ.get("MCP_AGENT_PROFILE"))
    if allowed_ops is not None and operation not in allowed_ops:
        raise ValueError(f"当前智能体（{_PROFILE_LABEL}）不能访问业务功能 {operation}")
    return operation


def ensure_submit_allowed():
    if not profile_allows_submit(os.environ.get("MCP_AGENT_PROFILE")):
        raise ValueError(
            f"当前智能体（{_PROFILE_LABEL}）仅允许查询与导航，不能提交计算任务"
        )


def overview_only() -> bool:
    return _PROFILE == "overview"


def strip_agent_links(result):
    """Overview links only; each agent opens its own workspace."""
    if isinstance(result, dict):
        return {
            key: strip_agent_links(value)
            for key, value in result.items()
            if key not in ("dashboard_url", "dashboards")
        }
    if isinstance(result, list):
        return [strip_agent_links(value) for value in result]
    return result


def scoped_links(result):
    result = public_links(result)
    return strip_agent_links(result) if overview_only() else result


@mcp.tool
def list_business_operations(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """列出可访问的五类业务功能和上下游依赖；总览只返回业务总览看板地址。"""
    catalog = scoped_links(client.request("GET", route(scenario)))
    if overview_only():
        for row in catalog.get("operations", []):
            row["open_tool"] = _OPEN_BY_PROFILE.get(row.get("key"))
        catalog["dashboard_url"] = workspace_url(scenario, "overview")
    return catalog


@mcp.tool
def get_operation_inputs(operation: str, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """读取功能的当前输入及有权限访问的上游结果，不重算上游。"""
    return scoped_links(
        client.request("GET", route(scenario, feature(operation) + "/inputs/"))
    )


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def submit_business_operation(operation: str, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """写操作：明确获得用户执行意图后提交一个业务任务。可能更新现有结果，返回task_id；不等待完成，不连续轮询。"""
    ensure_submit_allowed()
    return public_links(
        client.request_csrf(
            "POST", route(scenario, feature(operation) + "/submit/"), body={}
        )
    )


@mcp.tool
def get_business_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """用户要求查看进度时查询任务状态。"""
    return client.request("GET", route(scenario, f"tasks/{int(task_id)}/"))


@mcp.tool
def get_operation_results(operation: str, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """读取当前有效结果样本；不是按任务保存的历史版本。"""
    result = client.request("GET", route(scenario, feature(operation) + "/results/"))
    return scoped_links(result)


def agent_overview(operation, scenario):
    catalog = public_links(client.request("GET", route(scenario)))
    entry = next(
        (row for row in catalog["operations"] if row["key"] == operation), None
    )
    if not entry:
        raise ValueError("没有访问该业务专家的权限")
    open_tool = _OPEN_BY_PROFILE.get(operation, "open_business_dashboard")
    page = entry.get("page") or operation
    if operation == "quote":
        page = "quotation"
    payload = {
        "scenario": scenario,
        "expert": entry,
        "url": workspace_url(scenario, operation, page),
        "usage": (
            f"打开页面→{open_tool}；"
            "分析→get_operation_inputs / get_operation_results；"
            "用户明确要求生成时→submit_business_operation；"
            "查进度→get_business_task。"
        ),
    }
    return payload


@mcp.tool
def forecast_agent(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【预测·概览】返回需求预测职责、关联看板与推荐工具用法。"""
    overview = agent_overview("forecast", scenario)
    overview["usage"] = _domain_usage("forecast")
    overview["url"] = workspace_url(scenario, "forecast", "forecast")
    return overview


@mcp.tool
def inventory_agent(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【库存·概览】返回库存管理职责、关联看板与推荐工具用法。"""
    overview = agent_overview("inventory", scenario)
    overview["usage"] = _domain_usage("inventory")
    overview["url"] = workspace_url(scenario, "inventory", "inventory")
    return overview


@mcp.tool
def distribution_agent(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【供应链优化·概览】返回职责边界、推荐工具流和工作区入口。"""
    overview = agent_overview("distribution", scenario)
    overview["usage"] = _domain_usage("distribution")
    overview["url"] = workspace_url(scenario, "distribution", "distribution")
    return overview


@mcp.tool
def supply_agent(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【生产计划·概览】返回供应/生产计划职责、关联看板与推荐工具用法。"""
    overview = agent_overview("supply", scenario)
    overview["usage"] = _domain_usage("supply")
    overview["url"] = workspace_url(scenario, "supply", "supply")
    return overview


@mcp.tool
def schedule_agent(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【排产·概览】返回排产调度职责、关联看板与推荐工具用法。"""
    overview = agent_overview("schedule", scenario)
    overview["usage"] = _domain_usage("schedule")
    overview["url"] = workspace_url(scenario, "schedule", "schedule")
    return overview


@mcp.tool
def quotation_agent(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【报价·概览】返回智能报价职责、关联看板与推荐工具用法。"""
    overview = agent_overview("quote", scenario)
    overview["usage"] = (
        "打开页面→open_quote_workspace；"
        "查询询价→list_quote_orders / get_quote；"
        "用户同意后计价→batch_quote(confirmed=true)；"
        "客户确认→confirm_quote(confirmed=true)；"
        "查任务→get_quote_task。"
    )
    overview["url"] = workspace_url(scenario, "quote", "quotation")
    return overview


@mcp.tool(annotations={"readOnlyHint": True})
def open_forecast_workspace(
    page: str = "forecast", scenario: str = _DASHBOARD_SCENARIO
) -> dict:
    """【预测·导航】打开需求预测工作区。page 默认 forecast。"""
    return forecast_tools.open_forecast_workspace_payload(scenario, page)


@mcp.tool(annotations={"readOnlyHint": True})
def get_forecast_inputs(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【预测·查询】读取当前预测输入与上游样本。"""
    return public_links(forecast_tools.get_forecast_inputs(client, scenario))


@mcp.tool(annotations={"readOnlyHint": True})
def get_forecast(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【预测·查询】读取当前有效预测结果样本。"""
    return public_links(forecast_tools.get_forecast(client, scenario))


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def submit_forecast(scenario: str = _DEFAULT_SCENARIO, confirmed: bool = False) -> dict:
    """【预测·执行】生成/刷新需求预测。须用户明确同意后传 confirmed=true。"""
    ensure_submit_allowed()
    return public_links(
        forecast_tools.submit_forecast(client, scenario, confirmed=confirmed)
    )


@mcp.tool
def get_forecast_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【预测·进度】查询预测相关后台任务状态。"""
    return forecast_tools.get_forecast_task(client, scenario, task_id)


@mcp.tool(annotations={"readOnlyHint": True})
def open_inventory_workspace(
    page: str = "inventory", scenario: str = _DASHBOARD_SCENARIO
) -> dict:
    """【库存·导航】打开库存管理工作区。page 默认 inventory。"""
    return domain_ops.open_workspace(scenario, "inventory", page)


@mcp.tool(annotations={"readOnlyHint": True})
def get_inventory_inputs(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【库存·查询】读取当前库存输入与上游样本。"""
    return public_links(domain_ops.get_inputs(client, scenario, "inventory"))


@mcp.tool(annotations={"readOnlyHint": True})
def get_inventory(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【库存·查询】读取当前有效库存结果样本。"""
    return public_links(domain_ops.get_results(client, scenario, "inventory"))


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def submit_inventory(scenario: str = _DEFAULT_SCENARIO, confirmed: bool = False) -> dict:
    """【库存·执行】生成/刷新库存计划。须用户明确同意后传 confirmed=true。"""
    ensure_submit_allowed()
    return public_links(
        domain_ops.submit(client, scenario, "inventory", confirmed=confirmed)
    )


@mcp.tool
def get_inventory_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【库存·进度】查询库存相关后台任务状态。"""
    return domain_ops.get_task(client, scenario, task_id)


@mcp.tool(annotations={"readOnlyHint": True})
def open_distribution_workspace(page: str = "distribution", scenario: str = _DASHBOARD_SCENARIO) -> dict:
    """【供应链优化·导航】打开供应链优化工作区（返回登录跳转链接）。默认进入配送订单页。"""
    return domain_ops.open_workspace(scenario, "distribution", page)


@mcp.tool
def get_distribution_inputs(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【供应链优化·查询】读取供应链优化输入与上游数据样本（只读，不执行计算）。"""
    return public_links(domain_ops.get_inputs(client, scenario, "distribution"))


@mcp.tool
def get_distribution(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【供应链优化·查询】读取当前有效供应链优化结果样本（只读，不执行计算）。"""
    return public_links(domain_ops.get_results(client, scenario, "distribution"))


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def submit_distribution(
    scenario: str = _DEFAULT_SCENARIO,
    confirmed: bool = False,
    solver: str | None = None,
) -> dict:
    """【供应链优化·执行】生成/刷新供应链优化。须用户明确同意后传 confirmed=true。solver 可选：distribution、mrp、fas（不传默认 distribution）。"""
    ensure_submit_allowed()
    return public_links(
        domain_ops.submit(client, scenario, "distribution", confirmed=confirmed, solver=solver)
    )


@mcp.tool
def get_distribution_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【供应链优化·进度】查询供应链优化相关后台任务状态。"""
    return domain_ops.get_task(client, scenario, task_id)


@mcp.tool(annotations={"readOnlyHint": True})
def open_supply_workspace(page: str = "supply", scenario: str = _DASHBOARD_SCENARIO) -> dict:
    """【生产计划·导航】打开生产计划工作区。page 默认 supply。"""
    return domain_ops.open_workspace(scenario, "supply", page)


@mcp.tool(annotations={"readOnlyHint": True})
def get_supply_inputs(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【生产计划·查询】读取当前生产计划输入与上游样本。"""
    return public_links(domain_ops.get_inputs(client, scenario, "supply"))


@mcp.tool(annotations={"readOnlyHint": True})
def get_supply(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【生产计划·查询】读取当前有效生产计划结果样本。"""
    return public_links(domain_ops.get_results(client, scenario, "supply"))


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def submit_supply(
    scenario: str = _DEFAULT_SCENARIO,
    confirmed: bool = False,
    solver: str | None = None,
) -> dict:
    """【生产计划·执行】生成/刷新生产计划。须用户明确同意后传 confirmed=true。solver 可选：mrp、fas、distribution（不传则使用当前场景 plan.solver 配置）。"""
    ensure_submit_allowed()
    return public_links(
        domain_ops.submit(client, scenario, "supply", confirmed=confirmed, solver=solver)
    )


@mcp.tool
def get_supply_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【生产计划·进度】查询生产计划相关后台任务状态。"""
    return domain_ops.get_task(client, scenario, task_id)


@mcp.tool(annotations={"readOnlyHint": True})
def open_schedule_workspace(
    page: str = "schedule", scenario: str = _DASHBOARD_SCENARIO
) -> dict:
    """【排产·导航】打开排产调度工作区。page 默认 schedule。"""
    return domain_ops.open_workspace(scenario, "schedule", page)


@mcp.tool(annotations={"readOnlyHint": True})
def get_schedule_inputs(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【排产·查询】读取当前排产输入与上游样本。"""
    return public_links(domain_ops.get_inputs(client, scenario, "schedule"))


@mcp.tool(annotations={"readOnlyHint": True})
def get_schedule(scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【排产·查询】读取当前有效排产结果样本。"""
    return public_links(domain_ops.get_results(client, scenario, "schedule"))


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def submit_schedule(
    scenario: str = _DEFAULT_SCENARIO,
    confirmed: bool = False,
    solver: str | None = None,
) -> dict:
    """【排产·执行】生成/刷新排产计划。须用户明确同意后传 confirmed=true。solver 可选：cp、ga（不传则使用当前场景 plan.scheduler 配置）。"""
    ensure_submit_allowed()
    return public_links(
        domain_ops.submit(client, scenario, "schedule", confirmed=confirmed, solver=solver)
    )


@mcp.tool
def get_schedule_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【排产·进度】查询排产相关后台任务状态。"""
    return domain_ops.get_task(client, scenario, task_id)


@mcp.tool(annotations={"readOnlyHint": True})
def open_quote_workspace(page: str = "quotation", scenario: str = _DASHBOARD_SCENARIO) -> dict:
    """【报价·导航】打开智能报价工作区。page 默认 quotation（订单报价页）。"""
    return quote_tools.open_quote_workspace_payload(scenario, page)


@mcp.tool(annotations={"readOnlyHint": True})
def list_quote_orders(
    scenario: str = _DEFAULT_SCENARIO, keyword: str = "", limit: int = 50
) -> dict:
    """【报价·查询】列出可报价订单及当前金额摘要；可按 keyword 过滤。"""
    return quote_tools.list_quote_orders(
        client, scenario, keyword=keyword or None, limit=limit
    )


@mcp.tool(annotations={"readOnlyHint": True})
def get_quote(
    order_number: str, scenario: str = _DEFAULT_SCENARIO, detail: bool = True
) -> dict:
    """【报价·查询】读取单笔订单报价；detail=true 时含成本分项。"""
    return quote_tools.get_quote(
        client, scenario, order_number=order_number, detail=detail
    )


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def batch_quote(scenario: str = _DEFAULT_SCENARIO, confirmed: bool = False) -> dict:
    """【报价·执行】对询价/已报价订单批量重算金额。须用户明确同意后传 confirmed=true。"""
    ensure_submit_allowed()
    return quote_tools.batch_quote(client, scenario, confirmed=confirmed)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def confirm_quote(
    order_number: str, scenario: str = _DEFAULT_SCENARIO, confirmed: bool = False
) -> dict:
    """【报价·执行】确认当前报价版本（不自动转销售订单）。须客户确认后传 confirmed=true。"""
    ensure_submit_allowed()
    return quote_tools.confirm_quote(
        client, scenario, order_number=order_number, confirmed=confirmed
    )


@mcp.tool
def get_quote_task(task_id: int, scenario: str = _DEFAULT_SCENARIO) -> dict:
    """【报价·进度】查询报价相关后台任务状态。"""
    return client.request("GET", route(scenario, f"tasks/{int(task_id)}/"))


@mcp.tool(annotations={"readOnlyHint": True})
def open_business_dashboard(
    operation: str = "overview", dashboard: str = "", scenario: str = _DASHBOARD_SCENARIO
) -> dict:
    """【总览·导航】打开业务总览；综合业务可指定 operation 打开对应业务工作区。"""
    if operation == "overview":
        payload = open_workspace_payload(scenario, operation, dashboard)
        return {**payload, "operation": operation, "dashboard": "业务总览"}
    if overview_only():
        open_tool = _OPEN_BY_PROFILE.get(operation, "对应智能体的 open_*_workspace")
        raise ValueError(f"总览只能打开业务总览；请由对应智能体调用 {open_tool} 打开")
    op = feature(operation)
    if op == "quote":
        return quote_tools.open_quote_workspace_payload(scenario, dashboard or "quotation")
    if not dashboard:
        payload = open_workspace_payload(scenario, op)
        return {**payload, "operation": op, "dashboard": PROFILES[op]["label"]}
    expert = agent_overview(op, scenario)["expert"]
    page = dashboard
    name = next(
        (
            row["name"]
            for row in expert.get("dashboards", [])
            if row["key"] == page
        ),
        expert.get("name") or op,
    )
    payload = open_workspace_payload(scenario, op, page)
    payload["operation"] = op
    payload["dashboard"] = name
    payload["markdown_link"] = f"[{name}]({payload['url']})"
    return payload


if __name__ == "__main__":
    if os.environ.get("CCAPPS_API_TOKEN", "").startswith("REPLACE_"):
        raise SystemExit("请填写真实 CCAPPS_API_TOKEN")
    if not os.environ.get("CCAPPS_BASE_URL"):
        raise SystemExit("请设置 CCAPPS_BASE_URL")
    if not os.environ.get("CCAPPS_API_TOKEN") and not (
        os.environ.get("CCAPPS_USER") and os.environ.get("CCAPPS_PASSWORD")
    ):
        raise SystemExit("请设置专用账号或 API Token，不使用默认凭据")
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport == "stdio":
        mcp.run(transport="stdio")
    elif transport == "http":
        import uvicorn

        token = os.environ.get("MCP_TOKEN", "")
        if not token or token.startswith("REPLACE_") or len(token) < 32:
            raise SystemExit("远程 HTTP 模式必须设置至少32字符的随机 MCP_TOKEN")
        app = TokenAuth(mcp.http_app(path="/mcp", transport="streamable-http"), token)
        uvicorn.run(
            app,
            host=os.environ.get("MCP_HOST", "127.0.0.1"),
            port=int(os.environ.get("MCP_PORT", "9011")),
        )
    else:
        raise SystemExit("MCP_TRANSPORT 仅支持 stdio 或 http")
