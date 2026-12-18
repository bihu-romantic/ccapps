"""Translate existing built-in parameter descriptions, preserving keys and values."""

import argparse
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccAPPSdb.settings")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")


def main():
    import django

    django.setup()
    from django.db import transaction
    from django.utils import timezone
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.common.parameter_descriptions import parameter_description

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--database", action="append")
    args = parser.parse_args()
    aliases = args.database or ["default"] + [
        "scenario" + str(index) for index in range(1, 11)
    ]
    changes, unknown, baseline = [], [], {}
    for alias in aliases:
        rows = list(
            Parameter.objects.using(alias).values("name", "value", "description")
        )
        baseline[alias] = {row["name"]: row["value"] for row in rows}
        for row in rows:
            if not re.search("[A-Za-z]", row["description"] or ""):
                continue
            translated = parameter_description(row["name"])
            if not translated or re.search("[A-Za-z]", translated):
                unknown.append({"database": alias, "name": row["name"]})
                continue
            changes.append(
                {
                    "database": alias,
                    "name": row["name"],
                    "before": row["description"],
                    "after": translated,
                }
            )
    if unknown:
        print(json.dumps({"untranslated": unknown}, ensure_ascii=False, indent=2))
        raise SystemExit("Unknown descriptions must be reviewed before applying")
    report = (
        ROOT
        / "artifacts"
        / (
            "parameter_descriptions_"
            + timezone.now().strftime("%Y%m%d_%H%M%S")
            + ".json"
        )
    )
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(
        json.dumps(
            {"applied": args.apply, "changes": changes}, ensure_ascii=False, indent=2
        )
    )
    if args.apply:
        for alias in aliases:
            with transaction.atomic(using=alias):
                for change in changes:
                    if change["database"] != alias:
                        continue
                    updated = (
                        Parameter.objects.using(alias)
                        .filter(name=change["name"], description=change["before"])
                        .update(description=change["after"])
                    )
                    if updated != 1:
                        raise RuntimeError(
                            "Parameter description changed concurrently: "
                            + change["name"]
                        )
                assert (
                    dict(Parameter.objects.using(alias).values_list("name", "value"))
                    == baseline[alias]
                )
                assert not any(
                    re.search("[A-Za-z]", text or "")
                    for text in Parameter.objects.using(alias).values_list(
                        "description", flat=True
                    )
                )
    print(
        json.dumps(
            {
                "applied": args.apply,
                "counts": {
                    alias: sum(change["database"] == alias for change in changes)
                    for alias in aliases
                },
                "keys_and_values_unchanged": True,
                "report": str(report),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
