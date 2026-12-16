"""Quote-domain MCP helpers for the workbuddy quote agent.

Tool surface (quote profile only):
  导航   open_quote_workspace
  概览   quotation_agent  (registered in server.py)
  查询   list_quote_orders / get_quote
  执行   batch_quote / confirm_quote
  进度   get_quote_task
"""

from __future__ import annotations

from workspace_urls import open_workspace_payload, workspace_url


def _summary(demand: dict, detail: bool = False) -> dict:
    quote = demand.get("quote_data") or demand.get("quote") or {}
    row = {
        "id": demand.get("id"),
        "order_number": demand.get("name"),
        "customer": demand.get("customer"),
        "item": demand.get("item"),
        "quantity": demand.get("quantity"),
        "due": demand.get("due"),
        "order_status": demand.get("status"),
        "quote_enabled": demand.get("quote_enabled", False),
        "quote_status": (
            "confirmed" if demand.get("pricing_status") == "confirmed" else "draft"
        ),
        "calculation_method": quote.get("calculation_method"),
        "quote_complete": quote.get("cost_complete"),
        "total_cost": quote.get("total_cost"),
        "total_with_tax": quote.get("total_with_tax"),
        "quote_generated_at": quote.get("quote_generated_at"),
    }
    if detail:
        for key in (
            "material_cost",
            "resource_cost",
            "operation_cost",
            "overhead_cost",
            "scrap_cost",
            "transport_cost",
            "discount_amount",
            "profit_amount",
            "tax_amount",
            "quote_valid_until",
            "quote_warnings",
            "cost_source",
            "cost_snapshot_id",
            "referenced_snapshot_id",
        ):
            row[key] = quote.get(key)
        row["subtotal_cost"] = quote.get("cost_total")
    return row


def _rows(client, scenario: str, keyword: str | None = None, limit: int | None = None):
    rows, page = [], 1
    while True:
        payload = client.request(
            "GET",
            client.scen(scenario, "api/quote/ctp/"),
            params={
                "page": page,
                "page_size": 100,
                "q": keyword or "",
                "sort": "due",
            },
        )
        if not isinstance(payload, dict):
            raise ValueError("报价接口返回无效")
        rows.extend(payload.get("records", []))
        if page >= payload.get("pages", 1) or (limit is not None and len(rows) >= limit):
            return rows[:limit] if limit is not None else rows
        page += 1


def _demand(client, scenario: str, order_number: str) -> dict:
    matches = [
        row
        for row in _rows(client, scenario, order_number)
        if row.get("name") == order_number
    ]
    if len(matches) > 1:
        raise ValueError("存在同名报价订单，请在报价页面手工选择")
    if matches:
        return matches[0]
    raise ValueError(f"未找到报价订单: {order_number}")


def list_quote_orders(client, scenario: str, keyword: str | None = None, limit: int = 50):
    limit = max(1, min(200, int(limit)))
    orders = [
        _summary(row)
        for row in _rows(client, scenario, keyword, limit)
        if row.get("quote_enabled")
    ]
    return {
        "scenario": scenario,
        "count": len(orders),
        "orders": orders,
        "url": workspace_url(scenario, "quote", "quotation"),
    }


def get_quote(client, scenario: str, order_number: str, detail: bool = True):
    return {
        "scenario": scenario,
        "order": _summary(_demand(client, scenario, order_number), detail),
        "url": workspace_url(scenario, "quote", "quotation"),
    }


def batch_quote(client, scenario: str, confirmed: bool = False):
    if not confirmed:
        return {
            "status": "confirmation_required",
            "message": "将刷新待报价订单金额。用户明确同意后请传 confirmed=true。",
        }
    ids = [
        row["id"]
        for row in _rows(client, scenario)
        if row.get("quote_enabled") and row.get("status") in ("inquiry", "quoted")
    ]
    orders, failures = [], []
    for offset in range(0, len(ids), 50):
        result = client.request_csrf(
            "POST",
            client.scen(scenario, "api/quote/ctp/"),
            body={"action": "quote_selected", "ids": ids[offset : offset + 50]},
        )
        orders.extend(_summary(row, True) for row in result.get("records", []))
        failures.extend(result.get("failures", []))
    return {
        "status": "Partial" if failures else "Done",
        "scenario": scenario,
        "calculation": "cpp_bom_routing",
        "quote_order_count": len(orders),
        "orders": orders,
        "failures": failures,
        "url": workspace_url(scenario, "quote", "quotation"),
    }


def confirm_quote(client, scenario: str, order_number: str, confirmed: bool = False):
    if not confirmed:
        return {
            "status": "confirmation_required",
            "message": "仅在客户明确确认后传 confirmed=true。确认不会自动生成销售订单。",
        }
    demand = _demand(client, scenario, order_number)
    snapshot = (demand.get("quote_data") or {}).get("cost_snapshot_id")
    if not demand.get("id") or not snapshot:
        raise ValueError("该订单尚无已生成的报价结果")
    row = client.request_csrf(
        "POST",
        client.scen(scenario, "api/quote/ctp/"),
        body={
            "action": "history_status",
            "id": demand["id"],
            "snapshot_id": snapshot,
            "status": "confirmed",
            "version": demand.get("version"),
        },
    )
    return {
        "status": "confirmed",
        "scenario": scenario,
        "order_number": order_number,
        "order": _summary(row, True),
        "url": workspace_url(scenario, "quote", "quotation"),
    }


def open_quote_workspace_payload(scenario: str, page: str = "quotation") -> dict:
    return open_workspace_payload(scenario, "quote", page)
