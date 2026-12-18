"""Shared helpers for inventory / supply / schedule domain MCP tools.

Naming (same shape as forecast):
  导航  open_{op}_workspace
  概览  {op}_agent                 (server.py; schedule → schedule_agent)
  查询  get_{op}_inputs / get_{op}
  执行  submit_{op}
  进度  get_{op}_task
"""

from __future__ import annotations

from workspace_urls import open_workspace_payload, workspace_url

# operation key → default page + confirm copy
DOMAINS = {
    "inventory": {
        "page": "inventory",
        "confirm": "将生成/刷新库存计划。用户明确同意后请传 confirmed=true。",
    },
    "distribution": {
        "page": "distribution",
        "confirm": "将生成/刷新供应链计划。用户明确同意后请传 confirmed=true。",
    },
    "supply": {
        "page": "supply",
        "confirm": "将生成/刷新生产计划。用户明确同意后请传 confirmed=true。",
    },
    "schedule": {
        "page": "schedule",
        "confirm": "将生成/刷新排产计划。用户明确同意后请传 confirmed=true。",
    },
}


def _meta(operation: str) -> dict:
    try:
        return DOMAINS[operation]
    except KeyError as exc:
        raise ValueError(f"未知业务功能: {operation}") from exc


def _route(scenario: str, suffix: str = "") -> str:
    prefix = "" if scenario == "default" else f"{scenario}/"
    return f"{prefix}assistant/operations/{suffix}"


def _url(scenario: str, operation: str) -> str:
    meta = _meta(operation)
    return workspace_url(scenario, operation, meta["page"])


def get_inputs(client, scenario: str, operation: str) -> dict:
    result = client.request("GET", _route(scenario, f"{operation}/inputs/"))
    if isinstance(result, dict):
        result["url"] = _url(scenario, operation)
    return result


def get_results(client, scenario: str, operation: str) -> dict:
    result = client.request("GET", _route(scenario, f"{operation}/results/"))
    if isinstance(result, dict):
        result["url"] = _url(scenario, operation)
    return result


def submit(
    client,
    scenario: str,
    operation: str,
    confirmed: bool = False,
    solver: str | None = None,
) -> dict:
    meta = _meta(operation)
    if not confirmed:
        payload = {
            "status": "confirmation_required",
            "message": meta["confirm"],
            "url": _url(scenario, operation),
        }
        if solver:
            payload["solver"] = solver
        return payload
    body = {}
    if solver is not None and str(solver).strip():
        body["solver"] = str(solver).strip()
    result = client.request_csrf(
        "POST", _route(scenario, f"{operation}/submit/"), body=body
    )
    if isinstance(result, dict):
        result["url"] = _url(scenario, operation)
    return result


def get_task(client, scenario: str, task_id: int) -> dict:
    return client.request("GET", _route(scenario, f"tasks/{int(task_id)}/"))


def open_workspace(scenario: str, operation: str, page: str | None = None) -> dict:
    meta = _meta(operation)
    return open_workspace_payload(scenario, operation, page or meta["page"])
