import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from ccAPPSdb.safetystock.inventory import rollup_history
from ccAPPSdb.safetystock.views import dashboard_data


class DashboardDataTests(unittest.TestCase):
    def test_projection_does_not_double_count_opening_stock(self):
        result = SimpleNamespace(
            asof=datetime(2021, 2, 1),
            calculated_at=datetime(2021, 2, 1),
            buffer=SimpleNamespace(
                pk=1,
                item_id="ball",
                location_id="RDC",
                onhand=25,
                item=SimpleNamespace(category="sport", cost=10),
            ),
            leadtime_days=7,
            ss=90,
            roq=300,
            mean=3,
            deviation=2,
            details={"segments": [], "sources": {}, "params": {}, "history_days": 365},
        )
        order = SimpleNamespace(
            reference="po1",
            type="PO",
            status="proposed",
            supplier_id="supplier",
            origin_id=None,
            location_id="RDC",
        )
        flow = SimpleNamespace(
            item_id="ball",
            location_id="RDC",
            operationplan=order,
            flowdate=datetime(2021, 2, 8),
            quantity=100,
        )
        sales, ledger = MagicMock(), MagicMock()
        sales.using.return_value.filter.return_value.exclude.return_value.annotate.return_value.values.return_value.annotate.return_value.order_by.return_value = (
            []
        )
        sales.using.return_value.filter.return_value.values.return_value = []
        sales.using.return_value.exclude.return_value.annotate.return_value.values.return_value.annotate.return_value = (
            []
        )
        ledger.using.return_value.filter.return_value.exclude.return_value.select_related.return_value.order_by.return_value = [
            flow
        ]
        states = {
            ("ball", "RDC"): {
                "inventory_position": 25,
                "risk": "critical",
                "ratio": 25 / 114,
                "little_s": 114,
                "big_s": 414,
                "replenishment_quantity": 389,
                "backlog": 0,
            }
        }
        with (
            patch("ccAPPSdb.safetystock.views.Demand.objects", sales),
            patch("ccAPPSdb.safetystock.views.OperationPlanMaterial.objects", ledger),
            patch(
                "ccAPPSdb.safetystock.views.inventory_position_states",
                return_value=states,
            ),
        ):
            data = dashboard_data("scenario2", [result])
        row = data["rows"][0]
        self.assertEqual(row["projected"], 125)
        self.assertEqual(row["onhand"], 25)
        self.assertEqual(row["risk"], "critical")
        self.assertEqual(row["inventory_position"], 25)
        self.assertEqual(row["pipeline"]["po_proposed"], 100)
        self.assertEqual(row["pipeline"]["po_confirmed"], 0)
        daily={period["start"]:period for period in row["balance"]}
        self.assertEqual(daily["2021-02-07"]["ending"],25)
        self.assertEqual(daily["2021-02-08"]["ending"],125)
        self.assertEqual(row["cover_days"], 8.3)
        self.assertEqual(data["purchases"], 1)
        ledger.using.return_value.filter.return_value.exclude.assert_called_once_with(
            operationplan__type="STCK"
        )
        # The same physical stock is healthy when a firm receipt covers s.
        # This specifically rejects the old min(onhand, projected) coloring.
        order.status = "confirmed"
        states[("ball", "RDC")].update(
            inventory_position=125,
            risk="healthy",
            ratio=125 / 114,
            replenishment_quantity=0,
        )
        with (
            patch("ccAPPSdb.safetystock.views.Demand.objects", sales),
            patch("ccAPPSdb.safetystock.views.OperationPlanMaterial.objects", ledger),
            patch(
                "ccAPPSdb.safetystock.views.inventory_position_states",
                return_value=states,
            ),
        ):
            row = dashboard_data("scenario2", [result])["rows"][0]
        self.assertEqual(row["onhand"], 25)
        self.assertEqual(row["inventory_position"], 125)
        self.assertEqual(row["risk"], "healthy")
        self.assertEqual(row["replenishment_quantity"], 0)

    def test_multiple_material_rows_and_transfer_destination_are_preserved(self):
        result = SimpleNamespace(
            asof=datetime(2021, 2, 1),
            calculated_at=datetime(2021, 2, 1),
            buffer=SimpleNamespace(
                pk=1,
                item_id="ball",
                location_id="RDC",
                onhand=25,
                item=SimpleNamespace(category="sport", cost=10),
            ),
            leadtime_days=7,
            ss=10,
            roq=20,
            mean=3,
            deviation=2,
            details={"segments": [], "sources": {}, "params": {}, "history_days": 365},
        )
        order = SimpleNamespace(
            reference="do1",
            type="DO",
            status="proposed",
            supplier_id="",
            origin_id="SOURCE",
            destination_id="RDC",
            location_id=None,
            remark="推送",
        )
        flows = [
            SimpleNamespace(
                item_id="ball",
                location_id="RDC",
                operationplan=order,
                flowdate=datetime(2021, 2, day),
                quantity=quantity,
            )
            for day, quantity in ((8, 20), (9, 30))
        ]
        ledger = MagicMock()
        ledger.using.return_value.filter.return_value.exclude.return_value.select_related.return_value.order_by.return_value = (
            flows
        )
        with (
            patch("ccAPPSdb.safetystock.views.Demand.objects"),
            patch("ccAPPSdb.safetystock.views.OperationPlanMaterial.objects", ledger),
            patch(
                "ccAPPSdb.safetystock.views.inventory_position_states", return_value={}
            ),
            patch("ccAPPSdb.safetystock.views.detail_context", return_value={}),
            patch("ccAPPSdb.safetystock.views.load_forecast_plans", return_value={}),
            patch("ccAPPSdb.safetystock.views.replenishment_setup", return_value={}),
            patch("ccAPPSdb.safetystock.views.assignment_map", return_value={}),
            patch("ccAPPSdb.safetystock.views.calendar_weekdays", return_value={}),
        ):
            row = dashboard_data("scenario2", [result])["rows"][0]
        self.assertEqual(len(row["orders"]), 2)
        self.assertEqual(sum(order["quantity"] for order in row["orders"]), 50)
        daily={period["start"]:period for period in row["balance"]}
        self.assertEqual(daily["2021-02-08"]["ending"],45)
        self.assertEqual(daily["2021-02-09"]["ending"],75)
        self.assertEqual(daily["2021-02-08"]["transaction_count"],1)
        self.assertEqual(daily["2021-02-09"]["transaction_count"],1)
        self.assertEqual(row["orders"][0]["destination"], "RDC")
        self.assertEqual(row["orders"][0]["remark"], "推送")

    def test_empty_results(self):
        self.assertEqual(dashboard_data("scenario2", [])["rows"], [])

    def test_downstream_demand_rolls_up_to_the_origin(self):
        rolled = rollup_history(
            {
                ("球", "Brussels"): {"2020-02": 47},
                ("球", "Paris"): {"2020-02": 40, "2020-03": 5},
            },
            lambda key: ("球", "RDC") if key[1] != "RDC" else None,
        )
        self.assertEqual(rolled[("球", "Brussels")]["2020-02"], 47)
        self.assertEqual(rolled[("球", "RDC")]["2020-02"], 87)
        self.assertEqual(rolled[("球", "RDC")]["2020-03"], 5)
