"""Replenishment calendars decide which days an order may be released.

An open weekday has calendar value 1. Every other day uses the calendar
default of 0, which the solver treats as closed. In distribution planning,
the native policy reads these weekdays as review days; they do not change
the supplier's working calendar or the elapsed replenishment lead time.
A stock point without an assignment can be replenished on any day.
"""

from datetime import timedelta
from decimal import Decimal

WEEKDAYS = (
    ("monday", "周一"),
    ("tuesday", "周二"),
    ("wednesday", "周三"),
    ("thursday", "周四"),
    ("friday", "周五"),
    ("saturday", "周六"),
    ("sunday", "周日"),
)
WEEKDAY_KEYS = tuple(key for key, _label in WEEKDAYS)
WEEKDAY_LABELS = dict(WEEKDAYS)
DEFAULT_CALENDAR_NAME = "每天"


def normalize_weekdays(values):
    if not isinstance(values, list) or not values:
        raise ValueError("请至少选择一个补货日")
    if any(day not in WEEKDAY_KEYS for day in values):
        raise ValueError("补货日无效")
    return [day for day in WEEKDAY_KEYS if day in values]


def weekday_text(weekdays):
    return "、".join(WEEKDAY_LABELS[day] for day in weekdays if day in WEEKDAY_LABELS)


def _open_indexes(weekdays):
    indexes = sorted(
        {WEEKDAY_KEYS.index(day) for day in (weekdays or []) if day in WEEKDAY_KEYS}
    )
    return indexes or list(range(7))


def review_gaps(weekdays):
    """Days from each replenishment day to the next, in weekday order.

    Monday and Thursday are 3 then 4. Monday through Friday are 1, 1, 1, 1, 3.
    An empty calendar is open every day, so every gap is 1.
    """
    indexes = _open_indexes(weekdays)
    gaps = [later - earlier for earlier, later in zip(indexes, indexes[1:])]
    gaps.append(indexes[0] + 7 - indexes[-1])
    return gaps


def review_interval_on(weekdays, day):
    """Review interval containing `day`: previous replenishment day to the next."""
    indexes = _open_indexes(weekdays)
    gaps = review_gaps(weekdays)
    start = max(
        (index for index in indexes if index <= day.weekday()),
        default=indexes[-1],
    )
    return gaps[indexes.index(start)]


def review_intervals(database, day):
    """Review interval and gap sequence of each explicitly assigned stock point."""
    from django.db import connections

    if "safetystock_replenishmentassignment" not in connections[database].introspection.table_names():
        return {}
    from .models import ReplenishmentAssignment

    schedules = {}
    for row in ReplenishmentAssignment.objects.using(database).select_related("calendar"):
        gaps = review_gaps(row.calendar.weekdays)
        schedules[row.buffer_id] = (review_interval_on(row.calendar.weekdays, day), gaps)
    return schedules


def calendar_weekdays(database):
    """Name to open weekdays, including the inherited default calendar."""
    from django.db import connections

    if "safetystock_replenishmentcalendar" not in connections[database].introspection.table_names():
        return {DEFAULT_CALENDAR_NAME: list(WEEKDAY_KEYS)}
    from .models import ReplenishmentCalendar

    ensure_default_calendar(database)
    return {
        row.name: row.weekdays
        for row in ReplenishmentCalendar.objects.using(database)
    }


def assignment_map(database):
    from django.db import connections

    if "safetystock_replenishmentassignment" not in connections[database].introspection.table_names():
        return {}
    from .models import ReplenishmentAssignment

    return dict(
        ReplenishmentAssignment.objects.using(database).values_list(
            "buffer_id", "calendar_id"
        )
    )


def ensure_default_calendar(database):
    """Calendar inherited by stock points that have no assignment of their own."""
    from .models import ReplenishmentCalendar

    existing = (
        ReplenishmentCalendar.objects.using(database)
        .filter(pk=DEFAULT_CALENDAR_NAME)
        .first()
    )
    if existing:
        return existing
    return save_calendar(database, DEFAULT_CALENDAR_NAME, list(WEEKDAY_KEYS))


def save_calendar(database, name, weekdays, existing=None):
    from ccAPPSdb.input.models import Calendar, CalendarBucket

    from .models import ReplenishmentCalendar

    weekdays = normalize_weekdays(weekdays)
    if existing is None:
        if ReplenishmentCalendar.objects.using(database).filter(pk=name).exists():
            raise ValueError("补货日历名称已存在")
        if Calendar.objects.using(database).filter(pk=name).exists():
            raise ValueError("已有同名日历，请换一个名称")
        calendar = Calendar(
            name=name,
            category="补货日历",
            defaultvalue=Decimal("0"),
            description="补货审查日历：开放日检查库存并发起补货",
        )
        calendar.save(using=database)
        existing = ReplenishmentCalendar(name=name, calendar=calendar)
    else:
        calendar = existing.calendar
        calendar.category = "补货日历"
        calendar.defaultvalue = Decimal("0")
        calendar.save(using=database)
    CalendarBucket.objects.using(database).filter(calendar=calendar).delete()
    bucket = CalendarBucket(calendar=calendar, value=Decimal("1"), priority=0)
    selected = set(weekdays)
    for day in WEEKDAY_KEYS:
        setattr(bucket, day, day in selected)
    bucket.save(using=database)
    existing.weekdays = weekdays
    existing.save(using=database)
    return existing


def delete_calendar(database, calendar):
    from ccAPPSdb.input.models import CalendarBucket

    from .models import ReplenishmentAssignment

    if calendar.name == DEFAULT_CALENDAR_NAME:
        raise ValueError("默认日历「每天」供未指定的库存点继承，不能删除")
    if (
        ReplenishmentAssignment.objects.using(database)
        .filter(calendar=calendar)
        .exists()
    ):
        raise ValueError("还有库存点使用这个补货日历，请先取消指定")
    stored = calendar.calendar
    CalendarBucket.objects.using(database).filter(calendar=stored).delete()
    calendar.delete(using=database)
    stored.delete(using=database)


def solver_buffer_name(item, location, batch, item_type):
    if batch and item_type == "make to order":
        return f"{item} @ {batch} @ {location}"
    return f"{item} @ {location}"


def attach_calendar(operation, calendar, weekdays):
    """Set review weekdays without changing operation availability.

    Alternate replenishment routes receive it on each child. Manufacturing
    operations are left unchanged.
    """
    kind = type(operation).__name__
    if kind == "operation_alternate":
        for child in operation.suboperations:
            attach_calendar(child.operation, calendar, weekdays)
        return
    if kind in ("operation_itemsupplier", "operation_itemdistribution"):
        # Sunday is bit 0, matching the native date representation.
        operation.inventory_review_weekdays = sum(
            1 << ((WEEKDAY_KEYS.index(day) + 1) % 7)
            for day in normalize_weekdays(weekdays)
        )


def levels_on(result, weekdays, day, cache):
    """Targets in force on one day, for the balance chart."""
    from .policy import calculate

    _, _, mean, deviation = demand_periods(result, day, day + timedelta(seconds=1))[0]
    key = (mean, deviation, review_interval_on(weekdays, day))
    if key not in cache:
        cache[key] = calculate(
            mean, deviation, result.leadtime_days,
            float(result.buffer.item.cost or 0), result.details["params"],
            review_days=key[2],
        )
    return cache[key]


def demand_periods(result, start, end):
    """(start, end, mean, deviation) pieces of the forecast profile in [start, end)."""
    from datetime import datetime

    points = sorted(
        (datetime.fromisoformat(row["start"]), float(row["mean"]), float(row["deviation"]))
        for row in result.details.get("mean_profile") or []
    )
    base = (float(result.mean), float(result.deviation))
    pieces, cursor, level = [], start, base
    for when, mean, deviation in points:
        if when <= cursor:
            level = (mean, deviation)
            continue
        if when >= end:
            break
        pieces.append((cursor, when, *level))
        cursor, level = when, (mean, deviation)
    pieces.append((cursor, end, *level))
    return pieces


def target_segments(result, weekdays, current):
    """Dated MRP targets: forecast months crossed with unequal review gaps.

    Returns [(start, end, weekday mask, levels)] for the target horizon and the
    levels that stay in force after it.
    """
    from .policy import calculate

    end = current + timedelta(days=result.details["mrp_target_days"])
    masks = {}
    for offset in range(7):
        day = current + timedelta(days=offset)
        gap = review_interval_on(weekdays, day)
        masks[gap] = masks.get(gap, 0) | (1 << ((day.weekday() + 1) % 7))
    cache = {}

    def levels(mean, deviation, gap):
        key = (mean, deviation, gap)
        if key not in cache:
            cache[key] = calculate(
                mean, deviation, result.leadtime_days,
                float(result.buffer.item.cost or 0), result.details["params"],
                review_days=gap,
            )
        return cache[key]

    segments = [
        (first, last, mask, levels(mean, deviation, gap))
        for first, last, mean, deviation in demand_periods(result, current, end)
        for gap, mask in masks.items()
    ]
    _, _, mean, deviation = demand_periods(result, end, end + timedelta(days=1))[-1]
    tail = levels(mean, deviation, review_interval_on(weekdays, end - timedelta(seconds=1)))
    return segments, tail


def attach_mrp_targets(target, result, weekdays, current):
    """Time-phase MRP targets by forecast month and unequal weekly review gaps."""
    import ccAPPS

    if (
        not result
        or result.asof != current
        or not result.details.get("applied")
        or result.details.get("replenishment_strategy") != "mrp"
        or target.minimum_calendar
        or target.maximum_calendar
        or result.details.get("mrp_target_days", 0) <= 0
        or (
            len(set(review_gaps(weekdays))) == 1
            and not result.details.get("mean_profile")
        )
    ):
        return

    segments, tail = target_segments(result, weekdays, current)
    for field, key in (("minimum_calendar", "little_s"), ("maximum_calendar", "big_s")):
        values = {row[3][key] for row in segments} | {tail[key]}
        if len(values) == 1:
            continue
        calendar = ccAPPS.calendar(
            name=f"MRP {key} for buffer {result.buffer_id}", action="A", default=0
        )
        # The engine identifies buckets by range and priority, not weekday.
        # Ranges never overlap across months, and masks never overlap within one.
        for first, last, mask, row in segments:
            gap = row["review_days"]
            ccAPPS.bucket(
                calendar=calendar, start=first, end=last,
                priority=int(gap) if gap == int(gap) else 0, days=mask, value=row[key],
            )
        ccAPPS.bucket(calendar=calendar, start=segments[-1][1], value=tail[key])
        setattr(target, field, calendar)


def attach_inventory_targets(target, result, weekdays, current, override=True):
    """Install the policy's s/S on one in-memory buffer, never on master data."""
    details = result.details or {}
    if (
        not details.get("applied")
        or details.get("replenishment_strategy") != "mrp"
        or target.minimum_calendar
        or target.maximum_calendar
    ):
        return False
    if not override and (float(target.minimum or 0) > 0 or float(target.maximum or 0) > 0):
        return False
    target.minimum = float(details["little_s"])
    target.maximum = float(details["big_s"])
    attach_mrp_targets(target, result, weekdays, current)
    return True


def apply_inventory_targets(database):
    """MRP stock targets from inventory management, applied to this plan only."""
    import logging

    import ccAPPS
    from django.db import connections

    from ccAPPSdb.common.models import Parameter
    from .models import InventoryResult

    tables = connections[database].introspection.table_names()
    if "safetystock_inventoryresult" not in tables:
        return 0
    logger = logging.getLogger(__name__)
    override = bool(
        float(Parameter.getValue("inventoryplanning.override", database, "1"))
    )
    weekdays_by_name = calendar_weekdays(database)
    assigned = assignment_map(database)
    default = weekdays_by_name.get(DEFAULT_CALENDAR_NAME) or list(WEEKDAY_KEYS)
    current = ccAPPS.settings.current
    results = (
        InventoryResult.objects.using(database)
        .filter(details__applied=True, details__replenishment_strategy="mrp")
        .select_related("buffer__item")
    )
    applied = 0
    for result in results:
        buffer = result.buffer
        if buffer.batch or buffer.minimum_calendar_id or buffer.maximum_calendar_id:
            continue
        if not override and (
            float(buffer.minimum or 0) > 0 or float(buffer.maximum or 0) > 0
        ):
            continue
        name = solver_buffer_name(
            buffer.item_id, buffer.location_id, buffer.batch, buffer.item.type
        )
        try:
            target = ccAPPS.buffer(name=name, action="C")
        except ccAPPS.DataException:
            continue
        weekdays = weekdays_by_name.get(assigned.get(buffer.pk)) or default
        applied += attach_inventory_targets(
            target, result, weekdays, current, override=override
        )
    logger.info("Applied inventory targets to %s MRP stock points", applied)
    return applied


def apply_replenishment_calendars(database):
    """Attach saved calendars to the in-memory replenishment operations."""
    import logging
    import os

    from ccAPPSdb.common.models import Parameter

    # The C++ distribution policy already reads review weekdays directly.
    # Installing them as operation availability would incorrectly stop work
    # between review days and overwrite existing supplier availability.
    solver = os.environ.get(
        "CCAPPS_SOLVER", Parameter.getValue("plan.solver", database, "heuristic")
    )
    if solver == "distribution":
        return 0

    import ccAPPS
    from django.db import connections

    from .models import ReplenishmentAssignment

    tables = connections[database].introspection.table_names()
    if "safetystock_replenishmentassignment" not in tables:
        return 0

    logger = logging.getLogger(__name__)
    rows = ReplenishmentAssignment.objects.using(database).select_related(
        "buffer__item", "calendar"
    )
    attached = 0
    for row in rows:
        buffer = row.buffer
        name = solver_buffer_name(
            buffer.item_id,
            buffer.location_id,
            buffer.batch,
            buffer.item.type,
        )
        try:
            target = ccAPPS.buffer(name=name, action="C")
            calendar = ccAPPS.calendar(name=row.calendar_id, action="C")
            attach_calendar(target.producing, calendar, row.calendar.weekdays)
            attached += 1
        except Exception as exc:
            logger.error("补货日历 %s 未能应用到 %s：%s", row.calendar_id, name, exc)
            raise
    logger.info("Applied replenishment calendars to %s stock points", attached)
    return attached
