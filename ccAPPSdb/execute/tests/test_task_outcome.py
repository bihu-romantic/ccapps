import json
import unittest
from ccAPPSdb.common.commands import planning_failure_message, planning_success_status


class PlanningOutcomeTests(unittest.TestCase):
    def test_rejected_outcome_survives_outer_exit_error(self):
        original='local_outcome='+json.dumps({'status':False,'incomplete':1,'solver':'fas'})
        first=planning_failure_message(original,RuntimeError('订单无法满足'))
        final=planning_failure_message(first,RuntimeError('Failed with exit code 1'))
        outcome=json.loads(final[len('local_outcome='):])
        self.assertFalse(outcome['status'])
        self.assertEqual(outcome['incomplete'],1)
        self.assertEqual(outcome['error'],'订单无法满足')
        self.assertEqual(planning_success_status(final)[0],'Failed')

    def test_export_failure_cannot_leave_successful_outcome(self):
        original='local_outcome='+json.dumps({'status':True,'solver':'mrp'})
        result=planning_failure_message(original,RuntimeError('导出失败'))
        self.assertEqual(planning_success_status(result)[0],'Failed')

    def test_non_reschedule_task_keeps_plain_error(self):
        self.assertEqual(planning_failure_message('正在载入',RuntimeError('载入失败')),'载入失败')

    def test_success_keeps_per_task_result(self):
        original='local_outcome='+json.dumps({'status':True,'solver':'fas'})
        self.assertEqual(planning_success_status(original),('Done',original))
