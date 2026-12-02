"""Regression checks against the compiled C++ quotation executable."""

import copy
import json
import subprocess
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "bin/ccapps-quote-cost"
base = {
    "item": "finished",
    "location": "factory",
    "quantity": "5",
    "operation": "",
    "settings": {"margin_rate": "20", "discount_rate": "10", "tax_rate": "13"},
    "items": [{"name": "finished", "cost": "100"}, {"name": "raw", "cost": "3"}],
    "operations": [
        {
            "name": "make",
            "item_id": "finished",
            "location_id": "factory",
            "type": "fixed_time",
            "cost": "2",
            "duration": 3600,
        }
    ],
    "resources": [{"name": "machine", "cost": "10"}],
    "suboperations": [],
    "flows": [
        {"operation_id": "make", "item_id": "finished", "quantity": "1"},
        {"operation_id": "make", "item_id": "raw", "quantity": "-2"},
    ],
    "loads": [{"operation_id": "make", "resource_id": "machine", "quantity": "1"}],
    "suppliers": [],
    "distributions": [],
}


def run(data, error=False):
    process = subprocess.run(
        [str(ENGINE)],
        input=json.dumps(data),
        text=True,
        capture_output=True,
        check=False,
    )
    if error:
        assert process.returncode != 0, process.stdout
        return process.stderr
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


q = run(base)
assert (
    q["material_cost"] == 30 and q["resource_cost"] == 10 and q["operation_cost"] == 10
)
assert q["total_cost"] == 54 and q["total_with_tax"] == 61.02, q
assert q["cost_complete"]
credit = copy.deepcopy(base)
credit["operations"][0]["sizeminimum"] = "10"
credit["settings"] = {"batch_cost_allocation": "inventory_credit"}
assert run(credit)["total_cost"] == 45
full = copy.deepcopy(credit)
full["settings"]["batch_cost_allocation"] = "full_batch"
assert run(full)["total_cost"] == 90
included = copy.deepcopy(base)
included["settings"] = {"operation_cost_includes_resources": True}
assert run(included)["resource_cost"] == 0 and run(included)["total_cost"] == 40
missing = copy.deepcopy(base)
missing["resources"][0]["cost"] = None
assert not run(missing)["cost_complete"] and run(missing)["quote_warnings"]
cycle = copy.deepcopy(base)
cycle["flows"][1]["item_id"] = "finished"
assert "循环" in run(cycle, error=True)
invalid = copy.deepcopy(base)
invalid["quantity"] = "NaN"
assert "有限" in run(invalid, error=True)
yielded = copy.deepcopy(base)
yielded["flows"][0]["quantity"] = "2"
yielded["settings"] = {}
assert run(yielded)["total_cost"] == 30
purchase = copy.deepcopy(base)
purchase["operations"] = []
purchase["flows"] = []
purchase["loads"] = []
purchase["settings"] = {}
purchase["suppliers"] = [
    {
        "item_id": "finished",
        "location_id": "factory",
        "supplier_id": "vendor",
        "cost": "4",
        "sizeminimum": "10",
    }
]
assert run(purchase)["total_cost"] == 20
purchase["settings"] = {"batch_cost_allocation": "full_batch"}
assert run(purchase)["total_cost"] == 40
routed = copy.deepcopy(base)
routed["location"] = "shop"
routed["settings"] = {}
routed["distributions"] = [
    {"item_id": "finished", "location_id": "shop", "origin_id": "factory", "cost": "2"}
]
assert run(routed)["total_cost"] == 60
inherited = copy.deepcopy(routed)
inherited["items"].append({"name": "all-items"})
inherited["items"][0]["owner_id"] = "all-items"
inherited["distributions"][0]["item_id"] = "all-items"
assert run(inherited)["total_cost"] == 60
aggregated = run(
    {
        "action": "aggregate",
        "lines": [{"name": "line1", "price": q}, {"name": "line2", "price": q}],
    }
)
assert aggregated["total_cost"] == 108 and aggregated["total_with_tax"] == 122.04
assert aggregated["material_cost"] == 60 and aggregated["line_count"] == 2
assert aggregated["cost_complete"]
partial = dict(q, cost_complete=False, quote_warnings=["缺少费率"])
assert not run({"action": "aggregate", "lines": [{"name": "line1", "price": partial}]})[
    "cost_complete"
]
assert "1至50" in run({"action": "aggregate", "lines": []}, error=True)

print(
    "PASS: C++ BOM, resource hours, yield, batch allocation, purchase MOQ, distribution shipping, tax/margin/discount, missing costs, cycles, invalid quantities."
)
