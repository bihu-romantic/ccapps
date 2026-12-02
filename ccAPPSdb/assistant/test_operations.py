import unittest
from unittest.mock import patch
from django.db import transaction
from django.test import RequestFactory
from ccAPPSdb.common.models import User
from ccAPPSdb.execute.models import Task
from . import operations


class BusinessOperationsTests(unittest.TestCase):
    def test_execution_options_are_saved_in_task_arguments(self):
        request = RequestFactory().post("/scenario2/assistant/operations/")
        request.database = "scenario2"
        request.prefix = "/scenario2"
        request.user = User.objects.using("scenario2").get(username="admin")
        for options, expected in (({"plantype": "1", "constraints": ["capa", "po_lt"]}, "--constraint=capa,po_lt --plantype=1"), ({"plantype": "2", "constraints": []}, "--constraint=0 --plantype=2")):
            with transaction.atomic(using="scenario2"), patch.object(operations, "launchWorker") as worker:
                result = operations.submit(request, "supply", options=options)
                task = Task.objects.using("scenario2").get(pk=result["task_id"])
                self.assertIn(expected, task.arguments)
                transaction.set_rollback(True, using="scenario2")
            worker.assert_not_called()
        for options in (["bad"], {"plantype": "9"}, {"constraints": "capa"}, {"constraints": ["shell"]}, {"solver": "shell"}):
            with self.assertRaises(ValueError):
                operations.submit(request, "supply", options=options)

    def test_independent_submissions_use_only_their_own_stage(self):
        request = RequestFactory().post("/scenario2/assistant/operations/")
        request.database = "scenario2"
        request.prefix = "/scenario2"
        request.user = User.objects.using("scenario2").get(username="admin")
        expected = {
            "forecast": "fcst",
            "inventory": "inventorypolicy",
            "supply": "supply",
            "schedule": "supply",
            "quote": "quote",
        }
        for key, env in expected.items():
            with (
                self.subTest(operation=key),
                transaction.atomic(using="scenario2"),
                patch.object(operations, "launchWorker") as worker,
            ):
                result = operations.submit(request, key)
                task = Task.objects.using("scenario2").get(pk=result["task_id"])
                self.assertIn("--env=" + env, task.arguments)
                self.assertEqual("--schedule-only" in task.arguments, key == "schedule")
                self.assertEqual(result["scenario"], "scenario2")
                # A second task must never race the waiting stage.
                with self.assertRaises(ValueError):
                    operations.submit(request, key)
                transaction.set_rollback(True, using="scenario2")
            worker.assert_not_called()

    def test_unknown_operation_rejected(self):
        with self.assertRaises(ValueError):
            operations.operation("shell")
