#pragma once
#include "ccAPPS/inventorypolicy.h"
#include <set>

namespace ccAPPS {
using InventoryPoint = std::pair<std::string, std::string>;
struct InventoryDemandChoice {
  InventoryPoint point;
  bool use_forecast = true;
  bool forecast_available = false;
  double historical_quantity = 0, future_quantity = 0, minimum_ratio = 0;
  int history_days = 0, coverage_days = 0, required_days = 0;
  std::string reason;
};
using InventoryDemandChoices = std::map<InventoryPoint, InventoryDemandChoice>;
InventoryDemandChoices loadInventoryDemandSelection(const std::string&, Date);
struct InventoryBomFlow {
  InventoryPoint point;
  double quantity = 0;
  double fixed = 0;
  long offset = 0;
  std::string type = "start";
  std::string alternate;
  int priority = 1;
  Date start = Date::infinitePast;
  Date end = Date::infiniteFuture;
};
struct InventoryBomOperation {
  std::string name, type, parent;
  InventoryPoint output;
  int priority = 1;
  long duration = 0;
  double duration_per = 0;
  double minimum = 0, multiple = 0;
  Date start = Date::infinitePast;
  Date end = Date::infiniteFuture;
  std::vector<InventoryBomFlow> flows;
  std::vector<std::string> children;
};
struct InventoryBomRoute {
  InventoryPoint destination;
  std::string origin;
  int priority = 1;
  long leadtime = 0;
  Date start = Date::infinitePast;
  Date end = Date::infiniteFuture;
};
struct InventoryBomRequest { InventoryPoint point; Date due; double quantity = 0; };
struct InventoryBomSeries {
  std::map<Date, double> quantities;
  std::set<std::string> operations;
  std::vector<std::string> warnings;
  DemandStatsResult stats;
  std::string source;
  Date start, end;
  double total = 0;
  InventoryDemandChoices demand_selection;
};
using InventoryBomSeriesMap = std::map<InventoryPoint, InventoryBomSeries>;
struct InventoryBomModel {
  std::map<std::string, InventoryBomOperation> operations;
  std::map<InventoryPoint, std::vector<std::string>> producers;
  std::vector<InventoryBomRoute> purchases, transfers;
  std::map<std::string, std::string> item_parents;
  std::map<InventoryPoint, std::map<Date, double>> stock;
  std::set<InventoryPoint> raw_points;
};
// A quantity/date estimate only. Finite capacity and actual batch consumption
// come from production-plan material flows, which are the preferred source.
InventoryBomSeriesMap projectInventoryBom(InventoryBomModel model,
    std::vector<InventoryBomRequest> requests, Date start, Date end);
InventoryBomSeriesMap loadInventoryBomDemand(const std::string& connection,
    Date current, int horizon_days = 0, const std::string& source = "");
void registerInventoryBomPython();
}  // namespace ccAPPS
