#pragma once

#include "ccAPPS/inventorypolicy.h"

namespace ccAPPS {

// Additional consumption reserved for planning only, never a customer order.
struct DistributionDemand {
  bool use_forecast = true;
  std::map<Date, double> history;
};
using DistributionDemands = std::map<std::pair<std::string, std::string>, DistributionDemand>;
DistributionDemands loadDistributionDemands(const std::string&, Date);

// Native inventory-to-distribution contract. No Python attributes or callbacks.
struct InventoryReplenishmentPolicy {
  double little_s = 0.0;
  double big_s = 0.0;
  double safety_stock = 0.0;
  double review_days = 1.0;
  double leadtime_days = 0.0;
  double mean = 0.0;
  double deviation = 0.0;
  double cost = 0.0;
  unsigned weekdays = 127;  // Sunday = bit 0, matching the native calendar.
  bool recalculate = false;
  InventoryPolicyParams params;
  // Forecast demand rate and deviation from each date on; empty = constant.
  std::map<Date, std::pair<double, double>> profile;

  void validate() const;
  bool isReviewDay(Date) const;
  double reviewInterval(Date) const;
  Date nextOrderDate(Date) const;
  InventoryPolicyResult levelsAt(Date) const;
};

using InventoryReplenishmentPolicies =
    std::map<std::pair<std::string, std::string>, InventoryReplenishmentPolicy>;

// Read only the current plan's connection. Never infer a scenario from env vars.
InventoryReplenishmentPolicies loadInventoryReplenishmentPolicies(
    const std::string& connection, Date current);

double inventoryReplenishmentQuantity(double little_s, double big_s,
                                      double inventory_position);

double inventoryPositionQuantity(double onhand,
                                 const std::vector<double>& commitments,
                                 double backlog);

struct InventoryPositionState {
  double position = 0.0;
  double ratio = 0.0;
  double replenishment = 0.0;
  double little_s = 0.0;
  double big_s = 0.0;
  double backlog = 0.0;
  double timing_shortage = 0.0;
  double assessed_inventory = 0.0;
  std::string assessed_date;
  std::string assessment_start, assessment_end;
  double protection_days = 0.0;
  bool has_ratio = false;
  std::string risk;
};

InventoryPositionState inventoryPositionState(double position, double s, double S);
std::map<std::pair<std::string, std::string>, InventoryPositionState>
loadInventoryPositions(const std::string& connection, Date current);
void registerInventoryPositionPython();

}  // namespace ccAPPS
