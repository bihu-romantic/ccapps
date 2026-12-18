Projected inventory replenishment
================================

MRP core is unchanged. Distribution now also plans explicit dated demand plus
safety stock, rather than inventory-position (T,s,S) triggers.

- Orders and planned net forecast buckets are separate demand inputs. Forecast
  is materialized in the engine, never inserted as fictitious sales orders.
- Lower stock bound = safety stock; target = safety stock + constrained lot.
  Expected lead-time demand is NOT added to the stock bound.
- Distribution projects dated stock, firm receipts, local demand and dependent
  transfers. A projected shortfall triggers replenishment to the target.
- Generated supply is allocated once to its requesting period during netting,
  with batch surplus carried into later periods. Real receipt dates remain
  authoritative for stock availability, capacity and customer deliveries.
- Late firm receipts cannot hide an earlier shortage. Infeasible deadlines
  result in late/unmet deliveries; future supply is never available early.
- Delivery/replenishment calendars constrain release dates; they do not create
  artificial review-date demand. Distribution safety stock can still cover the
  uncertainty over lead time and the calendar gap. This is risk coverage only.
- MRP continues to receive safety stock / safety stock + lot as buffer bounds.
  Distribution reads its target results directly. The legacy little_s/big_s JSON
  fields remain compatibility aliases for lower/upper projected-stock bounds.
  Legacy saved targets recover only the lot width, not expected-demand coverage.

Per-buffer or business-rule parameters:
- replenishment_mode: 0 auto, 1 MRP, 2 distribution (executor selection only).
- order_minimum / order_multiple: minimum lot and compatible case size.
- storage_capacity: per-item/location ceiling (0 unlimited); not shared capacity.
- fixed_order_cost, holding_cost and ROQ bounds continue to constrain lot size.

Distribution PO/DO receipt capacity checks, route lot splitting, fair share,
rebalance, push and manufacturing fallback remain in effect. Capacity is not a
hard constraint on MRP receipts; MRP core is unchanged.

Recalculate saved targets after upgrading. Production plans and stock quantities
are never rewritten merely by calculating targets.

Native regression cases include dated_demand, two_demands, late_onorder,
forecast_once, calendar, case_capacity, capacity_onorder, network_policy_purchase,
repeat_solve, mrp_policy, strategy_math and isolated database fixtures.

Rebalancing protection and value filters
---------------------------------------
Rebalancing is evaluated after a first roll-up of downstream dated requirements.
A candidate donor retains its current target, and the smallest future projected
balance above safety stock caps the transfer. Dated firm receipts may support a
transfer only when they arrive before the consumption they cover. Pending sales
and net forecast buckets are protected, as are dependent transfers for children.
Already planned deliveries/transfers are not subtracted twice. After rebalancing,
requirements are rebuilt to account for the returned stock before purchasing.
Push uses the same protected surplus so it cannot undo those reservations.

The active main solver reads these scenario parameters before changing plans:
- distribution.rebalancing_part_cost_threshold: minimum item unit value.
- distribution.rebalancing_total_cost_threshold: minimum actual transfer quantity
  multiplied by item unit value, after lot rounding. Zero disables either filter.
Invalid, negative, or nonfinite thresholds fail explicitly. These are merchandise
value filters, not transport cost estimates. They apply to forward/reverse
rebalancing and the global-purchase excess-return path.

The former distribution.rebalancing_burnout_threshold is deprecated and ignored
by the main solver. Do not derive projected surplus from historical mean times a
fixed cover period. Migration 0002 labels the old parameter as inactive without
changing its stored value or existing monetary settings.
