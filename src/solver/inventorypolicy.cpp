/***************************************************************************
 * Inventory policy core algorithms (C++).
 ***************************************************************************/

#include "ccAPPS/inventorypolicy.h"

#include <cmath>
#include <limits>

namespace ccAPPS {

namespace {

double round6(double value) {
  return std::round(value * 1e6) / 1e6;
}

/* Acklam's inverse normal CDF approximation for p in (0, 1). */
double inverseNormalCdf(double p) {
  if (!(p > 0.0 && p < 1.0))
    throw DataException("service level must map to a probability in (0, 1)");
  static const double a1 = -3.969683028665376e+01;
  static const double a2 = 2.209460984245205e+02;
  static const double a3 = -2.759285104469687e+02;
  static const double a4 = 1.383577518672690e+02;
  static const double a5 = -3.066479806614716e+01;
  static const double a6 = 2.506628277459239e+00;
  static const double b1 = -5.447609879822406e+01;
  static const double b2 = 1.615858368580409e+02;
  static const double b3 = -1.556989798598866e+02;
  static const double b4 = 6.680131188771972e+01;
  static const double b5 = -1.328068155288572e+01;
  static const double c1 = -7.784894002430293e-03;
  static const double c2 = -3.223964580411365e-01;
  static const double c3 = -2.400758277161838e+00;
  static const double c4 = -2.549732539343734e+00;
  static const double c5 = 4.374664141464968e+00;
  static const double c6 = 2.938163982698783e+00;
  static const double d1 = 7.784695709041462e-03;
  static const double d2 = 3.224671290700398e-01;
  static const double d3 = 2.445134137142996e+00;
  static const double d4 = 3.754408661907416e+00;
  const double plow = 0.02425;
  const double phigh = 1.0 - plow;
  if (p < plow) {
    const double q = std::sqrt(-2.0 * std::log(p));
    return (((((c1 * q + c2) * q + c3) * q + c4) * q + c5) * q + c6) /
           ((((d1 * q + d2) * q + d3) * q + d4) * q + 1.0);
  }
  if (p > phigh) {
    const double q = std::sqrt(-2.0 * std::log(1.0 - p));
    return -(((((c1 * q + c2) * q + c3) * q + c4) * q + c5) * q + c6) /
           ((((d1 * q + d2) * q + d3) * q + d4) * q + 1.0);
  }
  const double q = p - 0.5;
  const double r = q * q;
  return (((((a1 * r + a2) * r + a3) * r + a4) * r + a5) * r + a6) * q /
         (((((b1 * r + b2) * r + b3) * r + b4) * r + b5) * r + 1.0);
}

bool finiteNonNegative(double value) {
  return std::isfinite(value) && value >= 0.0;
}

double optionalParam(PyObject* dict, const char* key, double unset = -1.0) {
  if (!dict || !PyDict_Check(dict)) return unset;
  PyObject* item = PyDict_GetItemString(dict, key);
  if (!item || item == Py_None) return unset;
  double value = PyFloat_AsDouble(item);
  if (PyErr_Occurred()) throw DataException("invalid inventory parameter");
  return value;
}

Date parseDateArg(PyObject* obj) {
  if (!obj || obj == Py_None) return Date::infinitePast;
  if (PyUnicode_Check(obj)) {
    const char* text = PyUnicode_AsUTF8(obj);
    return Date(text);
  }
  PythonData data(obj);
  return data.getDate();
}

}  // namespace

double inventoryNormalQuantile(double service_level_percent) {
  if (!std::isfinite(service_level_percent) || service_level_percent < 50.0 ||
      service_level_percent >= 100.0)
    throw DataException(
        "周期服务水平必须在50（含）至100（不含）之间");
  return inverseNormalCdf(service_level_percent / 100.0);
}

DemandStatsResult inventoryDemandStats(const std::map<Date, double>& quantities,
                                       Date first_day, Date window_start,
                                       Date window_end) {
  DemandStatsResult out;
  if (first_day == Date::infinitePast) return out;
  Date start = first_day < window_start ? window_start : first_day;
  const long seconds = (window_end - start).getSeconds();
  const int days = static_cast<int>(seconds / 86400L);
  if (days <= 0) return out;
  double total = 0.0;
  double sum_squares = 0.0;
  for (const auto& entry : quantities) {
    if (entry.first < start || !(entry.first < window_end)) continue;
    total += entry.second;
    sum_squares += entry.second * entry.second;
  }
  out.days = days;
  out.mean = total / days;
  if (days < 2) {
    out.deviation = 0.0;
    return out;
  }
  const double variance =
      std::max(0.0, (sum_squares - total * total / days) / (days - 1));
  out.deviation = std::sqrt(variance);
  return out;
}

double inventoryBounded(double value, double mean, double min_qty,
                        double max_qty, double min_poc, double max_poc) {
  double low = value;
  double high = value;
  bool has_low = false;
  bool has_high = false;
  auto consider_low = [&](double candidate) {
    if (!has_low) {
      low = candidate;
      has_low = true;
    } else {
      low = std::min(low, candidate);
    }
  };
  auto consider_high = [&](double candidate) {
    if (!has_high) {
      high = candidate;
      has_high = true;
    } else {
      high = std::max(high, candidate);
    }
  };
  if (min_qty >= 0.0) consider_low(min_qty);
  if (min_poc >= 0.0) consider_low(mean * min_poc);
  if (max_qty >= 0.0) consider_high(max_qty);
  if (max_poc >= 0.0) consider_high(mean * max_poc);
  if (has_low) value = std::max(value, low);
  if (has_high) value = std::min(value, high);
  return value;
}

InventoryPolicyResult inventoryPolicyCalculate(double mean, double deviation,
                                               double leadtime_days,
                                               double item_cost,
                                               const InventoryPolicyParams& params,
                                               double review_days) {
  InventoryPolicyResult out;
  if (!finiteNonNegative(review_days))
    throw DataException("审查期必须为非负有限数");
  if (!finiteNonNegative(mean) || !finiteNonNegative(deviation) ||
      !finiteNonNegative(leadtime_days) || !finiteNonNegative(item_cost))
    throw DataException("需求、波动、提前期和成本必须为非负有限数");
  if (params.service_level < 50.0 || params.service_level >= 100.0)
    throw DataException(
        "周期服务水平必须在50（含）至100（不含）之间");

  out.review_days = review_days;
  if (params.do_not_stock) {
    out.ss = 0.0;
    out.roq = 1.0;
    out.little_s = 0.0;
    out.big_s = 1.0;
    return out;
  }

  double lt = params.leadtime_days >= 0.0 ? params.leadtime_days : leadtime_days;
  double dev =
      params.demand_deviation >= 0.0 ? params.demand_deviation : deviation;
  for (double constraint : {params.order_minimum, params.order_multiple, params.storage_capacity})
    if (!finiteNonNegative(constraint))
      throw DataException("补货批量和仓储容量必须为非负有限数");
  // Both solvers net the dated demand. Only its uncertainty needs protection
  // through the next possible replenishment (lead time + review interval).
  const double protection = lt + review_days;
  const double z = inventoryNormalQuantile(params.service_level);
  double ss = z * std::sqrt(protection * dev * dev +
                            mean * mean * params.leadtime_deviation *
                                params.leadtime_deviation);
  double roq = 0.0;
  const double holding = item_cost * params.holding_cost;
  if (mean <= 0.0) {
    out.warnings.emplace_back("历史窗口无需求，统计计算不产生补货目标");
  } else if (holding <= 0.0) {
    out.warnings.emplace_back(
        "物料价值或持有成本率为0，EOQ不可计算，请设置ROQ下限");
  } else {
    roq = std::sqrt(2.0 * mean * 365.0 * params.fixed_order_cost / holding);
  }
  ss = round6(inventoryBounded(ss, mean, params.ss_min_qty, params.ss_max_qty,
                               params.ss_min_poc, params.ss_max_poc));
  roq = round6(inventoryBounded(roq, mean, params.roq_min_qty, params.roq_max_qty,
                                params.roq_min_poc, params.roq_max_poc));
  if (params.order_minimum > 0.0) roq = std::max(roq, params.order_minimum);
  if (params.order_multiple > 0.0)
    roq = std::ceil(roq / params.order_multiple - 1e-9) * params.order_multiple;
  // Explicit ROQ caps are hard constraints, including after case-size rounding.
  double batch_cap = -1.0;
  if (params.roq_max_qty >= 0.0) batch_cap = params.roq_max_qty;
  if (params.roq_max_poc >= 0.0)
    batch_cap = batch_cap < 0.0 ? mean * params.roq_max_poc
                               : std::min(batch_cap, mean * params.roq_max_poc);
  if (batch_cap >= 0.0 && roq > batch_cap + 1e-6)
    throw DataException("补货批量上限与最小批量或整箱倍数冲突");
  // Expected demand is always an explicit dated planning input. These are
  // projected-stock bounds; never add average lead-time demand a second time.
  const double little_s = ss;
  if (params.storage_capacity > 0.0) {
    if (little_s > params.storage_capacity + 1e-6)
      throw DataException("仓储容量低于最低库存，请调整容量或安全库存参数");
    double room = params.storage_capacity - little_s;
    if (roq > room + 1e-6) {
      roq = params.order_multiple > 0.0
          ? std::floor(room / params.order_multiple + 1e-9) * params.order_multiple : room;
      if (roq < params.order_minimum - 1e-6 || roq <= 1e-6)
        throw DataException("仓储容量无法容纳一个补货批量");
      out.warnings.emplace_back("补货目标已按仓储容量下调，实际到货仍校验容量");
    }
  }
  if ((params.roq_min_qty >= 0.0 && roq < params.roq_min_qty - 1e-6) ||
      (params.roq_min_poc >= 0.0 && roq < mean * params.roq_min_poc - 1e-6))
    throw DataException("仓储容量与配置的最小补货批量冲突");
  out.ss = ss;
  out.roq = roq;
  out.little_s = little_s;
  out.big_s = round6(little_s + roq);
  return out;
}

PyObject* python_inventory_normal_quantile(PyObject*, PyObject* args) {
  try {
    double service_level = 0.0;
    if (!PyArg_ParseTuple(args, "d:inventory_normal_quantile", &service_level))
      return nullptr;
    return PyFloat_FromDouble(inventoryNormalQuantile(service_level));
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

PyObject* python_inventory_demand_stats(PyObject*, PyObject* args) {
  try {
    PyObject* quantities_obj = nullptr;
    PyObject* first_obj = nullptr;
    PyObject* start_obj = nullptr;
    PyObject* end_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OOOO:inventory_demand_stats", &quantities_obj,
                          &first_obj, &start_obj, &end_obj))
      return nullptr;
    if (!PyDict_Check(quantities_obj))
      throw DataException("quantities must be a dict");
    std::map<Date, double> quantities;
    PyObject *key, *value;
    Py_ssize_t pos = 0;
    while (PyDict_Next(quantities_obj, &pos, &key, &value)) {
      Date day = parseDateArg(key);
      double qty = PyFloat_AsDouble(value);
      if (PyErr_Occurred()) throw DataException("invalid quantity");
      quantities[day] += qty;
    }
    auto stats = inventoryDemandStats(quantities, parseDateArg(first_obj),
                                      parseDateArg(start_obj),
                                      parseDateArg(end_obj));
    return Py_BuildValue("(ddi)", stats.mean, stats.deviation, stats.days);
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

PyObject* python_inventory_policy_calculate(PyObject*, PyObject* args,
                                            PyObject* kwds) {
  try {
    static const char* kwlist[] = {"mean",         "deviation", "leadtime",
                                   "cost",         "params",    "review_days",
                                   nullptr};
    double mean = 0.0;
    double deviation = 0.0;
    double leadtime = 0.0;
    double cost = 0.0;
    PyObject* params_obj = nullptr;
    double review_days = 0.0;
    if (!PyArg_ParseTupleAndKeywords(args, kwds, "dddd|Od:inventory_policy_calculate",
                                     const_cast<char**>(kwlist), &mean,
                                     &deviation, &leadtime, &cost, &params_obj,
                                     &review_days))
      return nullptr;

    InventoryPolicyParams params;
    if (params_obj && params_obj != Py_None) {
      if (!PyDict_Check(params_obj))
        throw DataException("params must be a dict");
      double service = optionalParam(params_obj, "service_level", 95.0);
      params.service_level = service;
      params.leadtime_days = optionalParam(params_obj, "leadtime_days");
      params.leadtime_deviation =
          optionalParam(params_obj, "leadtime_deviation", 0.0);
      if (params.leadtime_deviation < 0.0) params.leadtime_deviation = 0.0;
      params.demand_deviation = optionalParam(params_obj, "demand_deviation");
      params.ss_min_qty = optionalParam(params_obj, "ss_min_qty");
      params.ss_max_qty = optionalParam(params_obj, "ss_max_qty");
      params.ss_min_poc = optionalParam(params_obj, "ss_min_poc");
      params.ss_max_poc = optionalParam(params_obj, "ss_max_poc");
      params.roq_min_qty = optionalParam(params_obj, "roq_min_qty");
      params.roq_max_qty = optionalParam(params_obj, "roq_max_qty");
      params.roq_min_poc = optionalParam(params_obj, "roq_min_poc");
      params.roq_max_poc = optionalParam(params_obj, "roq_max_poc");
      params.fixed_order_cost =
          optionalParam(params_obj, "fixed_order_cost", 20.0);
      if (params.fixed_order_cost < 0.0) params.fixed_order_cost = 20.0;
      params.holding_cost = optionalParam(params_obj, "holding_cost", 0.05);
      if (params.holding_cost < 0.0) params.holding_cost = 0.05;
      params.mrp = optionalParam(params_obj, "replenishment_mode", 0.0) == 1.0;
      params.order_minimum = optionalParam(params_obj, "order_minimum", 0.0);
      params.order_multiple = optionalParam(params_obj, "order_multiple", 0.0);
      params.storage_capacity = optionalParam(params_obj, "storage_capacity", 0.0);
      double dns = optionalParam(params_obj, "do_not_stock", 0.0);
      params.do_not_stock = dns >= 0.5;
    }

    auto computed =
        inventoryPolicyCalculate(mean, deviation, leadtime, cost, params,
                                 review_days);
    PyObject* result = PyDict_New();
    auto setDouble = [&](const char* key, double value) {
      PyObject* obj = PyFloat_FromDouble(value);
      PyDict_SetItemString(result, key, obj);
      Py_DECREF(obj);
    };
    setDouble("ss", computed.ss);
    setDouble("roq", computed.roq);
    setDouble("review_days", computed.review_days);
    setDouble("little_s", computed.little_s);
    setDouble("big_s", computed.big_s);
    PyObject* warnings = PyList_New(0);
    for (const auto& warning : computed.warnings) {
      PyObject* text = PyUnicode_FromString(warning.c_str());
      PyList_Append(warnings, text);
      Py_DECREF(text);
    }
    PyDict_SetItemString(result, "warnings", warnings);
    Py_DECREF(warnings);
    return result;
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}

void registerInventoryBalancePython();

void registerInventoryPolicyPython() {
  registerInventoryBalancePython();
  PythonInterpreter::registerGlobalMethod(
      "inventory_normal_quantile", python_inventory_normal_quantile, METH_VARARGS,
      "Normal quantile for an inventory service level percentage.");
  PythonInterpreter::registerGlobalMethod(
      "inventory_demand_stats", python_inventory_demand_stats, METH_VARARGS,
      "Compute demand mean and sample deviation over an observed span.");
  PythonInterpreter::registerGlobalMethod(
      "inventory_policy_calculate",
      reinterpret_cast<PyCFunction>(python_inventory_policy_calculate),
      METH_VARARGS | METH_KEYWORDS,
      "Compute safety stock, ROQ and (T,s,S) levels.");
}

}  // namespace ccAPPS
