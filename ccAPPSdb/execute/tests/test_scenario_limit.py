"""A full numbered-scenario quota must reject before any configuration write."""

import unittest
from unittest.mock import patch

from django.test import override_settings

from ccAPPSdb.execute.utils import updateScenarioCount


class ScenarioLimitTests(unittest.TestCase):
    @override_settings(MAX_NUMBER_OF_SCENARIOS=10)
    def test_ten_numbered_scenarios_reject_addition_before_writing(self):
        for numbered in (10, 11):
            with (
                self.subTest(numbered=numbered),
                patch("ccAPPSdb.execute.utils.Scenario.objects") as objects,
                patch("builtins.open") as file_open,
            ):
                queryset = objects.using.return_value
                queryset.count.return_value = numbered + 1
                queryset.exclude.return_value.count.return_value = numbered
                self.assertEqual(updateScenarioCount(addition=True), 2)
                queryset.exclude.assert_called_once_with(name="default")
                file_open.assert_not_called()

    @override_settings(MAX_NUMBER_OF_SCENARIOS=10, CCAPPS_CONFIGDIR="/unused")
    def test_nine_numbered_scenarios_have_one_slot(self):
        with (
            patch("ccAPPSdb.execute.utils.Scenario.objects") as objects,
            patch(
                "builtins.open", side_effect=FileNotFoundError("configuration fixture")
            ) as file_open,
        ):
            queryset = objects.using.return_value
            queryset.count.return_value = 10
            queryset.exclude.return_value.count.return_value = 9
            # The quota permits this request to reach configuration handling.
            with self.assertRaises(FileNotFoundError):
                updateScenarioCount(addition=True)
            file_open.assert_called_once()
