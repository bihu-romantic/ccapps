#!/usr/bin/env python3
"""Load scenario from DB (keep opplans), run CP only (no FAS), export plan."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ccAPPSdb"))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PASSWORD", "ccapps")
os.environ.setdefault("CCAPPS_WEBSERVICE", "false")
os.environ.setdefault("nowebservice", "1")
os.environ["FAS_FRESH_BASELINE"] = "0"  # import existing operationplans
os.environ.setdefault("CCAPPS_DATABASE", "scenario8")
os.environ.setdefault("CCAPPS_PLANTYPE", "1")
os.environ.setdefault("CCAPPS_CONSTRAINT", "capa,mfg_lt,po_lt")


def _seq(task) -> float:
    seq = getattr(task, "sequence", None)
    if isinstance(seq, tuple):
        return float(seq[0])
    if seq is None:
        return 10**9
    return float(seq)


def main() -> int:
    import django

    django.setup()

    from django.conf import settings

    settings.DEBUG = False

    from ccAPPSdb.common.middleware import _thread_locals
    from ccAPPSdb.common.commands import PlanTaskRegistry

    database = os.environ.get("CCAPPS_DATABASE", "scenario8")
    setattr(_thread_locals, "database", database)

    import ccAPPS

    PlanTaskRegistry.autodiscover()
    PlanTaskRegistry.addArguments(database=database, export=False, cluster=-1)

    # Collect leaf load tasks with sequence < 200 (before supply/FAS).
    leaves = []

    def walk(node):
        steps = getattr(node, "steps", None)
        if steps:
            for child in steps:
                walk(child)
            return
        # Only concrete PlanTask subclasses (have classmethod run on type).
        if isinstance(node, type):
            leaves.append(node)

    walk(PlanTaskRegistry.reg)

    # Only the data needed to resume CP on an existing schedule. Skip forecast,
    # odoo deltas, and MakePlanFeasible (199) which can reshape the seed.
    allow_prefix = (
        "Importing ",
        "Associate calendars",
        "Setting database",
        "Checking ",
        "Load measures",
        "Sanity check",
    )
    deny_sub = (
        "forecast",
        "Forecast",
        "Odoo",
        "sales order",
        "Clean static",
        "Export resources",
        "Plan Size",
        "Initial plan problems",
        "Validate aggregated",
        "Calculate statistical",
        "Export forecast",
        "Populate forecast",
        "Aggregate demand",
        "Calculate demand pattern",
    )

    ccAPPS.erase(True)
    print(f"warm-continue: loading seed tasks from {database}", flush=True)
    for task in sorted(leaves, key=_seq):
        seq = _seq(task)
        if seq >= 200:
            continue
        desc = str(getattr(task, "description", getattr(task, "__name__", str(task))))
        if deny_sub and any(s in desc for s in deny_sub):
            continue
        if not any(desc.startswith(p) for p in allow_prefix):
            # Keep known numeric load steps even if description differs.
            if seq < 90 or seq > 112:
                continue
        try:
            weight = task.getWeight(database=database, export=False)
        except TypeError:
            weight = task.getWeight()
        except Exception as exc:
            print(f"  skip {getattr(task,'__name__',task)}: getWeight error {exc}", flush=True)
            continue
        if weight is None or weight < 0:
            continue
        print(f"  load seq={seq} {desc}", flush=True)
        task.run(database=database)

    n_plans = sum(1 for _ in ccAPPS.operationplans())
    print(f"warm-continue: operationplans={n_plans}; run_cp...", flush=True)
    # Force lex path (DB/env can otherwise fall into pure throughput).
    os.environ["CP_OBJECTIVE_METHOD"] = "lexicographic"
    os.environ.setdefault("CP_LOT_SPLIT", "0")
    ccAPPS.run_cp()
    print("warm-continue: exporting plan...", flush=True)
    from datetime import datetime
    from types import SimpleNamespace
    from ccAPPSdb.output.commands import (
        TruncatePlan,
        ExportOperationPlans,
        ExportOperationPlanMaterials,
        ExportOperationPlanResources,
        ExportResourcePlans,
    )

    # ExportOperationPlans.getData uses cls.parent.timestamp (not plan.lastmodified).
    # Direct .run() without PlanTaskSequence leaves parent unset → "None" → COPY fails.
    now = datetime.now()
    parent = SimpleNamespace(timestamp=now, task=None)
    for cls in (
        TruncatePlan,
        ExportOperationPlans,
        ExportOperationPlanMaterials,
        ExportOperationPlanResources,
        ExportResourcePlans,
    ):
        cls.parent = parent

    TruncatePlan.run(database=database)
    ExportOperationPlans.run(database=database)
    ExportOperationPlanMaterials.run(database=database, timestamp=now)
    ExportOperationPlanResources.run(database=database, timestamp=now)
    ExportResourcePlans.run(database=database)
    print("warm-continue: done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
