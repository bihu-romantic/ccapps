"""The execution UI queues independent supply and scheduling stages."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory

from ccAPPSdb.execute.views import wrapTask
from ccAPPSdb.execute.management.commands.runschedule import Command


class PlannerConnectionTests(unittest.TestCase):
    def test_alternate_machine_change_preserves_supply_but_quantity_and_firm_changes_do_not(self):
        import ccAPPS
        from ccAPPSdb.execute.commands import schedule_supply_signature

        owner = SimpleNamespace(reference="slot-1", status="proposed", operation=ccAPPS.operation_alternate(name="signature-test-alternate"))
        plan = SimpleNamespace(quantity=10, status="proposed", owner=owner, operation=SimpleNamespace(name="machine-a"))
        before = schedule_supply_signature(plan)
        plan.operation = SimpleNamespace(name="machine-b")
        self.assertEqual(before, schedule_supply_signature(plan))
        plan.quantity = 9
        self.assertNotEqual(before, schedule_supply_signature(plan))
        plan.quantity = 10
        owner.status = "confirmed"
        before = schedule_supply_signature(plan)
        plan.operation = SimpleNamespace(name="machine-c")
        self.assertNotEqual(before, schedule_supply_signature(plan))

    def test_release_only_unrelated_nontransactional_connections(self):
        from ccAPPSdb.common.commands import close_unrelated_database_connections

        aliases = {
            "scenario3": SimpleNamespace(in_atomic_block=False, close=Mock()),
            "scenario1": SimpleNamespace(in_atomic_block=False, close=Mock()),
            "default": SimpleNamespace(in_atomic_block=True, close=Mock()),
        }
        with patch("ccAPPSdb.common.commands.connections", aliases):
            close_unrelated_database_connections("scenario3")
        aliases["scenario3"].close.assert_not_called()
        aliases["scenario1"].close.assert_called_once_with()
        aliases["default"].close.assert_not_called()

    def test_scheduling_does_not_recalculate_or_consume_forecasts(self):
        from ccAPPSdb.forecast.commands import CalculateForecast

        with patch.dict(os.environ, {"CCAPPS_SCHEDULE_ONLY": "1", "supply": "1"}):
            self.assertEqual(CalculateForecast.getWeight(database="scenario3"), -1)


class ScheduleStageTests(unittest.TestCase):
    def request(self, data):
        request = RequestFactory().post("/execute/launch/", data)
        request.database = "scenario1"
        request.prefix = "/scenario1"
        request.user = SimpleNamespace(has_perm=lambda permission: True)
        return request

    def queue(self, action, data, scheduler="cp"):
        with (
            patch("ccAPPSdb.execute.views.Task") as task,
            patch(
                "ccAPPSdb.execute.views.Parameter.getValue",
                side_effect=lambda key, *args: (
                    scheduler if key == "plan.scheduler" else "false"
                ),
            ),
            patch("ccAPPSdb.execute.views.launchWorker") as worker,
        ):
            result = wrapTask(self.request(data), action)
            worker.assert_called_once_with(database="scenario1")
            self.assertEqual(task.call_args.kwargs["name"], "runplan")
            return result.arguments

    def test_supply_algorithms_do_not_enable_scheduling(self):
        for solver in ("mrp", "fas", "distribution"):
            with self.subTest(solver=solver):
                arguments = self.queue(
                    "runplan", {"solver": solver, "scheduler": "ga", "env": ["supply"]}
                )
                self.assertIn("--solver=" + solver, arguments)
                self.assertNotIn("--schedule-only", arguments)
                self.assertNotIn("--scheduler=", arguments)

    def test_both_checked_queue_supply_then_selected_scheduler(self):
        for baseline in ("mrp", "fas"):
            for scheduler in ("cp", "ga"):
                arguments = self.queue(
                    "runplan",
                    {
                        "solver": baseline,
                        "scheduler": scheduler,
                        "env": ["supply", "schedule"],
                    },
                    scheduler=scheduler,
                )
                self.assertIn("--solver=" + baseline, arguments)
                self.assertIn("--scheduler=" + scheduler, arguments)
                self.assertNotIn("--schedule-only", arguments)

    def test_only_schedule_checked_preserves_existing_plan(self):
        arguments = self.queue(
            "runplan",
            {
                "solver": "mrp",
                "scheduler": "ga",
                "env": ["schedule"],
            },
            scheduler="ga",
        )
        self.assertIn("--solver=ga", arguments)
        self.assertIn("--schedule-only", arguments)
        self.assertNotIn("--scheduler=", arguments)

    def test_scheduling_ignores_forecast_and_inventory_generation_steps(self):
        for solver in ("cp", "ga"):
            with self.subTest(solver=solver):
                arguments = self.queue(
                    "runschedule",
                    {"solver": solver, "env": ["fcst", "inventorypolicy", "supply"]},
                    scheduler=solver,
                )
                self.assertIn("--solver=" + solver, arguments)
                self.assertIn("--schedule-only", arguments)
                self.assertIn("--env=supply", arguments)
                self.assertNotIn("fcst", arguments)
                self.assertNotIn("inventorypolicy", arguments)

    def test_algorithms_cannot_be_posted_to_the_wrong_stage(self):
        for action, solver in (
            ("runplan", "cp"),
            ("runplan", "ga"),
        ):
            with (
                self.subTest(action=action, solver=solver),
                patch("ccAPPSdb.execute.views.launchWorker") as worker,
            ):
                with self.assertRaises(ValueError):
                    wrapTask(self.request({"solver": solver}), action)
                worker.assert_not_called()

    def test_schedule_form_and_permission(self):
        request = self.request({})
        html = Command.getHTML(request)
        self.assertIn("/scenario1/execute/launch/runschedule/", html)
        self.assertNotIn('name="solver"', html)
        request.user.has_perm = lambda permission: False
        self.assertIsNone(Command.getHTML(request))

    def test_system_parameter_overrides_posted_scheduler(self):
        arguments = self.queue(
            "runplan",
            {"solver": "mrp", "scheduler": "cp", "env": ["supply", "schedule"]},
            scheduler="ga",
        )
        self.assertIn("--scheduler=ga", arguments)
        self.assertNotIn("--scheduler=cp", arguments)
