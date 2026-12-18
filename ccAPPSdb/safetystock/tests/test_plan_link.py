import os
import unittest
from unittest.mock import patch

from ccAPPSdb.safetystock.commands import (
    CalculateInventoryPolicies,
    CalculateSafetyStock,
    inventory_targets_active,
)
from ccAPPSdb.safetystock.views import queue_replenishment_plan


class InventorySupplyLinkTests(unittest.TestCase):
    def test_scenario_with_policies_publishes_targets_before_supply(self):
        self.assertTrue(inventory_targets_active("scenario2"))
        with patch.dict(os.environ, {"supply": "true"}, clear=False):
            os.environ.pop("inventorypolicy", None)
            os.environ.pop("safetystock", None)
            self.assertEqual(
                CalculateInventoryPolicies.getWeight(database="scenario2"), 1
            )
            self.assertEqual(CalculateSafetyStock.getWeight(database="scenario2"), -1)

    def test_targets_stay_idle_until_a_supply_plan_starts(self):
        saved = {
            name: os.environ.pop(name, None)
            for name in ("supply", "inventorypolicy", "safetystock")
        }
        try:
            self.assertEqual(
                CalculateInventoryPolicies.getWeight(database="scenario2"), -1
            )
            os.environ["safetystock"] = "1"
            self.assertEqual(CalculateSafetyStock.getWeight(database="scenario2"), -1)
            self.assertEqual(
                CalculateInventoryPolicies.getWeight(database="scenario2"), 1
            )
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    def test_queue_asks_supply_to_publish_inventory_targets(self):
        created = {}

        class FakeTask:
            def __init__(self, **kwargs):
                created.update(kwargs)

            def save(self, using=None):
                created["database"] = using
                self.id = 41

        manager = FakeTask
        with (
            patch("ccAPPSdb.execute.models.Task") as task,
            patch(
                "ccAPPSdb.execute.management.commands.runworker.launchWorker"
            ) as launch,
            patch("ccAPPSdb.common.models.Parameter.getValue", return_value="false"),
        ):
            task.objects.using.return_value.filter.return_value.exclude.return_value.exists.return_value = (
                False
            )
            task.side_effect = lambda **kwargs: manager(**kwargs)
            taskid = queue_replenishment_plan("scenario2", user="admin")
        self.assertEqual(taskid, 41)
        self.assertEqual(created["database"], "scenario2")
        self.assertIn("--env=supply,inventorypolicy", created["arguments"])
        self.assertNotIn("--background", created["arguments"])
        launch.assert_called_once_with(database="scenario2")

    def test_waiting_and_running_plans_block_duplicate_submission(self):
        from django.db import transaction
        from django.utils import timezone
        from ccAPPSdb.execute.models import Task

        for status in ("Waiting", "50%"):
            with self.subTest(status=status), transaction.atomic(using="scenario2"):
                Task.objects.using("scenario2").create(
                    name="runplan",
                    submitted=timezone.now(),
                    status=status,
                )
                count = Task.objects.using("scenario2").count()
                with patch(
                    "ccAPPSdb.execute.management.commands.runworker.launchWorker"
                ) as launch:
                    self.assertIsNone(queue_replenishment_plan("scenario2", user=None))
                    launch.assert_not_called()
                self.assertEqual(Task.objects.using("scenario2").count(), count)
                transaction.set_rollback(True, using="scenario2")

    def test_old_progress_without_a_process_does_not_block_submission(self):
        from datetime import timedelta
        from django.db import transaction
        from django.utils import timezone
        from ccAPPSdb.execute.models import Task

        with transaction.atomic(using="scenario2"):
            old = timezone.now() - timedelta(days=1)
            Task.objects.using("scenario2").create(
                name="runplan",
                submitted=old,
                started=old,
                status="50%",
                processid=None,
            )
            with (
                patch(
                    "ccAPPSdb.execute.management.commands.runworker.launchWorker"
                ) as launch,
                patch(
                    "ccAPPSdb.common.models.Parameter.getValue", return_value="false"
                ),
            ):
                identifier = queue_replenishment_plan("scenario2", user=None)
                launch.assert_not_called()  # the surrounding transaction hasn't committed
            self.assertIsNotNone(identifier)
            self.assertEqual(
                Task.objects.using("scenario2").get(pk=identifier).status, "Waiting"
            )
            transaction.set_rollback(True, using="scenario2")
