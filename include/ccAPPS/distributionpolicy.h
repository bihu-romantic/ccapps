/***************************************************************************
 * Distribution planning core algorithms (C++).
 *
 * Implements frePPLe-style:
 *   - inventory rebalancing (reverse distribution orders)
 *   - push-mode allocation by push priority weights
 *   - fair-share scaling of scarce upstream supply
 ***************************************************************************/
#pragma once
#ifndef DISTRIBUTIONPOLICY_H
#define DISTRIBUTIONPOLICY_H

#include "ccAPPS/utils.h"

#include <string>
#include <vector>

using namespace ccAPPS::utils;

namespace ccAPPS {

struct DistPoint {
  std::string item;
  std::string location;
  double onhand = 0.0;
  double ss = 0.0;
  double roq = 0.0;
  double high = 0.0;
  double mean = 0.0;
  double cost = 0.0;
  bool push_mode = false;
};

struct DistRoute {
  long id = 0;
  std::string item;
  std::string origin;
  std::string destination;
  double leadtime_days = 0.0;
  double push_priority = 1.0;
  int priority = 1;
};

struct DistOrderNeed {
  std::string reference;
  std::string item;
  std::string origin;
  std::string destination;
  double quantity = 0.0;
};

struct DistProposal {
  std::string item;
  std::string origin;
  std::string destination;
  double quantity = 0.0;
  double leadtime_days = 0.0;
  std::string remark;
  std::string reference;  // for fair-share updates
  double previous = 0.0;
};

struct DistRebalanceThresholds {
  double part_cost = 0.0;   // minimum item unit cost; 0 disables
  double total_cost = 0.0;  // minimum qty * unit cost; 0 disables
  // Legacy field kept for ABI/Python kwarg compatibility. Ignored: surplus
  // protection is time-phased in SolverDistribution, not mean*cover-days.
  double burnout_days = 0.0;
};

std::vector<DistProposal> distributionRebalance(
    const std::vector<DistPoint>& points, const std::vector<DistRoute>& routes,
    const DistRebalanceThresholds& thresholds);

std::vector<DistProposal> distributionPush(const std::vector<DistPoint>& points,
                                           const std::vector<DistRoute>& routes);

std::vector<DistProposal> distributionFairShare(
    const std::vector<DistOrderNeed>& orders,
    const std::vector<DistPoint>& points);

PyObject* python_distribution_rebalance(PyObject*, PyObject*, PyObject*);
PyObject* python_distribution_push(PyObject*, PyObject*, PyObject*);
PyObject* python_distribution_fair_share(PyObject*, PyObject*, PyObject*);

void registerDistributionPolicyPython();

}  // namespace ccAPPS

#endif
