/***************************************************************************
 * Distribution network solver (plan.solver=distribution).
 ***************************************************************************/

#include "ccAPPS/solverdistribution.h"
#include "ccAPPS/database.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <unordered_set>

namespace ccAPPS {

const MetaClass* SolverDistribution::metadata = nullptr;

namespace {

Duration leadTimeOf(const ItemDistribution* route) {
  return route ? route->getLeadTime() : Duration(0L);
}

double compatibleMultiple(double route, double configured) {
  if (configured <= ROUNDING_ERROR) return route;
  if (route <= ROUNDING_ERROR) return configured;
  const double larger = max(route, configured), smaller = min(route, configured);
  if (std::abs(larger / smaller - std::round(larger / smaller)) > 1e-7)
    throw DataException("Configured case size conflicts with supply route multiple");
  return larger;
}

}  // namespace

void SolverDistribution::setRebalancePartCost(double value) {
  if (!std::isfinite(value) || value < 0)
    throw DataException("Rebalance unit-value threshold must be finite and nonnegative");
  rebalancePartCost = value;
}
void SolverDistribution::setRebalanceTotalCost(double value) {
  if (!std::isfinite(value) || value < 0)
    throw DataException("Rebalance transfer-value threshold must be finite and nonnegative");
  rebalanceTotalCost = value;
}
void SolverDistribution::loadRebalanceThresholds(const std::string& connection) {
  if (connection.empty()) return;
  DatabaseReader db(connection);
  DatabaseStatement exists("select to_regclass('common_parameter') is not null");
  DatabaseResult present(db,exists);
  if (!present.getValueBool(0,0)) return;
  DatabaseStatement query("select name,value from common_parameter where name in "
      "('distribution.rebalancing_part_cost_threshold','distribution.rebalancing_total_cost_threshold')");
  DatabaseResult rows(db,query);
  setRebalancePartCost(0); setRebalanceTotalCost(0);
  for (int row=0;row<rows.countRows();++row) {
    const std::string text=rows.getValueString(row,1);
    size_t used=0; double value;
    try { value=std::stod(text,&used); }
    catch (...) { throw DataException("Invalid rebalance monetary threshold: "+rows.getValueString(row,0)); }
    if (used!=text.size()) throw DataException("Invalid rebalance monetary threshold: "+rows.getValueString(row,0));
    if (rows.getValueString(row,0)=="distribution.rebalancing_part_cost_threshold") setRebalancePartCost(value);
    else setRebalanceTotalCost(value);
  }
}

double SolverDistribution::roundLot(double qty, double minimum, double multiple,
                                    double maximum) {
  if (qty <= ROUNDING_ERROR) return 0.0;
  if (qty < minimum) qty = minimum;
  if (multiple > ROUNDING_ERROR)
    qty = ceil(qty / multiple - ROUNDING_ERROR) * multiple;
  if (qty > maximum) {
    qty = multiple > ROUNDING_ERROR
              ? floor(maximum / multiple + ROUNDING_ERROR) * multiple
              : maximum;
  }
  return qty + ROUNDING_ERROR < minimum ? 0.0 : qty;
}

double SolverDistribution::roundLotFit(double qty, double minimum,
                                       double multiple, double maximum,
                                       double available) {
  if (qty <= ROUNDING_ERROR || available <= ROUNDING_ERROR) return 0.0;
  double asked = min(qty, available);
  double rounded = roundLot(asked, minimum, multiple, maximum);
  if (rounded <= available + ROUNDING_ERROR) return rounded;
  // Scarce: round down to a feasible multiple, never exceed the pool.
  if (multiple > ROUNDING_ERROR) {
    double down =
        floor(available / multiple + ROUNDING_ERROR) * multiple;
    if (down + ROUNDING_ERROR < minimum) return 0.0;
    return min(down, maximum);
  }
  if (available + ROUNDING_ERROR < minimum) return 0.0;
  return min(available, maximum);
}

// Protect already committed future withdrawals as well as today's balance.
double SolverDistribution::stockAt(const Node& node, Date when) {
  double balance = 0.0;
  for (const auto& event : node.stock)
    if (event.first <= when) balance += event.second;
  double available = balance;
  for (const auto& event : node.stock) {
    if (event.first <= when) continue;
    balance += event.second;
    available = min(available, balance);
  }
  return max(0.0, available);
}

std::map<Date,double> SolverDistribution::projectedEvents(const Node& node) {
  auto events=node.stock;
  const Date current=Plan::instance().getCurrent();
  for (const Period& period:node.periods) {
    double local=period.demand;
    if (!period.demands.empty()) {
      local=period.history;
      for (const Demand* demand:period.demands)
        local+=max(0.0,demand->getQuantity()-demand->getPlannedQuantity());
    }
    auto assigned=node.allocated_dependent.find(max(current,period.due));
    const double dependent=max(0.0,period.dependent-(assigned==node.allocated_dependent.end()?0.0:assigned->second));
    events[max(current,period.due)]-=local+dependent;
  }
  // Inventory calendar boundaries must be checked even without a material flow.
  if (node.buffer) for (auto event=node.buffer->getFlowPlans().begin();event!=node.buffer->getFlowPlans().end();++event)
    if ((event->getEventType()==3 || event->getEventType()==4) && event->getDate()>=current && event->getDate()<Date::infiniteFuture)
      events[event->getDate()]+=0;
  if (node.inventory_policy)
    for (const auto& point:node.policy.profile)
      if (point.first>=current) events[point.first]+=0.0;
  if (node.inventory_policy && node.policy.recalculate) {
    // Statistical safety stock can change with unequal weekly order gaps.
    // Between material events the balance is constant, so one full weekly
    // cycle after each event checks every possible safety-stock level.
    std::vector<Date> anchors{current};
    for (const auto& event:events)
      if (event.first>=current && event.first<Date::infiniteFuture-Duration(8L*86400)) anchors.push_back(event.first);
    for (Date anchor:anchors) {
      Date day(anchor.toString("%Y-%m-%d").c_str(),"%Y-%m-%d");
      for (int offset=0;offset<8;++offset,day+=Duration(86400L))
        if (day>=current && node.policy.isReviewDay(day)) events[day]+=0.0;
    }
  }
  return events;
}

double SolverDistribution::projectedAt(const Node& node,Date when) {
  double balance=0;
  for (const auto& event:projectedEvents(node)) if (event.first<=when) balance+=event.second;
  return balance;
}

double SolverDistribution::protectedSurplus(const Node& node,Date when) {
  const auto events=projectedEvents(node);
  double balance=0;
  for (const auto& event:events) if (event.first<=when) balance+=event.second;
  auto lower=[&](Date date) { return node.inventory_policy?node.policy.levelsAt(date).ss:safetyStockAt(node.buffer,date); };
  const double target=node.inventory_policy?node.policy.levelsAt(when).big_s:bufferMaximumAt(node.buffer,when);
  double excess=balance-max(target,lower(when));
  for (const auto& event:events) {
    if (event.first<=when) continue;
    balance+=event.second;
    excess=min(excess,balance-lower(event.first));
  }
  return max(0.0,excess);
}

double SolverDistribution::capacityAvailable(const Node& node, Date receipt) {
  if (!node.inventory_policy || node.policy.params.storage_capacity <= 0.0) return DBL_MAX;
  auto events = node.stock;
  for (const auto& period : node.periods) {
    // Fulfilled deliveries are already present in node.stock. Only residual
    // demand can free additional space before a future receipt.
    double pending=period.demand;
    if (!period.demands.empty()) {
      pending=period.history;
      for (const Demand* demand:period.demands)
        pending+=max(0.0,demand->getQuantity()-demand->getPlannedQuantity());
    }
    events[max(Plan::instance().getCurrent(), period.due)]-=pending;
  }
  events[receipt] += 0.0;
  double balance = 0.0, peak = 0.0;
  for (const auto& event : events) {
    balance += event.second;
    if (event.first >= receipt) peak = max(peak, balance);
  }
  return max(0.0, node.policy.params.storage_capacity - peak);
}

void SolverDistribution::netNode(Node& node) {
  if (node.inventory_policy) {
    const Date current = Plan::instance().getCurrent();
    auto events = node.stock;
    for (const auto& flow : node.planned_flows) events[flow.first] -= flow.second;
    for (const Period& period : node.periods)
      events[max(current,period.due)] += period.allocated - period.demand - period.dependent;
    auto event = events.begin();
    double balance = 0.0;
    for (Period& period : node.periods) {
      Date due = max(current,period.due);
      while (event != events.end() && event->first <= due) {
        balance += event->second;
        ++event;
      }
      const auto levels = node.policy.levelsAt(due);
      // A partially filled request stays active until its target is reached;
      // crossing the safety threshold mid-allocation must not cancel the rest.
      const bool partial = period.allocated > ROUNDING_ERROR &&
          period.need > period.allocated + ROUNDING_ERROR;
      const double required = partial ? max(0.0,levels.big_s-balance)
          : inventoryReplenishmentQuantity(levels.ss,levels.big_s,balance);
      double additional = roundLot(required, node.policy.params.order_minimum,
          node.policy.params.order_multiple, DBL_MAX);
      // Rounding up to a case multiple would overshoot S. One case less
      // still restores s, so the stock stays within [s, S].
      const double multiple = node.policy.params.order_multiple;
      if (multiple > ROUNDING_ERROR && additional > required + ROUNDING_ERROR) {
        const double down = additional - multiple;
        if (down > ROUNDING_ERROR &&
            down + ROUNDING_ERROR >= node.policy.params.order_minimum &&
            balance + down >= levels.ss - ROUNDING_ERROR)
          additional = down;
      }
      period.need = period.allocated + additional;
      // Virtual coverage prevents ordering the same shortfall twice. Only
      // node.stock (actual receipt dates) is used to promise customer delivery.
      balance += additional;
      Date wanted_release = due - Duration(static_cast<long>(ceil(node.policy.leadtime_days * 86400.0)));
      if (wanted_release < current) wanted_release = current;
      // Last open day at or before the desired release; otherwise the next
      // feasible open day. A late order must remain visible as a late receipt.
      Date release = wanted_release;
      for (int days = 0; days < 7 && !node.policy.isReviewDay(release); ++days)
        release -= Duration(86400L);
      period.release = release >= current ? release : node.policy.nextOrderDate(current);
    }
    return;
  }
  Node projected = node;
  for (Period& period : node.periods) {
    double required = period.demand + period.dependent;
    double cover = min(required, stockAt(projected, period.due));
    projected.stock[period.due] -= cover;
    period.need = required - cover;
  }
  if (node.ss > ROUNDING_ERROR) {
    Date due = node.periods.empty() ? Plan::instance().getCurrent()
                                  : node.periods.front().due;
    double gap = max(0.0, node.ss - stockAt(projected, due));
    ensurePeriod(node, due).need += gap;
  }
}

double SolverDistribution::safetyStockAt(Buffer* buffer, Date when) {
  if (!buffer) return 0.0;
  if (Calendar* cal = buffer->getMinimumCalendar()) {
    if (CalendarBucket* bucket = cal->findBucket(when, true))
      return bucket->getValue();
  }
  return buffer->getMinimum();
}

double SolverDistribution::bufferMaximumAt(Buffer* buffer, Date when) {
  if (!buffer) return 0.0;
  if (Calendar* cal = buffer->getMaximumCalendar()) {
    if (CalendarBucket* bucket = cal->findBucket(when, true))
      return bucket->getValue();
  }
  return buffer->getMaximum();
}

// Decide once for the whole network. Generated purchasing, transport,
// inventory and delivery operations must never trigger manufacturing.
bool SolverDistribution::hasManufacturing() {
  const Date current = Plan::instance().getCurrent();
  for (auto& op : Operation::all()) {
    if (op.getHidden() || op.getPriority() <= 0 || op.getEffectiveEnd() <= current ||
        op.hasType<OperationItemSupplier, OperationItemDistribution>() ||
        op.hasType<OperationInventory, OperationDelivery>())
      continue;
    if (op.getItem() || op.hasType<OperationRouting>()) return true;
    for (auto& flow : op.getFlows())
      if (flow.isProducer()) return true;
  }
  return false;
}

PyObject* SolverDistribution::requiresMRP(PyObject*, PyObject*) {
  try {
    return PyBool_FromLong(hasManufacturing());
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

SolverDistribution::Period& SolverDistribution::ensurePeriod(Node& node,
                                                             Date due) {
  for (Period& period : node.periods)
    if (period.due == due) return period;
  node.periods.push_back(Period());
  node.periods.back().due = due;
  return node.periods.back();
}

void SolverDistribution::eraseProposedPlans() const {
  for (auto& operation : Operation::all())
    operation.deleteOperationPlans(false, true);
}

OperationPlan* SolverDistribution::createPlan(Operation* oper, double qty,
                                              Date end, Demand* demand, Date release) const {
  if (!oper || qty <= ROUNDING_ERROR) return nullptr;
  Date current = Plan::instance().getCurrent();
  if (end < current) end = current;
  // Honour release fence when present.
  if (oper->getFence() && end < current + oper->getFence())
    end = current + oper->getFence();
  OperationPlan* opplan = oper->createOperationPlan(
      qty, Date::infinitePast, end,
      demand ? demand->getBatch() : PooledString(), demand, nullptr, true,
      false);
  if (!opplan) return nullptr;
  if (release && opplan->getStart() < release)
    opplan->setStart(release, false, false);
  if (opplan->getQuantity() <= ROUNDING_ERROR) {
    delete opplan;
    return nullptr;
  }
  opplan->activate();
  return opplan;
}

void SolverDistribution::collectNodes(std::map<NodeKey, Node>& nodes) const {
  const Date current = Plan::instance().getCurrent();

  auto ensure = [&](Item* item, Location* location) -> Node* {
    if (!item || !location) return nullptr;
    NodeKey key{item, location};
    auto found = nodes.find(key);
    if (found != nodes.end()) return &found->second;
    Buffer* buffer = Buffer::findOrCreate(item, location);
    Node node;
    node.buffer = buffer;
    node.key = key;
    node.onhand = buffer->getOnHand(current);
    node.stock[current] = node.onhand;
    for (auto flow = buffer->getFlowPlans().begin();
         flow != buffer->getFlowPlans().end(); ++flow) {
      auto* plan = flow->getOperationPlan();
      if (plan && !plan->getProposed() && flow->getDate() > current)
        node.stock[flow->getDate()] += flow->getQuantity();
    }
    node.ss = safetyStockAt(buffer, current);
    auto inserted = nodes.emplace(key, node);
    return &inserted.first->second;
  };

  for (auto demand = Demand::begin(); demand != Demand::end(); ++demand) {
    if (demand->getStatus() != Demand::STATUS_OPEN) continue;
    // Parent forecast rows are containers; plan their bucket members only.
    if (demand->getType().type == "demand_forecast") continue;
    if (demand->getDue() >= Date::infiniteFuture ||
        demand->getDue() <= Date::infinitePast)
      continue;
    double open = demand->getQuantity() - demand->getPlannedQuantity();
    if (open <= ROUNDING_ERROR) continue;
    Item* item = demand->getItem();
    Location* location = demand->getLocation();
    if (!item || !location) continue;
    if (demand->getType().type == "demand_forecastbucket") {
      auto source = distributionDemands.find({item->getName(), location->getName()});
      if (source != distributionDemands.end() && !source->second.use_forecast) continue;
    }
    Node* node = ensure(item, location);
    if (!node) continue;
    Period& period = ensurePeriod(*node, demand->getDue());
    period.demand += open;
    period.demands.push_back(&*demand);
  }

  for (const auto& point : distributionDemands) {
    if (point.second.history.empty()) continue;
    auto* item = Item::find(point.first.first);
    auto* location = Location::find(point.first.second);
    if (!item || !location) continue;
    auto* node = ensure(item, location);
    if (!node) continue;
    for (const auto& day : point.second.history) {
      auto& period = ensurePeriod(*node, day.first);
      period.history = day.second;
      period.demand += day.second;
    }
  }

  for (const auto& policy : inventoryPolicies) {
    Item* item = Item::find(policy.first.first);
    Location* location = Location::find(policy.first.second);
    if (item && location) ensure(item, location);
  }

  for (auto& buffer : Buffer::all()) {
    Item* item = buffer.getItem();
    Location* location = buffer.getLocation();
    if (!item || !location) continue;
    double ss = safetyStockAt(&buffer, current);
    if (ss <= ROUNDING_ERROR &&
        buffer.getOnHand(current, false) <= ROUNDING_ERROR)
      continue;
    ensure(item, location);
  }

  for (auto& item : Item::all()) {
    auto routes = item.getDistributionIterator();
    while (ItemDistribution* route = routes.next()) {
      if (!route->getPriority()) continue;
      if (!route->getOrigin() || !route->getDestination()) continue;
      ensure(&item, route->getOrigin());
      ensure(&item, route->getDestination());
    }
    auto suppliers = item.getSupplierIterator();
    while (ItemSupplier* supplier = suppliers.next()) {
      if (!supplier->getPriority()) continue;
      if (supplier->getLocation()) ensure(&item, supplier->getLocation());
    }
  }

  for (auto& entry : nodes) {
    Node& node = entry.second;
    stable_sort(node.periods.begin(), node.periods.end(),
                [](const Period& a, const Period& b) { return a.due < b.due; });
  }
}

void SolverDistribution::collectEdges(std::vector<Edge>& edges) const {
  for (auto& item : Item::all()) {
    auto routes = item.getDistributionIterator();
    while (ItemDistribution* route = routes.next()) {
      if (!route->getPriority()) continue;
      Location* origin = route->getOrigin();
      Location* destination = route->getDestination();
      if (!origin || !destination) continue;
      Edge edge;
      edge.route = route;
      edge.origin = NodeKey{&item, origin};
      edge.destination = NodeKey{&item, destination};
      edge.priority = route->getPriority();
      edge.push_priority = route->getDoubleProperty("push_priority", 1.0);
      if (edge.push_priority < 0.0) edge.push_priority = 0.0;
      edge.leadtime = leadTimeOf(route);
      edge.size_minimum = route->getSizeMinimum();
      edge.size_multiple = route->getSizeMultiple();
      edge.size_maximum = route->getSizeMaximum();
      edges.push_back(edge);
    }
  }
}

void SolverDistribution::computeLevels(std::map<NodeKey, Node>& nodes,
                                       const std::vector<Edge>& edges) const {
  std::map<NodeKey, std::vector<NodeKey>> children;
  std::map<NodeKey, int> indegree;
  for (auto& entry : nodes) indegree[entry.first] = 0;
  for (const Edge& edge : edges) {
    if (!nodes.count(edge.origin) || !nodes.count(edge.destination)) continue;
    children[edge.origin].push_back(edge.destination);
    indegree[edge.destination] += 1;
  }

  std::map<NodeKey, short> depth;
  std::vector<NodeKey> queue;
  for (auto& entry : indegree)
    if (entry.second == 0) {
      depth[entry.first] = 0;
      queue.push_back(entry.first);
    }
  for (size_t i = 0; i < queue.size(); ++i) {
    NodeKey cur = queue[i];
    for (const NodeKey& child : children[cur]) {
      short next = static_cast<short>(depth[cur] + 1);
      if (!depth.count(child) || depth[child] < next) depth[child] = next;
      if (--indegree[child] == 0) queue.push_back(child);
    }
  }

  if (queue.size() != nodes.size())
    throw DataException("Distribution network contains a cycle; remove cyclic routes before planning");

  short max_depth = 0;
  for (auto& entry : depth) max_depth = max(max_depth, entry.second);
  for (auto& entry : nodes) {
    short d = depth.count(entry.first) ? depth[entry.first] : 0;
    entry.second.level = static_cast<short>(max_depth - d);
  }
}

void SolverDistribution::prepareInventoryPolicies(std::map<NodeKey, Node>& nodes) const {
  const Date current = Plan::instance().getCurrent();
  for (auto& entry : nodes) {
    Node& node = entry.second;
    auto found = inventoryPolicies.find({entry.first.item->getName(), entry.first.location->getName()});
    if (found == inventoryPolicies.end() || found->second.params.mrp || !node.buffer ||
        node.buffer->getMinimumCalendar() || node.buffer->getMaximumCalendar()) continue;
    node.inventory_policy = true;
    node.policy = found->second;
    node.ss = node.policy.levelsAt(current).ss;
    // Bound checks are needed at every dated consumption and receipt, as
    // well as today. There are no artificial review-date demand buckets.
    ensurePeriod(node,current);
    for (const auto& event : node.stock)
      ensurePeriod(node,max(current,event.first));
    // A forecast-driven target can rise without any material event.
    for (const auto& point : node.policy.profile)
      if (point.first > current) ensurePeriod(node,point.first);
    stable_sort(node.periods.begin(), node.periods.end(),
                [](const Period& a, const Period& b) { return a.due < b.due; });
  }
}

void SolverDistribution::netPeriods(std::map<NodeKey, Node>& nodes) const {
  for (auto& entry : nodes) netNode(entry.second);
}

void SolverDistribution::rollupNeeds(std::map<NodeKey, Node>& nodes,
                                     const std::vector<Edge>& edges) const {
  short max_level = 0;
  for (auto& entry : nodes) max_level = max(max_level, entry.second.level);

  std::map<NodeKey, std::vector<const Edge*>> inbound;
  for (const Edge& edge : edges) {
    if (!nodes.count(edge.origin) || !nodes.count(edge.destination)) continue;
    inbound[edge.destination].push_back(&edge);
  }
  for (auto& entry : inbound) {
    stable_sort(entry.second.begin(), entry.second.end(),
                [](const Edge* a, const Edge* b) {
                  if (a->priority != b->priority)
                    return a->priority < b->priority;
                  return a->route < b->route;
                });
  }

  const Date current = Plan::instance().getCurrent();
  for (short level = 0; level <= max_level; ++level) {
    for (auto& entry : nodes) {
      Node& dest = entry.second;
      if (dest.level != level) continue;
      netNode(dest);
      auto found = inbound.find(entry.first);
      if (found == inbound.end() || found->second.empty()) continue;
      const Edge* edge = found->second.front();
      auto origin_it = nodes.find(edge->origin);
      if (origin_it == nodes.end()) continue;
      Node& origin = origin_it->second;
      for (Period& period : dest.periods) {
        double qty = period.need - period.allocated;
        if (qty <= ROUNDING_ERROR) continue;
        Date origin_due = dest.inventory_policy ? period.release : period.due - edge->leadtime;
        if (origin_due < current) origin_due = current;
        Period& up = ensurePeriod(origin, origin_due);
        up.dependent += qty;
      }
      stable_sort(origin.periods.begin(), origin.periods.end(),
                  [](const Period& a, const Period& b) {
                    return a.due < b.due;
                  });
    }
  }
}

void SolverDistribution::createPurchases(
    std::map<NodeKey, Node>& nodes) const {
  const Date current = Plan::instance().getCurrent();

  std::unordered_set<const Node*> has_inbound;
  for (auto& item : Item::all()) {
    auto routes = item.getDistributionIterator();
    while (ItemDistribution* route = routes.next()) {
      if (!route->getPriority() || !route->getDestination()) continue;
      NodeKey key{&item, route->getDestination()};
      auto it = nodes.find(key);
      if (it != nodes.end()) has_inbound.insert(&it->second);
    }
  }

  for (auto& entry : nodes) {
    Node& node = entry.second;
    if (has_inbound.count(&node)) continue;
    netNode(node);
    Item* item = node.key.item;
    Location* location = node.key.location;
    if (!item || !location || !node.buffer) continue;

    ItemSupplier* best = nullptr;
    auto suppliers = item->getSupplierIterator();
    while (ItemSupplier* supplier = suppliers.next()) {
      if (!supplier->getPriority()) continue;
      if (supplier->getLocation() && supplier->getLocation() != location)
        continue;
      if (!best || supplier->getPriority() < best->getPriority())
        best = supplier;
    }
    if (!best) continue;

    // Time-phased purchase: cover each period's unmet need by its due date.
    for (Period& period : node.periods) {
      netNode(node);
      double uncovered = node.inventory_policy ? period.need - period.allocated : period.need;
      if (uncovered <= ROUNDING_ERROR) continue;

      while (uncovered > ROUNDING_ERROR) {
        Date receipt = node.inventory_policy
            ? max(current,period.release) + best->getLeadTime()
            : max(current + best->getLeadTime(), period.due);
        double minimum = best->getSizeMinimum(), multiple = best->getSizeMultiple();
        if (node.inventory_policy) {
          minimum = max(minimum, node.policy.params.order_minimum);
          // A configured case size must be compatible with the route size.
          multiple = compatibleMultiple(multiple, node.policy.params.order_multiple);
        }
        double qty = roundLotFit(uncovered, minimum, multiple,
                                  best->getSizeMaximum(), capacityAvailable(node, receipt));
        if (qty <= ROUNDING_ERROR) break;

        OperationItemSupplier* oper =
            OperationItemSupplier::findOrCreate(best, node.buffer);
        OperationPlan* opplan = createPlan(oper, qty, receipt, nullptr, period.release);
        if (!opplan) break;
        if (opplan->getQuantity() > capacityAvailable(node, opplan->getEnd()) + ROUNDING_ERROR) {
          delete opplan;
          break;
        }
        double actual = opplan->getQuantity();
        period.allocated += actual;
        node.stock[opplan->getEnd()] += actual;
        if (node.inventory_policy) node.planned_flows[opplan->getEnd()] += actual;
        if (getLogLevel() > 0)
          logger << "Distribution: PO " << actual << " of " << item << " @ "
                 << location << " due " << receipt << '\n';
        uncovered -= actual;
      }
    }
  }
}

void SolverDistribution::allocateDownstream(
    std::map<NodeKey, Node>& nodes, const std::vector<Edge>& edges) const {
  short max_level = 0;
  std::map<NodeKey, std::vector<const Edge*>> outbound;
  for (const auto& entry : nodes) max_level = max(max_level, entry.second.level);
  for (const Edge& edge : edges)
    if (nodes.count(edge.origin) && nodes.count(edge.destination))
      outbound[edge.origin].push_back(&edge);
  const Date current = Plan::instance().getCurrent();
  // Complete upstream allocation before planning a downstream hop. Receipt
  // dates then propagate through every hop, including overdue demand.
  for (short level = max_level; level >= 0; --level) {
    for (auto& entry : nodes) {
      Node& origin = entry.second;
      if (origin.level != level) continue;
      auto found = outbound.find(entry.first);
      if (found == outbound.end()) continue;
      std::vector<Date> dues;
      for (const Edge* edge : found->second)
        for (const Period& period : nodes.at(edge->destination).periods)
          dues.push_back(period.due);
      sort(dues.begin(), dues.end());
      dues.erase(unique(dues.begin(), dues.end()), dues.end());
      for (Date due : dues) {
        std::vector<Date> dates;
        for (const Edge* edge : found->second) {
          const Node& dest = nodes.at(edge->destination);
          if (dest.inventory_policy) {
            for (const Period& period : dest.periods)
              if (period.due == due) dates.push_back(period.release);
            for (const auto& event : origin.stock)
              if (event.first >= current && event.second > ROUNDING_ERROR)
                dates.push_back(dest.policy.nextOrderDate(event.first));
          }
        }
        for (const Edge* edge : found->second)
          dates.push_back(max(current, due - edge->leadtime));
        for (const auto& event : origin.stock)
          if (event.first >= current && event.second > ROUNDING_ERROR)
            dates.push_back(event.first);
        sort(dates.begin(), dates.end());
        dates.erase(unique(dates.begin(), dates.end()), dates.end());
        for (Date ship_date : dates) {
          Node exportable = origin;
          for (const Period& period : origin.periods)
            exportable.stock[max(current, period.due)] -= period.demand;
          const double safety = origin.inventory_policy
              ? origin.policy.levelsAt(ship_date).ss : origin.ss;
          double pool = max(0.0, stockAt(exportable, ship_date) - safety);
          if (pool <= ROUNDING_ERROR) continue;
          struct ChildReq { const Edge* edge; Node* dest; Period* period; double need; };
          std::vector<ChildReq> children;
          double total_need = 0.0;
          for (const Edge* edge : found->second) {
            Node& dest = nodes.at(edge->destination);
            if (dest.inventory_policy && !dest.policy.isReviewDay(ship_date)) continue;
            if (dest.inventory_policy) netNode(dest);
            for (Period& period : dest.periods) {
              double need = period.need - period.allocated;
              if (period.due != due || need <= ROUNDING_ERROR ||
                  (period.release && ship_date < period.release)) continue;
              children.push_back({edge, &dest, &period, need});
              total_need += need;
            }
          }
          if (children.empty()) continue;
          stable_sort(children.begin(), children.end(), [](const ChildReq& a, const ChildReq& b) {
            if (a.edge->priority != b.edge->priority) return a.edge->priority < b.edge->priority;
            if (a.dest->key.location->getName() != b.dest->key.location->getName())
              return a.dest->key.location->getName() < b.dest->key.location->getName();
            return a.edge->route < b.edge->route;
          });
          double remaining = pool;
          for (ChildReq& child : children) {
            double need = child.period->need - child.period->allocated;
            double share = fairShare && total_need > pool + ROUNDING_ERROR
                               ? need / total_need * pool : min(need, remaining);
            while (share > ROUNDING_ERROR && remaining > ROUNDING_ERROR) {
              Date receipt = child.dest->inventory_policy ? ship_date + child.edge->leadtime
                  : max(ship_date + child.edge->leadtime, child.period->due);
              double multiple = child.dest->inventory_policy
                  ? compatibleMultiple(child.edge->size_multiple, child.dest->policy.params.order_multiple) : child.edge->size_multiple;
              double minimum = child.dest->inventory_policy
                  ? max(child.edge->size_minimum, child.dest->policy.params.order_minimum) : child.edge->size_minimum;
              double qty = roundLotFit(share, minimum, multiple, child.edge->size_maximum,
                                       min(remaining, capacityAvailable(*child.dest, receipt)));
              if (qty <= ROUNDING_ERROR) break;
              Operation* ship = OperationItemDistribution::findOrCreate(
                  child.edge->route, origin.buffer, child.dest->buffer);
              OperationPlan* opplan = createPlan(ship, qty, receipt, nullptr, child.dest->inventory_policy ? ship_date : child.period->release);
              if (!opplan) break;
              if (opplan->getQuantity() > capacityAvailable(*child.dest, opplan->getEnd()) + ROUNDING_ERROR) {
                delete opplan;
                break;
              }
              double actual = opplan->getQuantity();
              origin.stock[opplan->getStart()] -= actual;
              Date dependent_date=child.dest->inventory_policy?child.period->release:child.period->due-child.edge->leadtime;
              origin.allocated_dependent[max(current,dependent_date)]+=actual;
              child.dest->stock[opplan->getEnd()] += actual;
              if (origin.inventory_policy) origin.planned_flows[opplan->getStart()] -= actual;
              if (child.dest->inventory_policy)
                child.dest->planned_flows[opplan->getEnd()] += actual;
              child.period->allocated += actual;
              remaining -= actual;
              share -= actual;
              if (getLogLevel() > 0)
                logger << "Distribution: DO " << actual << " " << child.edge->origin.item
                       << " " << child.edge->origin.location << " -> "
                       << child.edge->destination.location << " due " << opplan->getEnd() << '\n';
            }
          }
        }
      }
    }
  }
}

void SolverDistribution::createDeliveries(std::map<NodeKey, Node>& nodes) const {
  for (auto& entry : nodes) {
    Node& node = entry.second;
    for (Period& period : node.periods) {
      stable_sort(period.demands.begin(), period.demands.end(), [](const Demand* a, const Demand* b) {
        if (a->getPriority() != b->getPriority()) return a->getPriority() < b->getPriority();
        return a->getName() < b->getName();
      });
      for (Demand* demand : period.demands) {
        Operation* delivery = demand->getDeliveryOperation();
        if (!delivery) continue;
        double open = demand->getQuantity() - demand->getPlannedQuantity();
        Date when = max(Plan::instance().getCurrent(), demand->getDue());
        while (open > ROUNDING_ERROR) {
          double free = stockAt(node, when);
          if (free <= ROUNDING_ERROR) {
            for (const auto& event : node.stock) {
              if (event.first <= when) continue;
              double available = stockAt(node, event.first);
              if (available > ROUNDING_ERROR) {
                when = event.first;
                free = available;
                break;
              }
            }
          }
          if (free <= ROUNDING_ERROR) break;
          OperationPlan* opplan = createPlan(delivery, min(open, free), when, demand);
          if (!opplan) break;
          node.stock[opplan->getStart()] -= opplan->getQuantity();
          open -= opplan->getQuantity();
          if (getLogLevel() > 0)
            logger << "Distribution: deliver " << opplan->getQuantity()
                   << " for " << demand << " due " << opplan->getEnd() << '\n';
        }
      }
    }
  }
}

void SolverDistribution::rebalanceInventory(
    std::map<NodeKey, Node>& nodes, const std::vector<Edge>& edges) const {
  bool network_purchase = false;
  for (const auto& entry : nodes)
    network_purchase |= entry.first.item->getBoolProperty("global_purchase", false);
  if (!rebalance && !network_purchase) return;
  const Date current = Plan::instance().getCurrent();

  auto targetOf = [&](const Node& node) {
    double high = node.inventory_policy ? node.policy.levelsAt(current).big_s
                                        : bufferMaximumAt(node.buffer, current);
    if (high <= ROUNDING_ERROR) high = node.ss;
    return max(high, node.ss);
  };
  auto excessOf = [&](const Node& node) { return protectedSurplus(node,current); };
  auto gapOf = [&](const Node& node,Date receipt) {
    const double safety=node.inventory_policy?node.policy.levelsAt(receipt).ss:safetyStockAt(node.buffer,receipt);
    return max(0.0,safety-projectedAt(node,receipt));
  };

  // Stable edge order: higher-priority paths first (lower priority value).
  std::vector<const Edge*> ordered;
  ordered.reserve(edges.size());
  for (const Edge& edge : edges) ordered.push_back(&edge);
  stable_sort(ordered.begin(), ordered.end(),
              [](const Edge* a, const Edge* b) {
                if (a->priority != b->priority) return a->priority < b->priority;
                return a->route < b->route;
              });

  auto shipAlong = [&](const Edge& edge, Node& from, Node& to,
                       double asked, const char* tag) -> double {
    if (asked <= ROUNDING_ERROR || !from.buffer || !to.buffer) return 0.0;
    const double unit_cost=from.key.item->getCost();
    if (unit_cost+ROUNDING_ERROR<rebalancePartCost) return 0.0;
    double qty = roundLotFit(asked, edge.size_minimum, edge.size_multiple,
                             edge.size_maximum, min(excessOf(from), capacityAvailable(to, current + edge.leadtime)));
    if (qty*unit_cost+ROUNDING_ERROR<rebalanceTotalCost) return 0.0;
    if (qty <= ROUNDING_ERROR) return 0.0;
    Operation* ship = OperationItemDistribution::findOrCreate(
        edge.route, from.buffer, to.buffer);
    Date receipt = current + edge.leadtime;
    OperationPlan* opplan = createPlan(ship, qty, receipt);
    if (!opplan) return 0.0;
    if (opplan->getQuantity() > capacityAvailable(to, opplan->getEnd()) + ROUNDING_ERROR ||
        opplan->getQuantity() > protectedSurplus(from,opplan->getStart()) + ROUNDING_ERROR ||
        opplan->getQuantity()*unit_cost+ROUNDING_ERROR<rebalanceTotalCost) {
      delete opplan;
      return 0.0;
    }
    double actual = opplan->getQuantity();
    opplan->setRemark(tag);
    from.stock[opplan->getStart()] -= actual;
    to.stock[opplan->getEnd()] += actual;
    to.rebalance_in += actual;
    from.onhand = max(0.0, from.onhand - actual);
    if (getLogLevel() > 0)
      logger << "Distribution: " << tag << " DO " << actual << " "
             << edge.origin.item << " " << from.key.location << " -> "
             << to.key.location << '\n';
    return actual;
  };

  // Phase 1: along an existing route, move from an origin that is above its
  // stocking target into a destination below SS (peer-to-peer or hub->shop
  // when the hub itself has an explicit maximum/SS target).
  for (const Edge* edge : ordered) {
    if (!rebalance) continue;
    auto origin_it = nodes.find(edge->origin);
    auto dest_it = nodes.find(edge->destination);
    if (origin_it == nodes.end() || dest_it == nodes.end()) continue;
    Node& origin = origin_it->second;
    Node& dest = dest_it->second;
    if (!origin.buffer || !dest.buffer)
      continue;
    if (targetOf(origin) <= ROUNDING_ERROR) continue;
    double move = min(excessOf(origin), gapOf(dest,current+edge->leadtime));
    if (move <= ROUNDING_ERROR) continue;
    double actual = shipAlong(*edge, origin, dest, move, "再平衡");
    if (actual <= ROUNDING_ERROR) continue;

  }

  // Phase 2: reverse remaining overstock at destinations back upstream.
  // Returned stock raises hub on-hand so later purchase/allocate can fill
  // siblings without buying; leaves trim down to maximum/SS.
  for (const Edge* edge : ordered) {
    if (!rebalance && !edge->origin.item->getBoolProperty("global_purchase", false)) continue;
    auto dest_it = nodes.find(edge->destination);
    auto origin_it = nodes.find(edge->origin);
    if (dest_it == nodes.end() || origin_it == nodes.end()) continue;
    Node& dest = dest_it->second;
    Node& origin = origin_it->second;
    if (!dest.buffer || !origin.buffer) continue;
    if (targetOf(dest) <= ROUNDING_ERROR) continue;
    double excess = excessOf(dest);
    if (excess <= ROUNDING_ERROR) continue;
    shipAlong(*edge, dest, origin, excess, "再平衡");
  }
}

void SolverDistribution::pushExcessInventory(
    std::map<NodeKey, Node>& nodes, const std::vector<Edge>& edges) const {
  if (!pushExcess) return;
  const Date current = Plan::instance().getCurrent();

  std::map<NodeKey, std::vector<const Edge*>> outbound;
  for (const Edge& edge : edges) {
    if (!nodes.count(edge.origin) || !nodes.count(edge.destination)) continue;
    outbound[edge.origin].push_back(&edge);
  }

  for (auto& entry : nodes) {
    Node& origin = entry.second;
    if (!origin.buffer) continue;
    if (!origin.buffer->getBoolProperty("push_mode", false)) continue;

    double excess = protectedSurplus(origin,current);
    if (excess <= ROUNDING_ERROR) continue;

    auto found = outbound.find(entry.first);
    if (found == outbound.end() || found->second.empty()) continue;

    double weight_sum = 0.0;
    for (const Edge* edge : found->second) weight_sum += edge->push_priority;
    if (weight_sum <= ROUNDING_ERROR) continue;

    // Freeze shares from the original excess so later destinations are not
    // under-weighted after earlier shipments reduce the remaining pool.
    const double pool = excess;
    for (const Edge* edge : found->second) {
      double share = pool * (edge->push_priority / weight_sum);
      double qty = roundLotFit(share, edge->size_minimum, edge->size_multiple,
                               edge->size_maximum, excess);
      if (qty <= ROUNDING_ERROR) continue;
      auto dest_it = nodes.find(edge->destination);
      if (dest_it == nodes.end()) continue;
      qty = roundLotFit(qty, edge->size_minimum, edge->size_multiple,
                        edge->size_maximum, capacityAvailable(dest_it->second, current + edge->leadtime));
      if (qty <= ROUNDING_ERROR) continue;
      Operation* ship = OperationItemDistribution::findOrCreate(
          edge->route, origin.buffer, dest_it->second.buffer);
      Date receipt = current + edge->leadtime;
      OperationPlan* opplan = createPlan(ship, qty, receipt);
      if (!opplan) continue;
      if (opplan->getQuantity() > capacityAvailable(dest_it->second, opplan->getEnd()) + ROUNDING_ERROR ||
          opplan->getQuantity() > protectedSurplus(origin,opplan->getStart()) + ROUNDING_ERROR) {
        delete opplan;
        continue;
      }
      opplan->setRemark("推送");
      origin.stock[opplan->getStart()] -= opplan->getQuantity();
      dest_it->second.stock[opplan->getEnd()] += opplan->getQuantity();
      excess -= opplan->getQuantity();
      if (getLogLevel() > 0)
        logger << "Distribution: push DO " << opplan->getQuantity() << " "
               << edge->origin.item << " " << edge->origin.location << " -> "
               << edge->destination.location << '\n';
    }
  }
}

void SolverDistribution::solve(void*) {
  // Direct engine callers use the same rule as runplan. Delegate before
  // changing any plans, so MRP sees the original downstream demands.
  if (hasManufacturing()) {
    if (getLogLevel() > 0)
      logger << "Manufacturing detected: planning entire network with MRP\n";
    SolverCreate mrp;
    mrp.setConstraints(getConstraints());
    mrp.setPlanType(getPlanType());
    mrp.setLogLevel(getLogLevel());
    mrp.setErasePreviousFirst(getErasePreviousFirst());
    mrp.solve();
    return;
  }
  if (getLogLevel() > 0)
    logger << "Start distribution solver"
           << (fairShare ? " (fair share on)" : " (fair share off)") << '\n';

  // Validate topology before erasing an existing plan.
  std::vector<Edge> edges;
  collectEdges(edges);
  {
    std::map<NodeKey, Node> topology;
    for (const Edge& edge : edges) {
      topology.try_emplace(edge.origin);
      topology.try_emplace(edge.destination);
    }
    computeLevels(topology, edges);
  }
  const auto& connection = Plan::instance().getDBconnection();
  if (!connection.empty()) {
    inventoryPolicies = loadInventoryReplenishmentPolicies(connection, Plan::instance().getCurrent());
    distributionDemands = loadDistributionDemands(connection, Plan::instance().getCurrent());
    loadRebalanceThresholds(connection);
  }
  if (getLogLevel() > 0)
    logger << "Distribution: loaded " << inventoryPolicies.size() << " native projected-inventory policies\n";
  // Database policies have been validated before erasing the preceding plan.
  if (erasePreviousFirst) eraseProposedPlans();

  // Materialize planned forecast buckets (forecastnet) as open Demands.
  // Body lives in the forecast module; resolved when linking libccAPPS.
  try {
    size_t fcst = ensureForecastDemandsForPlanning();
    if (getLogLevel() > 0)
      logger << "Distribution: materialized " << fcst
             << " forecast demand buckets\n";
  } catch (const exception& e) {
    throw DataException(string("Forecast demand materialization failed: ") + e.what());
  } catch (...) {
    throw DataException("Forecast demand materialization failed");
  }

  std::map<NodeKey, Node> nodes;
  collectNodes(nodes);
  if (nodes.empty()) {
    if (getLogLevel() > 0) logger << "Distribution solver: nothing to plan\n";
    return;
  }

  computeLevels(nodes, edges);
  prepareInventoryPolicies(nodes);

  // Return overstock from leaves to hubs before buy/allocate so sibling
  // shortages can consume that stock instead of purchasing.
  netPeriods(nodes);
  rollupNeeds(nodes, edges);  // reserve downstream dated demand before exporting surplus
  rebalanceInventory(nodes, edges);
  // Returned stock can change child needs. Rebuild dependent requirements once.
  for (auto& entry:nodes)
    for (Period& period:entry.second.periods) period.dependent=0.0;
  netPeriods(nodes);
  rollupNeeds(nodes, edges);
  createPurchases(nodes);
  allocateDownstream(nodes, edges);
  createDeliveries(nodes);
  pushExcessInventory(nodes, edges);

  // Publish the same safety levels used in netting to the plan timeline.
  // This changes neither buffer master data nor explicit min/max calendars.
  for (auto& entry : nodes) {
    Node& node = entry.second;
    if (!node.inventory_policy) continue;
    auto& timeline = node.buffer->getFlowPlans();
    const Date current = Plan::instance().getCurrent();
    Date horizon = current;
    // A repeated solve can have minimum events from the previous policy.
    for (auto it = timeline.begin(); it != timeline.end();) {
      auto* event = &*it;
      ++it;
      if (event->getEventType() == 3) {
        timeline.erase(event);
        delete event;
      } else if (event->getDate() < Date::infiniteFuture) {
        horizon = max(horizon, event->getDate());
      }
    }
    node.buffer->setMinimum(node.ss);
    if (!node.policy.recalculate ||
        (node.policy.weekdays == 127 && node.policy.profile.empty()))
      continue;
    double previous = node.ss;
    Date day(current.toString("%Y-%m-%d").c_str(), "%Y-%m-%d");
    const Duration oneDay(86400L);
    for (day += oneDay; day <= horizon; day += oneDay) {
      if (!node.policy.isReviewDay(day) && !node.policy.profile.count(day)) continue;
      double safety = node.policy.levelsAt(day).ss;
      if (fabs(safety - previous) <= ROUNDING_ERROR) continue;
      timeline.insert(new Buffer::flowplanlist::EventMinQuantity(day, &timeline, safety));
      previous = safety;
    }
  }

  if (getLogLevel() > 0) {
    size_t unmet = 0;
    for (auto demand = Demand::begin(); demand != Demand::end(); ++demand) {
      if (demand->getStatus() != Demand::STATUS_OPEN) continue;
      if (demand->getQuantity() - demand->getPlannedQuantity() > ROUNDING_ERROR)
        ++unmet;
    }
    logger << "Finished distribution solver: " << nodes.size() << " buffers, "
           << edges.size() << " routes, " << unmet << " unmet demands\n";
  }
}

int SolverDistribution::initialize() {
  metadata = MetaClass::registerClass<SolverDistribution>(
      "solver", "solver_distribution", Object::create<SolverDistribution>);
  auto* fields = const_cast<MetaClass*>(metadata);
  fields->addBoolField<SolverDistribution>(
      Keyword::find("erasePreviousFirst"),
      &SolverDistribution::getErasePreviousFirst,
      &SolverDistribution::setErasePreviousFirst);
  fields->addShortField<SolverDistribution>(
      Tags::plantype, &SolverDistribution::getPlanType,
      &SolverDistribution::setPlanType);
  fields->addShortField<SolverDistribution>(
      Tags::constraints, &SolverDistribution::getConstraints,
      &SolverDistribution::setConstraints);
  fields->addBoolField<SolverDistribution>(
      Keyword::find("fairshare"), &SolverDistribution::getFairShare,
      &SolverDistribution::setFairShare);
  fields->addBoolField<SolverDistribution>(
      Keyword::find("pushexcess"), &SolverDistribution::getPushExcess,
      &SolverDistribution::setPushExcess);
  fields->addBoolField<SolverDistribution>(
      Keyword::find("rebalance"), &SolverDistribution::getRebalance,
      &SolverDistribution::setRebalance);
  fields->addDoubleField<SolverDistribution>(Keyword::find("rebalancePartCost"),
      &SolverDistribution::getRebalancePartCost,&SolverDistribution::setRebalancePartCost);
  fields->addDoubleField<SolverDistribution>(Keyword::find("rebalanceTotalCost"),
      &SolverDistribution::getRebalanceTotalCost,&SolverDistribution::setRebalanceTotalCost);
  Solver::registerFields<SolverDistribution>(fields);

  auto& x = PythonExtension<SolverDistribution>::getPythonType();
  x.setName("solver_distribution");
  x.setDoc(
      "Time-phased distribution solver with fair share, rebalance, push "
      "and whole-network MRP for manufacturing");
  x.supportgetattro();
  x.supportsetattro();
  x.supportcreate(SolverDistribution::create);
  x.addMethod("requires_mrp", SolverDistribution::requiresMRP, METH_NOARGS,
              "whether the loaded model requires manufacturing");
  x.addMethod("solve", Solver::solve, METH_NOARGS, "run distribution solver");
  x.addMethod("commit", SolverDistribution::commit, METH_NOARGS,
              "commit distribution plan (no-op; plans activate during solve)");
  x.addMethod("rollback", SolverDistribution::rollback, METH_NOARGS,
              "rollback distribution plan (unsupported)");
  metadata->setPythonClass(x);
  return x.typeReady();
}

PyObject* SolverDistribution::create(PyTypeObject*, PyObject*, PyObject* kwds) {
  try {
    auto* solver = new SolverDistribution();
    if (kwds) {
      PyObject *key, *value;
      Py_ssize_t pos = 0;
      while (PyDict_Next(kwds, &pos, &key, &value)) {
        PythonData field(value);
        PyObject* key_utf8 = PyUnicode_AsUTF8String(key);
        DataKeyword attr(PyBytes_AsString(key_utf8));
        Py_DECREF(key_utf8);
        const MetaFieldBase* fmeta = metadata->findField(attr.getHash());
        if (!fmeta) fmeta = Solver::metadata->findField(attr.getHash());
        if (fmeta)
          fmeta->setField(solver, field);
        else
          solver->setProperty(attr.getName(), value);
      }
    }
    return static_cast<PyObject*>(solver);
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

PyObject* SolverDistribution::commit(PyObject*, PyObject*) { Py_RETURN_NONE; }

PyObject* SolverDistribution::rollback(PyObject*, PyObject*) {
  PyErr_SetString(PyExc_RuntimeError,
                  "solver_distribution rollback is not supported");
  return nullptr;
}

}  // namespace ccAPPS
