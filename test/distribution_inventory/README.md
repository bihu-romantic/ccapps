# Native inventory replenishment integration

The distribution solver reads inventory targets directly with the existing C++
`DatabaseReader` and `Plan::getDBconnection()`. No Python property synchronization
is used for s, S, safety stock, or review calendars.

- Source: the current scenario's `safetystock_inventoryresult`, joined to `buffer`
  and `item`. Effective numeric parameters come from the result's `details.params`.
- Review weekdays: assigned replenishment calendar, falling back to the default
  calendar named `每天`, or all weekdays when calendar tables are unavailable.
- At each review, inventory position includes on-hand, outstanding replenishment,
  committed withdrawals, and consumption through that review. Future forecast is
  consumed over time rather than deducted a second time from a threshold that
  already covers expected lead-time demand.
- Below s, request S minus inventory position. Proposed orders count as on-order
  at their release date, preventing duplicate replenishment at later reviews.
- Review intervals and statistical targets are calculated with the native
  inventory-policy math, including unequal intervals such as Monday/Thursday.
- Requests use the existing dated PO/DO allocation and fair-share logic. Lot
  constraints still apply; rounding can result in inventory above S.
- Non-stock policies, batch buffers, explicit min/max-calendar buffers, and
  manufacturing nodes retain their existing planning behavior.
- Missing result tables retain demand-driven planning. Invalid or stale target
  rows fail before prior proposed orders are erased; recalculate inventory
  management for the scenario's business date before planning.

The normal application task sequence already sets the native database connection
and computes inventory results before solving. Neither scenario selection nor
connection credentials are inferred by the native policy loader.

Build the native regression executable explicitly:

```sh
venv/bin/cmake -S . -B build
venv/bin/cmake --build build --target distribution_inventory_tests -j 4
```

Run these cases with the build library directory first in the library search path
and the Python runtime configured as required by the existing engine:

```sh
for name in math below above onorder forecast_once repeat_reviews calendar \
            distribution batches repeat_solve network_policies \
            network_policy_purchase distribution_batches; do
  build/src/distribution_inventory_tests "$name" || exit 1
done
```

Optional PostgreSQL tests use `CCAPPS_TEST_DB_CONNECTION`:

- `database_read` reads existing policy rows using the scenario business date.
- `database` creates an isolated, process-specific schema, exercises native
  loading and solving, then drops the schema. Application tables are untouched.
