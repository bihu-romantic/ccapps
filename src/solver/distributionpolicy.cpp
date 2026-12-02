/***************************************************************************
 * Distribution planning core algorithms (C++).
 ***************************************************************************/

#include "ccAPPS/distributionpolicy.h"

#include <cmath>
#include <map>
#include <unordered_map>

namespace ccAPPS {

namespace {

constexpr const char* kRemarkRebalance = "再平衡";
constexpr const char* kRemarkPush = "推送";
constexpr const char* kRemarkFairShare = "公平份额";

std::string dictString(PyObject* dict, const char* key) {
  PyObject* item = PyDict_GetItemString(dict, key);
  if (!item || item == Py_None) return std::string();
  if (PyUnicode_Check(item)) return std::string(PyUnicode_AsUTF8(item));
  PyObject* as_str = PyObject_Str(item);
  std::string out = PyUnicode_AsUTF8(as_str);
  Py_DECREF(as_str);
  return out;
}

double dictDouble(PyObject* dict, const char* key, double fallback = 0.0) {
  PyObject* item = PyDict_GetItemString(dict, key);
  if (!item || item == Py_None) return fallback;
  double value = PyFloat_AsDouble(item);
  if (PyErr_Occurred()) {
    PyErr_Clear();
    return fallback;
  }
  return value;
}

bool dictBool(PyObject* dict, const char* key, bool fallback = false) {
  PyObject* item = PyDict_GetItemString(dict, key);
  if (!item || item == Py_None) return fallback;
  return PyObject_IsTrue(item) == 1;
}

long dictLong(PyObject* dict, const char* key, long fallback = 0) {
  PyObject* item = PyDict_GetItemString(dict, key);
  if (!item || item == Py_None) return fallback;
  long value = PyLong_AsLong(item);
  if (PyErr_Occurred()) {
    PyErr_Clear();
    return fallback;
  }
  return value;
}

DistPoint parsePoint(PyObject* dict) {
  DistPoint point;
  point.item = dictString(dict, "item");
  point.location = dictString(dict, "location");
  point.onhand = dictDouble(dict, "onhand");
  point.ss = dictDouble(dict, "ss");
  point.roq = dictDouble(dict, "roq");
  point.high = dictDouble(dict, "high");
  point.mean = dictDouble(dict, "mean");
  point.cost = dictDouble(dict, "cost");
  point.push_mode = dictBool(dict, "push_mode");
  return point;
}

DistRoute parseRoute(PyObject* dict) {
  DistRoute route;
  route.id = dictLong(dict, "id");
  route.item = dictString(dict, "item");
  route.origin = dictString(dict, "origin");
  route.destination = dictString(dict, "destination");
  route.leadtime_days = dictDouble(dict, "leadtime_days");
  route.push_priority = dictDouble(dict, "push_priority", 1.0);
  route.priority = static_cast<int>(dictLong(dict, "priority", 1));
  return route;
}

DistOrderNeed parseOrder(PyObject* dict) {
  DistOrderNeed order;
  order.reference = dictString(dict, "reference");
  order.item = dictString(dict, "item");
  order.origin = dictString(dict, "origin");
  order.destination = dictString(dict, "destination");
  order.quantity = dictDouble(dict, "quantity");
  return order;
}

std::vector<DistPoint> parsePoints(PyObject* list) {
  std::vector<DistPoint> out;
  if (!list || !PyList_Check(list)) throw DataException("points must be a list");
  const Py_ssize_t n = PyList_Size(list);
  out.reserve(static_cast<size_t>(n));
  for (Py_ssize_t i = 0; i < n; ++i) {
    PyObject* item = PyList_GetItem(list, i);
    if (!PyDict_Check(item)) throw DataException("point must be a dict");
    out.push_back(parsePoint(item));
  }
  return out;
}

std::vector<DistRoute> parseRoutes(PyObject* list) {
  std::vector<DistRoute> out;
  if (!list || !PyList_Check(list)) throw DataException("routes must be a list");
  const Py_ssize_t n = PyList_Size(list);
  out.reserve(static_cast<size_t>(n));
  for (Py_ssize_t i = 0; i < n; ++i) {
    PyObject* item = PyList_GetItem(list, i);
    if (!PyDict_Check(item)) throw DataException("route must be a dict");
    out.push_back(parseRoute(item));
  }
  return out;
}

std::vector<DistOrderNeed> parseOrders(PyObject* list) {
  std::vector<DistOrderNeed> out;
  if (!list || !PyList_Check(list)) throw DataException("orders must be a list");
  const Py_ssize_t n = PyList_Size(list);
  out.reserve(static_cast<size_t>(n));
  for (Py_ssize_t i = 0; i < n; ++i) {
    PyObject* item = PyList_GetItem(list, i);
    if (!PyDict_Check(item)) throw DataException("order must be a dict");
    out.push_back(parseOrder(item));
  }
  return out;
}

PyObject* proposalToDict(const DistProposal& proposal) {
  PyObject* dict = PyDict_New();
  auto setString = [&](const char* key, const std::string& value) {
    PyObject* obj = PyUnicode_FromString(value.c_str());
    PyDict_SetItemString(dict, key, obj);
    Py_DECREF(obj);
  };
  auto setDouble = [&](const char* key, double value) {
    PyObject* obj = PyFloat_FromDouble(value);
    PyDict_SetItemString(dict, key, obj);
    Py_DECREF(obj);
  };
  setString("item", proposal.item);
  setString("origin", proposal.origin);
  setString("destination", proposal.destination);
  setDouble("quantity", proposal.quantity);
  setDouble("leadtime_days", proposal.leadtime_days);
  setString("remark", proposal.remark);
  if (!proposal.reference.empty()) setString("reference", proposal.reference);
  if (proposal.previous > 0.0) setDouble("previous", proposal.previous);
  return dict;
}

PyObject* proposalsToList(const std::vector<DistProposal>& proposals) {
  PyObject* list = PyList_New(0);
  for (const auto& proposal : proposals) {
    PyObject* dict = proposalToDict(proposal);
    PyList_Append(list, dict);
    Py_DECREF(dict);
  }
  return list;
}

using PointKey = std::pair<std::string, std::string>;

struct PointKeyHash {
  size_t operator()(const PointKey& key) const {
    return std::hash<std::string>()(key.first) ^
           (std::hash<std::string>()(key.second) << 1);
  }
};

std::unordered_map<PointKey, DistPoint, PointKeyHash> indexPoints(
    const std::vector<DistPoint>& points) {
  std::unordered_map<PointKey, DistPoint, PointKeyHash> index;
  for (const auto& point : points)
    index[PointKey(point.item, point.location)] = point;
  return index;
}

}  // namespace

std::vector<DistProposal> distributionRebalance(
    const std::vector<DistPoint>& points, const std::vector<DistRoute>& routes,
    const DistRebalanceThresholds& thresholds) {
  auto index = indexPoints(points);
  std::vector<DistProposal> proposals;
  for (const auto& route : routes) {
    if (route.priority <= 0) continue;
    auto found = index.find(PointKey(route.item, route.destination));
    if (found == index.end()) continue;
    const DistPoint& dest = found->second;
    // Economic filters only. Do not gate on mean*cover-days; the live solver
    // protects dated demand via SolverDistribution::protectedSurplus.
    if (dest.cost + 1e-9 < thresholds.part_cost) continue;
    const double target =
        dest.high > 0.0 ? dest.high : std::max(0.0, dest.ss + dest.roq);
    const double quantity = dest.onhand - target;
    if (quantity <= 0.0) continue;
    if (quantity * dest.cost + 1e-9 < thresholds.total_cost) continue;
    DistProposal proposal;
    proposal.item = route.item;
    proposal.origin = route.destination;  // reverse
    proposal.destination = route.origin;
    proposal.quantity = quantity;
    proposal.leadtime_days = route.leadtime_days;
    proposal.remark = kRemarkRebalance;
    proposals.push_back(proposal);
  }
  return proposals;
}

std::vector<DistProposal> distributionPush(const std::vector<DistPoint>& points,
                                           const std::vector<DistRoute>& routes) {
  auto index = indexPoints(points);
  std::map<PointKey, std::vector<const DistRoute*>> outbound;
  for (const auto& route : routes) {
    if (route.priority <= 0) continue;
    if (route.push_priority <= 0.0) continue;
    outbound[PointKey(route.item, route.origin)].push_back(&route);
  }

  std::vector<DistProposal> proposals;
  for (const auto& entry : outbound) {
    auto found = index.find(entry.first);
    if (found == index.end()) continue;
    const DistPoint& origin = found->second;
    if (!origin.push_mode) continue;
    // When no high target is set, push the full on-hand (promotional push).
    double excess = origin.high > 0.0
                        ? std::max(0.0, origin.onhand - origin.high)
                        : std::max(0.0, origin.onhand);
    if (excess <= 0.0) continue;
    double total_weight = 0.0;
    for (const DistRoute* route : entry.second)
      total_weight += route->push_priority;
    if (total_weight <= 0.0) continue;
    double remaining = excess;
    for (size_t i = 0; i < entry.second.size(); ++i) {
      const DistRoute* route = entry.second[i];
      double quantity = 0.0;
      if (i + 1 == entry.second.size())
        quantity = remaining;
      else {
        quantity = std::round(excess * route->push_priority / total_weight * 1e8) /
                   1e8;
        remaining -= quantity;
      }
      if (quantity <= 0.0) continue;
      DistProposal proposal;
      proposal.item = route->item;
      proposal.origin = route->origin;
      proposal.destination = route->destination;
      proposal.quantity = quantity;
      proposal.leadtime_days = route->leadtime_days;
      proposal.remark = kRemarkPush;
      proposals.push_back(proposal);
    }
  }
  return proposals;
}

std::vector<DistProposal> distributionFairShare(
    const std::vector<DistOrderNeed>& orders,
    const std::vector<DistPoint>& points) {
  auto index = indexPoints(points);
  std::map<PointKey, std::vector<const DistOrderNeed*>> grouped;
  for (const auto& order : orders) {
    if (order.item.empty() || order.origin.empty() || order.destination.empty())
      continue;
    grouped[PointKey(order.item, order.origin)].push_back(&order);
  }

  std::vector<DistProposal> updates;
  for (const auto& entry : grouped) {
    auto found = index.find(entry.first);
    const double available =
        found == index.end() ? 0.0 : std::max(0.0, found->second.onhand);
    double total_need = 0.0;
    for (const DistOrderNeed* order : entry.second)
      total_need += std::max(0.0, order->quantity);
    if (available <= 0.0 || total_need <= 0.0 ||
        total_need <= available + 1e-9)
      continue;
    for (const DistOrderNeed* order : entry.second) {
      const double need = std::max(0.0, order->quantity);
      const double quantity =
          total_need > 0.0
              ? std::round(available * need / total_need * 1e8) / 1e8
              : 0.0;
      if (quantity <= 0.0 || std::fabs(quantity - order->quantity) < 1e-8)
        continue;
      DistProposal update;
      update.reference = order->reference;
      update.item = order->item;
      update.origin = order->origin;
      update.destination = order->destination;
      update.quantity = quantity;
      update.previous = order->quantity;
      update.remark = kRemarkFairShare;
      updates.push_back(update);
    }
  }
  return updates;
}

PyObject* python_distribution_rebalance(PyObject*, PyObject* args,
                                        PyObject* kwds) {
  try {
    static const char* kwlist[] = {"points",
                                   "routes",
                                   "part_cost_threshold",
                                   "total_cost_threshold",
                                   "burnout_threshold",  // accepted, ignored
                                   nullptr};
    PyObject* points_obj = nullptr;
    PyObject* routes_obj = nullptr;
    double part_cost = 0.0;
    double total_cost = 0.0;
    double burnout_ignored = 0.0;
    if (!PyArg_ParseTupleAndKeywords(
            args, kwds, "OO|ddd:distribution_rebalance",
            const_cast<char**>(kwlist), &points_obj, &routes_obj, &part_cost,
            &total_cost, &burnout_ignored))
      return nullptr;
    DistRebalanceThresholds thresholds;
    thresholds.part_cost = part_cost;
    thresholds.total_cost = total_cost;
    thresholds.burnout_days = 0.0;
    (void)burnout_ignored;
    auto proposals =
        distributionRebalance(parsePoints(points_obj), parseRoutes(routes_obj),
                              thresholds);
    return proposalsToList(proposals);
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

PyObject* python_distribution_push(PyObject*, PyObject* args, PyObject* kwds) {
  try {
    static const char* kwlist[] = {"points", "routes", nullptr};
    PyObject* points_obj = nullptr;
    PyObject* routes_obj = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kwds, "OO:distribution_push",
                                     const_cast<char**>(kwlist), &points_obj,
                                     &routes_obj))
      return nullptr;
    auto proposals =
        distributionPush(parsePoints(points_obj), parseRoutes(routes_obj));
    return proposalsToList(proposals);
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

PyObject* python_distribution_fair_share(PyObject*, PyObject* args,
                                         PyObject* kwds) {
  try {
    static const char* kwlist[] = {"orders", "points", nullptr};
    PyObject* orders_obj = nullptr;
    PyObject* points_obj = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kwds, "OO:distribution_fair_share",
                                     const_cast<char**>(kwlist), &orders_obj,
                                     &points_obj))
      return nullptr;
    auto updates =
        distributionFairShare(parseOrders(orders_obj), parsePoints(points_obj));
    return proposalsToList(updates);
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

void registerDistributionPolicyPython() {
  PythonInterpreter::registerGlobalMethod(
      "distribution_rebalance",
      reinterpret_cast<PyCFunction>(python_distribution_rebalance),
      METH_VARARGS | METH_KEYWORDS,
      "Compute reverse distribution-order proposals for rebalancing.");
  PythonInterpreter::registerGlobalMethod(
      "distribution_push",
      reinterpret_cast<PyCFunction>(python_distribution_push),
      METH_VARARGS | METH_KEYWORDS,
      "Compute push-mode distribution-order proposals.");
  PythonInterpreter::registerGlobalMethod(
      "distribution_fair_share",
      reinterpret_cast<PyCFunction>(python_distribution_fair_share),
      METH_VARARGS | METH_KEYWORDS,
      "Proportionally scale proposed distribution orders under scarcity.");
}

}  // namespace ccAPPS
