"""Integration checks against scenario2, fully rolled back after every test."""
import json
import unittest
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.test import RequestFactory
from ccAPPSdb.common.models import User
from ccAPPSdb.input.models import Buffer
from ccAPPSdb.safetystock.management_api import inventory_manage
from ccAPPSdb.safetystock.models import Segment, BusinessRule, InventoryPolicy, InventoryResult


class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.atomic = transaction.atomic(using="scenario2")
        self.atomic.__enter__()
        self.user = User.objects.using("scenario2").get(username="admin")
        self.rule = BusinessRule.objects.using("scenario2").get(rule="service_level")

    def tearDown(self):
        transaction.set_rollback(True, using="scenario2")
        self.atomic.__exit__(None, None, None)

    def request(self, body):
        request = RequestFactory().post("/inventory/manage/", data=json.dumps(body), content_type="application/json")
        request.database = "scenario2"
        request.user = self.user
        return inventory_manage(request)

    def snapshot(self):
        return (list(Buffer.objects.using("scenario2").order_by("id").values()),
                list(InventoryResult.objects.using("scenario2").order_by("buffer_id").values()),
                list(Segment.objects.using("scenario2").order_by("name").values()),
                list(BusinessRule.objects.using("scenario2").order_by("id").values()))

    def test_preview_rolls_back_all_tables(self):
        before = self.snapshot()
        response = self.request({"entity":"rule", "mode":"preview", "id":self.rule.pk,
            "revision":self.rule.lastmodified.isoformat(), "data":{
                "segment":self.rule.segment_id, "rule":"service_level", "value":99, "priority":0}})
        self.assertEqual(response.status_code, 200)
        result = json.loads(response.content)
        self.assertEqual(result["member_count"], 6)
        self.assertEqual(result["changed_count"], 6)
        self.assertFalse(result["saved"])
        self.assertEqual(before, self.snapshot())

    def test_stale_edit_is_rejected_without_writes(self):
        before = self.snapshot()
        response = self.request({"entity":"rule", "mode":"save", "id":self.rule.pk,
            "revision":"stale", "data":{}})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(before, self.snapshot())

    def test_segment_query_is_validated(self):
        response = self.request({"entity":"segment", "mode":"save", "data":{
            "name":"TEST_bad", "query":"item.cost=20; drop table item"}})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Segment.objects.using("scenario2").filter(pk="TEST_bad").exists())

    def test_save_and_delete_override_do_not_apply_targets(self):
        buffer = Buffer.objects.using("scenario2").first()
        before = (buffer.minimum, buffer.maximum, buffer.onhand)
        response = self.request({"entity":"override", "mode":"save", "data":{
            "buffer":buffer.pk, "overrides":{"ss_min_qty":123,"ss_max_qty":123}}})
        self.assertEqual(response.status_code, 200)
        override = InventoryPolicy.objects.using("scenario2").get(buffer_id=buffer.pk)
        self.assertEqual(InventoryResult.objects.using("scenario2").get(buffer_id=buffer.pk).ss,123)
        response = self.request({"entity":"override", "mode":"delete", "id":override.pk,
            "revision":override.lastmodified.isoformat()})
        self.assertEqual(response.status_code,200)
        self.assertFalse(InventoryPolicy.objects.using("scenario2").filter(pk=override.pk).exists())
        buffer.refresh_from_db(using="scenario2")
        self.assertEqual(before,(buffer.minimum,buffer.maximum,buffer.onhand))

    def test_read_only_staff_cannot_modify_policy(self):
        from types import SimpleNamespace
        self.user=SimpleNamespace(is_active=True,is_staff=True,
            has_perm=lambda permission: permission=="safetystock.view_inventoryresult")
        with self.assertRaises(PermissionDenied):
            self.request({"entity":"segment","mode":"save","data":{}})

    def test_group_rule_override_chain(self):
        """Exercise the actual editing endpoint and native calculation together."""
        from ccAPPSdb.safetystock.management_api import policy_rows

        buffer = Buffer.objects.using("scenario2").exclude(type="infinite").first()
        InventoryPolicy.objects.using("scenario2").filter(buffer=buffer).delete()
        quoted = lambda value: str(value).replace("'", "''")
        name = "TEST_rule_chain"
        query = "item.name='%s' AND location.name='%s'" % (
            quoted(buffer.item_id), quoted(buffer.location_id))

        def save(entity, data, obj=None, mode="save"):
            body = {"entity": entity, "mode": mode, "data": data}
            if obj is not None:
                obj.refresh_from_db(using="scenario2")
                body.update(id=obj.pk, revision=obj.lastmodified.isoformat())
            response = self.request(body)
            self.assertEqual(response.status_code, 200, response.content)
            return json.loads(response.content)

        def result():
            return InventoryResult.objects.using("scenario2").get(buffer=buffer)

        save("segment", {"name": name, "query": query})
        self.assertEqual(Segment.objects.using("scenario2").get(pk=name).sku_count, 1)
        for key in ("ss_min_qty", "ss_max_qty"):
            save("rule", {"segment": name, "rule": key, "value": 17,
                          "priority": -99999})
        self.assertEqual(result().ss, 17)
        self.assertIn(name, result().details["segments"])

        # Smaller priority wins; equal priority falls back to the earlier ID.
        for value, priority in ((23, -99998), (29, -99999)):
            save("rule", {"segment": name, "rule": "service_level",
                          "value": 90 + value / 10, "priority": priority})
        self.assertEqual(result().details["params"]["service_level"], 92.9)
        save("rule", {"segment": name, "rule": "service_level",
                      "value": 99, "priority": -99999})
        self.assertEqual(result().details["params"]["service_level"], 92.9)

        before = {r.buffer_id: r.ss for r in InventoryResult.objects.using("scenario2")}
        save("override", {"buffer": buffer.pk,
                           "overrides": {"ss_min_qty": 31, "ss_max_qty": 31}})
        self.assertEqual(result().ss, 31)
        self.assertEqual(result().details["sources"]["ss_min_qty"], "单品覆盖")
        self.assertEqual(before, {r.buffer_id: (17 if r.buffer_id == buffer.pk else r.ss)
                                for r in InventoryResult.objects.using("scenario2")})
        row = next(r for r in policy_rows("scenario2") if r["buffer"] == buffer.pk)
        self.assertEqual(row["inherited"]["ss_min_qty"], 17)
        self.assertEqual(row["overrides"]["ss_min_qty"], 31)

        override = InventoryPolicy.objects.using("scenario2").get(buffer=buffer)
        save("override", {"buffer": buffer.pk, "overrides": {}}, override)
        self.assertEqual(result().ss, 17)
        save("override", {}, override, mode="delete")
        self.assertEqual(result().ss, 17)
        group = Segment.objects.using("scenario2").get(pk=name)
        save("segment", {}, group, mode="delete")
        self.assertFalse(BusinessRule.objects.using("scenario2").filter(segment_id=name).exists())
        self.assertNotIn(name, result().details["segments"])
