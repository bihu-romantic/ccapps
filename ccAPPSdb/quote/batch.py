"""Price existing selected records and aggregate successful rows in C++."""

import uuid
from django.db import transaction, connections
from django.utils import timezone
from .models import DeliveryQuote
from .ctp import perform
from .documents import aggregate_prices


def quote_selected(database, identifiers, actor=None):
    if not isinstance(identifiers, list) or not 1 <= len(identifiers) <= 50:
        raise ValueError("请选择1至50条订单")
    try:
        identifiers = [str(uuid.UUID(str(value))) for value in identifiers]
    except (ValueError, TypeError, AttributeError):
        raise ValueError("订单编号格式无效")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("订单编号不能重复")
    records, failures = [], []
    with transaction.atomic(using=database):
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56504C414E])
        names = dict(
            DeliveryQuote.objects.using(database)
            .filter(pk__in=identifiers)
            .values_list("id", "name")
        )
        for identifier in identifiers:
            try:
                records.append(
                    perform(database, "quote", identifier=identifier, actor=actor)
                )
            except DeliveryQuote.DoesNotExist:
                failures.append(
                    {
                        "id": identifier,
                        "name": names.get(uuid.UUID(identifier), "订单记录"),
                        "error": "订单记录不存在",
                    }
                )
            except ValueError as exc:
                failures.append(
                    {
                        "id": identifier,
                        "name": names.get(uuid.UUID(identifier), "订单记录"),
                        "error": str(exc),
                    }
                )
        lookup = {
            str(row.pk): row
            for row in DeliveryQuote.objects.using(database).filter(
                pk__in=[row["id"] for row in records]
            )
        }
        totals = (
            aggregate_prices(database, [lookup[row["id"]] for row in records])
            if records
            else {}
        )
        if totals and failures:
            totals["cost_complete"] = False
            totals["quote_warnings"] = [
                *totals.get("quote_warnings", []),
                "部分订单报价失败，当前合计仅包含成功的%d条订单。" % len(records),
            ]
        return {
            "operation": "quote_selected",
            "ids": identifiers,
            "records": records,
            "failures": failures,
            "quote_data": totals,
            "total_count": len(identifiers),
            "success_count": len(records),
            "failed_count": len(failures),
            "generated_at": timezone.now().isoformat(),
        }


def inquire_selected(database, identifiers):
    from .models import QuoteDocument
    from .documents import _lock_plan, _inquire
    from .ctp import public_result

    if not isinstance(identifiers, list) or not 2 <= len(identifiers) <= 50:
        raise ValueError("请选择2至50条订单一起询期")
    try:
        identifiers = [str(uuid.UUID(str(value))) for value in identifiers]
    except (ValueError, TypeError, AttributeError):
        raise ValueError("订单编号格式无效")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("订单编号不能重复")
    with transaction.atomic(using=database):
        _lock_plan(database)
        lookup = {
            str(row.pk): row
            for row in DeliveryQuote.objects.using(database)
            .select_for_update()
            .filter(pk__in=identifiers)
        }
        if len(lookup) != len(identifiers):
            raise ValueError("所选订单已不存在，请刷新后重试")
        rows = [lookup[key] for key in identifiers]
        for row in rows:
            if row.status not in ("inquiry", "quoted") or row.document_id:
                raise ValueError(
                    "订单“%s”当前不能参与联合询期，请选择未确认、未取消的独立报价记录"
                    % row.name
                )
        # A transient native demand group shares inventory/capacity across all lines.
        # No quote document, formal demand or supply plan is created.
        result = _inquire(database, QuoteDocument(), rows, policy="independent")
        for row in rows:
            if row.status != "quoted":
                row.status = "inquiry"
            row.save(using=database, update_fields=["result", "status", "updated"])
        return {
            "operation": "inquiry_selected",
            "ids": identifiers,
            "records": [public_result(row) for row in rows],
            "result": result,
            "total_count": len(rows),
        }


def selected_prices(database, identifiers):
    """Read stored prices; aggregate them natively without repricing."""
    if not isinstance(identifiers, list) or not 1 <= len(identifiers) <= 50:
        raise ValueError("请选择1至50条订单")
    try:
        identifiers = [str(uuid.UUID(str(value))) for value in identifiers]
    except (ValueError, TypeError, AttributeError):
        raise ValueError("订单编号格式无效")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("订单编号不能重复")
    from .ctp import public_result
    from .listing import quote_query

    with transaction.atomic(using=database):
        rows = {
            str(row.pk): row
            for row in quote_query(database, {}).filter(pk__in=identifiers)
        }
        if len(rows) != len(identifiers):
            raise ValueError("所选订单已不存在，请刷新")
        priced = [
            rows[key]
            for key in identifiers
            if rows[key].quote_data.get("total_cost") is not None
            and rows[key].status != "canceled"
        ]
        missing = [
            {
                "id": key,
                "name": rows[key].name,
                "error": "已取消" if rows[key].status == "canceled" else "未报价",
            }
            for key in identifiers
            if rows[key] not in priced
        ]
        return {
            "ids": identifiers,
            "records": [public_result(rows[key]) for key in identifiers],
            "quote_data": aggregate_prices(database, priced) if priced else {},
            "failures": missing,
            "success_count": len(priced),
            "failed_count": len(missing),
            "total_count": len(identifiers),
            "stored": True,
        }
