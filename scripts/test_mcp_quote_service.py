"""Verify MCP quotations use only the current C++-backed HTTP service."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


class APIError(Exception):
    pass


class FakeClient:
    def __init__(self, records):
        self.records = records
        self.calls = []

    def scen(self, scenario, suffix):
        return scenario + "/" + suffix

    def request(self, method, path, params=None):
        self.calls.append((method, path, params))
        assert path.endswith("api/quote/ctp/"), path
        records = [
            row for row in self.records if (params.get("q") or "") in row["name"]
        ]
        page = params.get("page", 1)
        return {
            "records": records[(page - 1) * 100 : page * 100],
            "pages": max(1, (len(records) + 99) // 100),
        }

    def request_csrf(self, method, path, body):
        self.calls.append((method, path, body))
        assert path.endswith("api/quote/ctp/"), path
        if body["action"] == "quote_selected":
            return {
                "records": [row for row in self.records if row["id"] in body["ids"]],
                "failures": [],
            }
        assert body["action"] == "history_status" and body["status"] == "confirmed"
        row = next(row for row in self.records if row["id"] == body["id"])
        return {**row, "pricing_status": "confirmed"}


def load_tools(client):
    names = {
        "_quote_summary",
        "_quote_rows",
        "_get_demand",
        "list_quote_orders",
        "get_quote",
        "batch_quote",
        "confirm_quote",
    }
    source = ast.parse(Path("deploy/mcp/server.py").read_text())
    functions = [
        node
        for node in source.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    for node in functions:
        node.decorator_list = []
    namespace = {"client": client, "DEFAULT": "scenario1", "CcappsError": APIError}
    exec(
        compile(
            ast.Module(body=functions, type_ignores=[]), "mcp_quote_functions", "exec"
        ),
        namespace,
    )
    return SimpleNamespace(**{name: namespace[name] for name in names})


def record(index):
    return {
        "id": str(index),
        "name": "Q-%03d" % index,
        "status": "quoted",
        "quote_enabled": True,
        "quantity": "2",
        "pricing_status": "unconfirmed",
        "quote_data": {
            "cost_snapshot_id": "snapshot-%d" % index,
            "cost_complete": True,
            "total_cost": 100,
            "calculation_method": "bom_routing",
        },
    }


class MCPQuoteServiceTests(unittest.TestCase):
    def test_write_tools_require_explicit_confirmation(self):
        client = FakeClient([])
        tools = load_tools(client)
        self.assertEqual(tools.batch_quote()["status"], "confirmation_required")
        self.assertEqual(
            tools.confirm_quote("Q-000")["status"], "confirmation_required"
        )
        self.assertEqual(client.calls, [])

    def test_batch_reads_all_pages_then_uses_cpp_quote_endpoint(self):
        client = FakeClient([record(index) for index in range(101)])
        result = load_tools(client).batch_quote(confirmed=True)
        self.assertEqual(result["quote_order_count"], 101)
        self.assertEqual(result["calculation"], "cpp_bom_routing")
        writes = [call for call in client.calls if call[0] == "POST"]
        self.assertEqual([len(call[2]["ids"]) for call in writes], [50, 50, 1])
        self.assertEqual([call[0] for call in client.calls[:2]], ["GET", "GET"])

    def test_confirmation_only_confirms_financial_snapshot(self):
        client = FakeClient([record(0)])
        result = load_tools(client).confirm_quote("Q-000", confirmed=True)
        self.assertEqual(result["order"]["quote_status"], "confirmed")
        self.assertEqual(client.calls[-1][2]["snapshot_id"], "snapshot-0")

    def test_duplicate_names_do_not_choose_an_arbitrary_record(self):
        client = FakeClient([record(0), {**record(1), "name": "Q-000"}])
        with self.assertRaises(APIError):
            load_tools(client).get_quote("Q-000")


if __name__ == "__main__":
    unittest.main()
