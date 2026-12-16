"""Forecast-domain MCP helpers (forecast profile only).

  导航  open_forecast_workspace
  概览  forecast_agent          (server.py)
  查询  get_forecast_inputs / get_forecast
  执行  submit_forecast
  进度  get_forecast_task
"""

from __future__ import annotations

from workspace_urls import open_workspace_payload, workspace_url

OPERATION = "forecast"
PAGE = "forecast"


def _route(scenario: str, suffix: str = "") -> str:
    prefix = "" if scenario == "default" else f"{scenario}/"
    return f"{prefix}assistant/operations/{suffix}"


def _url(scenario: str) -> str:
    return workspace_url(scenario, OPERATION, PAGE)


def get_forecast_inputs(client, scenario: str) -> dict:
    result = client.request("GET", _route(scenario, f"{OPERATION}/inputs/"))
    if isinstance(result, dict):
        result["url"] = _url(scenario)
    return result


def get_forecast(client, scenario: str) -> dict:
    result = client.request("GET", _route(scenario, f"{OPERATION}/results/"))
    if isinstance(result, dict):
        result["url"] = _url(scenario)
    return result


def submit_forecast(client, scenario: str, confirmed: bool = False) -> dict:
    if not confirmed:
        return {
            "status": "confirmation_required",
            "message": "将生成/刷新需求预测。用户明确同意后请传 confirmed=true。",
            "url": _url(scenario),
        }
    result = client.request_csrf(
        "POST", _route(scenario, f"{OPERATION}/submit/"), body={}
    )
    if isinstance(result, dict):
        result["url"] = _url(scenario)
    return result


def get_forecast_task(client, scenario: str, task_id: int) -> dict:
    return client.request("GET", _route(scenario, f"tasks/{int(task_id)}/"))


def open_forecast_workspace_payload(scenario: str, page: str = PAGE) -> dict:
    return open_workspace_payload(scenario, OPERATION, page)
