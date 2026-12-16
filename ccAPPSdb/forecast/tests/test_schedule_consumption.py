"""Scheduling must not resize the saved forecast supply plan."""
from unittest.mock import patch
from django.test import SimpleTestCase
from ccAPPSdb.forecast.commands import CalculateForecast


class ScheduleConsumptionTests(SimpleTestCase):
    def weight(self, parameters, environment):
        def get(name, database, default=None):
            return parameters.get(name, default)
        with patch.dict('os.environ', environment, clear=True), patch(
            'ccAPPSdb.forecast.commands.Parameter.getValue', side_effect=get
        ):
            return CalculateForecast.getWeight(database='scenario3')

    def test_schedule_only_skips_consumption(self):
        self.assertEqual(self.weight({}, {'CCAPPS_SCHEDULE_ONLY':'1','supply':'1'}), -1)

    def test_local_schedule_skips_consumption(self):
        self.assertEqual(self.weight({'local.reschedule':'1','plan.skip_supply':'1',
                                     'forecast.calendar':'day'}, {'supply':'1'}), -1)

    def test_local_supply_repair_keeps_consumption(self):
        self.assertEqual(self.weight({'local.reschedule':'1','plan.skip_supply':'0',
                                     'forecast.calendar':'day'}, {'supply':'1'}), 1)

    def test_inactive_stale_skip_flag_does_not_disable_forecast(self):
        self.assertEqual(self.weight({'local.reschedule':'0','plan.skip_supply':'1',
                                     'forecast.calendar':'day'}, {'fcst':'1'}), 1)

    def test_legacy_local_schedule_skips_consumption(self):
        self.assertEqual(self.weight({'cp.local_reschedule':'true','cp.local_skip_supply':'true',
                                     'forecast.calendar':'day'}, {'supply':'1'}), -1)

    def test_direct_cp_never_recalculates_forecast(self):
        self.assertEqual(self.weight({'local.reschedule':'1','plan.skip_supply':'0',
                                     'plan.solver':'cp','forecast.calendar':'day'}, {'supply':'1'}), -1)

    def test_supply_then_cp_keeps_forecast_consumption(self):
        # FAS/MRP + scheduler=cp still has a supply stage.
        self.assertEqual(self.weight({'local.reschedule':'1','plan.skip_supply':'0',
                                     'local.scheduler':'cp','forecast.calendar':'day'}, {'supply':'1'}), 1)
