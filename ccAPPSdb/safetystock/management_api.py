"""Scenario-scoped policy editing and rollback-only impact previews."""

import json
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from ccAPPSdb.common.models import Parameter
from ccAPPSdb.input.models import Buffer
from .inventory import compute_inventory
from .models import (
    Segment,
    BusinessRule,
    InventoryPolicy,
    InventoryResult,
    ReplenishmentCalendar,
    ReplenishmentAssignment,
)
from .replenishment import (
    DEFAULT_CALENDAR_NAME,
    delete_calendar,
    ensure_default_calendar,
    review_gaps,
    save_calendar,
    weekday_text,
)
from .policy import DEFAULTS, compile_segment, matches, validate_parameters


def policy_rows(database):
    """One row per stock point: inherited parameter, then any typed override."""
    inherited = dict(DEFAULTS)
    inherited["fixed_order_cost"] = float(
        Parameter.getValue("inventoryplanning.fixed_order_cost", database, "20")
    )
    inherited["holding_cost"] = float(
        Parameter.getValue("inventoryplanning.holding_cost", database, "0.05")
    )
    inherited["service_level"] = float(
        Parameter.getValue("inventoryplanning.service_level", database, "95")
    )
    compiled = {
        segment.pk: compile_segment(segment.query)
        for segment in Segment.objects.using(database).order_by("name")
    }
    rules = list(BusinessRule.objects.using(database).order_by("priority", "id"))
    policies = {
        policy.buffer_id: policy
        for policy in InventoryPolicy.objects.using(database).all()
    }
    rows = []
    for buffer in (
        Buffer.objects.using(database)
        .exclude(type="infinite")
        .select_related("item", "location")
        .order_by("item_id", "location_id")
    ):
        attrs = {}
        for entity in ("item", "location"):
            obj = getattr(buffer, entity)
            for field in ("name", "category", "subcategory", "cost", "description"):
                attrs[f"{entity}.{field}"] = getattr(obj, field, None)
        groups = {
            name for name, clauses in compiled.items() if matches(clauses, attrs)
        }
        params, sources, selected = dict(inherited), {}, set()
        for rule in rules:
            if rule.segment_id in groups and rule.rule not in selected:
                params[rule.rule] = rule.value
                sources[rule.rule] = rule.segment_id
                selected.add(rule.rule)
        policy = policies.get(buffer.pk)
        rows.append(
            {
                "buffer": buffer.pk,
                "item": buffer.item_id,
                "location": buffer.location_id,
                "inherited": {
                    key: None if value is None else float(value)
                    for key, value in params.items()
                },
                "sources": sources,
                "overrides": policy.overrides if policy else {},
                "id": policy.pk if policy else None,
                "revision": policy.lastmodified.isoformat() if policy else None,
            }
        )
    return rows


def management_data(database, user):
    segments = []
    for segment in Segment.objects.using(database).order_by("name"):
        segments.append(
            {
                "id": segment.pk,
                "name": segment.name,
                "description": segment.description,
                "query": segment.query,
                "count": segment.sku_count,
                "revision": segment.lastmodified.isoformat(),
                "conditions": [
                    {"field": k, "op": op, "value": value}
                    for k, op, value in compile_segment(segment.query)
                ],
            }
        )
    rules = [
        {
            "id": rule.pk,
            "segment": rule.segment_id,
            "rule": rule.rule,
            "value": rule.value,
            "priority": rule.priority,
            "description": rule.description,
            "revision": rule.lastmodified.isoformat(),
        }
        for rule in BusinessRule.objects.using(database).order_by("priority", "id")
    ]
    overrides = [
        {
            "id": p.pk,
            "buffer": p.buffer_id,
            "item": p.buffer.item_id,
            "location": p.buffer.location_id,
            "overrides": p.overrides,
            "revision": p.lastmodified.isoformat(),
        }
        for p in InventoryPolicy.objects.using(database).select_related("buffer")
    ]
    permissions = {
        entity: {
            action: user.has_perm(f"safetystock.{action}_{model}")
            for action in ("add", "change", "delete")
        }
        for entity, model in (
            ("segment", "segment"),
            ("rule", "businessrule"),
            ("override", "inventorypolicy"),
            ("calendar", "replenishmentcalendar"),
            ("assignment", "replenishmentassignment"),
        )
    }
    return {
        "segments": segments,
        "rules": rules,
        "overrides": overrides,
        "policies": policy_rows(database),
        "calendars": _calendar_rows(database),
        "assignments": [
            {
                "id": row.buffer_id,
                "buffer": row.buffer_id,
                "item": row.buffer.item_id,
                "location": row.buffer.location_id,
                "calendar": row.calendar_id,
                "days": weekday_text(row.calendar.weekdays),
                "review_gaps": review_gaps(row.calendar.weekdays),
                "revision": row.lastmodified.isoformat(),
            }
            for row in ReplenishmentAssignment.objects.using(database)
            .select_related("buffer", "calendar")
            .order_by("buffer__item_id", "buffer__location_id")
        ],
        "permissions": permissions,
    }


def _calendar_rows(database):
    ensure_default_calendar(database)
    assigned = ReplenishmentAssignment.objects.using(database).count()
    stock_points = Buffer.objects.using(database).exclude(type="infinite").count()
    inherited = max(0, stock_points - assigned)
    rows = []
    for calendar in ReplenishmentCalendar.objects.using(database).order_by("name"):
        default = calendar.name == DEFAULT_CALENDAR_NAME
        rows.append(
            {
                "id": calendar.pk,
                "name": calendar.name,
                "weekdays": calendar.weekdays,
                "days": weekday_text(calendar.weekdays),
                "review_gaps": review_gaps(calendar.weekdays),
                "count": ReplenishmentAssignment.objects.using(database)
                .filter(calendar_id=calendar.pk)
                .count(),
                "inherited": inherited if default else 0,
                "default": default,
                "revision": calendar.lastmodified.isoformat(),
            }
        )
    return rows


def edit_entity(database, entity, identifier, values, revision, delete=False):
    models = {
        "segment": Segment,
        "rule": BusinessRule,
        "override": InventoryPolicy,
        "calendar": ReplenishmentCalendar,
        "assignment": ReplenishmentAssignment,
    }
    cls = models[entity]
    if identifier is not None:
        obj = cls.objects.using(database).select_for_update().get(pk=identifier)
        if revision != obj.lastmodified.isoformat():
            raise ValueError("此记录已被其他操作修改，请刷新页面后重试")
    else:
        if delete:
            raise ValueError("请选择要删除的记录")
        obj = cls()
    if delete:
        if entity == "calendar":
            delete_calendar(database, obj)
        else:
            obj.delete(using=database)
        return None
    if entity == "segment":
        name = str(values.get("name", "")).strip()
        if not name or len(name) > 200:
            raise ValueError("分组名称必填，最多200个字符")
        if identifier is not None and name != identifier:
            raise ValueError("编辑时不支持重命名分组，请新建分组")
        if (
            identifier is None
            and Segment.objects.using(database).filter(pk=name).exists()
        ):
            raise ValueError("分组名称已存在")
        query = values.get("query", "")
        if not isinstance(query, str) or len(query) > 4000:
            raise ValueError("分组条件无效或过长")
        compile_segment(query)
        obj.name, obj.query = name, query
        obj.description = str(values.get("description", ""))[:2000]
    elif entity == "rule":
        segment = str(values.get("segment", ""))
        if not Segment.objects.using(database).filter(pk=segment).exists():
            raise ValueError("请选择有效分组")
        rule, value = str(values.get("rule", "")), float(values.get("value"))
        validate_parameters({rule: value})
        priority = int(values.get("priority", 0))
        if float(values.get("priority", 0)) != priority:
            raise ValueError("优先级必须是整数")
        if priority < -100000 or priority > 100000:
            raise ValueError("优先级超出范围")
        obj.segment_id, obj.rule, obj.value, obj.priority = (
            segment,
            rule,
            value,
            priority,
        )
        obj.description = str(values.get("description", ""))[:2000]
    elif entity == "calendar":
        name = str(values.get("name", "")).strip()
        if not name or len(name) > 200:
            raise ValueError("日历名称必填，最多200个字符")
        if identifier is not None and name != identifier:
            raise ValueError("编辑时不支持重命名日历，请新建日历")
        return save_calendar(
            database, name, values.get("weekdays"), existing=obj if identifier else None
        )
    elif entity == "assignment":
        buffer_id = int(identifier if identifier is not None else values.get("buffer"))
        if (
            not Buffer.objects.using(database)
            .filter(pk=buffer_id)
            .exclude(type="infinite")
            .exists()
        ):
            raise ValueError("请选择有效库存点")
        calendar_name = str(values.get("calendar", "")).strip()
        if not ReplenishmentCalendar.objects.using(database).filter(pk=calendar_name).exists():
            raise ValueError("请选择补货日历")
        if (
            identifier is None
            and ReplenishmentAssignment.objects.using(database)
            .filter(buffer_id=buffer_id)
            .exists()
        ):
            raise ValueError("此库存点已有补货日历，请编辑现有指定")
        obj.buffer_id = buffer_id
        obj.calendar_id = calendar_name
    else:
        buffer_id = int(values.get("buffer"))
        if (
            not Buffer.objects.using(database)
            .filter(pk=buffer_id)
            .exclude(type="infinite")
            .exists()
        ):
            raise ValueError("请选择有效库存点")
        if (
            InventoryPolicy.objects.using(database)
            .filter(buffer_id=buffer_id)
            .exclude(pk=obj.pk)
            .exists()
        ):
            raise ValueError("此库存点已有单品覆盖，请编辑现有记录")
        overrides = values.get("overrides", {})
        validate_parameters(overrides)
        obj.buffer_id, obj.overrides = buffer_id, overrides
    obj.save(using=database)
    return obj


def _calendar_message(entity, mode, obj):
    if mode == "preview":
        return "试算不会保存。补货日历只决定下次供应计划的下单日，不改变安全库存。"
    if mode == "delete":
        return "已删除。没有指定补货日历的库存点，每天都可以补货。"
    if entity == "calendar":
        return f"已保存补货日历「{obj.name}」。下次生成供应计划时，只在{weekday_text(obj.weekdays)}补货。"
    return "已指定补货日历。下次生成供应计划时按该日历决定补货日期。"


def impact(database, before, segment):
    changes, members = [], []
    ss_value_change, roq_value_change = 0.0, 0.0
    for row in InventoryResult.objects.using(database).select_related("buffer__item"):
        old = before.get(row.buffer_id)
        if segment in row.details["segments"]:
            members.append(
                {"item": row.buffer.item_id, "location": row.buffer.location_id}
            )
        if old and (
            abs(old["ss"] - row.ss) > 0.000001
            or abs(old["roq"] - row.roq) > 0.000001
            or old["params"] != row.details["params"]
        ):
            cost = float(row.buffer.item.cost or 0)
            ss_value_change += (row.ss - old["ss"]) * cost
            roq_value_change += (row.roq - old["roq"]) * cost
            changes.append(
                {
                    "item": row.buffer.item_id,
                    "location": row.buffer.location_id,
                    "before_ss": old["ss"],
                    "after_ss": row.ss,
                    "before_roq": old["roq"],
                    "after_roq": row.roq,
                }
            )
    return {
        "changes": changes[:100],
        "changed_count": len(changes),
        "members": members[:100],
        "member_count": len(members),
        "ss_value_change": round(ss_value_change, 2),
        "roq_value_change": round(roq_value_change, 2),
    }


@staff_member_required
@require_POST
def inventory_manage(request):
    if not request.user.has_perm("safetystock.view_inventoryresult"):
        raise PermissionDenied
    try:
        body = json.loads(request.body)
        if not isinstance(body, dict):
            raise ValueError("请求必须是JSON对象")
        entity, mode = body.get("entity"), body.get("mode")
        if entity not in (
            "segment",
            "rule",
            "override",
            "calendar",
            "assignment",
        ) or mode not in (
            "preview",
            "save",
            "delete",
        ):
            raise ValueError("无效的管理操作")
        identifier = body.get("id")
        model = {
            "segment": "segment",
            "rule": "businessrule",
            "override": "inventorypolicy",
            "calendar": "replenishmentcalendar",
            "assignment": "replenishmentassignment",
        }[entity]
        action = (
            "delete"
            if mode == "delete"
            else ("change" if identifier is not None else "add")
        )
        if not request.user.has_perm(f"safetystock.{action}_{model}"):
            raise PermissionDenied
        values = body.get("data", {})
        if not isinstance(values, dict):
            raise ValueError("编辑内容必须是对象")
        database = request.database
        with transaction.atomic(using=database):
            if entity in ("calendar", "assignment"):
                obj = edit_entity(
                    database,
                    entity,
                    identifier,
                    values,
                    body.get("revision"),
                    mode == "delete",
                )
                if mode == "preview":
                    transaction.set_rollback(True, using=database)
                return JsonResponse(
                    {
                        "changes": [],
                        "changed_count": 0,
                        "members": [],
                        "member_count": 0,
                        "ss_value_change": 0,
                        "roq_value_change": 0,
                        "saved": mode != "preview",
                        "calendar": True,
                        "message": _calendar_message(entity, mode, obj),
                    }
                )
            # Preview both sides with the same current inputs, not stale results.
            compute_inventory(database)
            before = {
                r.buffer_id: {"ss": r.ss, "roq": r.roq, "params": r.details["params"]}
                for r in InventoryResult.objects.using(database)
            }
            obj = edit_entity(
                database,
                entity,
                identifier,
                values,
                body.get("revision"),
                mode == "delete",
            )
            compute_inventory(database)
            segment = (
                obj.pk
                if entity == "segment" and obj
                else (obj.segment_id if entity == "rule" and obj else None)
            )
            result = impact(database, before, segment)
            result["saved"] = mode != "preview"
            result["message"] = (
                "试算完成，尚未保存"
                if mode == "preview"
                else "已保存政策并更新计算结果；实物库存目标尚未应用"
            )
            if mode == "preview":
                transaction.set_rollback(True, using=database)
        return JsonResponse(result)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "记录冲突，请刷新页面后重试"}, status=409)
    except (
        Segment.DoesNotExist,
        BusinessRule.DoesNotExist,
        InventoryPolicy.DoesNotExist,
        ReplenishmentCalendar.DoesNotExist,
        ReplenishmentAssignment.DoesNotExist,
    ):
        return JsonResponse({"error": "记录已不存在，请刷新页面"}, status=404)
