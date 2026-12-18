# BOM demand to raw-material inventory targets

The calculation lives in `src/solver/inventorybom.cpp`. Django only supplies the
scenario connection, persists returned statistics, and displays the results.
`compute_inventory` feeds the native raw-demand mean/deviation into the existing
native `(T,s,S)` calculation. No Python BOM explosion or demand-stat algorithm is
introduced.

## Sources and parameters

Maintain these in the existing parameter table:

- `inventoryplanning.raw_demand_source = auto` (default): use active manufacturing
  orders in the window when present; otherwise estimate from independent demand.
- `production_plan`: read negative MO/WO material flows at their real dates.
  Never re-explode already planned intermediate quantities or add their forecast
  again. A missing material ledger falls back to that operation's direct BOM and
  order dates, with a visible warning. Transfer-batch timing requires real flows.
- `forecast_bom`: use open customer demand plus stored net forecast for planned
  forecast records. Net finished/intermediate inventory and firm supplies, select
  one effective priority path, and recurse through BOM and transfer paths. Old
  proposed MOs are ignored. Firm MO raw requirements are included once alongside
  the uncovered forecast estimate.
- `history`: leave existing historical-demand behavior unchanged.
- `inventoryplanning.bom_horizon_days = 90` (default): 2–730 days; include zero-use
  days when computing the mean and sample deviation.

The forecast path is a quantity/date estimate, not a second finite-capacity
manufacturing solver. Routing, effective flow alternatives, output coefficients,
fixed consumption, minimum/multiple lots and transfer offsets are supported.
Split and transfer-batch estimates explicitly require production-plan flows.
Ties between supply types choose purchase, then transfer, then manufacture;
actual manufacturing-plan flow data remains authoritative.

## Inventory boundaries

Automatic raw candidates are unmanufactured inputs of the BOM at their consuming
locations. Their own on-hand and incoming purchases are **not** subtracted from
consumption statistics. They are netted later when calculating replenishment.
Finished and intermediate inventory can reduce the manufacturing quantity that
needs a deeper BOM expansion.

In manufacturing scenarios, automatic target calculation updates raw candidates
and explicitly configured stock points. Other existing policy results are left
alone. Distribution-only scenarios keep the historical behavior. An explicit
`raw_only=True` calculation can initialize only raw results without publishing
buffer targets. The public engine source reads do not modify orders or stock.

Results record `details.demand_source` and `details.bom_demand`, including the
window, raw gross quantity, daily quantities, consuming operations, statistics,
and warnings. The inventory detail view shows a raw-demand chart and provenance,
instead of presenting it as an independent customer-sales forecast.

Production-plan mode covers only orders already present in the saved plan. It
must not be interpreted as covering customer demand that has not yet been planned.
Recalculate inventory policies after production-plan changes to refresh statistics.
The daily-use standard deviation describes the planned usage pattern, not a
measured forecast error; demand-deviation overrides and SS bounds remain available.

## Verification

```sh
venv/bin/cmake -S . -B build
venv/bin/cmake --build build --target inventory_bom_tests -j 4
build/src/inventory_bom_tests
```

With the usual engine runtime/library paths and `CCAPPS_TEST_DB_CONNECTION` set:

```sh
build/src/inventory_bom_tests database
build/src/inventory_bom_tests production_plan
build/src/inventory_bom_tests forecast_bom
```

The database case creates and drops an isolated test schema. The last two modes
only read scenario1 and validate its four raw materials. No test regenerates or
exports the scenario's production, purchase or distribution orders.

Co-product operations also require production-plan flows in forecast mode,
because a single-output estimate must not count shared input twice.
