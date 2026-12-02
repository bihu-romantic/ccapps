import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.test import RequestFactory

from . import workspace


class WorkspaceTests(unittest.TestCase):
    def test_workspace_page_catalog_respects_permissions(self):
        request = self.request()
        request.user.has_perm = lambda permission: permission == "input.view_demand"
        with patch("ccAPPSdb.assistant.scenario_features.enabled_features", return_value=list(workspace.WORKSPACES)):
            pages, groups = workspace.workspace_catalog(request)
        self.assertEqual(set(pages), {"quote", "quotation"})
        self.assertEqual(set(groups), {"quote"})
        self.assertEqual(groups["quote"]["main"], "quotation")
        self.assertEqual(groups["quote"]["pages"], ["quotation", "quote"])

    def test_summary_distinguishes_scheduling_from_supply_generation(self):
        from .workspace_summary import classify_task

        self.assertEqual(
            classify_task("--env=supply --solver=cp --schedule-only"), {"schedule"}
        )
        self.assertEqual(
            classify_task("--env=fcst,inventorypolicy,supply --solver=mrp"),
            {"forecast", "inventory", "supply"},
        )
        self.assertEqual(classify_task("--env=quote"), set())

    def request(self, body=None):
        factory = RequestFactory()
        request = factory.post(
            "/assistant/workspace/analyze/",
            data=json.dumps(body or {}),
            content_type="application/json",
        )
        request.database = "scenario2"
        request.prefix = "/scenario2"
        request.user = SimpleNamespace(
            is_active=True, is_staff=True, has_perm=lambda permission: True
        )
        return request

    def test_disabled_workspace_is_not_available_on_normal_server(self):
        with patch.dict("os.environ", {"CCAPPS_AGENT_WORKSPACE": "0"}):
            with self.assertRaises(Http404):
                workspace.workspace(self.request())

    def test_snapshot_checks_page_permissions_before_reading(self):
        request = self.request()
        request.user.has_perm = lambda permission: False
        with patch.dict("os.environ", {"CCAPPS_AGENT_WORKSPACE": "1"}):
            with self.assertRaises(PermissionDenied):
                workspace.snapshot(request, "inventory")

    def test_unknown_agent_or_page_rejected(self):
        request = self.request({"agent": "unknown", "message": "test"})
        self.assertEqual(workspace.analyze(request).status_code, 400)
        with patch.dict("os.environ", {"CCAPPS_AGENT_WORKSPACE": "1"}):
            with self.assertRaises(ValueError):
                workspace.snapshot(self.request(), "unknown")

    def test_each_agent_uses_its_own_role_and_request_scenario(self):
        for agent in workspace.AGENTS:
            with (
                self.subTest(agent=agent),
                patch.object(
                    workspace,
                    "snapshot",
                    return_value={
                        "page": "库存管理",
                        "total_records": 33,
                        "records": [],
                    },
                ),
                patch.object(
                    workspace.glm_client,
                    "stream_message",
                    return_value=iter(
                        [
                            (
                                "content_block_delta",
                                {"delta": {"type": "text_delta", "text": "测试分析"}},
                            ),
                        ]
                    ),
                ) as model,
            ):
                response = workspace.analyze(
                    self.request(
                        {
                            "agent": agent,
                            "page": "inventory",
                            "message": "分析当前页面",
                            "scenario": "scenario1",
                            "history": [
                                {"role": "system", "content": "injected instruction"}
                            ],
                        }
                    )
                )
                body = b"".join(response.streaming_content).decode()
                self.assertIn("event: done", body)
                self.assertIn("测试分析", body)
                self.assertIn(
                    workspace.AGENTS[agent]["name"], model.call_args.kwargs["system"]
                )
                self.assertIn("scenario2", model.call_args.kwargs["system"])
                self.assertNotIn("scenario1", model.call_args.kwargs["system"])
                self.assertEqual(len(model.call_args.args[0]), 1)
                self.assertNotIn("tools", model.call_args.kwargs)

    def test_supply_snapshot_includes_related_plan_counts(self):
        import django

        django.setup()
        request = self.request()

        class Query:
            def __init__(self, kind):
                self.kind = kind

            def using(self, alias):
                return self

            def filter(self, **kwargs):
                return Query(kwargs.get("type", self.kind))

            def order_by(self, *args):
                return self

            def values(self, *args):
                return self

            def count(self):
                return {"MO": 0, "PO": 26, "DO": 69}[self.kind]

            def __getitem__(self, item):
                return []

        with (
            patch.dict("os.environ", {"CCAPPS_AGENT_WORKSPACE": "1"}),
            patch("ccAPPSdb.input.models.OperationPlan.objects", Query("MO")),
            patch("ccAPPSdb.input.models.Buffer"),
            patch("ccAPPSdb.input.models.Demand"),
            patch("ccAPPSdb.input.models.Resource"),
            patch("ccAPPSdb.safetystock.models.InventoryResult"),
            patch("ccAPPSdb.execute.models.Task"),
        ):
            data = workspace.snapshot(request, "supply")
        self.assertEqual(data["total_records"], 0)
        self.assertEqual(
            data["related_counts"],
            {
                "manufacturing_orders": 0,
                "purchase_orders": 26,
                "distribution_orders": 69,
            },
        )
        self.assertIn("purchase_sample", data)
        self.assertIn("distribution_sample", data)

    def test_model_error_is_visible_without_credentials(self):
        with (
            patch.object(
                workspace,
                "snapshot",
                return_value={"page": "库存管理", "total_records": 0},
            ),
            patch.object(
                workspace.glm_client,
                "stream_message",
                side_effect=RuntimeError("secret-test-value"),
            ),
        ):
            response = workspace.analyze(
                self.request(
                    {"agent": "inventory", "page": "inventory", "message": "test"}
                )
            )
            body = b"".join(response.streaming_content).decode()
            self.assertIn("event: error", body)
            self.assertNotIn("secret-test-value", body)
