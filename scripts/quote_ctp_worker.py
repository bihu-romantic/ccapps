"""Isolated native incremental CTP; reads the saved plan, never exports it."""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
for key in ("supply", "fcst", "inventorypolicy", "quote"):
    os.environ.pop(key, None)
os.environ["loadplan"] = "1"
os.environ["nowebservice"] = "1"
import django

django.setup()
import ccAPPS
from ccAPPSdb.common.commands import PlanTaskRegistry
from ccAPPSdb.common.middleware import _thread_locals
from ccAPPSdb.output.commands import ExportOperationPlans


def run(payload):
    database = payload["database"]
    _thread_locals.database = database
    PlanTaskRegistry.autodiscover()
    PlanTaskRegistry.arguments = {"database": database, "cluster": -1, "export": False}
    allowed = {
        90,
        90.25,
        90.5,
        91,
        92,
        93,
        94,
        94.5,
        95,
        96,
        97,
        97.5,
        98,
        99,
        100,
        101,
        102,
        104,
        105,
        105.5,
        106,
        107,
        107.5,
        108,
        109,
        150,
    }
    for step in PlanTaskRegistry.reg.steps:
        if (
            step.sequence in allowed
            and step.getWeight(database=database, cluster=-1) > 0
        ):
            step.run(database=database, cluster=-1)
    ExportOperationPlans.attrs = []
    timestamp = datetime.now().replace(microsecond=0)

    def core(plan):
        return (
            plan.operation.name,
            float(plan.quantity),
            str(plan.start),
            str(plan.end),
            plan.status,
            plan.owner.reference if plan.owner else None,
        )

    def plan_pending_formals(solver):
        from ccAPPSdb.input.models import Demand

        saved = {plan.reference: core(plan) for plan in ccAPPS.operationplans()}
        considered = set()
        for name in (
            Demand.objects.using(database)
            .filter(status="open", quantity__gt=0)
            .order_by("priority", "due", "name")
            .values_list("name", flat=True)
        ):
            existing = ccAPPS.demand(name=name, action="C")
            if float(existing.planned_quantity) >= float(existing.quantity) - 1e-6:
                continue
            grouped = (
                existing.owner
                and getattr(existing.owner, "policy", "independent") != "independent"
            )
            demand_to_plan = existing.owner if grouped else existing
            if demand_to_plan.name in considered:
                continue
            considered.add(demand_to_plan.name)
            solver.solve(demand_to_plan)
        solver.commit()
        # Trial supply for previously accepted orders has priority over the new inquiry.
        for plan in ccAPPS.operationplans():
            if plan.status in ("proposed", "approved"):
                plan.status = "confirmed"
        after_baseline = {
            plan.reference: core(plan) for plan in ccAPPS.operationplans()
        }
        if any(after_baseline.get(ref) != value for ref, value in saved.items()):
            raise ValueError("正式订单试算改变了已有计划，已拒绝结果")
        return len(considered), after_baseline

    pending_count = 0
    before = {plan.reference: core(plan) for plan in ccAPPS.operationplans()}
    target = payload["demand_name"]
    if payload["action"] == "group_inquiry":
        # All saved supplies are fixed commitments for this isolated inquiry.
        # Confirmed native plans cannot be moved, resized or merged by MRP.
        # These temporary statuses are never exported to the database.
        for plan in ccAPPS.operationplans():
            if plan.status in ("proposed", "approved"):
                plan.status = "confirmed"
        before = {plan.reference: core(plan) for plan in ccAPPS.operationplans()}
        policy = payload.get("policy", "alltogether")
        if policy not in ("independent", "alltogether"):
            raise ValueError("无效交付策略")
        group = ccAPPS.demand_group(name=target, policy=policy)
        members = []
        for row in payload["lines"]:
            demand = ccAPPS.demand(
                name=row["demand_name"],
                owner=group,
                item=ccAPPS.item(name=row["item"], action="C"),
                location=ccAPPS.location(name=row["location"], action="C"),
                customer=ccAPPS.customer(name=row["customer"], action="C"),
                quantity=float(row["quantity"]),
                due=datetime.fromisoformat(row["due"]).replace(tzinfo=None),
                status="open",
                priority=row["request_options"].get("priority", 1000),
            )
            options = row["request_options"]
            if options.get("operation"):
                demand.operation = ccAPPS.operation(
                    name=options["operation"], action="C"
                )
            if options.get("minshipment") is not None:
                demand.minshipment = float(options["minshipment"])
            if options.get("maxlateness_days") is not None:
                demand.maxlateness = timedelta(days=float(options["maxlateness_days"]))
            members.append((row, demand))
        solver = ccAPPS.solver_mrp(
            constraints=4 + 16 + 32, plantype=1, erasePreviousFirst=False, loglevel=0
        )
        pending_count, before = plan_pending_formals(solver)
        if policy == "alltogether":
            solver.solve(group)
        else:
            # Orchestrate native incremental solves in business priority order.
            # Keep one engine and its trial plan for the whole selection.
            for row, demand in sorted(
                members, key=lambda pair: (pair[1].priority, pair[1].due, pair[0]["id"])
            ):
                solver.solve(demand)
        solver.commit()
        after = {plan.reference: core(plan) for plan in ccAPPS.operationplans()}
        if any(
            reference not in after or after[reference] != value
            for reference, value in before.items()
        ):
            changes = [
                (key, value, after.get(key))
                for key, value in before.items()
                if after.get(key) != value
            ]
            raise ValueError("整单试算改变了已有计划，已拒绝结果: %r" % changes[:3])
        lines = {}
        dates = set()
        for row, demand in members:
            deliveries = [
                {
                    "reference": plan.reference,
                    "quantity": float(plan.quantity),
                    "start": str(plan.start),
                    "end": str(plan.end),
                }
                for plan in demand.operationplans
            ]
            dates.update(delivery["end"] for delivery in deliveries)
            lines[row["id"]] = {
                "deliveries": deliveries,
                "planned_quantity": float(demand.planned_quantity),
                "complete": float(demand.planned_quantity) > 0
                and float(demand.planned_quantity) >= float(row["quantity"]) - 1e-6,
                "constraints": [
                    {
                        "name": str(problem.name),
                        "description": str(problem.description),
                        "start": str(problem.start),
                        "end": str(problem.end),
                    }
                    for problem in demand.constraints
                ],
                "engine": "C++ incremental MRP",
                "policy": policy,
            }
        complete = all(line["complete"] for line in lines.values())
        if policy == "alltogether" and complete and len(dates) != 1:
            raise ValueError("整单交付日期未同步，已拒绝结果")
        result = {
            "policy": policy,
            "pending_open_orders_considered": pending_count,
            "complete": complete,
            "common_delivery_date": (
                next(iter(dates)) if complete and len(dates) == 1 else None
            ),
            "lines": lines,
            "engine": "C++ incremental MRP",
        }
        solver.rollback()
        return result
    if payload["action"] == "inquiry":
        for plan in ccAPPS.operationplans():
            if plan.status in ("proposed", "approved"):
                plan.status = "confirmed"
        before = {plan.reference: core(plan) for plan in ccAPPS.operationplans()}
    if payload["action"] == "cancel":
        demand = ccAPPS.demand(name=target, action="C")
        # Unlock only plans owned by this quote. Native excess cleanup retains
        # supply still required by other reservations or actual orders.
        owned = set(payload.get("reserved_references", []))
        protected = set()
        for plan in ccAPPS.operationplans():
            if plan.reference in owned and plan.status == "approved":
                plan.status = "proposed"
            elif plan.reference not in owned and plan.status == "proposed":
                protected.add(plan.reference)
                plan.status = "approved"
        ccAPPS.solver_delete(loglevel=0).solve(demand)
        for plan in ccAPPS.operationplans():
            if plan.reference in protected:
                plan.status = before[plan.reference][4]
    else:
        demand = ccAPPS.demand(
            name=target,
            item=ccAPPS.item(name=payload["item"], action="C"),
            location=ccAPPS.location(name=payload["location"], action="C"),
            customer=ccAPPS.customer(name=payload["customer"], action="C"),
            quantity=float(payload["quantity"]),
            due=datetime.fromisoformat(payload["due"]).replace(tzinfo=None),
            status="open",
            priority=payload.get("request_options", {}).get("priority", 1000),
        )
        options = payload.get("request_options", {})
        if options.get("operation"):
            demand.operation = ccAPPS.operation(name=options["operation"], action="C")
        if options.get("minshipment") is not None:
            demand.minshipment = float(options["minshipment"])
        if options.get("maxlateness_days") is not None:
            demand.maxlateness = timedelta(days=float(options["maxlateness_days"]))
        solver = ccAPPS.solver_mrp(
            constraints=4 + 16 + 32, plantype=1, erasePreviousFirst=False, loglevel=0
        )
        pending_count, before = plan_pending_formals(solver)
        solver.solve(demand)
        solver.commit()
    after = {plan.reference: core(plan) for plan in ccAPPS.operationplans()}
    changed = {
        reference for reference, row in after.items() if before.get(reference) != row
    }
    if payload["action"] != "cancel" and any(
        reference not in after or after[reference] != value
        for reference, value in before.items()
    ):
        raise ValueError("增量报价修改了已有计划，已拒绝保存")
    plans = []
    materials = []
    resources = []
    for plan in (() if payload["action"] == "inquiry" else ccAPPS.operationplans()):
        if plan.reference not in changed:
            continue
        if payload["action"] != "cancel" or (
            plan.reference in before and before[plan.reference][4] == "approved"
        ):
            plan.status = "approved"
        row = ExportOperationPlans.getDataOpplan(plan.operation, plan, False, timestamp)
        if row:
            plans.append(row)
        for flow in plan.flowplans:
            materials.append(
                {
                    "operationplan_id": plan.reference,
                    "item_id": flow.buffer.item.name,
                    "location_id": flow.buffer.location.name,
                    "quantity": float(flow.quantity),
                    "flowdate": str(flow.date),
                    "onhand": float(flow.onhand),
                    "minimum": float(flow.minimum),
                    "status": flow.status,
                }
            )
        seen = set()
        for load in plan.loadplans:
            if load.quantity < 0 and load.resource.name not in seen:
                seen.add(load.resource.name)
                resources.append(
                    {
                        "operationplan_id": plan.reference,
                        "resource_id": load.resource.name,
                        "quantity": float(-load.quantity),
                        "setup": load.setup or "",
                        "status": load.status,
                    }
                )
    deliveries = [
        {
            "reference": plan.reference,
            "quantity": float(plan.quantity),
            "start": str(plan.start),
            "end": str(plan.end),
        }
        for plan in demand.operationplans
    ]
    problems = []
    for problem in demand.constraints:
        problems.append(
            {
                "name": str(problem.name),
                "description": str(problem.description),
                "start": str(problem.start),
                "end": str(problem.end),
            }
        )
    result = {
        "deliveries": deliveries,
        "pending_open_orders_considered": pending_count,
        "planned_quantity": float(demand.planned_quantity),
        "complete": float(demand.planned_quantity) > 0
        and float(demand.planned_quantity) >= float(payload.get("quantity", 0)) - 1e-6,
        "constraints": problems,
        "plans": plans,
        "materials": materials,
        "resources": resources,
        "deleted": list(before.keys() - after.keys()),
        "reserved_references": [] if payload["action"] == "inquiry" else list(changed),
        "engine": "C++ incremental solver_mrp / solver_delete",
    }
    if payload["action"] != "cancel":
        solver.rollback()
    return result


if __name__ == "__main__":
    payload = json.loads(Path(sys.argv[1]).read_text())
    from django.db import transaction

    with transaction.atomic(using=payload["database"]):
        result = run(payload)
        transaction.set_rollback(True, using=payload["database"])
    Path(sys.argv[2]).write_text(json.dumps(result, default=str, ensure_ascii=False))
