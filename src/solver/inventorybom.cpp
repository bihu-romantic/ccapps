#include "ccAPPS/inventorybom.h"
#include "ccAPPS/database.h"
#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>

namespace ccAPPS {
namespace {
Date dayOf(Date date) { return Date(date.toString("%Y-%m-%d").c_str(), "%Y-%m-%d"); }
bool effective(Date start, Date end, Date date) { return start <= date && date < end; }
void validQuantity(double quantity) {
  if (!std::isfinite(quantity) || quantity < 0)
    throw DataException("Invalid BOM demand quantity");
}
void add(InventoryBomSeriesMap& series, const InventoryPoint& point, Date when,
         double quantity, const std::string& operation, Date start, Date end) {
  validQuantity(quantity);
  if (when >= end || quantity <= ROUNDING_ERROR) return;
  // Overdue, unconsumed requirements are visible at the planning window start.
  Date date = dayOf(max(when, start));
  series[point].quantities[date] += quantity;
  series[point].operations.insert(operation);
}
void finish(InventoryBomSeriesMap& series, Date start, Date end, const std::string& source) {
  for (auto& entry : series) {
    auto& row = entry.second;
    row.start = start; row.end = end; row.source = source;
    row.stats = inventoryDemandStats(row.quantities, start, start, end);
    row.total = 0;
    for (const auto& value : row.quantities) row.total += value.second;
  }
}
std::vector<const InventoryBomFlow*> flowsAt(const InventoryBomOperation& operation, Date when) {
  std::vector<const InventoryBomFlow*> result;
  std::map<std::string, const InventoryBomFlow*> alternatives;
  for (const auto& flow : operation.flows) {
    if (flow.priority <= 0 || !effective(flow.start,flow.end,when)) continue;
    if (flow.alternate.empty()) result.push_back(&flow);
    else {
      auto found = alternatives.find(flow.alternate);
      if (found == alternatives.end() || flow.priority < found->second->priority)
        alternatives[flow.alternate] = &flow;
    }
  }
  for (const auto& entry : alternatives) result.push_back(entry.second);
  return result;
}
class Projection {
 public:
  InventoryBomModel model;
  InventoryBomSeriesMap result;
  Date start, end;
  std::set<InventoryPoint> active;
  std::set<std::string> active_operations;
  Projection(InventoryBomModel input, Date begin, Date finish)
      : model(std::move(input)), start(begin), end(finish) {
    for (const auto& point : model.raw_points) result[point];
  }
  double take(const InventoryPoint& point, double quantity, Date due) {
    auto& events = model.stock[point];
    double balance = 0;
    for (const auto& event : events) if (event.first <= due) balance += event.second;
    double free = balance;
    for (const auto& event : events) if (event.first > due) {
      balance += event.second; free = std::min(free,balance);
    }
    double covered = std::min(quantity,std::max(0.0,free));
    events[due] -= covered;
    return quantity - covered;
  }
  Date operation(const std::string& name, double quantity, Date due) {
    if(!active_operations.insert(name).second)
      throw DataException("Cycle in routing operations: "+name);
    const auto& op = model.operations.at(name);
    if (!effective(op.start,op.end,due))
      throw DataException("BOM operation is not effective: " + name);
    if (op.type == "split")
      throw DataException("Split-operation BOM estimates require production-plan material flows: " + name);
    std::set<InventoryPoint> outputs;
    for(auto flow:flowsAt(op,due))
      if(flow->quantity>0 || flow->fixed>0) outputs.insert(flow->point);
    if(outputs.size()>1)
      throw DataException("Co-product BOM estimates require production-plan material flows: "+name);
    Date begin = due;
    auto children = op.children;
    std::sort(children.begin(),children.end(),[&](const std::string& a,const std::string& b) {
      const auto& x=model.operations.at(a); const auto& y=model.operations.at(b);
      return x.priority == y.priority ? a < b : x.priority < y.priority;
    });
    children.erase(std::remove_if(children.begin(),children.end(),[&](const std::string& child) {
      const auto& c=model.operations.at(child);
      return c.priority<=0 || !effective(c.start,c.end,due);
    }),children.end());
    if (op.type == "alternate") {
      if (children.empty()) throw DataException("No effective alternate operation: " + name);
      begin = operation(children.front(),quantity,due);
    } else if (op.type == "routing") {
      for (auto child=children.rbegin();child!=children.rend();++child)
        begin = operation(*child,quantity,begin);
    } else {
      const double seconds=op.duration+op.duration_per*quantity;
      validQuantity(seconds);
      if(seconds>static_cast<double>(std::numeric_limits<long>::max()))
        throw DataException("BOM duration overflow: "+name);
      begin = due-Duration(static_cast<long>(std::ceil(seconds)));
    }
    for (auto flow : flowsAt(op,begin)) {
      if (flow->quantity>=0 && flow->fixed>=0) continue;
      if (flow->type == "transfer_batch")
        throw DataException("Transfer-batch BOM estimates require production-plan material flows: " + name);
      Date when=(flow->type=="end" ? due : begin)+Duration(flow->offset);
      expand(flow->point,-flow->quantity*quantity-flow->fixed,when,name);
    }
    active_operations.erase(name);
    return begin;
  }
  void expand(const InventoryPoint& point, double quantity, Date due, const std::string& origin) {
    validQuantity(quantity);
    if (quantity<=ROUNDING_ERROR || due>=end) return;
    due=max(start,due);
    // Statistics use raw gross consumption, not purchases net of raw stock.
    if (model.raw_points.count(point)) { add(result,point,due,quantity,origin,start,end); return; }
    if (!active.insert(point).second)
      throw DataException("Cycle in inventory BOM or transfer path: " + point.first + " @ " + point.second);
    quantity=take(point,quantity,due);
    if (quantity<=ROUNDING_ERROR) { active.erase(point); return; }
    int priority=std::numeric_limits<int>::max(),kind=3;
    std::string producer;
    const InventoryBomRoute* chosen=nullptr;
    // Priority ties choose purchase, then transfer, then manufacture. The
    // preview never adds the quantities of alternate supply paths together.
    auto choose=[&](const InventoryBomRoute& route,int candidate,const std::string& item) {
      if (route.destination.first!=item || (!route.destination.second.empty() && route.destination.second!=point.second) ||
          route.priority<=0 || !effective(route.start,route.end,due)) return;
      if (route.priority<priority || (route.priority==priority && candidate<kind)) {
        priority=route.priority;kind=candidate;chosen=&route;producer.clear();
      }
    };
    std::set<std::string> parents;
    for (std::string item=point.first;!item.empty();) {
      if (!parents.insert(item).second) throw DataException("Cycle in item hierarchy");
      for (const auto& route : model.purchases) choose(route,0,item);
      for (const auto& route : model.transfers) choose(route,1,item);
      auto parent=model.item_parents.find(item);
      item=parent==model.item_parents.end()?"":parent->second;
    }
    auto found=model.producers.find(point);
    if (found!=model.producers.end()) for (const auto& name : found->second) {
      const auto& op=model.operations.at(name);
      if (op.priority<=0 || !effective(op.start,op.end,due)) continue;
      if (op.priority<priority || (op.priority==priority && kind==2 && name<producer)) {
        priority=op.priority;kind=2;producer=name;chosen=nullptr;
      }
    }
    if (kind==1 && chosen) {
      expand({point.first,chosen->origin},quantity,due-Duration(chosen->leadtime),origin);
    } else if (kind==2) {
      const auto& op=model.operations.at(producer);
      double yield=1,fixed=0;
      for (auto flow : flowsAt(op,due)) if (flow->point==point && flow->quantity>0) {
        yield=flow->quantity;fixed=flow->fixed;break;
      }
      double lot=std::max(0.0,(quantity-fixed)/yield);
      lot=std::max(lot,op.minimum);
      if (op.multiple>ROUNDING_ERROR) lot=std::ceil(lot/op.multiple-ROUNDING_ERROR)*op.multiple;
      operation(producer,lot,due);
      model.stock[point][due]+=std::max(0.0,lot*yield+fixed-quantity);
    } else if (kind==3) {
      throw DataException("No supply path for BOM demand: " + point.first + " @ " + point.second);
    }
    active.erase(point);
  }
};
}  // namespace

InventoryBomSeriesMap projectInventoryBom(InventoryBomModel model,
    std::vector<InventoryBomRequest> requests, Date start, Date end) {
  Projection projection(std::move(model),start,end);
  std::sort(requests.begin(),requests.end(),[](const InventoryBomRequest& a,const InventoryBomRequest& b) {
    return a.due==b.due ? a.point<b.point : a.due<b.due;
  });
  for (const auto& request : requests) projection.expand(request.point,request.quantity,request.due,"independent demand");
  finish(projection.result,start,end,"forecast_bom");
  for (auto& entry : projection.result)
    entry.second.warnings.push_back("BOM估算未考虑有限产能及工作日历；准确领料日期以生产计划为准");
  return projection.result;
}
}  // namespace ccAPPS

namespace ccAPPS {
namespace {
double value(const DatabaseResult& rows,int row,int field,double fallback=0) {
  auto number=rows.getValueDoubleOrNull(row,field);
  if (number.second) return fallback;
  if (!std::isfinite(number.first)) throw DataException("Non-finite BOM input");
  return number.first;
}
Date dateValue(const DatabaseResult& rows,int row,int field,Date fallback) {
  auto number=rows.getValueDoubleOrNull(row,field);
  return number.second ? fallback : Date(static_cast<time_t>(number.first));
}
bool tableExists(DatabaseReader& db,const std::string& table) {
  DatabaseStatement statement("select to_regclass($1::text) is not null",table);
  DatabaseResult rows(db,statement);return rows.getValueBool(0,0);
}
std::string parameter(DatabaseReader& db,const std::string& name,const std::string& fallback) {
  DatabaseStatement statement("select value from common_parameter where name=$1::text",name);
  DatabaseResult rows(db,statement);return rows.countRows() ? rows.getValueString(0,0) : fallback;
}
struct Production {
  std::string reference,operation,status;
  double quantity=0;
  Date start,end;
};
}
InventoryDemandChoices loadInventoryDemandSelection(const std::string& connection, Date current) {
  DatabaseReader db(connection);
  auto number=[&](const std::string& key,const std::string& fallback,double low,double high) {
    auto text=parameter(db,key,fallback);size_t parsed=0;double result;
    try { result=std::stod(text,&parsed); }
    catch(...) { throw DataException("订单与预测选择参数无效："+key); }
    if(parsed!=text.size() || !std::isfinite(result) || result<low || result>high)
      throw DataException("订单与预测选择参数无效："+key);
    return result;
  };
  auto integer=[&](const std::string& key,const std::string& fallback,int low,int high) {
    double result=number(key,fallback,low,high);
    if(result!=std::floor(result)) throw DataException("订单与预测选择的模式及天数必须为整数："+key);
    return static_cast<int>(result);
  };
  const int mode=integer("inventoryplanning.demand_mode","0",0,3);
  if(mode==0) return {};  // Compatibility: follow existing forecast eligibility / production plan.
  const int history=integer("inventoryplanning.history_days","365",2,3650);
  const int coverage=integer("inventoryplanning.order_coverage_days","90",1,3650);
  const int bucket=integer("inventoryplanning.order_check_days","30",1,3650);
  const double threshold=number("inventoryplanning.order_volume_ratio","80",0.01,1000)/100;
  Date start=dayOf(current), past=start-Duration(history*86400L), end=start+Duration(coverage*86400L);
  InventoryDemandChoices choices;
  std::map<InventoryPoint,std::map<int,double>> orders;
  {
    DatabaseStatement statement("select item_id,location_id,status,extract(epoch from due),sum(quantity) "
      "from demand where (status='closed' and due>=$1::timestamp and due<$2::timestamp) "
      "or (status='open' and due>=$2::timestamp and due<$3::timestamp) "
      "group by item_id,location_id,status,due order by item_id,location_id,due",
      past.toString("%Y-%m-%d %H:%M:%S"),start.toString("%Y-%m-%d %H:%M:%S"),end.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      InventoryPoint point{rows.getValueString(i,0),rows.getValueString(i,1)};
      auto& choice=choices[point];choice.point=point;
      double quantity=value(rows,i,4);validQuantity(quantity);
      if(rows.getValueString(i,2)=="closed") choice.historical_quantity+=quantity;
      else {
        choice.future_quantity+=quantity;
        int offset=(dateValue(rows,i,3,start)-start).getSeconds()/86400;
        orders[point][offset/bucket]+=quantity;
      }
    }
  }
  if(tableExists(db,"forecast")) {
    DatabaseStatement statement("select distinct item_id,location_id from forecast where planned");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      InventoryPoint point{rows.getValueString(i,0),rows.getValueString(i,1)};
      choices[point].point=point;
    }
  }
  if(tableExists(db,"forecast") && tableExists(db,"forecastplan")) {
    DatabaseStatement statement("select distinct f.item_id,f.location_id from forecast f join forecastplan p "
      "on (p.item_id,p.location_id,p.customer_id)=(f.item_id,f.location_id,f.customer_id) "
      "where f.planned and coalesce(f.method,'automatic')<>'aggregate' "
      "and (p.forecastbaseline is not null or p.forecasttotal is not null or p.forecastoverride is not null) "
      "and p.enddate>$1::timestamp and p.startdate<$2::timestamp",
      start.toString("%Y-%m-%d %H:%M:%S"),end.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      InventoryPoint point{rows.getValueString(i,0),rows.getValueString(i,1)};
      auto& choice=choices[point];choice.point=point;choice.forecast_available=true;
    }
  }
  for(auto& entry:choices) {
    auto& choice=entry.second;choice.history_days=history;choice.required_days=coverage;
    choice.minimum_ratio=std::numeric_limits<double>::infinity();
    bool enough=choice.historical_quantity>ROUNDING_ERROR, prefix=true;
    for(int offset=0,index=0;offset<coverage;offset+=bucket,++index) {
      const int days=std::min(bucket,coverage-offset);
      const double expected=choice.historical_quantity/history*days;
      const double ratio=expected>ROUNDING_ERROR ? orders[entry.first][index]/expected : 0;
      choice.minimum_ratio=std::min(choice.minimum_ratio,ratio);
      const bool adequate=expected>ROUNDING_ERROR && ratio+ROUNDING_ERROR>=threshold;
      enough=enough && adequate;
      if(prefix && adequate) choice.coverage_days+=days;
      else prefix=false;
    }
    choice.use_forecast=mode==3 || (mode==1 && !enough);
    choice.reason=mode==2 ? "已配置仅使用实际订单" : mode==3 ? "已配置实际订单加净预测" :
      enough ? "各检查区间订单量均达标，且满足覆盖时长" :
      choice.historical_quantity<=ROUNDING_ERROR ? "缺少历史需求基准，使用实际订单加净预测" :
      "订单量或连续覆盖时长不足，使用实际订单加净预测";
    if(choice.use_forecast && !choice.forecast_available)
      choice.reason+="；尚无启用的预测结果，需先生成预测，当前只能按已有订单估算";
  }
  return choices;
}

InventoryBomSeriesMap loadInventoryBomDemand(const std::string& connection,
    Date current,int horizon_days,const std::string& requested_source) {
  if (connection.empty()) throw DataException("A scenario database connection is required for BOM demand");
  DatabaseReader db(connection);
  std::string source=requested_source.empty() ? parameter(db,"inventoryplanning.raw_demand_source","auto") : requested_source;
  if (source=="history") return {};
  if (source!="auto" && source!="production_plan" && source!="forecast_bom")
    throw DataException("inventoryplanning.raw_demand_source must be auto, production_plan, forecast_bom or history");
  auto demand_selection=loadInventoryDemandSelection(connection,current);
  const bool select_demand=std::stod(parameter(db,"inventoryplanning.demand_mode","0"))!=0;
  if (!horizon_days) {
    std::string configured=parameter(db,"inventoryplanning.bom_horizon_days","90");
    size_t used=0;
    try { horizon_days=std::stoi(configured,&used); }
    catch (...) { throw DataException("Invalid inventoryplanning.bom_horizon_days"); }
    if (used!=configured.size()) throw DataException("Invalid inventoryplanning.bom_horizon_days");
  }
  if (horizon_days<2 || horizon_days>730) throw DataException("BOM demand horizon must be 2 to 730 days");
  Date start=dayOf(current),end=start+Duration(horizon_days*86400L);
  if (!tableExists(db,"operationmaterial")) return {};
  InventoryBomModel model;
  {
    DatabaseStatement statement("select name,coalesce(type,'fixed_time'),coalesce(item_id,''),location_id,"
      "coalesce(owner_id,''),coalesce(priority,1),extract(epoch from duration),extract(epoch from duration_per),"
      "sizeminimum,sizemultiple,extract(epoch from effective_start),extract(epoch from effective_end) from operation order by name");
    DatabaseResult rows(db,statement);
    for (int i=0;i<rows.countRows();++i) {
      InventoryBomOperation op;
      op.name=rows.getValueString(i,0);op.type=rows.getValueString(i,1);
      op.output={rows.getValueString(i,2),rows.getValueString(i,3)};op.parent=rows.getValueString(i,4);
      op.priority=rows.getValueInt(i,5);op.duration=value(rows,i,6);op.duration_per=value(rows,i,7);
      op.minimum=value(rows,i,8);op.multiple=value(rows,i,9);
      op.start=dateValue(rows,i,10,Date::infinitePast);op.end=dateValue(rows,i,11,Date::infiniteFuture);
      model.operations.emplace(op.name,op);
    }
  }
  {
    DatabaseStatement statement("select m.operation_id,m.item_id,coalesce(m.location_id,o.location_id),"
      "m.quantity,m.quantity_fixed,coalesce(m.type,'start'),coalesce(m.name,''),coalesce(m.priority,1),"
      "extract(epoch from m.effective_start),extract(epoch from m.effective_end),extract(epoch from m.\"offset\") "
      "from operationmaterial m join operation o on o.name=m.operation_id order by m.operation_id,m.priority,m.id");
    DatabaseResult rows(db,statement);
    for (int i=0;i<rows.countRows();++i) {
      InventoryBomFlow flow;
      flow.point={rows.getValueString(i,1),rows.getValueString(i,2)};
      flow.quantity=value(rows,i,3);flow.fixed=value(rows,i,4);flow.type=rows.getValueString(i,5);
      flow.alternate=rows.getValueString(i,6);flow.priority=rows.getValueInt(i,7);
      flow.start=dateValue(rows,i,8,Date::infinitePast);flow.end=dateValue(rows,i,9,Date::infiniteFuture);
      flow.offset=value(rows,i,10);
      model.operations.at(rows.getValueString(i,0)).flows.push_back(flow);
    }
  }
  if(tableExists(db,"suboperation")) {
    DatabaseStatement statement("select operation_id,suboperation_id,priority,"
      "extract(epoch from effective_start),extract(epoch from effective_end) "
      "from suboperation order by operation_id,priority,id");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      auto child=model.operations.find(rows.getValueString(i,1));
      const auto parent=rows.getValueString(i,0);
      if(child==model.operations.end() || !model.operations.count(parent))
        throw DataException("Missing routing operation in BOM");
      if(!child->second.parent.empty() && child->second.parent!=parent)
        throw DataException("Conflicting routing owners: "+child->first);
      child->second.parent=parent;child->second.priority=rows.getValueInt(i,2);
      child->second.start=dateValue(rows,i,3,Date::infinitePast);
      child->second.end=dateValue(rows,i,4,Date::infiniteFuture);
    }
  }
  for (const auto& entry:model.operations) {
    const auto& op=entry.second;
    if (!op.parent.empty()) {
      auto parent=model.operations.find(op.parent);
      if (parent!=model.operations.end()) parent->second.children.push_back(op.name);
    } else if (!op.output.first.empty() && op.priority>0) model.producers[op.output].push_back(op.name);
    if (op.parent.empty()) for (const auto& flow:op.flows)
      if (flow.quantity>0 && op.priority>0 && std::find(model.producers[flow.point].begin(),model.producers[flow.point].end(),op.name)==model.producers[flow.point].end())
        model.producers[flow.point].push_back(op.name);
  }
  // Only unmanufactured BOM inputs are automatic raw-material candidates.
  // Finished goods and internally manufactured intermediates keep their policy.
  for (const auto& entry:model.operations) if (entry.second.priority>0)
    for (const auto& flow:entry.second.flows)
      if ((flow.quantity<0 || flow.fixed<0) && flow.priority>0 && !model.producers.count(flow.point))
        model.raw_points.insert(flow.point);
  if (model.raw_points.empty()) return {};
  {
    DatabaseStatement statement("select name,coalesce(owner_id,'') from item");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) model.item_parents[rows.getValueString(i,0)]=rows.getValueString(i,1);
  }
  {
    DatabaseStatement statement("select item_id,coalesce(location_id,''),priority,extract(epoch from leadtime),"
      "extract(epoch from effective_start),extract(epoch from effective_end) from itemsupplier where priority>0 order by priority,id");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      InventoryBomRoute route;route.destination={rows.getValueString(i,0),rows.getValueString(i,1)};
      route.priority=rows.getValueInt(i,2);route.leadtime=value(rows,i,3);
      route.start=dateValue(rows,i,4,Date::infinitePast);route.end=dateValue(rows,i,5,Date::infiniteFuture);
      model.purchases.push_back(route);
    }
  }
  {
    DatabaseStatement statement("select item_id,origin_id,coalesce(location_id,''),priority,extract(epoch from leadtime),"
      "extract(epoch from effective_start),extract(epoch from effective_end) from itemdistribution where priority>0 order by priority,id");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      InventoryBomRoute route;route.destination={rows.getValueString(i,0),rows.getValueString(i,2)};
      route.origin=rows.getValueString(i,1);route.priority=rows.getValueInt(i,3);route.leadtime=value(rows,i,4);
      route.start=dateValue(rows,i,5,Date::infinitePast);route.end=dateValue(rows,i,6,Date::infiniteFuture);
      model.transfers.push_back(route);
    }
  }
  std::map<std::string,Production> production;
  {
    DatabaseStatement statement("select reference,operation_id,quantity,extract(epoch from startdate),"
      "extract(epoch from enddate),status from operationplan where type in ('MO','WO') "
      "and status in ('proposed','approved','confirmed') and operation_id is not null "
      "and (enddate>=$1::timestamp or enddate is null) and (startdate<$2::timestamp or startdate is null) order by reference",
      start.toString("%Y-%m-%d %H:%M:%S"),end.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      Production op;op.reference=rows.getValueString(i,0);op.operation=rows.getValueString(i,1);
      op.quantity=value(rows,i,2);validQuantity(op.quantity);
      if(op.quantity<=ROUNDING_ERROR) continue;
      op.start=dateValue(rows,i,3,Date::infinitePast);op.end=dateValue(rows,i,4,Date::infinitePast);
      if (!op.start && !op.end) throw DataException("Production plan has no dates: "+op.reference);
      if (!op.start) op.start=op.end;
      if (!op.end) op.end=op.start;
      op.status=rows.getValueString(i,5);production.emplace(op.reference,op);
    }
  }
  // An explicit demand policy must not reuse proposed MOs from an older policy.
  // Re-project selected orders / net forecasts; firm production stays in the ledger.
  const bool use_plan=!select_demand && (source=="production_plan" || (source=="auto" && !production.empty()));
  if (!select_demand && source=="production_plan" && production.empty())
    throw DataException("No production plan in BOM horizon; generate a supply plan or select forecast_bom");
  InventoryBomSeriesMap planned;
  for(const auto& point:model.raw_points) planned[point];
  std::set<std::string> ledger;
  {
    DatabaseStatement statement("select m.operationplan_id,m.item_id,m.location_id,m.quantity,extract(epoch from m.flowdate) "
      "from operationplanmaterial m join operationplan o on o.reference=m.operationplan_id "
      "where o.type in ('MO','WO') and o.status in ('proposed','approved','confirmed') and m.quantity<0 order by m.id");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      auto found=production.find(rows.getValueString(i,0));
      if(found==production.end() || (!use_plan && found->second.status=="proposed")) continue;
      ledger.insert(found->first);
      InventoryPoint point{rows.getValueString(i,1),rows.getValueString(i,2)};
      if(!model.producers.count(point)) {
        model.raw_points.insert(point);
        add(planned,point,dateValue(rows,i,4,found->second.start),
            -value(rows,i,3),found->second.operation,start,end);
      }
    }
  }
  for(const auto& entry:production) {
    const auto& plan=entry.second;
    if(ledger.count(entry.first) || (!use_plan && plan.status=="proposed")) continue;
    auto op=model.operations.find(plan.operation);
    if(op==model.operations.end()) throw DataException("Missing production operation: "+plan.operation);
    for(auto flow:flowsAt(op->second,plan.start)) {
      if((flow->quantity>=0 && flow->fixed>=0) || !model.raw_points.count(flow->point)) continue;
      if(flow->type=="transfer_batch")
        throw DataException("Production transfer-batch consumption requires material flow dates: "+plan.reference);
      Date when=(flow->type=="end" ? plan.end : plan.start)+Duration(flow->offset);
      add(planned,flow->point,when,-flow->quantity*plan.quantity-flow->fixed,plan.operation,start,end);
      planned[flow->point].warnings.push_back("生产单缺少领料流水，按该工序BOM和生产单日期计算");
    }
  }
  if(use_plan) { finish(planned,start,end,"production_plan");return planned; }
  {
    DatabaseStatement statement("select item_id,location_id,coalesce(onhand,0) from buffer "
      "where coalesce(batch,'')='' and coalesce(type,'default')<>'infinite'");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) model.stock[{rows.getValueString(i,0),rows.getValueString(i,1)}][start]+=value(rows,i,2);
  }
  {
    DatabaseStatement statement("select m.item_id,m.location_id,m.quantity,extract(epoch from m.flowdate) "
      "from operationplanmaterial m join operationplan o on o.reference=m.operationplan_id "
      "where o.status in ('approved','confirmed') order by m.id");
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) model.stock[{rows.getValueString(i,0),rows.getValueString(i,1)}]
      [max(start,dateValue(rows,i,3,start))]+=value(rows,i,2);
  }
  std::vector<InventoryBomRequest> requests;
  {
    DatabaseStatement statement("select d.item_id,d.location_id,greatest(0,d.quantity-coalesce(p.quantity,0)),extract(epoch from d.due) "
      "from demand d left join (select demand_id,sum(quantity) quantity from operationplan where type='DLVR' "
      "and status in ('approved','confirmed','completed') group by demand_id) p on p.demand_id=d.name "
      "where d.status='open' and d.due<$1::timestamp order by d.due,d.name",end.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) requests.push_back({{rows.getValueString(i,0),rows.getValueString(i,1)},dateValue(rows,i,3,start),value(rows,i,2)});
  }
  if(tableExists(db,"forecastplan") && tableExists(db,"forecast")) {
    std::string forecast_query="select p.item_id,p.location_id,extract(epoch from p.startdate),extract(epoch from p.enddate),"
      "greatest(0,coalesce(p.forecastnet,coalesce(p.forecasttotal,p.forecastbaseline,0)-coalesce(p.ordersopen,0))) "
      "from forecastplan p join forecast f on f.item_id=p.item_id and f.location_id=p.location_id and f.customer_id=p.customer_id "
      "where f.planned and coalesce(f.method,'automatic')<>'aggregate' and p.enddate>$1::timestamp and p.startdate<$2::timestamp ";
    if(select_demand) forecast_query+=
      "and not exists (select 1 from forecast parent join customer pc on pc.name=parent.customer_id "
      "join customer child on child.name=f.customer_id where parent.planned "
      "and coalesce(parent.method,'automatic')<>'aggregate' and parent.item_id=f.item_id "
      "and parent.location_id=f.location_id and pc.lft<child.lft and pc.rght>child.rght) ";
    forecast_query+="order by p.startdate,p.item_id,p.location_id,p.customer_id";
    DatabaseStatement statement(forecast_query,
      start.toString("%Y-%m-%d %H:%M:%S"),end.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult rows(db,statement);
    for(int i=0;i<rows.countRows();++i) {
      InventoryPoint point{rows.getValueString(i,0),rows.getValueString(i,1)};
      auto choice=demand_selection.find(point);
      if(select_demand && (choice==demand_selection.end() || !choice->second.use_forecast)) continue;
      Date from=max(start,dayOf(dateValue(rows,i,2,start))),until=dayOf(dateValue(rows,i,3,end));
      const long days=(until-from).getSeconds()/86400;
      if(days<=0) continue;
      const double daily=value(rows,i,4)/days;
      for(Date day=from;day<min(end,until);day+=Duration(86400L))
        requests.push_back({point,day,daily});
    }
  }
  auto result=projectInventoryBom(std::move(model),std::move(requests),start,end);
  for(const auto& entry:planned) {
    auto& target=result[entry.first];
    for(const auto& quantity:entry.second.quantities) target.quantities[quantity.first]+=quantity.second;
    target.operations.insert(entry.second.operations.begin(),entry.second.operations.end());
    target.warnings.insert(target.warnings.end(),entry.second.warnings.begin(),entry.second.warnings.end());
  }
  bool any_forecast=false;
  for(const auto& choice:demand_selection) any_forecast=any_forecast || choice.second.use_forecast;
  finish(result,start,end,select_demand && !any_forecast ? "orders_bom" : "forecast_bom");
  for(auto& entry:result) {
    entry.second.demand_selection=demand_selection;
    for(const auto& choice:demand_selection)
      if(choice.second.use_forecast && !choice.second.forecast_available)
        entry.second.warnings.push_back(choice.first.first+" @ "+choice.first.second+"："+choice.second.reason);
  }
  return result;
}

namespace {
PyObject* selectionPython(const InventoryDemandChoices& choices) {
  PyObject* result=PyList_New(0);
  for(const auto& entry:choices) {
    const auto& c=entry.second;
    PyObject* row=Py_BuildValue("{s:s,s:s,s:O,s:O,s:d,s:d,s:d,s:i,s:i,s:i,s:s}",
      "item",c.point.first.c_str(),"location",c.point.second.c_str(),
      "use_forecast",c.use_forecast ? Py_True : Py_False,
      "forecast_available",c.forecast_available ? Py_True : Py_False,
      "historical_quantity",c.historical_quantity,"future_quantity",c.future_quantity,
      "minimum_ratio",c.minimum_ratio,"history_days",c.history_days,
      "coverage_days",c.coverage_days,"required_days",c.required_days,"reason",c.reason.c_str());
    PyList_Append(result,row);Py_DECREF(row);
  }
  return result;
}
PyObject* python_inventory_demand_selection(PyObject*,PyObject* args) {
  try {
    const char *connection=nullptr,*when=nullptr;
    if(!PyArg_ParseTuple(args,"ss:inventory_demand_selection",&connection,&when)) return nullptr;
    return selectionPython(loadInventoryDemandSelection(connection,Date(when)));
  } catch(...) {PythonType::evalException();return nullptr;}
}
PyObject* python_inventory_bom_demand(PyObject*,PyObject* args) {
  try {
    const char* connection=nullptr;const char* when=nullptr;const char* source="";int horizon=0;
    if(!PyArg_ParseTuple(args,"ss|is:inventory_bom_demand",&connection,&when,&horizon,&source)) return nullptr;
    auto series=loadInventoryBomDemand(connection,Date(when),horizon,source);
    PyObject* result=PyDict_New();
    for(const auto& entry:series) {
      const auto& row=entry.second;
      PyObject* key=Py_BuildValue("(ss)",entry.first.first.c_str(),entry.first.second.c_str());
      PyObject* record=Py_BuildValue("{s:d,s:d,s:i,s:d,s:s,s:s,s:s}","mean",row.stats.mean,
        "deviation",row.stats.deviation,"days",row.stats.days,"gross_quantity",row.total,
        "source",row.source.c_str(),"start",row.start.toString("%Y-%m-%d").c_str(),"end",row.end.toString("%Y-%m-%d").c_str());
      PyObject* daily=PyList_New(0);PyObject* operations=PyList_New(0);PyObject* warnings=PyList_New(0);
      for(const auto& quantity:row.quantities) {
        PyObject* value=Py_BuildValue("{s:s,s:d}","date",quantity.first.toString("%Y-%m-%d").c_str(),"quantity",quantity.second);
        PyList_Append(daily,value);Py_DECREF(value);
      }
      for(const auto& operation:row.operations) {PyObject* value=PyUnicode_FromString(operation.c_str());PyList_Append(operations,value);Py_DECREF(value);}
      std::set<std::string> unique(row.warnings.begin(),row.warnings.end());
      for(const auto& warning:unique) {PyObject* value=PyUnicode_FromString(warning.c_str());PyList_Append(warnings,value);Py_DECREF(value);}
      PyDict_SetItemString(record,"daily",daily);PyDict_SetItemString(record,"operations",operations);PyDict_SetItemString(record,"warnings",warnings);
      PyObject* selection=selectionPython(row.demand_selection);
      PyDict_SetItemString(record,"demand_selection",selection);Py_DECREF(selection);
      Py_DECREF(daily);Py_DECREF(operations);Py_DECREF(warnings);PyDict_SetItem(result,key,record);Py_DECREF(record);Py_DECREF(key);
    }
    return result;
  } catch(...) {PythonType::evalException();return nullptr;}
}
}
void registerInventoryBomPython() {
  PythonInterpreter::registerGlobalMethod("inventory_demand_selection",python_inventory_demand_selection,METH_VARARGS,
    "Select order-only or order plus net-forecast demand per item/location using native coverage checks.");
  PythonInterpreter::registerGlobalMethod("inventory_bom_demand",python_inventory_bom_demand,METH_VARARGS,
    "Read native BOM raw-material gross demand series and statistics for inventory policies.");
}
}  // namespace ccAPPS
