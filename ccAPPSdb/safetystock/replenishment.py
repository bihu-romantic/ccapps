"""Replenishment calendars decide which days an order may be released.

An open weekday has calendar value 1. Every other day uses the calendar
default of 0, which the solver treats as closed. In distribution planning,
the native policy reads these weekdays as review days; they do not change
the supplier's working calendar or the elapsed replenishment lead time.
A stock point without an assignment can be replenished on any day.
"""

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

    if "safetystock_replenishmentassignment" not in connections[database].introspection.table_names():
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
