/***************************************************************************
 * Inventory policy core algorithms (C++).
 *
 * Ports the (T,s,S) math previously implemented in Python:
 *   - normal quantile for service level
 *   - demand mean / sample deviation over an observed history span
 *   - safety stock, EOQ/ROQ and min/max bound combination
 ***************************************************************************/
#pragma once
#ifndef INVENTORYPOLICY_H
#define INVENTORYPOLICY_H

#include "ccAPPS/utils.h"

#include <map>
#include <string>
#include <vector>

using namespace ccAPPS::utils;

namespace ccAPPS {

struct InventoryPolicyParams {
  double service_level = 95.0;
  double leadtime_days = -1.0;      // <0 means use caller lead time
  double leadtime_deviation = 0.0;
  double demand_deviation = -1.0;   // <0 means use caller deviation
  double ss_min_qty = -1.0;         // <0 means unset
  double ss_max_qty = -1.0;
  double ss_min_poc = -1.0;
  double ss_max_poc = -1.0;
  double roq_min_qty = -1.0;
  double roq_max_qty = -1.0;
  double roq_min_poc = -1.0;
  double roq_max_poc = -1.0;
  double fixed_order_cost = 20.0;
  double holding_cost = 0.05;
  bool do_not_stock = false;
  bool mrp = false;  // MRP safety-stock risk excludes distribution review gaps
  double order_minimum = 0.0;
  double order_multiple = 0.0;
  double storage_capacity = 0.0;  // 0 means no configured physical limit
};

struct InventoryPolicyResult {
  double ss = 0.0;
  double roq = 0.0;
  double review_days = 0.0;
  double little_s = 0.0;
  double big_s = 0.0;
  std::vector<std::string> warnings;
};

struct DemandStatsResult {
  double mean = 0.0;
  double deviation = 0.0;
  int days = 0;
};

/* Standard-normal quantile for a service level percentage in [50, 100). */
double inventoryNormalQuantile(double service_level_percent);

/* Mean and sample stdev over [max(first_day, window_start), window_end). */
DemandStatsResult inventoryDemandStats(
    const std::map<Date, double>& quantities, Date first_day, Date window_start,
    Date window_end);

/* Apply frePPLe-style min/max quantity and period-of-cover bounds. */
double inventoryBounded(double value, double mean, double min_qty,
                        double max_qty, double min_poc, double max_poc);

/* Compute safety stock, constrained lot and projected-stock bounds. */
InventoryPolicyResult inventoryPolicyCalculate(double mean, double deviation,
                                               double leadtime_days,
                                               double item_cost,
                                               const InventoryPolicyParams& params,
                                               double review_days = 0.0);

/* Python module entry points. */
PyObject* python_inventory_normal_quantile(PyObject*, PyObject*);
PyObject* python_inventory_demand_stats(PyObject*, PyObject*);
PyObject* python_inventory_policy_calculate(PyObject*, PyObject*, PyObject*);

void registerInventoryPolicyPython();

}  // namespace ccAPPS

#endif
