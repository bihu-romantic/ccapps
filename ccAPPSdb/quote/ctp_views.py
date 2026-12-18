from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.shortcuts import render
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from ccAPPSdb.input.models import Item, Location, Customer, Operation
from ccAPPSdb.common.report import getCurrentDate
from .models import DeliveryQuote
from .ctp import perform, public_result, QuoteConflict


@staff_member_required
def page(request):
    if not request.user.has_perm("input.view_demand"):
        raise PermissionDenied
    return render(
        request,
        "quote/ctp.html",
        {
            "title": "订单报价",
            "can_change_quote": request.user.has_perm("input.change_demand"),
            "can_add_quote": request.user.has_perm("input.add_demand"),
            "operations": Operation.objects.using(request.database)
            .order_by("name")
            .values_list("name", flat=True)[:500],
            "items": Item.objects.using(request.database)
            .order_by("name")
            .values_list("name", flat=True)[:500],
            "locations": Location.objects.using(request.database)
            .order_by("name")
            .values_list("name", flat=True)[:500],
            "customers": Customer.objects.using(request.database)
            .order_by("name")
            .values_list("name", flat=True)[:500],
            "current": getCurrentDate(request.database).strftime("%Y-%m-%dT%H:%M"),
        },
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def api(request):
    if not request.user.has_perm("input.view_demand"):
        return Response({"error": "没有查看订单的权限"}, status=403)
    if request.method == "GET":
        if request.query_params.get("history") or request.query_params.get(
            "correction"
        ):
            from .models import QuoteCostSnapshot
            import uuid

            try:
                identifier = uuid.UUID(
                    request.query_params.get("history")
                    or request.query_params["correction"]
                )
            except ValueError:
                return Response({"error": "报价编号无效"}, status=400)
            if (
                not DeliveryQuote.objects.using(request.database)
                .filter(pk=identifier)
                .exists()
            ):
                return Response({"error": "报价记录不存在"}, status=404)
            from .history import history_record, history_export, reference_candidates

            if request.query_params.get("correction"):
                from .similarity import preview_adjustment

                try:
                    return Response(preview_adjustment(request.database, identifier))
                except (ValueError, ValidationError) as exc:
                    return Response({"error": str(exc)}, status=400)
            if request.query_params.get("export") == "1":
                return history_export(request.database, identifier)
            snapshots = QuoteCostSnapshot.objects.using(request.database).filter(
                quote_id=identifier
            )
            return Response(
                {
                    "records": [history_record(row) for row in snapshots[:50]],
                    "count": snapshots.count(),
                    "references": reference_candidates(
                        request.database,
                        DeliveryQuote.objects.using(request.database).get(
                            pk=identifier
                        ),
                    ),
                }
            )
        from .listing import quote_page

        try:
            return Response(quote_page(request.database, request.query_params))
        except ValueError as exc:
            return Response({"error": str(exc)}, status=400)
    if not isinstance(request.data, dict):
        return Response({"error": "订单操作必须为JSON对象"}, status=400)
    action = request.data.get("action")
    permission = (
        "input.view_demand"
        if action == "selected_prices"
        else (
            "input.add_demand"
            if action in ("save", "inquiry", "quote") and not request.data.get("id")
            else "input.change_demand"
        )
    )
    if not request.user.has_perm(permission):
        return Response({"error": "没有执行此订单操作的权限"}, status=403)
    try:
        if action == "apply_history_adjustment":
            from .similarity import apply_adjustment

            return Response(
                apply_adjustment(
                    request.database,
                    request.data.get("id"),
                    request.data.get("token"),
                    request.user.get_username(),
                )
            )
        if action in ("history_status", "reference_history"):
            from .history import history_action

            return Response(
                history_action(
                    request.database,
                    request.data.get("id"),
                    request.data.get("snapshot_id"),
                    action,
                    request.user.get_username(),
                    request.data.get("status"),
                    version=request.data.get("version"),
                )
            )
        if action == "selected_prices":
            from .batch import selected_prices

            return Response(selected_prices(request.database, request.data.get("ids")))
        if action == "inquiry_selected":
            from .batch import inquire_selected

            return Response(inquire_selected(request.database, request.data.get("ids")))
        if action == "quote_selected":
            from .batch import quote_selected

            return Response(
                quote_selected(
                    request.database,
                    request.data.get("ids"),
                    request.user.get_username(),
                )
            )
        return Response(
            perform(
                request.database,
                action,
                request.data,
                request.data.get("id"),
                actor=request.user.get_username(),
            )
        )
    except QuoteConflict as exc:
        return Response({"error": str(exc)}, status=409)
    except DeliveryQuote.DoesNotExist:
        return Response({"error": "报价记录不存在"}, status=404)
    except ValidationError:
        return Response({"error": "报价记录编号或输入格式无效"}, status=400)
    except DatabaseError:
        return Response(
            {"error": "报价保存失败，事务已回滚，请检查关联数据"}, status=409
        )
    except (ValueError, TypeError) as exc:
        return Response({"error": str(exc)}, status=400)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def documents_api(request):
    from .models import QuoteDocument
    from .documents import quote_document, document_result, document_action

    if not request.user.has_perm("input.view_demand"):
        return Response({"error": "没有查看报价的权限"}, status=403)
    try:
        if request.method == "GET":
            if request.query_params.get("id"):
                document = QuoteDocument.objects.using(request.database).get(
                    pk=request.query_params["id"]
                )
                return Response(document_result(document))
            return Response(
                {
                    "documents": [
                        document_result(row, False)
                        for row in QuoteDocument.objects.using(
                            request.database
                        ).order_by("-updated")[:50]
                    ]
                }
            )
        if not isinstance(request.data, dict):
            return Response({"error": "报价单操作必须为JSON对象"}, status=400)
        permission = (
            "input.change_demand" if request.data.get("id") else "input.add_demand"
        )
        if not request.user.has_perm(permission):
            return Response({"error": "没有维护报价单的权限"}, status=403)
        action = request.data.get("action", "quote")
        if action in ("confirm", "cancel"):
            if not request.data.get("id"):
                return Response({"error": "请先选择报价单"}, status=400)
            return Response(
                document_action(
                    request.database,
                    request.data["id"],
                    action,
                    request.user.get_username(),
                )
            )
        return Response(
            quote_document(
                request.database,
                request.data,
                request.data.get("id"),
                action,
                actor=request.user.get_username(),
            )
        )
    except QuoteDocument.DoesNotExist:
        return Response({"error": "报价单不存在"}, status=404)
    except (ValidationError, ValueError, TypeError) as exc:
        return Response({"error": str(exc)}, status=400)
    except DatabaseError:
        return Response({"error": "报价单保存失败，整单已回滚"}, status=409)
