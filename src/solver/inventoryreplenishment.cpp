#include "ccAPPS/inventoryreplenishment.h"
#include "ccAPPS/inventorybom.h"
#include "ccAPPS/database.h"

#include <algorithm>
#include <cmath>
#include <cfloat>

namespace ccAPPS {
namespace {
double number(const DatabaseResult& rows, int row, int field,
              const std::string& label, double fallback = 0.0) {
  std::string value = rows.getValueString(row, field);
  if (value.empty()) return fallback;
  size_t consumed = 0;
  double result;
  try {
    result = std::stod(value, &consumed);
  } catch (...) {
    throw DataException("Invalid inventory policy " + label);
  }
  if (consumed != value.size() || !std::isfinite(result))
    throw DataException("Invalid inventory policy " + label);
  return result;
}
}  // namespace

void InventoryReplenishmentPolicy::validate() const {
  for (double value : {little_s, big_s, safety_stock, review_days,
                       leadtime_days, mean, deviation, cost})
    if (!std::isfinite(value) || value < 0.0)
      throw DataException("Inventory stock targets must be finite and nonnegative");
  if (big_s < little_s || safety_stock > little_s || weekdays == 0 || weekdays > 127)
    throw DataException("Invalid inventory stock targets or replenishment weekdays");
}

bool InventoryReplenishmentPolicy::isReviewDay(Date when) const {
  struct tm info;
  when.getInfo(&info);
  return weekdays & (1u << info.tm_wday);
}

Date InventoryReplenishmentPolicy::nextOrderDate(Date when) const {
  if (isReviewDay(when)) return when;
  Date day(when.toString("%Y-%m-%d").c_str(), "%Y-%m-%d");
  for (int offset = 1; offset <= 7; ++offset) {
    day += Duration(86400L);
    if (isReviewDay(day)) return day;
  }
  throw DataException("Replenishment calendar has no open weekday");
}

double InventoryReplenishmentPolicy::reviewInterval(Date when) const {
  struct tm info;
  when.getInfo(&info);
  int previous = info.tm_wday;
  for (int days = 0; days < 7; ++days) {
    int weekday = (info.tm_wday - days + 7) % 7;
    if (weekdays & (1u << weekday)) {
      previous = weekday;
      break;
    }
  }
  for (int days = 1; days <= 7; ++days)
    if (weekdays & (1u << ((previous + days) % 7))) return days;
  throw DataException("Inventory review calendar has no open weekdays");
}

InventoryPolicyResult InventoryReplenishmentPolicy::levelsAt(Date when) const {
  if (recalculate) {
    double rate = mean, spread = deviation;
    auto point = profile.upper_bound(when);
    if (point != profile.begin()) {
      --point;
      rate = point->second.first;
      spread = point->second.second;
    }
    return inventoryPolicyCalculate(rate, spread, leadtime_days, cost, params,
                                    reviewInterval(when));
  }
  InventoryPolicyResult levels;
  // Legacy saved s/S fields are accepted only to recover the batch width.
  // Expected demand is planned separately, including on upgraded databases.
  levels.little_s = safety_stock;
  levels.big_s = safety_stock + std::max(0.0, big_s - little_s);
  levels.ss = safety_stock;
  levels.review_days = review_days;
  return levels;
}

double inventoryReplenishmentQuantity(double s, double S, double position) {
  if (!std::isfinite(s) || !std::isfinite(S) || !std::isfinite(position) ||
      s < 0.0 || S < s)
    throw DataException("Invalid inventory replenishment calculation");
  return position < s - ROUNDING_ERROR ? S - position : 0.0;
}

DistributionDemands loadDistributionDemands(const std::string& connection, Date current) {
  DistributionDemands result;
  if (connection.empty()) return result;
  DatabaseReader db(connection);
  DatabaseStatement tables("select to_regclass('safetystock_inventoryresult') is not null");
  DatabaseResult present(db, tables);
  if (!present.getValueBool(0, 0)) return result;
  DatabaseStatement query(
      "select b.item_id,b.location_id,(r.details->'distribution_demand'->>'use_forecast')::boolean,"
      "e.key,e.value from safetystock_inventoryresult r join buffer b on b.id=r.buffer_id "
      "left join lateral jsonb_each_text(r.details->'distribution_demand'->'history') e on true "
      "where r.asof::date=$1::date and r.details ? 'distribution_demand' and coalesce(b.batch,'')=''",
      current.toString("%Y-%m-%d"));
  DatabaseResult rows(db, query);
  for (int i = 0; i < rows.countRows(); ++i) {
    auto& point = result[{rows.getValueString(i,0), rows.getValueString(i,1)}];
    point.use_forecast = rows.getValueBool(i,2);
    auto day = rows.getValueString(i,3);
    if (day.empty()) continue;
    auto due = Date(day.c_str(), "%Y-%m-%d");
    double qty = number(rows,i,4,"distribution history");
    if (qty < 0) throw DataException("Negative distribution history");
    if (qty > ROUNDING_ERROR) point.history[std::max(current,due)] += qty;
  }
  return result;
}

InventoryReplenishmentPolicies loadInventoryReplenishmentPolicies(
    const std::string& connection, Date current) {
  InventoryReplenishmentPolicies policies;
  if (connection.empty()) return policies;
  DatabaseReader db(connection);
  DatabaseStatement tables(
      "select to_regclass('safetystock_inventoryresult') is not null, "
      "to_regclass('safetystock_replenishmentassignment') is not null and "
      "to_regclass('safetystock_replenishmentcalendar') is not null, "
      "to_regclass('common_parameter') is not null");
  DatabaseResult present(db, tables);
  if (!present.getValueBool(0, 0)) return policies;
  const bool calendars = present.getValueBool(0, 1);
  const bool parameters_present = present.getValueBool(0, 2);
  const std::vector<std::string> parameters = {
      "service_level", "leadtime_days", "leadtime_deviation", "demand_deviation",
      "ss_min_qty", "ss_max_qty", "ss_min_poc", "ss_max_poc", "roq_min_qty",
      "roq_max_qty", "roq_min_poc", "roq_max_poc", "fixed_order_cost", "holding_cost", "order_minimum", "order_multiple", "storage_capacity"};
  std::string sql =
      "select b.item_id, b.location_id, r.ss, r.details->>'little_s', "
      "r.details->>'big_s', r.details->>'review_days', r.leadtime_days, "
      "r.mean, r.deviation, coalesce(i.cost,0), r.asof::date::text, "
      "coalesce(r.details->'params'->>'do_not_stock','0')";
  if (calendars) {
    sql += ", case when c.name is null then 127 else "
           "(case when c.weekdays ? 'sunday' then 1 else 0 end + "
           "case when c.weekdays ? 'monday' then 2 else 0 end + "
           "case when c.weekdays ? 'tuesday' then 4 else 0 end + "
           "case when c.weekdays ? 'wednesday' then 8 else 0 end + "
           "case when c.weekdays ? 'thursday' then 16 else 0 end + "
           "case when c.weekdays ? 'friday' then 32 else 0 end + "
           "case when c.weekdays ? 'saturday' then 64 else 0 end) end";
  } else sql += ", 127";
  for (const auto& parameter : parameters)
    sql += ", r.details->'params'->>'" + parameter + "'";
  sql += ", r.details->>'replenishment_strategy'";
  sql += " from safetystock_inventoryresult r join buffer b on b.id=r.buffer_id "
         "join item i on i.name=b.item_id";
  if (calendars)
    sql += " left join safetystock_replenishmentassignment a on a.buffer_id=b.id "
           "left join safetystock_replenishmentcalendar c on c.name=coalesce(a.calendar_id,'每天')";
  sql += " where coalesce(b.type,'default') <> 'infinite' "
         "and coalesce(b.batch,'')='' and b.minimum_calendar_id is null "
         "and b.maximum_calendar_id is null";
  // inventoryplanning.override=0 keeps maintained buffer min/max.
  if (parameters_present)
    sql += " and (coalesce((select nullif(trim(value),'') from common_parameter "
           "where name='inventoryplanning.override'),'1')::numeric<>0 "
           "or (coalesce(b.minimum,0)<=0 and coalesce(b.maximum,0)<=0))";
  sql += " order by b.item_id,b.location_id";
  DatabaseStatement statement(sql);
  DatabaseResult rows(db, statement);
  for (int row = 0; row < rows.countRows(); ++row) {
    const std::string label = rows.getValueString(row, 0) + " @ " + rows.getValueString(row, 1);
    const std::string disabled = rows.getValueString(row, 11);
    if (disabled == "true" || (disabled != "false" && number(rows, row, 11, label + " do_not_stock") != 0.0)) continue;
    // A previously calculated business date must not silently supply today's targets.
    if (rows.getValueString(row, 10) != current.toString("%Y-%m-%d"))
      throw DataException("Inventory targets are stale for " + label + "; recalculate inventory policies");
    if (rows.getValueString(row, 3).empty() || rows.getValueString(row, 4).empty())
      throw DataException("Inventory stock targets are missing for " + label);
    InventoryReplenishmentPolicy policy;
    policy.safety_stock = number(rows, row, 2, label + " SS");
    policy.little_s = number(rows, row, 3, label + " s");
    policy.big_s = number(rows, row, 4, label + " S");
    policy.review_days = number(rows, row, 5, label + " T", 1.0);
    policy.leadtime_days = number(rows, row, 6, label + " L");
    policy.mean = number(rows, row, 7, label + " mean");
    policy.deviation = number(rows, row, 8, label + " deviation");
    policy.cost = number(rows, row, 9, label + " cost");
    policy.weekdays = rows.getValueInt(row, 12);
    double* values[] = {&policy.params.service_level, &policy.params.leadtime_days,
        &policy.params.leadtime_deviation, &policy.params.demand_deviation,
        &policy.params.ss_min_qty, &policy.params.ss_max_qty, &policy.params.ss_min_poc,
        &policy.params.ss_max_poc, &policy.params.roq_min_qty, &policy.params.roq_max_qty,
        &policy.params.roq_min_poc, &policy.params.roq_max_poc,
        &policy.params.fixed_order_cost, &policy.params.holding_cost,
        &policy.params.order_minimum, &policy.params.order_multiple, &policy.params.storage_capacity};
    for (size_t field = 0; field < parameters.size(); ++field)
      *values[field] = number(rows, row, 13 + field, label + " " + parameters[field], *values[field]);
    policy.params.mrp = rows.getValueString(row, 13 + parameters.size()) == "mrp";
    policy.validate();
    // Parameters are already resolved by inventory management. The native math
    // adjusts safety stock and targets when successive review-day intervals differ (eg Mon/Thu).
    policy.recalculate = !rows.getValueString(row, 13).empty();
    if (policy.recalculate) policy.levelsAt(current);  // validate before changing plans
    auto key = std::make_pair(rows.getValueString(row, 0), rows.getValueString(row, 1));
    if (!policies.emplace(key, policy).second)
      throw DataException("Multiple inventory policies for " + label);
  }
  DatabaseStatement profiles(
      "select b.item_id, b.location_id, e->>'start', e->>'mean', e->>'deviation' "
      "from safetystock_inventoryresult r join buffer b on b.id=r.buffer_id "
      "cross join lateral jsonb_array_elements(case when jsonb_typeof(r.details->'mean_profile')='array' "
      "then r.details->'mean_profile' else '[]'::jsonb end) e "
      "where coalesce(b.batch,'')=''");
  DatabaseResult points(db, profiles);
  for (int row = 0; row < points.countRows(); ++row) {
    auto policy = policies.find({points.getValueString(row, 0), points.getValueString(row, 1)});
    if (policy == policies.end() || !policy->second.recalculate) continue;
    const std::string label = points.getValueString(row, 0) + " @ " + points.getValueString(row, 1);
    std::string start = points.getValueString(row, 2);
    std::replace(start.begin(), start.end(), 'T', ' ');
    const double rate = number(points, row, 3, label + " profile mean");
    const double spread = number(points, row, 4, label + " profile deviation");
    if (rate < 0.0 || spread < 0.0)
      throw DataException("Negative inventory demand profile for " + label);
    policy->second.profile[Date(start.substr(0, 19).c_str(), "%Y-%m-%d %H:%M:%S")] = {rate, spread};
  }
  return policies;
}
}  // namespace ccAPPS

namespace ccAPPS {
double inventoryPositionQuantity(double onhand,
                                 const std::vector<double>& commitments,
                                 double backlog) {
  if (!std::isfinite(onhand) || !std::isfinite(backlog) || backlog < 0)
    throw DataException("Invalid inventory position inputs");
  double position = onhand - backlog;
  for (double quantity : commitments) {
    if (!std::isfinite(quantity)) throw DataException("Invalid inventory commitment");
    position += quantity;
  }
  if (!std::isfinite(position)) throw DataException("Inventory position overflow");
  return position;
}

InventoryPositionState inventoryPositionState(double position, double s, double S) {
  InventoryPositionState state;
  state.position = position;
  state.assessed_inventory = position;
  state.little_s = s;
  state.big_s = S;
  state.replenishment = inventoryReplenishmentQuantity(s, S, position);
  state.has_ratio = s > 0;
  state.ratio = state.has_ratio ? position / s : 0;
  // Separate an actual projected shortage from a depleted safety buffer.
  // Use the same numerical tolerance as the replenishment comparison.
  state.risk = position < -ROUNDING_ERROR ? "critical"
      : (position < s - ROUNDING_ERROR ? "attention"
      : (position > S + ROUNDING_ERROR ? "excess" : "healthy"));
  return state;
}

std::map<std::pair<std::string, std::string>, InventoryPositionState>
loadInventoryPositions(const std::string& connection, Date current) {
  // Same scenario, thresholds and outstanding commitments as a fresh supply run.
  auto policies = loadInventoryReplenishmentPolicies(connection, current);
  std::map<std::pair<std::string, std::string>, InventoryPositionState> states;
  if (connection.empty()) return states;
  auto demand_selection=loadInventoryDemandSelection(connection,current);
  const auto distribution = loadDistributionDemands(connection,current);
  for (const auto& point : distribution)
    demand_selection[point.first].use_forecast = point.second.use_forecast;
  DatabaseReader db(connection);
  DatabaseStatement query(
    "with commitments as ("
    "select item_id, location_id, quantity from operationplan "
    "where type='PO' and status in ('approved','confirmed','completed') "
    "union all select item_id, destination_id, quantity from operationplan "
    "where type='DO' and status in ('approved','confirmed','completed') "
    "union all select item_id, origin_id, -quantity from operationplan "
    "where type='DO' and status in ('approved','confirmed','completed') "
    "union all select m.item_id,m.location_id,m.quantity from operationplanmaterial m "
    "join operationplan o on o.reference=m.operationplan_id "
    "where o.type in ('MO','WO','DLVR') and o.status in ('approved','confirmed','completed')"
    "), outstanding as ("
    "select d.item_id,d.location_id,sum(greatest(0,d.quantity-coalesce(p.quantity,0))) quantity "
    "from demand d left join (select demand_id,sum(quantity) quantity from operationplan "
    "where type='DLVR' and status in ('approved','confirmed','completed') group by demand_id) p "
    "on p.demand_id=d.name where d.status='open' and d.due<=$1::timestamp "
    "group by d.item_id,d.location_id"
    ") select b.item_id,b.location_id,coalesce(b.onhand,0), "
    "coalesce((select sum(c.quantity) from commitments c where c.item_id=b.item_id "
    "and c.location_id=b.location_id),0),coalesce(d.quantity,0),"
    "r.details->>'little_s',r.details->>'big_s',r.details->>'mrp_target_days' "
    "from safetystock_inventoryresult r join buffer b on b.id=r.buffer_id "
    "left join outstanding d on d.item_id=b.item_id and d.location_id=b.location_id "
    "where coalesce(b.type,'default')<>'infinite' and coalesce(b.batch,'')=''",
    current.toString("%Y-%m-%d %H:%M:%S"));
  DatabaseResult rows(db, query);
  using DatedFlows = std::map<std::pair<std::string, std::string>, std::map<Date, double>>;
  auto read_flows = [&](bool proposed) {
    DatedFlows result;
    const std::string statuses = proposed ? "('proposed','approved','confirmed','completed')"
                                          : "('approved','confirmed','completed')";
    const std::string sql =
      "select item_id,location_id,eventdate::text,sum(quantity) from ("
      "select item_id,location_id,enddate eventdate,quantity from operationplan "
      "where type='PO' and enddate>$1::timestamp and status in " + statuses +
      " union all select item_id,destination_id,enddate,quantity from operationplan "
      "where type='DO' and enddate>$1::timestamp and status in " + statuses +
      " union all select item_id,origin_id,startdate,-quantity from operationplan "
      "where type='DO' and startdate>$1::timestamp and status in " + statuses +
      " union all select m.item_id,m.location_id,m.flowdate,m.quantity from operationplanmaterial m "
      "join operationplan o on o.reference=m.operationplan_id where o.type in ('MO','WO','DLVR') "
      "and m.flowdate>$1::timestamp and o.status in " + statuses +
      " union all select d.item_id,d.location_id,greatest(d.due,$1::timestamp),"
      "-greatest(0,d.quantity-coalesce(p.quantity,0)) from demand d left join "
      "(select demand_id,sum(quantity) quantity from operationplan where type='DLVR' "
      "and status in " + statuses + " group by demand_id) p "
      "on p.demand_id=d.name where d.status='open'"
      ") f where eventdate>=$1::timestamp group by item_id,location_id,eventdate order by eventdate";
    DatabaseStatement statement(sql, current.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult events(db,statement);
    for (int row = 0; row < events.countRows(); ++row)
      result[{events.getValueString(row,0),events.getValueString(row,1)}]
          [Date(events.getValueString(row,2).c_str(), "%Y-%m-%d %H:%M:%S")] += number(events,row,3,"dated flow");
    return result;
  };
  bool has_mrp = false;
  for (const auto& entry : policies) has_mrp |= entry.second.params.mrp;
  auto firm_flows = read_flows(false);
  for (const auto& point : distribution)
    for (const auto& day : point.second.history)
      firm_flows[point.first][day.first] -= day.second;
  DatabaseStatement forecast_tables("select to_regclass('forecastplan') is not null and to_regclass('forecast') is not null");
  DatabaseResult forecast_present(db,forecast_tables);
  if (forecast_present.getValueBool(0,0)) {
    std::string due_setting = "middle";
    DatabaseStatement parameter_table("select to_regclass('common_parameter') is not null");
    DatabaseResult parameter_present(db,parameter_table);
    if (parameter_present.getValueBool(0,0)) {
      DatabaseStatement parameter("select value from common_parameter where name='forecast.DueWithinBucket'");
      DatabaseResult configured(db,parameter);
      if (configured.countRows()) due_setting=configured.getValueString(0,0);
    }
    std::string due = due_setting == "start" ? "p.startdate" : due_setting == "end"
        ? "p.enddate-interval '1 second'" : "date_trunc('day',p.startdate+(p.enddate-p.startdate)/2)";
    DatabaseStatement forecast_column("select exists(select 1 from pg_attribute where attrelid='operationplan'::regclass and attname='forecast' and not attisdropped)");
    DatabaseResult column_present(db,forecast_column);
    std::string allocated = column_present.getValueBool(0,0)
        ? "coalesce((select sum(o.quantity) from operationplan o where o.type='DLVR' "
          "and o.status in ('approved','confirmed','completed') and o.forecast=f.name "
          "and coalesce(o.due,o.enddate)>=p.startdate and coalesce(o.due,o.enddate)<p.enddate),0)"
        : "0";
    DatabaseStatement forecasts(
      "select p.item_id,p.location_id,greatest($1::timestamp,"+due+")::text,sum(greatest(0,coalesce(p.forecastnet,0)-"+allocated+")) "
      "from forecastplan p join forecast f on f.item_id=p.item_id and f.location_id=p.location_id "
      "and f.customer_id=p.customer_id where f.planned and coalesce(f.method,'automatic')<>'aggregate' "
      "and p.enddate>$1::timestamp group by p.item_id,p.location_id,"+due,
      current.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult future(db,forecasts);
    for (int row=0;row<future.countRows();++row) {
      auto choice=demand_selection.find({future.getValueString(row,0),future.getValueString(row,1)});
      if(choice!=demand_selection.end() && !choice->second.use_forecast) continue;
      firm_flows[{future.getValueString(row,0),future.getValueString(row,1)}]
        [Date(future.getValueString(row,2).c_str(),"%Y-%m-%d %H:%M:%S")] -= number(future,row,3,"net forecast");
    }
  }
  auto mrp_flows = has_mrp ? read_flows(true) : DatedFlows();
  for (int row = 0; row < rows.countRows(); ++row) {
    auto key = std::make_pair(rows.getValueString(row,0),rows.getValueString(row,1));
    const double onhand = number(rows,row,2,"onhand");
    const double committed = number(rows,row,3,"commitments");
    const double backlog = number(rows,row,4,"backlog");
    double s = number(rows,row,5,"s");
    double S = number(rows,row,6,"S");
    auto policy = policies.find(key);
    if (policy != policies.end()) {
      auto levels = policy->second.levelsAt(current);
      s = levels.little_s;
      S = levels.big_s;
    }
    auto state = inventoryPositionState(inventoryPositionQuantity(onhand,{committed},backlog),s,S);
    state.assessed_date = current.toString("%Y-%m-%d");
    state.assessment_start = current.toString("%Y-%m-%d %H:%M:%S");
    if (policy != policies.end() && policy->second.params.mrp) {
      // A longer review interval can create a safety shortfall even when
      // there are no movements on the day the interval changes.
      auto& flows = mrp_flows[key];
      const int days = rows.getValueString(row,7).empty() ? 0 : rows.getValueInt(row,7);
      const auto& p = policy->second;
      const Date end = current + Duration(std::max(0, days) * 86400L);
      if (days > 0) {
        Date day(current.toString("%Y-%m-%d").c_str(), "%Y-%m-%d");
        for (day += Duration(86400L); day < end; day += Duration(86400L))
          if (p.isReviewDay(day)) flows.try_emplace(day,0.0);
      }
      double projected = onhand, lowest_margin = onhand - s;
      bool negative = onhand < -ROUNDING_ERROR;
      auto plan_state = inventoryPositionState(onhand, s, S);
      for (const auto& event : flows) {
        projected += event.second;
        double lower = s, upper = S;
        if (days > 0) {
          auto levels = p.levelsAt(std::min(event.first, end - Duration(1L)));
          lower = levels.little_s;
          upper = levels.big_s;
        }
        if (projected - lower < lowest_margin) {
          lowest_margin = projected - lower;
          plan_state = inventoryPositionState(projected,lower,upper);
        }
        negative |= projected < -ROUNDING_ERROR;
      }
      state.timing_shortage = std::max(0.0, -lowest_margin);
      state.risk = negative ? "critical" : plan_state.risk;
      state.has_ratio = plan_state.has_ratio;
      state.ratio = plan_state.ratio;
    } else if (policy != policies.end()) {
      const double protection = policy->second.leadtime_days +
          policy->second.reviewInterval(current);
      const Date cutoff = current + Duration(static_cast<long>(ceil(protection * 86400.0)));
      double projected = onhand, lowest = projected;
      Date lowest_date = current;
      for (const auto& event : firm_flows[key]) {
        // Half-open protection window: today's demand counts, the next
        // protection period and its supply do not affect today's risk.
        if (event.first >= cutoff) break;
        projected += event.second;
        if (projected < lowest) { lowest = projected; lowest_date = event.first; }
      }
      auto projected_state = inventoryPositionState(lowest,s,S);
      projected_state.position = state.position;
      projected_state.assessed_date = lowest_date.toString("%Y-%m-%d");
      projected_state.assessment_start = state.assessment_start;
      projected_state.assessment_end = cutoff.toString("%Y-%m-%d %H:%M:%S");
      projected_state.protection_days = protection;
      projected_state.timing_shortage = std::max(0.0,s-lowest);
      state = projected_state;
    }
    state.backlog = backlog;
    states.emplace(key,state);
  }
  return states;
}

namespace {
PyObject* python_inventory_positions(PyObject*, PyObject* args) {
  try {
    const char* connection = nullptr;
    const char* asof = nullptr;
    if (!PyArg_ParseTuple(args,"ss:inventory_positions",&connection,&asof)) return nullptr;
    auto states = loadInventoryPositions(connection,Date(asof));
    PyObject* result = PyDict_New();
    for (const auto& entry : states) {
      const auto& state = entry.second;
      PyObject* key = Py_BuildValue("(ss)",entry.first.first.c_str(),entry.first.second.c_str());
      PyObject* value = Py_BuildValue("{s:d,s:d,s:d,s:d,s:s,s:d,s:d,s:d,s:s,s:s,s:s,s:d}",
        "inventory_position",state.position,"little_s",state.little_s,"big_s",state.big_s,
        "replenishment_quantity",state.replenishment,"risk",state.risk.c_str(),"backlog",state.backlog,
        "timing_shortage",state.timing_shortage,"assessed_inventory",state.assessed_inventory,
        "assessed_date",state.assessed_date.c_str(),
        "assessment_start",state.assessment_start.c_str(),
        "assessment_end",state.assessment_end.c_str(),
        "protection_days",state.protection_days);
      PyObject* ratio = state.has_ratio ? PyFloat_FromDouble(state.ratio) : Py_NewRef(Py_None);
      PyDict_SetItemString(value,"ratio",ratio);
      Py_DECREF(ratio);
      PyDict_SetItem(result,key,value);
      Py_DECREF(key);
      Py_DECREF(value);
    }
    return result;
  } catch (...) {
    PythonType::evalException();
    return nullptr;
  }
}
}
void registerInventoryPositionPython() {
  PythonInterpreter::registerGlobalMethod("inventory_positions",python_inventory_positions,METH_VARARGS,
    "Read native inventory positions and projected-stock assessments for a scenario.");
}
}  // namespace ccAPPS
