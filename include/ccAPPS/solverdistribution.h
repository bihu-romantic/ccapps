/***************************************************************************
 * Distribution network solver (plan.solver=distribution).
 *
 * Level-by-level, time-phased planner for distribution / purchase networks:
 *   1) Bucket open demand by due date per buffer
 *   2) Net against on-hand / confirmed inbound, then roll needs upstream
 *   3) Create dated POs at ItemSupplier roots
 *   4) Allocate scarce supply downstream (fair share or priority)
 *   5) Create dated DOs and deliveries
 *   6) Inventory rebalance: reverse DO when a destination is above target
 *   7) Optional push of excess (buffer.push_mode / route push_priority)
 *   8) Manufacturing/BOM nodes: skip or MRP-fallback (bomMode)
 *
 * Not a replacement for finite-capacity FAS on complex BOM models.
 ***************************************************************************/
#pragma once
#ifndef SOLVERDISTRIBUTION_H
#define SOLVERDISTRIBUTION_H

#include "ccAPPS/solver.h"
#include "ccAPPS/inventoryreplenishment.h"

#include <cfloat>
#include <map>
#include <string>
#include <vector>

namespace ccAPPS {

/* Implemented by the forecast module (libforecast). No-op-safe when the
 * module is linked: creates open ForecastBucket demands from forecastnet. */
size_t ensureForecastDemandsForPlanning();

class SolverDistribution : public Solver {
 public:
  using Solver::solve;

  SolverDistribution() { initType(metadata); }
  ~SolverDistribution() override {}

  static int initialize();
  static PyObject* create(PyTypeObject*, PyObject*, PyObject*);
  static PyObject* commit(PyObject*, PyObject*);
  static PyObject* rollback(PyObject*, PyObject*);
  const MetaClass& getType() const override { return *metadata; }
  static const MetaClass* metadata;

  bool getErasePreviousFirst() const { return erasePreviousFirst; }
  void setErasePreviousFirst(bool b) { erasePreviousFirst = b; }

  short getPlanType() const { return planType; }
  void setPlanType(short value) {
    if (value < 1 || value > 3) throw DataException("Invalid plan type");
    planType = value;
  }

  short getConstraints() const { return constraints; }
  void setConstraints(short value) { constraints = value; }

  bool getFairShare() const { return fairShare; }
  void setFairShare(bool b) { fairShare = b; }

  bool getPushExcess() const { return pushExcess; }
  void setPushExcess(bool b) { pushExcess = b; }

  bool getRebalance() const { return rebalance; }
  void setRebalance(bool b) { rebalance = b; }

  double getRebalancePartCost() const { return rebalancePartCost; }
  void setRebalancePartCost(double);
  double getRebalanceTotalCost() const { return rebalanceTotalCost; }
  void setRebalanceTotalCost(double);

  /* skip | mrp_fallback | forbid */
  const string& getBomMode() const { return bomMode; }
  void setBomMode(const string& value);

  // Native callers can provide policies without a database (eg simulations).
  void setInventoryPolicy(const string& item, const string& location,
                          const InventoryReplenishmentPolicy& policy) {
    policy.validate();
    inventoryPolicies[{item, location}] = policy;
  }

  void solve(void* v = nullptr) override;

 private:
  struct NodeKey {
    Item* item = nullptr;
    Location* location = nullptr;
    bool operator<(const NodeKey& o) const {
      if (item != o.item) return item < o.item;
      return location < o.location;
    }
  };

  struct Edge {
    ItemDistribution* route = nullptr;
    NodeKey origin;
    NodeKey destination;
    int priority = 1;
    double push_priority = 1.0;
    Duration leadtime;
    double size_minimum = 1.0;
    double size_multiple = 1.0;
    double size_maximum = DBL_MAX;
  };

  struct Period {
    Date due;
    Date release = Date::infinitePast;
    double demand = 0.0;
    double need = 0.0;       // local + dependent net need at this due
    double dependent = 0.0;  // rolled-up child need at this due
    double allocated = 0.0;  // supply assigned covering this due
    std::vector<Demand*> demands;
  };

  struct Node {
    Buffer* buffer = nullptr;
    NodeKey key;
    short level = 0;
    bool manufacturing = false;
    double ss = 0.0;
    double onhand = 0.0;
    double rebalance_in = 0.0;  // prevent duplicate safety-stock rebalancing
    std::map<Date, double> stock;  // dated receipts and committed withdrawals
    bool inventory_policy = false;
    InventoryReplenishmentPolicy policy;
    // Actual generated flows are replaced by per-demand allocations during
    // netting only. Availability and deliveries retain their real dates.
    std::map<Date, double> planned_flows;
    std::map<Date, double> allocated_dependent;
    std::vector<Period> periods;
    std::vector<Demand*> demands;
  };

  bool erasePreviousFirst = true;
  short planType = 1;
  short constraints = 0;
  bool fairShare = true;
  bool pushExcess = true;
  bool rebalance = true;
  double rebalancePartCost = 0.0;
  double rebalanceTotalCost = 0.0;
  string bomMode = "mrp_fallback";
  mutable SolverCreate mrpExpander;
  InventoryReplenishmentPolicies inventoryPolicies;

  static double roundLot(double qty, double minimum, double multiple,
                         double maximum);
  static double roundLotFit(double qty, double minimum, double multiple,
                            double maximum, double available);
  static double safetyStockAt(Buffer* buffer, Date when);
  static double stockAt(const Node& node, Date when);
  static void netNode(Node& node);
  static double capacityAvailable(const Node&, Date);
  static std::map<Date,double> projectedEvents(const Node&);
  static double projectedAt(const Node&, Date);
  static double protectedSurplus(const Node&, Date);
  void loadRebalanceThresholds(const std::string&);
  static bool isManufacturingBuffer(Buffer* buffer);
  static Period& ensurePeriod(Node& node, Date due);

  void eraseProposedPlans() const;
  void collectNodes(std::map<NodeKey, Node>& nodes) const;
  void collectEdges(std::vector<Edge>& edges) const;
  void computeLevels(std::map<NodeKey, Node>& nodes,
                     const std::vector<Edge>& edges) const;
  void prepareInventoryPolicies(std::map<NodeKey, Node>& nodes) const;
  void netPeriods(std::map<NodeKey, Node>& nodes) const;
  void rollupNeeds(std::map<NodeKey, Node>& nodes,
                   const std::vector<Edge>& edges) const;
  void createPurchases(std::map<NodeKey, Node>& nodes) const;
  void allocateDownstream(std::map<NodeKey, Node>& nodes,
                          const std::vector<Edge>& edges) const;
  void createDeliveries(std::map<NodeKey, Node>& nodes) const;
  void rebalanceInventory(std::map<NodeKey, Node>& nodes,
                          const std::vector<Edge>& edges) const;
  void pushExcessInventory(std::map<NodeKey, Node>& nodes,
                           const std::vector<Edge>& edges) const;
  void fallbackManufacturing(std::map<NodeKey, Node>& nodes) const;
  static double bufferMaximumAt(Buffer* buffer, Date when);
  OperationPlan* createPlan(Operation* oper, double qty, Date end,
                            Demand* demand = nullptr,
                            Date release = Date::infinitePast) const;
};

}  // namespace ccAPPS

#endif
