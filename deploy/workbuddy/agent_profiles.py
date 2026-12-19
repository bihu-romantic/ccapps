"""Per-agent MCP tool allowlists for WorkBuddy profiles.

Set MCP_AGENT_PROFILE to one of PROFILES keys (or Chinese alias) so each
WorkBuddy 智能体只看到自己的工具。未设置时仍受管理员全局 tool_policy 约束。
"""

from __future__ import annotations

# operation keys used by get_operation_* / submit / open_business_dashboard
OPS = ("forecast", "inventory", "distribution", "supply", "schedule", "quote")


def _domain_tools(op: str, agent: str) -> tuple[str, ...]:
    """导航 → 概览 → 查询 → 执行 → 进度（与 forecast / quote 同构）。"""
    return (
        f"open_{op}_workspace",
        agent,
        f"get_{op}_inputs",
        f"get_{op}",
        f"submit_{op}",
        f"get_{op}_task",
    )


PROFILES: dict[str, dict] = {
    # 总览只提供跨业务查询与导航
    "overview": {
        "label": "总览",
        "tools": (
            "list_business_operations",
            "open_business_dashboard",
            "get_operation_inputs",
            "get_operation_results",
            "get_business_task",
        ),
        "operations": OPS,
        "allow_submit": False,
    },
    # 智能报价：导航 → 概览 → 查询 → 执行 → 进度
    "quote": {
        "label": "智能报价",
        "tools": (
            "open_quote_workspace",
            "quotation_agent",
            "list_quote_orders",
            "get_quote",
            "batch_quote",
            "confirm_quote",
            "get_quote_task",
        ),
        "operations": ("quote",),
        "allow_submit": True,
    },
    "forecast": {
        "label": "需求预测",
        "tools": _domain_tools("forecast", "forecast_agent"),
        "operations": ("forecast",),
        "allow_submit": True,
    },
    "inventory": {
        "label": "库存管理",
        "tools": _domain_tools("inventory", "inventory_agent"),
        "operations": ("inventory",),
        "allow_submit": True,
    },
    "distribution": {
        "label": "供应链优化",
        "tools": _domain_tools("distribution", "distribution_agent"),
        "operations": ("distribution",),
        "allow_submit": True,
    },
    "supply": {
        "label": "生产计划",
        "tools": _domain_tools("supply", "supply_agent"),
        "operations": ("supply",),
        "allow_submit": True,
    },
    "schedule": {
        "label": "排产调度",
        "tools": _domain_tools("schedule", "schedule_agent"),
        "operations": ("schedule",),
        "allow_submit": True,
    },
}

# 全功能入口沿用各业务的确认流程，不开放通用提交工具。
PROFILES["full"] = {
    "label": "综合业务",
    "tools": PROFILES["overview"]["tools"]
    + tuple(tool for op in OPS for tool in PROFILES[op]["tools"]),
    "operations": OPS,
    "allow_submit": True,
}

# Chinese / display aliases → profile key
ALIASES = {
    "总览": "overview",
    "综合业务": "full",
    "智能报价": "quote",
    "需求预测": "forecast",
    "库存管理": "inventory",
    "供应链优化": "distribution",
    "供应链计划": "distribution",
    "分销计划": "distribution",
    "生产计划": "supply",
    "排产调度": "schedule",
    "供应计划": "supply",
    "overview": "overview",
    "quote": "quote",
    "forecast": "forecast",
    "inventory": "inventory",
    "distribution": "distribution",
    "supply": "supply",
    "schedule": "schedule",
}


def normalize_profile(name: str | None) -> str | None:
    if not name:
        return None
    key = ALIASES.get(name.strip()) or ALIASES.get(name.strip().lower())
    if key:
        return key
    raw = name.strip().lower()
    return raw if raw in PROFILES else None


def profile_tools(profile: str | None) -> set[str] | None:
    """Return allowed tool names for a profile, or None if no profile filter."""
    key = normalize_profile(profile)
    if not key:
        return None
    return set(PROFILES[key]["tools"])


def profile_operations(profile: str | None) -> set[str] | None:
    key = normalize_profile(profile)
    if not key:
        return None
    return set(PROFILES[key]["operations"])


def profile_allows_submit(profile: str | None) -> bool:
    key = normalize_profile(profile)
    if not key:
        return True
    return bool(PROFILES[key]["allow_submit"])
