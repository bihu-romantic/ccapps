"""A completed task must not clear a subsequently submitted task's settings."""
from contextlib import nullcontext
import unittest
from unittest.mock import MagicMock, patch
from ccAPPSdb.execute.management.commands.runplan import clear_one_shot_local_reschedule


class RescheduleCleanupOwnershipTests(unittest.TestCase):
    def run_cleanup(self, owner, task_id):
        database = MagicMock()
        with patch('django.db.connections', {'scenario9': database}), \
             patch('django.db.transaction.atomic', side_effect=lambda **kw: nullcontext()), \
             patch('ccAPPSdb.execute.management.commands.runplan.Parameter.getValue', return_value=owner), \
             patch('ccAPPSdb.execute.management.commands.runplan._clear_one_shot_local_reschedule', return_value=True) as clear:
            result = clear_one_shot_local_reschedule('scenario9', task_id)
            return result, clear.call_count, database.cursor.return_value.__enter__.return_value.execute.call_args

    def test_old_task_leaves_new_task_settings_untouched(self):
        result, calls, lock = self.run_cleanup('202', 201)
        self.assertFalse(result)
        self.assertEqual(calls, 0)
        self.assertEqual(lock.args[1], ['ccapps.local_reschedule'])

    def test_owner_cleans_its_own_settings(self):
        result, calls, _ = self.run_cleanup('202', 202)
        self.assertTrue(result)
        self.assertEqual(calls, 1)

    def test_legacy_trigger_without_owner_still_cleans(self):
        result, calls, _ = self.run_cleanup('', 202)
        self.assertTrue(result)
        self.assertEqual(calls, 1)
