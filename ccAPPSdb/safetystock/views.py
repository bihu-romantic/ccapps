from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.db import connections, transaction
from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta
from collections import defaultdict
from ccAPPSdb.common.models import Comment, Parameter
from ccAPPSdb.input.models import Buffer, Demand, OperationPlanMaterial
from django.shortcuts import render
from django.views.decorators.http import require_http_methods, require_POST
from .balance import (build_balance, cover_days, plan_horizon_days,
                      PLAN_HORIZON_PARAMETER, DEFAULT_PLAN_HORIZON)
from .forecastplan import rollup_plans
from .plan_edit import edit_metadata, PERMISSIONS as PLAN_EDIT_PERMISSIONS
from .inventory import (
    compute_inventory,
    distribution_parent,
    replenishment_routes,
    replenishment_setup,
    rollup_history,
)
from .replenishment import (
    DEFAULT_CALENDAR_NAME,
    assignment_map,
    calendar_weekdays,
    review_gaps,
    levels_on,
    review_interval_on,
)
from .models import InventoryResult, Segment, BusinessRule

_NOTE_MODELS = ("buffer", "item", "location")


def _table_names(database):
    with connections[database].cursor() as cursor:
        return set(connections[database].introspection.table_names(cursor))


def _note_text(note):
    return {
        "type": note.type,
        "model": note.content_type.model,
        "object": note.object_repr,
        "comment": note.comment or "",
        "user": note.user.username if note.user_id else "",
        "at": note.lastmodified.isoformat(),
    }


def detail_context(database, results):
    """Master data, forecast buckets, comments and audit notes for the detail tabs."""
    if not results:
        return {}
    tables = _table_names(database)
    notes = defaultdict(lambda: {"comments": [], "history": []})
    if "common_comment" in tables:
        types = {
            row.model: row
            for row in ContentType.objects.using(database).filter(
                app_label="input", model__in=_NOTE_MODELS
            )
        }
        for note in (
            Comment.objects.using(database)
            .filter(content_type__in=types.values())
            .select_related("user", "content_type")
            .order_by("-lastmodified", "-id")
        ):
            notes[(note.content_type.model, str(note.object_pk).strip())][
                "comments" if note.type == "comment" else "history"
            ].append(_note_text(note))
    context = {}
    for result in results:
        buffer = result.buffer
        item = getattr(buffer, "item", None)
        location = getattr(buffer, "location", None)
        key = (buffer.item_id, buffer.location_id)
        related = (
            notes[("buffer", str(buffer.pk))]["comments"]
            + notes[("item", str(buffer.item_id))]["comments"]
            + notes[("location", str(buffer.location_id))]["comments"]
        )
        history = (
            notes[("buffer", str(buffer.pk))]["history"]
            + notes[("item", str(buffer.item_id))]["history"]
            + notes[("location", str(buffer.location_id))]["history"]
        )
        history.append(
            {
                "type": "calculate",
                "model": "inventory",
                "object": "%s @ %s" % key,
                "comment": "重新计算审查期、小 s 和大 S",
                "user": "",
                "at": result.calculated_at.isoformat(),
            }
        )
        history.sort(key=lambda row: row["at"], reverse=True)
        related.sort(key=lambda row: row["at"], reverse=True)
        context[buffer.pk] = {
            "item_description": getattr(item, "description", "") or "",
            "item_subcategory": getattr(item, "subcategory", "") or "",
            "location_description": getattr(location, "description", "") or "",
            "location_category": getattr(location, "category", "") or "",
            "buffer_description": getattr(buffer, "description", "") or "",
            "comments": related,
            "audit": history,
        }
    return context


def _stored_forecast_plans(database):
    """Read planned forecasts in the editor's column layout. Empty when none exist."""
    tables = _table_names(database)
    if "forecast" not in tables or "forecastplan" not in tables:
        return {}
    with connections[database].cursor() as cursor:
        cursor.execute("""
            select count(*)
            from forecastplan
            where forecastbaseline is not null or forecasttotal is not null
            """)
        if not cursor.fetchone()[0]:
            return {}
        cursor.execute("""
            select f.item_id, f.location_id, f.name, f.customer_id, f.method,
                   f.out_method, f.out_smape, f.planned,
                   p.startdate::date, p.enddate::date,
                   p.orderstotal, p.ordersopen, p.ordersadjustment,
                   p.forecastbaseline, p.forecastoverride, p.forecasttotal, p.forecastnet
            from forecast f
            join forecastplan p
              on p.item_id = f.item_id
             and p.location_id = f.location_id
             and p.customer_id = f.customer_id
            where f.planned
            order by p.startdate
            """)
        rows = cursor.fetchall()
    series = {}
    for (
        item_id,
        location_id,
        name,
        customer,
        method,
        out_method,
        error,
        planned,
        start,
        end,
        orders,
        opened,
        adjustment,
        baseline,
        override,
        total,
        net,
    ) in rows:
        key = (item_id, location_id)
        payload = series.setdefault(
            key,
            {
                "forecasts": [],
                "forecast_plan": [],
                "_seen": set(),
            },
        )
        if name not in payload["_seen"]:
            payload["_seen"].add(name)
            payload["forecasts"].append(
                {
                    "name": name,
                    "method": method or "",
                    "calculated_method": out_method or "",
                    "customer": customer or "",
                    "planned": bool(planned),
                    "error": float(error) if error is not None else None,
                    "source": "forecast",
                }
            )
        payload["forecast_plan"].append(
            {
                "start": start.isoformat(),
                "end": end.isoformat() if end else "",
                "orderstotal": float(orders) if orders is not None else None,
                "ordersopen": float(opened) if opened is not None else None,
                "ordersadjustment": (
                    float(adjustment) if adjustment is not None else None
                ),
                "forecastbaseline": float(baseline) if baseline is not None else None,
                "forecastoverride": float(override) if override is not None else None,
                "forecasttotal": float(total) if total is not None else None,
                "forecastnet": float(net) if net is not None else None,
            }
        )
    for payload in series.values():
        payload.pop("_seen", None)
    return series


def load_forecast_plans(database, asof, parent):
    """Same source as the forecast editor: only real forecastplan rows.

    No sales-history substitute curve when forecastplan is empty — that would
    diverge from the editor. Parent locations without their own plan still get
    a rollup of child planned forecasts for coverage display.
    """
    stored = _stored_forecast_plans(database)
    if not stored:
        return {}
    rolled = rollup_plans(stored, parent)
    for key, payload in rolled.items():
        if key in stored:
            continue
        for header in payload["forecasts"]:
            header["source"] = "forecast"
    return rolled


def _inventory_native_connection(database):
    from psycopg2.extensions import make_dsn

    config = connections[database].settings_dict
    mapping = {
        "NAME": "dbname",
        "USER": "user",
        "PASSWORD": "password",
        "HOST": "host",
        "PORT": "port",
    }
    options = {
        target: config[source]
        for source, target in mapping.items()
        if config.get(source)
    }
    return make_dsn(connect_timeout=10, **options)


def inventory_position_states(database, asof):
    """Presentation adapter: native code owns position and replenishment rules."""
    import ccAPPS
    return ccAPPS.inventory_positions(
        _inventory_native_connection(database), asof.strftime("%Y-%m-%dT%H:%M:%S")
    )


def inventory_uncovered_demand_events(database, asof, until):
    """Native dated demand matching, including late-delivery de-duplication."""
    import ccAPPS
    return ccAPPS.inventory_uncovered_demands(
        _inventory_native_connection(database), asof.strftime("%Y-%m-%dT%H:%M:%S"),
        until.strftime("%Y-%m-%dT%H:%M:%S"),
    )


def dashboard_data(database, results):
    """Read real ledger and sales history in batches, without mock curves."""
    if not results:
        return {"rows": [], "transactions": 0, "purchases": 0, "transfers": 0}
    asof = max(r.asof for r in results)
    position_states = inventory_position_states(database, asof)
    start = (asof.replace(day=1) - timedelta(days=365)).replace(day=1)
    history, events, orders = defaultdict(list), defaultdict(list), defaultdict(list)
    monthly = defaultdict(lambda: defaultdict(float))
    for sale in (
        Demand.objects.using(database)
        .filter(due__gte=start, due__lt=asof)
        .exclude(status__in=("canceled", "quote"))
        .annotate(month=TruncMonth("due"))
        .values("item_id", "location_id", "month")
        .annotate(qty=Sum("quantity"))
        .order_by("month")
    ):
        monthly[(sale["item_id"], sale["location_id"])][
            sale["month"].strftime("%Y-%m")
        ] += float(sale["qty"])
    rolled = rollup_history(
        monthly, distribution_parent(replenishment_routes(database, asof))
    )
    for key, months in rolled.items():
        history[key] = [
            {"month": month, "quantity": quantity}
            for month, quantity in sorted(months.items())
        ]
    window_warning = ""
    try:
        plan_days = plan_horizon_days(Parameter.getValue(PLAN_HORIZON_PARAMETER, database, "30"))
    except ValueError as exc:
        plan_days = DEFAULT_PLAN_HORIZON
        window_warning = str(exc) + "当前暂按30天显示。"
    window = asof + timedelta(days=plan_days)
    demand_requirements = inventory_uncovered_demand_events(database, asof, window)
    coverage_window = asof + timedelta(days=366)
    coverage_events = defaultdict(list)
    unique_orders, po, do = set(), set(), set()
    for flow in (
        OperationPlanMaterial.objects.using(database)
        .filter(
            flowdate__gte=asof,
            flowdate__lt=coverage_window,
            operationplan__status__in=(
                "proposed",
                "approved",
                "confirmed",
                "completed",
            ),
        )
        .exclude(operationplan__type="STCK")
        .select_related("operationplan__owner")
        .order_by("flowdate", "id")
    ):
        key, order = (flow.item_id, flow.location_id), flow.operationplan
        coverage_events[key].append(
            {
                "date": flow.flowdate.isoformat(),
                "quantity": float(flow.quantity),
                "type": order.type,
                "status": order.status,
            }
        )
        if flow.flowdate >= window:
            continue
        events[key].append(coverage_events[key][-1])
        orders[key].append(
            {
                "flow_id": getattr(flow, "pk", None),
                "flow_status": getattr(flow, "status", None),
                "reference": order.reference,
                "type": order.type,
                "status": order.status,
                "quantity": float(flow.quantity),
                "date": flow.flowdate.isoformat(),
                "supplier": order.supplier_id or "",
                "origin": order.origin_id or "",
                "destination": getattr(order, "destination_id", None)
                or order.location_id
                or "",
                "remark": str(getattr(order, "remark", "") or ""),
                **edit_metadata(order),
            }
        )
        unique_orders.add(order.reference)
        if order.type == "PO":
            po.add(order.reference)
        if order.type == "DO":
            do.add(order.reference)
    open_sales = defaultdict(list)
    for sale in (
        Demand.objects.using(database)
        .filter(status="open", due__gte=asof, due__lt=coverage_window)
        .values("item_id", "location_id", "due", "quantity")
    ):
        open_sales[(sale["item_id"], sale["location_id"])].append(
            {"date": sale["due"].isoformat(), "quantity": float(sale["quantity"] or 0)}
        )
    routes = replenishment_setup(database)
    assigned = assignment_map(database)
    weekdays_by_name = calendar_weekdays(database)
    details = detail_context(database, results)
    forecast_plans = load_forecast_plans(
        database, asof, distribution_parent(replenishment_routes(database, asof))
    )
    from .flow_routes import configured_flow_routes
    flow_routes = configured_flow_routes(database, [r.buffer for r in results], asof)
    rows = []
    for result in results:
        b = result.buffer
        key = (b.item_id, b.location_id)
        route = routes.get(key) or routes.get((b.item_id, None)) or {}
        onhand = float(b.onhand or 0)
        receipt_date = result.asof + timedelta(days=result.leadtime_days)
        projected = onhand + sum(
            e["quantity"] for e in events[key] if e["date"] <= receipt_date.isoformat()
        )
        calendar_name = assigned.get(b.pk) or DEFAULT_CALENDAR_NAME
        weekdays = weekdays_by_name.get(calendar_name) or list(
            weekdays_by_name.get(DEFAULT_CALENDAR_NAME, [])
        )
        gaps = review_gaps(weekdays)
        review_days = review_interval_on(weekdays, result.asof)
        little = result.details.get("minimum_stock", result.ss)
        if little is None:
            little = result.ss
        big = result.details.get("target_stock")
        if big is None:
            big = little + result.roq
        little, big = float(little), float(big)
        position_state = position_states.get(key, {})
        little = position_state.get("little_s", little)
        big = position_state.get("big_s", big)
        ratio = position_state.get("ratio")
        risk = position_state.get("risk", "unavailable")
        forecast = forecast_plans.get(key, {"forecasts": [], "forecast_plan": []})
        header = (forecast.get("forecasts") or [{}])[0]
        # Match editor + inventory forecast tab: no sales-history substitute,
        # and never treat BOM 领料 (manufacturing/raw) as a sales forecast.
        bom_demand = (result.details or {}).get("demand_source") in (
            "production_plan",
            "forecast_bom",
            "orders_bom",
        )
        use_forecast = (
            not bom_demand
            and result.details.get("distribution_demand", {}).get("use_forecast", True)
            and header.get("calculated_method") != "aggregate"
            and bool(forecast.get("forecast_plan"))
        )
        if bom_demand:
            forecast = {"forecasts": [], "forecast_plan": []}
        requirement_data = demand_requirements.get(key, {}) if not getattr(b, "batch", None) else {}
        requirements = requirement_data.get("events", [])
        extra_forecast = requirement_data.get("excess_forecast_plan", 0)
        demand_events = [
            {"date": e["date"], "quantity": e["stock_change"], "type": e["type"],
             "reference": e.get("reference", "需求匹配"), "status": "uncovered", "supplier": "", "origin": "", "destination": "",
             "remark": "已计入需求的交付抵销，避免重复扣减" if e["type"] == "coverage_credit" else "未被及时交货流水覆盖的需求"}
            for e in requirements
        ]
        balance = build_balance(
            onhand,
            result.ss,
            events[key],
            forecast.get("forecast_plan"),
            open_sales[key],
            result.asof,
            days=plan_days,
            requirements=requirements,
            use_forecast=use_forecast,
        )
        target_days = result.details.get("mrp_target_days", 0)
        if target_days > 0 or result.details.get("mean_profile"):
            cache = {}
            for offset, period in enumerate(balance["periods"]):
                if target_days > 0:
                    offset = min(offset, target_days - 1)
                day = result.asof + timedelta(days=offset)
                period["safety"] = levels_on(result, weekdays, day, cache)["ss"]
                period["short"] = period["ending"] < period["safety"]
        cover = cover_days(
            onhand,
            forecast.get("forecast_plan") if use_forecast else [],
            result.mean,
            result.asof,
            open_sales[key],
            None if use_forecast else coverage_events[key],
        )
        rows.append(
            {
                "id": b.pk,
                "item": b.item_id,
                "location": b.location_id,
                "category": b.item.category or "未分类",
                "cost": float(b.item.cost or 0),
                "onhand": onhand,
                "projected": round(projected, 6),
                "inventory_position": position_state.get("inventory_position"),
                "replenishment_quantity": position_state.get("replenishment_quantity"),
                "timing_shortage": position_state.get("timing_shortage", 0),
                "assessed_inventory": position_state.get("assessed_inventory"),
                "assessed_date": position_state.get("assessed_date"),
                "assessment_start": position_state.get("assessment_start"),
                "assessment_end": position_state.get("assessment_end"),
                "protection_days": position_state.get("protection_days"),
                "backlog": position_state.get("backlog"),
                "ratio": ratio,
                "risk": risk,
                "mean": result.mean,
                "deviation": result.deviation,
                "leadtime": result.leadtime_days,
                "calendar": calendar_name,
                "calendar_inherited": b.pk not in assigned,
                "batch_days": route.get("batch_days", 7),
                "supply": route.get("method") or "",
                "ss": result.ss,
                "roq": result.roq,
                "review_days": review_days,
                "review_gaps": gaps,
                "little_s": little,
                "big_s": big,
                "asof": result.asof.isoformat(),
                "calculated_at": result.calculated_at.isoformat(),
                "details": result.details,
                "history": history[key],
                "events": events[key],
                "orders": orders[key],
                "flow_routes": flow_routes[b.pk],
                "demand_events": demand_events,
                "demand_warning": f"已有建议交货量中有 {extra_forecast:g} 未匹配当前预测，请重新生成供应计划核对。" if extra_forecast > 0.000001 else "",
                "balance": balance["periods"],
                "balance_basis": balance["basis"],
                "plan_horizon_days": plan_days,
                "plan_window_warning": window_warning,
                "plan_window_start": balance["window_start"],
                "plan_window_end": balance["window_end"],
                "pipeline": balance["pipeline"],
                "cover_days": None if cover is None else round(cover, 1),
                **details.get(b.pk, {}),
                **forecast,
            }
        )
    from ccAPPSdb.common.report import getCurrentDate
    return {
        "editable_day": getCurrentDate(database).date().isoformat(),
        "rows": rows,
        "transactions": len(unique_orders),
        "purchases": len(po),
        "transfers": len(do),
    }


def queue_replenishment_plan(database, user):
    """Queue a supply plan that first publishes the current inventory targets."""
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.execute.management.commands.runworker import launchWorker
    from ccAPPSdb.execute.models import Task

    # Serialize check-and-create across tabs and users in this scenario. A
    # running plan must also block submission, not only a Waiting task.
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        if (
            Task.objects.using(database)
            .filter(
                Q(status="Waiting")
                | Q(processid__isnull=False)
                | Q(submitted__gte=timezone.now() - timedelta(minutes=5))
                | Q(started__gte=timezone.now() - timedelta(minutes=5)),
                name="runplan",
                finished__isnull=True,
            )
            .exclude(status__in=("Done", "Failed", "Canceled", "Cancelled"))
            .exists()
        ):
            return None
        arguments = (
            "--constraint=capa,mfg_lt,po_lt --plantype=1 --env=supply,inventorypolicy"
        )
        if Parameter.getValue("plan.webservice", database, "true").lower() == "true":
            arguments += " --background"
        task = Task(
            name="runplan",
            submitted=timezone.now(),
            status="Waiting",
            user=user,
            arguments=arguments,
        )
        task.save(using=database)
    transaction.on_commit(lambda: launchWorker(database=database), using=database)
    return task.id


@staff_member_required
@require_http_methods(["GET", "POST"])
def inventory_view(request):
    if not request.user.has_perm("safetystock.view_inventoryresult"):
        raise PermissionDenied
    database = request.database
    with connections[database].cursor() as cursor:
        tables = connections[database].introspection.table_names(cursor)
    if InventoryResult._meta.db_table not in tables:
        return render(
            request, "safetystock/inventory.html", {"unavailable": True}, status=503
        )
    context = {"title": "库存管理"}
    if request.method == "POST":
        if not request.user.has_perm("safetystock.change_inventorypolicy"):
            raise PermissionDenied
        action = request.POST.get("action")
        if action not in ("calculate", "apply", "plan"):
            return render(
                request, "safetystock/inventory.html", {"error": "未知操作"}, status=400
            )
        if not request.user.has_perm("input.change_buffer"):
            raise PermissionDenied
        if action == "plan" and not request.user.has_perm("auth.auth.generate_plan"):
            raise PermissionDenied
        try:
            if action == "plan":
                context["plan_task"] = queue_replenishment_plan(database, request.user)
                if context["plan_task"] is None:
                    context["error"] = "已有补货计划正在执行或排队，请到执行页面查看。"
            else:
                context["summary"] = compute_inventory(database, apply=True)
        except (ValueError, TypeError) as exc:
            context["error"] = str(exc)
    context.update(
        results=InventoryResult.objects.using(database)
        .select_related("buffer__item", "buffer__location")
        .order_by("buffer__item_id", "buffer__location_id"),
        segments=Segment.objects.using(database).all(),
        rules=BusinessRule.objects.using(database).select_related("segment").all(),
    )
    context["dashboard"] = dashboard_data(database, list(context["results"]))
    context["can_calculate"] = request.user.has_perm(
        "safetystock.change_inventorypolicy"
    )
    context["can_apply"] = context["can_calculate"] and request.user.has_perm(
        "input.change_buffer"
    )
    context["can_plan"] = context["can_apply"] and request.user.has_perm(
        "auth.auth.generate_plan"
    )
    context["can_comment"] = request.user.has_perm("common.add_comment")
    context["can_edit_plan_types"] = [kind for kind, permission in PLAN_EDIT_PERMISSIONS.items() if request.user.has_perm(permission)]
    context["can_create_plan_types"] = [kind for kind, permission in PLAN_EDIT_PERMISSIONS.items() if request.user.has_perm(permission) and request.user.has_perm(permission.replace(".change_", ".add_"))]
    from .management_api import management_data

    context["management"] = management_data(database, request.user)
    return render(request, "safetystock/inventory.html", context)


@staff_member_required
@require_POST
def inventory_comment(request):
    """Store a manual note on the selected stock point."""
    if not request.user.has_perm("common.add_comment"):
        raise PermissionDenied
    import json

    try:
        body = json.loads(request.body or "{}")
        buffer_id = int(body.get("buffer"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "库存点无效"}, status=400)
    text = str(body.get("comment") or "").strip()
    if not text:
        return JsonResponse({"error": "请填写备注"}, status=400)
    if len(text) > 4000:
        return JsonResponse({"error": "备注过长"}, status=400)
    try:
        stock = (
            Buffer.objects.using(request.database)
            .select_related("item", "location")
            .get(pk=buffer_id)
        )
    except Buffer.DoesNotExist:
        return JsonResponse({"error": "库存点不存在"}, status=404)
    content_type = ContentType.objects.using(request.database).get(
        app_label="input", model="buffer"
    )
    moment = timezone.now()
    Comment.objects.using(request.database).bulk_create(
        [
            Comment(
                type="comment",
                content_type=content_type,
                object_pk=str(stock.pk),
                object_repr="%s @ %s" % (stock.item_id, stock.location_id),
                comment=text,
                user=request.user,
                lastmodified=moment,
                processed=True,
            )
        ]
    )
    return JsonResponse(
        {
            "ok": True,
            "comment": {
                "type": "comment",
                "model": "buffer",
                "object": "%s @ %s" % (stock.item_id, stock.location_id),
                "comment": text,
                "user": request.user.get_username(),
                "at": moment.isoformat(),
            },
        }
    )
