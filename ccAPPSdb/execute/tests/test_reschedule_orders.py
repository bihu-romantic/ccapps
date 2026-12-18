"""Each order in one reschedule request carries its own action."""
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from ccAPPSdb.execute.commands import (
    existing_plan_differences,
    reschedule_allows_existing_quantity_change,
)
from ccAPPSdb.execute.views import _reschedule_values


class ExistingPlanProtectionTests(SimpleTestCase):
    def test_new_plan_is_allowed(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        after = {
            "MO-OLD": (10.0, "proposed", "装配"),
            "MO-NEW": (5.0, "proposed", "装配"),
        }
        self.assertEqual(existing_plan_differences(before, after), [])

    def test_existing_quantity_change_is_rejected(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        after = {"MO-OLD": (12.0, "proposed", "装配")}
        self.assertEqual(
            existing_plan_differences(before, after),
            [("MO-OLD", before["MO-OLD"], after["MO-OLD"])],
        )

    def test_status_and_operation_changes_are_allowed(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        after = {"MO-OLD": (10.0, "approved", "车削")}
        self.assertEqual(existing_plan_differences(before, after), [])

    def test_existing_plan_deletion_is_rejected(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        self.assertEqual(
            existing_plan_differences(before, {}),
            [("MO-OLD", before["MO-OLD"], None)],
        )

    def test_quantity_change_can_be_enabled_without_allowing_deletion(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        after = {"MO-OLD": (12.0, "proposed", "装配")}
        self.assertEqual(
            existing_plan_differences(
                before, after, allow_quantity_change=True
            ),
            [],
        )
        self.assertTrue(
            existing_plan_differences(
                before, {}, allow_quantity_change=True
            )
        )

    def test_scheduler_never_allows_new_supply_reference(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        after = dict(before, **{"MO-NEW": (5.0, "proposed", "装配")})
        self.assertTrue(
            existing_plan_differences(before, after, allow_new=False)
        )


class ExistingPlanProtectionParameterTests(SimpleTestCase):
    @patch("ccAPPSdb.execute.commands.Parameter.getValue", return_value="false")
    def test_default_is_disabled(self, _get_value):
        self.assertFalse(
            reschedule_allows_existing_quantity_change("default")
        )

    def test_saved_parameter_switches_quantity_check(self):
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        after = {"MO-OLD": (12.0, "proposed", "装配")}
        with patch(
            "ccAPPSdb.execute.commands.Parameter.getValue",
            return_value="false",
        ):
            allowed = reschedule_allows_existing_quantity_change("default")
        self.assertFalse(allowed)
        self.assertTrue(
            existing_plan_differences(
                before, after, allow_quantity_change=allowed
            )
        )

        with patch(
            "ccAPPSdb.execute.commands.Parameter.getValue",
            return_value="true",
        ):
            allowed = reschedule_allows_existing_quantity_change("default")
        self.assertTrue(allowed)
        self.assertEqual(
            existing_plan_differences(
                before, after, allow_quantity_change=allowed
            ),
            [],
        )

    @patch("ccAPPSdb.execute.commands.Parameter.getValue", return_value="true")
    def test_enabled_still_rejects_deletion_and_scheduler_new_supply(self, _get_value):
        allowed = reschedule_allows_existing_quantity_change("default")
        before = {"MO-OLD": (10.0, "proposed", "装配")}
        self.assertTrue(
            existing_plan_differences(
                before, {}, allow_quantity_change=allowed
            )
        )
        self.assertTrue(
            existing_plan_differences(
                before,
                dict(before, **{"MO-NEW": (5.0, "proposed", "装配")}),
                allow_quantity_change=allowed,
                allow_new=False,
            )
        )


class RescheduleModePolicyTests(SimpleTestCase):
    def test_mcp_omits_scope_by_default_and_preserves_explicit_level(self):
        import ast
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import Mock
        path=Path(__file__).resolve().parents[3]/"deploy/mcp/server.py"
        functions=[node for node in ast.parse(path.read_text()).body
                   if isinstance(node,ast.FunctionDef) and node.name in
                   ("_local_reschedule_parameters","run_reschedule")]
        for node in functions:node.decorator_list=[]
        client=SimpleNamespace(request=Mock(return_value={}),scen=lambda scenario,path:path)
        namespace={"client":client,"DEFAULT":"scenario3"}
        exec(compile(ast.Module(body=functions,type_ignores=[]),str(path),"exec"),namespace)
        tool=namespace["run_reschedule"]
        for solver in ("fas","mrp"):
            tool(category="order",mode="plan",solver=solver,new_orders=["SO-1"])
            payload=client.request.call_args.kwargs["body"]
            self.assertNotIn("level",payload)
            self.assertEqual(_reschedule_values(payload)["_solver"],solver)
        tool(category="resource",solver="cp",level="2",resources=["M-1"])
        self.assertEqual(client.request.call_args.kwargs["body"]["level"],"2")

    def test_supply_algorithms_reject_scope_fields(self):
        for solver in ("fas", "mrp"):
            for key in ("level", "scope", "scope_base", "scope_relax", "relax",
                        "window", "window_start", "window_end", "window_days", "horizon_days"):
                with self.subTest(solver=solver, key=key), self.assertRaisesMessage(ValidationError, "不支持重调度范围参数"):
                    _reschedule_values({"mode":"plan", "solver":solver, "category":"order",
                                        "orders":[{"name":"SO-1","action":"change"}], key:"auto"})

    def test_supply_algorithms_clear_stale_scope_and_accept_resource_dates(self):
        for solver in ("fas", "mrp"):
            values=_reschedule_values({"mode":"plan", "solver":solver, "category":"resource",
                                      "resources":[{"name":"M-1","start":"2026-12-08T08:00:00",
                                                    "end":"2026-12-08T12:00:00","capacity":0}]})
            self.assertEqual(values["local.reschedule_level"], "")
            self.assertEqual(values["cp.local_reschedule_level"], "")
            self.assertEqual(values["_resources"][0]["capacity"], 0)

    def test_scheduling_algorithms_keep_levels(self):
        for solver in ("ga", "cp"):
            for level in ("auto", "1", "2", "3"):
                values=_reschedule_values({"mode":"schedule", "solver":solver, "category":"resource",
                                          "resources":[{"name":"M-1"}], "level":level})
                self.assertEqual(values["local.reschedule_level"], level)

    def test_supply_then_ga_scope_belongs_to_ga(self):
        values=_reschedule_values({"mode":"schedule", "solver":"fas", "scheduler":"ga",
                                  "category":"order", "orders":[{"name":"SO-1","action":"change"}], "level":"2"})
        self.assertEqual(values["_solver"], "fas")
        self.assertEqual(values["_scheduler"], "ga")
        self.assertEqual(values["local.reschedule_level"], "2")

    def test_plan_mode_rejects_ga(self):
        with self.assertRaises(ValidationError):
            _reschedule_values(
                {
                    "mode": "plan",
                    "category": "order",
                    "solver": "ga",
                    "orders": [{"name": "SO-1", "action": "change", "quantity": 2}],
                }
            )

    def test_plan_mode_defaults_to_mrp(self):
        values = _reschedule_values(
            {
                "mode": "plan",
                "category": "order",
                "orders": [{"name": "SO-1", "action": "insert"}],
            }
        )
        self.assertEqual(values["_mode"], "plan")
        self.assertEqual(values["_solver"], "mrp")
        self.assertEqual(values["local.scheduler"], "")

    def test_schedule_resource_defaults_to_ga(self):
        values = _reschedule_values(
            {
                "mode": "schedule",
                "category": "resource",
                "resources": [
                    {
                        "name": "M-01",
                        "start": "2026-11-16T08:00:00",
                        "end": "2026-11-17T08:00:00",
                        "capacity": 0,
                    }
                ],
            }
        )
        self.assertEqual(values["_mode"], "schedule")
        self.assertEqual(values["_solver"], "ga")
        self.assertEqual(values["local.scheduler"], "")

    def test_schedule_resource_rejects_fas(self):
        with self.assertRaises(ValidationError):
            _reschedule_values(
                {
                    "mode": "schedule",
                    "category": "resource",
                    "solver": "fas",
                    "resources": [{"name": "M-01"}],
                }
            )

    def test_schedule_order_remaps_ga_to_fas_plus_scheduler(self):
        values = _reschedule_values(
            {
                "mode": "schedule",
                "category": "order",
                "solver": "ga",
                "orders": [{"name": "SO-1", "action": "change", "quantity": 5}],
            }
        )
        self.assertEqual(values["_solver"], "fas")
        self.assertEqual(values["_scheduler"], "ga")
        self.assertEqual(values["local.scheduler"], "ga")

    def test_schedule_order_fas_then_cp(self):
        values = _reschedule_values(
            {
                "mode": "生产调度",
                "category": "order",
                "solver": "fas",
                "scheduler": "cp",
                "level": "2",
                "orders": [{"name": "SO-1", "action": "insert"}],
            }
        )
        self.assertEqual(values["_mode"], "schedule")
        self.assertEqual(values["_solver"], "fas")
        self.assertEqual(values["_scheduler"], "cp")
        self.assertEqual(values["local.scheduler"], "cp")
        self.assertEqual(values["local.reschedule_level"], "2")
        self.assertEqual(values["local.insert_candidates"], "1")

    def test_schedule_order_remaps_cp_to_fas_plus_scheduler(self):
        triggers = [
            {"category":"order","orders":[{"name":"SO-1","action":"change","due":"2026-12-10T08:00:00"}]},
            {"category":"material","materials":[{"name":"raw","location":"factory","onhand":10}]},
            {"category":"all","orders":[{"name":"SO-1","action":"insert"}],
             "resources":[{"name":"machine"}]},
        ]
        for trigger in triggers:
            with self.subTest(trigger=trigger):
                values = _reschedule_values({"mode":"schedule","solver":"cp",**trigger})
                self.assertEqual(values["_solver"],"fas")
                self.assertEqual(values["_scheduler"],"cp")
                self.assertEqual(values["local.scheduler"],"cp")
                self.assertEqual(values["local.insert_candidates"],"1")

    def test_schedule_resource_keeps_direct_cp(self):
        values = _reschedule_values(
            {
                "mode": "schedule",
                "solver": "cp",
                "category": "resource",
                "level": "1",
                "resources": [{"name": "M-1"}],
            }
        )
        self.assertEqual(values["_solver"], "cp")
        self.assertEqual(values["_scheduler"], "")
        self.assertEqual(values["local.reschedule_level"], "1")
        self.assertEqual(values["local.insert_candidates"], "0")

    def test_cp_rejects_conflicting_scheduler(self):
        with self.assertRaises(ValidationError):
            _reschedule_values({"mode":"schedule","solver":"cp","scheduler":"ga",
                                "category":"order","orders":[{"name":"SO-1","action":"insert"}]})


class RescheduleOrderActionTests(SimpleTestCase):
    def test_one_request_mixes_insert_delete_and_change(self):
        values = _reschedule_values(
            {
                "category": "order",
                "orders": [
                    {"name": "SO-1", "action": "insert"},
                    {"name": "SO-2", "action": "删单"},
                    {"name": "SO-3", "action": "change"},
                ],
            }
        )
        self.assertEqual(
            values["_orders"],
            [
                {"name": "SO-1", "action": "insert"},
                {"name": "SO-2", "action": "delete"},
                {"name": "SO-3", "action": "change"},
            ],
        )
        self.assertEqual(values["local.new_demands"], "SO-1,SO-3")
        self.assertEqual(values["local.deleted_demands"], "SO-2,SO-3")

    def test_legacy_lists_still_map_to_actions(self):
        values = _reschedule_values(
            {
                "category": "order",
                "new_orders": ["SO-NEW", "SO-CHG"],
                "deleted_orders": ["SO-CHG", "SO-DEL"],
            }
        )
        self.assertEqual(
            values["_orders"],
            [
                {"name": "SO-NEW", "action": "insert"},
                {"name": "SO-CHG", "action": "change"},
                {"name": "SO-DEL", "action": "delete"},
            ],
        )

    def test_same_order_cannot_carry_two_actions(self):
        with self.assertRaises(ValidationError):
            _reschedule_values(
                {
                    "category": "order",
                    "orders": [
                        {"name": "SO-1", "action": "insert"},
                        {"name": "SO-1", "action": "delete"},
                    ],
                }
            )

    def test_one_request_carries_supply_and_resource_windows(self):
        values = _reschedule_values(
            {
                "category": "all",
                "orders": [
                    {
                        "name": "SO-1",
                        "action": "change",
                        "quantity": 50,
                        "due": "2026-11-20T08:00:00",
                    }
                ],
                "materials": [
                    {
                        "name": "RAW-A",
                        "po": "PO-9",
                        "quantity": 20,
                        "arrival": "2026-11-18T08:00:00",
                    }
                ],
                "resources": [
                    {
                        "name": "M-01",
                        "start": "2026-11-16T08:00:00",
                        "end": "2026-11-17T08:00:00",
                    }
                ],
            }
        )
        self.assertEqual(values["_orders"][0]["quantity"], "50")
        self.assertEqual(values["local.changed_materials"], "RAW-A")
        self.assertEqual(values["local.changed_resources"], "M-01")
        self.assertEqual(values["_resources"][0]["end"], "2026-11-17T08:00:00")

    def test_orders_and_name_lists_are_not_combined(self):
        with self.assertRaises(ValidationError):
            _reschedule_values(
                {
                    "category": "order",
                    "orders": [{"name": "SO-1", "action": "insert"}],
                    "deleted_orders": ["SO-2"],
                }
            )
