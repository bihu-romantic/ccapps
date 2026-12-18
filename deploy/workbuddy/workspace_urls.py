"""Direct browser links for MCP workspaces."""

from __future__ import annotations

import os
import re
from urllib.parse import urlencode


def public_base() -> str:
    return (
        os.environ.get("CCAPPS_PUBLIC_URL") or os.environ.get("CCAPPS_BASE_URL") or ""
    ).rstrip("/")


def scenario_prefix(scenario: str | None) -> str:
    name = (scenario or "").strip() or os.environ.get("DEFAULT_SCENARIO", "scenario2")
    if name in ("", "default"):
        return ""
    if not re.fullmatch(r"scenario(?:[1-9]|10)", name):
        raise ValueError("场景必须为 default 或 scenario1..10")
    return f"/{name}"


def workspace_path(
    scenario: str | None,
    workspace: str,
    page: str | None = None,
) -> str:
    query = {"workspace": workspace}
    if page and page != DEFAULT_PAGES.get(workspace):
        query["page"] = page
    return f"{scenario_prefix(scenario)}/assistant/workspace/?{urlencode(query)}"


def workspace_url(
    scenario: str | None,
    workspace: str,
    page: str | None = None,
) -> str:
    """MCP 对外只返回这一种看板地址。"""
    return public_base() + workspace_path(scenario, workspace, page)


# Default page per business workspace (quote uses quotation, not OPERATIONS.page).
DEFAULT_PAGES = {
    "overview": "home",
    "forecast": "forecast",
    "inventory": "inventory",
    "distribution": "distribution",
    "supply": "supply",
    "schedule": "schedule",
    "quote": "quotation",
}

LABELS = {
    "overview": "业务总览",
    "forecast": "需求预测",
    "inventory": "库存管理",
    "distribution": "供应链计划",
    "supply": "生产计划",
    "schedule": "排产调度",
    "quote": "智能报价",
}


def default_scenario(scenario: str | None = None) -> str:
    name = (scenario or "").strip() or os.environ.get("DEFAULT_SCENARIO", "scenario2")
    return name or "scenario2"


def open_workspace_payload(
    scenario: str | None,
    workspace: str,
    page: str | None = None,
) -> dict:
    """导航工具统一返回结构（聚焦业务工作区）。"""
    scenario = default_scenario(scenario)
    default = DEFAULT_PAGES.get(workspace, workspace)
    page = page or default
    if page in ("", "home"):
        page = default
    url = workspace_url(scenario, workspace, page)
    label = LABELS.get(workspace, workspace)
    return {
        "scenario": scenario,
        "workspace": workspace,
        "page": page,
        "url": url,
        "markdown_link": f"[{label}]({url})",
        "client_action": "使用客户端浏览器打开 url；否则展示 markdown_link。不要声称已打开。",
    }
