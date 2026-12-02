import unittest
from types import SimpleNamespace
from unittest.mock import patch
from django.test import RequestFactory
from rest_framework.test import APIRequestFactory, force_authenticate
from .ctp import DeliveryQuoteForm, change_commercial_state, public_result
from .ctp_views import api, page, documents_api
from django.core.exceptions import PermissionDenied


class DeliveryQuoteAPITests(unittest.TestCase):
    def test_view_permission_required(self):
        request = RequestFactory().get("/data/input/quote/")
        request.user = SimpleNamespace(
            is_active=True, is_staff=True, has_perm=lambda permission: False
        )
        with self.assertRaises(PermissionDenied):
            page(request)

    def test_read_only_user_cannot_change_quotes(self):
        user = SimpleNamespace(
            is_authenticated=True,
            has_perm=lambda permission: permission == "input.view_demand",
        )
        for action in (
            "save",
            "inquiry",
            "quote",
            "quote_selected",
            "history_status",
            "reference_history",
            "apply_history_adjustment",
            "inquiry_selected",
            "confirm",
            "cancel",
            "save_terms",
        ):
            request = APIRequestFactory().post(
                "/api/quote/ctp/", {"action": action}, format="json"
            )
            request.database = "scenario2"
            force_authenticate(request, user=user)
            with patch("ccAPPSdb.quote.ctp_views.perform") as perform:
                response = api(request)
                self.assertEqual(response.status_code, 403)
                perform.assert_not_called()

    def test_read_only_user_can_view_selected_price_summary(self):
        user = SimpleNamespace(
            is_authenticated=True,
            has_perm=lambda permission: permission == "input.view_demand",
        )
        request = APIRequestFactory().post(
            "/api/quote/ctp/", {"action": "selected_prices", "ids": []}, format="json"
        )
        request.database = "scenario2"
        force_authenticate(request, user=user)
        with patch(
            "ccAPPSdb.quote.batch.selected_prices", return_value={"total_count": 2}
        ) as summary:
            response = api(request)
            self.assertEqual(response.status_code, 200)
            summary.assert_called_once_with("scenario2", [])

    def test_non_object_post_is_rejected(self):
        user = SimpleNamespace(is_authenticated=True, has_perm=lambda permission: True)
        request = APIRequestFactory().post("/api/quote/ctp/", [], format="json")
        request.database = "scenario2"
        force_authenticate(request, user=user)
        self.assertEqual(api(request).status_code, 400)

    def test_invalid_quantities_rejected(self):
        for quantity in ("0", "-1", "NaN", "Infinity"):
            form = DeliveryQuoteForm(
                {
                    "item": "x",
                    "customer": "x",
                    "location": "x",
                    "quantity": quantity,
                    "due": "2026-11-18T10:00",
                }
            )
            self.assertFalse(form.is_valid(), quantity)
            self.assertIn("quantity", form.errors)


class QuoteStatusAuditTests(unittest.TestCase):
    def test_feedback_state_records_operator_once(self):
        original = {"quote_status": "draft", "total_cost": 100}
        submitted = change_commercial_state(original, "sent", "sales-user")
        self.assertEqual(submitted["submitted_by"], "sales-user")
        self.assertTrue(submitted["submitted_at"])
        self.assertEqual(len(submitted["quote_status_history"]), 1)
        self.assertNotIn("submitted_at", original)
        repeated = change_commercial_state(submitted, "sent", "other-user")
        self.assertEqual(repeated, submitted)
        draft = change_commercial_state(submitted, "draft", "sales-user")
        self.assertEqual(len(draft["quote_status_history"]), 2)
        self.assertEqual(draft["submitted_at"], submitted["submitted_at"])

    def test_old_sent_record_has_no_invented_timestamp(self):
        old = {"quote_status": "sent", "total_cost": 100}
        self.assertEqual(change_commercial_state(old, "sent", "admin"), old)


class InquiryStatusTests(unittest.TestCase):
    def test_inquiry_state_is_independent_of_quote_lifecycle(self):
        from datetime import datetime
        from uuid import uuid4

        for state in ("inquiry", "quoted", "confirmed", "canceled", "linked"):
            row = SimpleNamespace(
                pk=uuid4(),
                name="test",
                item_id="x",
                location_id="x",
                customer_id="x",
                quantity=1,
                due=datetime(2026, 11, 18),
                status=state,
                description="",
                category="",
                subcategory="",
                owner="",
                operation_id=None,
                priority=10,
                minshipment=None,
                maxlateness=None,
                quote_data={},
                quote_enabled=True,
                demand_name="",
                result={},
            )
            self.assertEqual(public_result(row)["inquiry_status"], "pending")
            row.result = {"planned_quantity": 0, "complete": False, "deliveries": []}
            self.assertEqual(public_result(row)["inquiry_status"], "inquired")


class QuotedStatusTests(unittest.TestCase):
    def test_quoted_status_requires_current_non_demo_amount(self):
        from datetime import datetime
        from .models import DeliveryQuote
        for data,expected in [({},False),({'total_cost':None},False),({'total_cost':0},True),
                              ({'total_cost':120},True),({'total_cost':120,'demo':True},False)]:
            row=DeliveryQuote(name='状态测试',item_id='物料',location_id='地点',customer_id='客户',
                              quantity=1,due=datetime(2026,11,29),quote_data=data)
            with self.subTest(data=data):self.assertEqual(public_result(row)['is_quoted'],expected)


class MultiLineQuotePermissionTests(unittest.TestCase):
    def test_readonly_user_cannot_create_document(self):
        user = SimpleNamespace(
            is_authenticated=True,
            has_perm=lambda permission: permission == "input.view_demand",
        )
        request = APIRequestFactory().post(
            "/api/quote/documents/", {"name": "test", "lines": []}, format="json"
        )
        request.database = "scenario2"
        force_authenticate(request, user=user)
        with patch("ccAPPSdb.quote.documents.quote_document") as create:
            response = documents_api(request)
            self.assertEqual(response.status_code, 403)
            create.assert_not_called()
