from datetime import timedelta
import json
import uuid
from django.db import migrations


def migrate_quotes(apps, schema_editor):
    Quote = apps.get_model("quote", "DeliveryQuote")
    alias = schema_editor.connection.alias
    # Older scenarios have varying input migration histories. Read existing columns
    # explicitly without forcing unrelated input schema changes.
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""select name, description, category, subcategory, owner,
            priority, operation_id, minshipment, maxlateness, quote_enabled, quote,
            item_id, location_id, customer_id, quantity, due, status
            from demand where quote_enabled or status='quote' or
            (quote is not null and quote <> '{}'::jsonb)""")
        names = [column[0] for column in cursor.description]
        rows = [dict(zip(names, row)) for row in cursor.fetchall()]
    for row in rows:
        pricing = row["quote"] or {}
        if isinstance(pricing, str):
            pricing = json.loads(pricing)
        fields = {
            key: row[key] or ""
            for key in ("description", "category", "subcategory", "owner")
        }
        fields.update(
            priority=row["priority"] if row["priority"] is not None else 1000,
            operation_id=row["operation_id"],
            minshipment=row["minshipment"],
            maxlateness=row["maxlateness"],
            quote_enabled=row["quote_enabled"],
            quote_data=pricing,
        )
        matches = Quote.objects.using(alias).filter(demand_name=row["name"])
        if matches.exists():
            matches.update(**fields)
        else:
            Quote.objects.using(alias).create(
                id=uuid.uuid5(
                    uuid.NAMESPACE_URL, "ccapps:deliveryquote:" + row["name"]
                ),
                name=row["name"],
                demand_name=row["name"],
                item_id=row["item_id"],
                location_id=row["location_id"],
                customer_id=row["customer_id"],
                quantity=row["quantity"],
                due=row["due"],
                status="linked",
                result={"legacy_import": True},
                **fields,
            )
    # Inquiries never created a demand; promote their JSON inputs to real columns.
    for quote in Quote.objects.using(alias).filter(status="inquiry").iterator():
        options = (quote.result or {}).get("request_options", {})
        for key in (
            "description",
            "category",
            "subcategory",
            "owner",
            "priority",
            "minshipment",
        ):
            if options.get(key) is not None:
                setattr(quote, key, options[key])
        if options.get("maxlateness_days") is not None:
            quote.maxlateness = timedelta(days=float(options["maxlateness_days"]))
        quote.save(using=alias)


class Migration(migrations.Migration):
    dependencies = [("quote", "0002_quote_business_fields")]
    operations = [migrations.RunPython(migrate_quotes, migrations.RunPython.noop)]
