"""Exercise the compiled native similar-order calibration, never Python pricing math."""

import copy
import json
from pathlib import Path
import subprocess

ENGINE = Path(__file__).resolve().parents[1] / "bin/ccapps-quote-cost"
price = {
    "calculation_method": "bom_routing",
    "cost_complete": True,
    "cost_total": 100,
    "total_cost": 120,
    "total_with_tax": 135.6,
    "tax_amount": 15.6,
    "tax_rate": 13,
    "material_cost": 70,
    "resource_cost": 20,
    "operation_cost": 10,
    "overhead_cost": 0,
    "scrap_cost": 0,
    "transport_cost": 0,
    "profit_amount": 20,
    "discount_amount": 0,
    "discount_applied": 0,
    "profit_margin_applied": 20,
    "unit_price": 12,
}
inputs = {
    "item": "product",
    "operation": "",
    "location": "factory",
    "quantity": "10",
    "settings": {},
    "quote_context": {"customer": "customer-a"},
}
base = {
    "action": "similar_orders",
    "as_of": "2026-11-19",
    "policy": {},
    "base": {
        "quote_id": "current",
        "source": "actual",
        "price": price,
        "input": inputs,
    },
    "samples": [],
}
for index, qty in enumerate([8, 10, 12]):
    sample = {
        "id": str(index),
        "quote_id": "prior-%d" % index,
        "name": "Order-%d" % index,
        "status": "confirmed",
        "source": "actual",
        "at": "2026-11-18",
        "input": copy.deepcopy(inputs),
        "price": copy.deepcopy(price),
    }
    sample["input"]["quantity"] = str(qty)
    sample["price"].update(cost_total=qty * 10, total_cost=qty * 13)
    base["samples"].append(sample)


def run(payload):
    response = subprocess.run(
        [str(ENGINE)], input=json.dumps(payload), capture_output=True, text=True
    )
    assert response.returncode == 0, response.stderr
    return json.loads(response.stdout)


q = run(base)
assert q["available"] and q["sample_count"] == 3 and q["suggested_total"] == 130, q
assert q["price"]["total_with_tax"] == 146.9 and q["price"]["profit_amount"] == 30, q
assert q["price"]["material_cost"] == 70 and q["price"]["resource_cost"] == 20
assert q["price"]["adjustment_method"] == "similar_orders"
missing = copy.deepcopy(base)
missing["samples"][0]["status"] = "unconfirmed"
assert not run(missing)["available"]
duplicate = copy.deepcopy(base)
for sample in duplicate["samples"]:
    sample["quote_id"] = "one-order"
assert run(duplicate)["sample_count"] == 1 and not run(duplicate)["available"]
outlier = copy.deepcopy(base)
bad = copy.deepcopy(base["samples"][1])
bad.update(id="outlier", quote_id="outlier")
bad["price"]["total_cost"] = 900
outlier["samples"].append(bad)
assert run(outlier)["outlier_count"] == 1 and run(outlier)["suggested_total"] == 130
limited = copy.deepcopy(base)
for sample in limited["samples"]:
    sample["price"]["total_cost"] = sample["price"]["cost_total"] * 1.8
assert run(limited)["suggested_total"] == 138 and run(limited)["limited"]
changed = copy.deepcopy(base)
changed["base"]["price"].update(cost_total=200, total_cost=240)
assert (
    run(changed)["suggested_total"] == 260
), "Historical amounts must be normalized to current cost"
other = copy.deepcopy(base)
for sample in other["samples"]:
    sample["input"]["quote_context"]["customer"] = "other-customer"
assert run(other)["available"] and run(other)["suggested_total"] == 130
mixed_sources = copy.deepcopy(base)
for sample, source in zip(mixed_sources['samples'], ['demo', 'actual', 'unspecified']):
    sample['source'] = source
assert run(mixed_sources)['available'] and run(mixed_sources)['sample_count'] == 3
for label, mutation in [
    ("future", lambda s: s.update(at="2027-01-01")),
    ("old", lambda s: s.update(at="2020-01-01")),
    ("quantity", lambda s: s["input"].update(quantity="1000")),
    ("derived", lambda s: s["price"].update(adjustment_method="similar_orders")),
    ("item", lambda s: s["input"].update(item="other")),
]:
    case = copy.deepcopy(base)
    for sample in case["samples"]:
        mutation(sample)
    assert not run(case)["available"], label
repeated = copy.deepcopy(base)
repeated["base"]["current_total"] = 130
assert run(repeated)["adjustment_amount"] == 0
discounted = copy.deepcopy(base)
discounted["base"]["price"].update(
    total_cost=108, total_with_tax=122.04, discount_applied=10, discount_amount=12
)
revised = run(discounted)["price"]
assert revised["total_cost"] == 124.2 and revised["discount_amount"] == 13.8
assert revised["profit_amount"] == 38 and revised["total_with_tax"] == 140.35
print(
    "PASS: native similarity weighting, independent samples, outliers, limits, current-cost normalization, tax/cost reconciliation and feedback exclusions."
)
