"""Read-only audit of current quotation records and saved planning inputs."""

import os
import sys
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
import django

django.setup()
from ccAPPSdb.quote.models import DeliveryQuote, QuoteCostSnapshot
from ccAPPSdb.input.models import Demand, OperationPlan
from django.db.models import F, Q


def audit(alias):
    rows = list(
        DeliveryQuote.objects.using(alias).values(
            "id", "name", "status", "quantity", "quote_data", "result", "demand_name"
        )
    )
    names = Counter(row["name"] for row in rows)
    result = {
        "records": len(rows),
        "states": dict(Counter(row["status"] for row in rows)),
        "duplicate_names": {name: count for name, count in names.items() if count > 1},
        "incomplete_costs": [],
        "infeasible_delivery": [],
        "integrity_errors": [],
    }
    for row in rows:
        q = row["quote_data"] or {}
        if row["status"] not in ("quoted", "confirmed", "linked"):
            continue
        identity = {"id": str(row["id"]), "name": row["name"]}
        if q.get("cost_complete") is not True:
            result["incomplete_costs"].append(
                {**identity, "warnings": q.get("quote_warnings", [])}
            )
        if row["result"].get("complete") is False:
            result["infeasible_delivery"].append(identity)
        if q.get("total_cost") is not None and q.get("total_with_tax") is not None:
            net, gross, tax = [
                Decimal(str(q.get(key) or 0))
                for key in ("total_cost", "total_with_tax", "tax_amount")
            ]
            if abs(gross - net - tax) > Decimal("0.01"):
                result["integrity_errors"].append(
                    {**identity, "problem": "gross != net + tax"}
                )
        if q.get("cost_snapshot_id"):
            snapshot = (
                QuoteCostSnapshot.objects.using(alias)
                .filter(pk=q["cost_snapshot_id"], quote_id=row["id"])
                .first()
            )
            if not snapshot:
                result["integrity_errors"].append(
                    {**identity, "problem": "Missing current cost snapshot"}
                )
            elif row["status"] == "confirmed" and snapshot.status != "confirmed":
                result["integrity_errors"].append(
                    {**identity, "problem": "Formal order price still unconfirmed"}
                )
        if (
            row["status"] == "confirmed"
            and not Demand.objects.using(alias).filter(pk=row["demand_name"]).exists()
        ):
            result["integrity_errors"].append(
                {**identity, "problem": "Missing formal sales order"}
            )
    # Parent routing dates must contain their children; this audit never moves a saved order.
    result["routing_frame_mismatches"] = (
        OperationPlan.objects.using(alias)
        .filter(owner_id__isnull=False)
        .filter(
            Q(startdate__lt=F("owner__startdate")) | Q(enddate__gt=F("owner__enddate"))
        )
        .count()
    )
    return result


if __name__ == "__main__":
    report = {
        alias: audit(alias)
        for alias in ["default"] + ["scenario%d" % n for n in range(1, 11)]
    }
    path = Path("artifacts") / (
        "quote_data_audit_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
    )
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("Read-only audit saved:", path)
