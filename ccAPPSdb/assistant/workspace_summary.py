"""Scenario summary of saved facts, without running any planning algorithms."""

import shlex
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.cache import never_cache
from django.db.models import Max
from django.http import Http404, JsonResponse
from django.utils import timezone
from .workspace import enabled, workspace_catalog


def classify_task(arguments):
    try:
        args = shlex.split(arguments or "")
    except ValueError:
        return set()
    environments = set()
    for index, token in enumerate(args):
        if token.startswith("--env="):
            environments.update(token[6:].split(","))
        elif token == "--env" and index + 1 < len(args):
            environments.update(args[index + 1].split(","))
    result = set()
    if "fcst" in environments:
        result.add("forecast")
    if "inventorypolicy" in environments:
        result.add("inventory")
    if "--schedule-only" in args:
        result.add("schedule")
    elif "supply" in environments:
        result.add("supply")
    return result


def build_summary(request):
    from ccAPPSdb.execute.models import Task
    from ccAPPSdb.forecast.models import Forecast
    from ccAPPSdb.safetystock.models import InventoryResult
    from ccAPPSdb.input.models import OperationPlan
    from ccAPPSdb.quote.models import DeliveryQuote, QuoteCostSnapshot

    pages, groups = workspace_catalog(request)
    alias = request.database
    latest, success = {}, {}
    if request.user.has_perm("execute.view_task"):
        for task in (
            Task.objects.using(alias)
            .filter(name="runplan")
            .order_by("-id")
            .values("id", "arguments", "status", "finished", "submitted")[:1000]
        ):
            for key in classify_task(task["arguments"]):
                if key not in groups:
                    continue
                latest.setdefault(key, task)
                if task["status"] == "Done" and task["finished"]:
                    success.setdefault(key, task["finished"])
    stages = []
    for key, config in groups.items():
        metrics, notes, updated = [], [], None
        if key == "forecast":
            queryset = Forecast.objects.using(alias)
            metrics = [
                {"label": "预测记录", "value": queryset.count()},
                {"label": "参与计划", "value": queryset.filter(planned=True).count()},
            ]
            updated = success.get(key)
            notes.append("记录数量不代表本次预测已执行；执行时间以成功任务为准。")
        elif key == "inventory":
            queryset = InventoryResult.objects.using(alias)
            metrics = [{"label": "库存目标结果", "value": queryset.count()}]
            updated = queryset.aggregate(at=Max("calculated_at"))["at"]
            if not metrics[0]["value"]:
                notes.append("当前场景尚无库存目标计算结果。")
        elif key == "supply":
            for page, kind, label in [
                ("supply", "MO", "生产单"),
                ("purchase", "PO", "采购单"),
                ("distribution", "DO", "调拨单"),
            ]:
                if page in pages:
                    metrics.append(
                        {
                            "label": label,
                            "value": OperationPlan.objects.using(alias)
                            .filter(type=kind)
                            .count(),
                        }
                    )
            updated = success.get(key)
            notes.append("展示已保存的供应计划，不自动生成或重算。")
        elif key == "schedule":
            queryset = OperationPlan.objects.using(alias).filter(type="MO")
            metrics = [
                {"label": "已保存生产任务", "value": queryset.count()},
                {
                    "label": "含起止时间",
                    "value": queryset.filter(
                        startdate__isnull=False, enddate__isnull=False
                    ).count(),
                },
            ]
            updated = success.get(key)
            notes.append(
                "生产任务有日期不等于已完成独立排产；排产状态以专用任务记录为准。"
            )
        elif key == "quote":
            queryset = DeliveryQuote.objects.using(alias)
            pending = queryset.filter(status__in=["inquiry", "quoted"])
            metrics = [
                {"label": "待处理询价", "value": pending.count()},
                {
                    "label": "已转正式订单",
                    "value": queryset.filter(status="confirmed").count(),
                },
            ]
            incomplete = (
                pending.filter(quote_data__has_key="total_cost")
                .exclude(quote_data__cost_complete=True)
                .count()
            )
            unavailable = pending.filter(result__complete=False).count()
            if incomplete:
                notes.append("%d条已有金额的询价成本不完整或尚未核验。" % incomplete)
            if unavailable:
                notes.append("%d条询价的最近试算未完整满足。" % unavailable)
            updated = QuoteCostSnapshot.objects.using(alias).aggregate(
                at=Max("created")
            )["at"]
            if not updated:
                notes.append("当前场景尚无报价成本快照。")
        task = latest.get(key)
        state = "已有数据" if any(metric["value"] for metric in metrics) else "暂无数据"
        if task and task["status"] not in ["Done", "Failed", "Canceled"]:
            state = "任务进行中"
        elif task and task["status"] == "Failed":
            state = "最近任务失败"
        elif key != "quote" and success.get(key):
            state = "有成功执行记录"
        stages.append(
            dict(
                key=key,
                name=config["name"],
                description=config["description"],
                main=config["main"],
                metrics=metrics,
                notes=notes,
                updated_at=updated,
                state=state,
                latest_task=task,
            )
        )
    links = []
    for parent, child in [
        ("forecast", "inventory"),
        ("forecast", "supply"),
        ("inventory", "supply"),
        ("supply", "schedule"),
    ]:
        if parent not in groups or child not in groups:
            continue
        upstream = success.get(parent)
        if parent == "inventory":
            upstream = next(
                (stage["updated_at"] for stage in stages if stage["key"] == parent),
                upstream,
            )
        downstream = success.get(child)
        if upstream and downstream and upstream > downstream:
            links.append(
                {
                    "upstream": parent,
                    "downstream": child,
                    "message": groups[parent]["name"]
                    + "已在"
                    + groups[child]["name"]
                    + "最近成功任务之后更新，建议核对是否需要重算。",
                }
            )
    return dict(
        scenario=alias,
        captured_at=timezone.now(),
        stages=stages,
        links=links,
        note="汇总当前场景已保存的数据；执行记录检查最近1000条计划任务。无执行记录时不推断已运行，更新时间不构成结果版本一致性证明。",
    )


@staff_member_required
@never_cache
def summary(request):
    if not enabled():
        raise Http404
    return JsonResponse(build_summary(request))
