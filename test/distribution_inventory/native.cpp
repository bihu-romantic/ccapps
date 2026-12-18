#include "ccAPPSinterface.h"
#include "ccAPPS/model.h"
#include "ccAPPS/solverdistribution.h"
#include "ccAPPS/database.h"

#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <unistd.h>

using namespace ccAPPS;
using namespace ccAPPS::utils;

namespace {
void check(bool condition, const std::string& message) {
  if (!condition) throw std::runtime_error(message);
}
void close(double actual, double expected, const std::string& message) {
  check(std::abs(actual - expected) < 1e-5,
        message + ": " + std::to_string(actual) + " != " + std::to_string(expected));
}
InventoryReplenishmentPolicy policy(double s = 100, double S = 180) {
  InventoryReplenishmentPolicy result;
  result.little_s = s;
  result.big_s = S;
  result.safety_stock = 20;
  result.leadtime_days = 2;
  return result;
}
void model(double onhand, bool shop = false, const std::string& extra = "",
           double maximum_lot = 1e9) {
  std::string xml = R"(<plan xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <current>2026-11-12T00:00:00</current>
    <locations><location name="DC"/><location name="SHOP"/></locations>
    <suppliers><supplier name="SUP"/></suppliers>
    <items><item name="I" cost="10"><itemsuppliers><itemsupplier>
    <supplier name="SUP"/><location name="DC"/><leadtime>P2D</leadtime>
    <size_maximum>)" + std::to_string(maximum_lot) + R"(</size_maximum>
    </itemsupplier></itemsuppliers><itemdistributions><itemdistribution>
    <origin name="DC"/><destination name="SHOP"/><leadtime>P1D</leadtime>
    </itemdistribution></itemdistributions></item></items><buffers>
    <buffer name="I @ DC"><item name="I"/><location name="DC"/><onhand>)" +
    std::to_string(shop ? 1000.0 : onhand) + R"(</onhand></buffer>
    <buffer name="I @ SHOP"><item name="I"/><location name="SHOP"/><onhand>)" +
    std::to_string(shop ? onhand : 0.0) + "</onhand></buffer></buffers>" + extra + "</plan>";
  ccAPPSReadXMLData(xml.c_str(), false, false);
}
double planned(const std::string& kind, Date* earliest = nullptr) {
  double total = 0;
  for (auto& operation : Operation::all()) {
    bool matches = kind == "PO" ? operation.hasType<OperationItemSupplier>()
                                : operation.hasType<OperationItemDistribution>();
    if (!matches) continue;
    for (auto plan = operation.getOperationPlans(); plan != OperationPlan::end(); ++plan) {
      if (!plan->getProposed()) continue;
      total += plan->getQuantity();
      if (earliest && plan->getStart() < *earliest) *earliest = plan->getStart();
    }
  }
  return total;
}
void solve(SolverDistribution& solver) {
  solver.setLogLevel(0);
  solver.setRebalance(false);
  solver.setPushExcess(false);
  solver.solve();
}
std::string confirmed(double quantity) {
  return "<operationplans><operationplan ordertype='PO' status='confirmed' quantity='" +
    std::to_string(quantity) + "' end='2026-11-14T00:00:00'><item name='I'/>"
    "<location name='DC'/><supplier name='SUP'/></operationplan></operationplans>";
}
std::string demand(double quantity, const std::string& day) {
  return "<demands><demand name='D' quantity='" + std::to_string(quantity) +
    "' due='" + day + "T00:00:00'><item name='I'/><location name='DC'/></demand></demands>";
}
void databaseTest(const std::string& connection) {
  DatabaseReader db(connection);
  std::string schema = "inventory_native_test_" + std::to_string(getpid());
  auto execute = [&](const std::string& sql) { DatabaseStatement statement(sql); db.executeSQL(statement); };
  execute("create schema " + schema);
  try {
    execute("set search_path=" + schema);
    execute("create table item(name text primary key,cost numeric);"
      "create table buffer(id integer primary key,item_id text,location_id text,type text,batch text,minimum_calendar_id text,maximum_calendar_id text);"
      "create table safetystock_inventoryresult(buffer_id integer,ss double precision,leadtime_days double precision,mean double precision,deviation double precision,asof timestamp,details jsonb);"
      "create table safetystock_replenishmentcalendar(name text,weekdays jsonb);"
      "create table safetystock_replenishmentassignment(buffer_id integer,calendar_id text)");
    execute("insert into item values('I',10);insert into buffer values(1,'I','DC','default','',null,null);"
      "insert into safetystock_inventoryresult values(1,20,2,0,0,'2026-11-12',"
      "'{\"little_s\":100,\"big_s\":180,\"review_days\":7}');"
      "insert into safetystock_replenishmentcalendar values('weekly','[\"monday\"]');"
      "insert into safetystock_replenishmentassignment values(1,'weekly')");
    const std::string scoped = connection + " options='-c search_path=" + schema + "'";
    const Date current("2026-11-12T00:00:00");
    auto policies = loadInventoryReplenishmentPolicies(scoped, current);
    check(policies.size() == 1, "native database mapping");
    close(policies.at({"I","DC"}).little_s, 100, "native little s");
    check(policies.at({"I","DC"}).weekdays == 2, "native calendar loading");
    model(10);
    Plan::instance().setDBconnection(scoped);
    SolverDistribution solver;
    solve(solver);
    Date first = Date::infiniteFuture;
    close(planned("PO", &first), 90, "database-to-solver without a Python bridge");
    check(first >= Date("2026-11-16T00:00:00"), "native calendar controls release");
    bool rejected = false;
    try { loadInventoryReplenishmentPolicies(scoped, Date("2026-11-13T00:00:00")); }
    catch (const DataException&) { rejected = true; }
    check(rejected, "stale policy rejected");
    execute("update safetystock_inventoryresult set details=jsonb_set(details,'{big_s}','50')");
    rejected = false;
    try { loadInventoryReplenishmentPolicies(scoped, current); }
    catch (const DataException&) { rejected = true; }
    check(rejected, "invalid database policy rejected");
    execute("update safetystock_inventoryresult set details=jsonb_set(details,'{big_s}','180');"
      "alter table buffer add column onhand numeric default 60;"
      "create table operationplan(reference text primary key,type text,status text,item_id text,"
      "location_id text,destination_id text,origin_id text,quantity numeric,demand_id text);"
      "create table operationplanmaterial(operationplan_id text,item_id text,location_id text,quantity numeric);"
      "create table demand(name text,item_id text,location_id text,quantity numeric,due timestamp,status text);"
      "insert into operationplan(reference,type,status,item_id,location_id,destination_id,origin_id,quantity,demand_id) values('P','PO','confirmed','I','DC',null,null,50,null),"
      "('T','DO','approved','I',null,'SHOP','DC',20,null),"
      "('suggested','PO','proposed','I','DC',null,null,999,null),"
      "('closed','PO','closed','I','DC',null,null,999,null);"
      "insert into demand values('D','I','DC',10,'2026-11-11','open')");
    execute("alter table operationplan add column startdate timestamp default '2026-11-14';"
            "alter table operationplan add column enddate timestamp default '2026-11-14';"
            "alter table operationplanmaterial add column flowdate timestamp default '2026-11-14'");
    auto states = loadInventoryPositions(scoped,current);
    auto state = states.at({"I","DC"});
    close(state.position,80,"position includes firm inbound, outbound and backlog");
    close(state.replenishment,0,"stock above safety does not order from inventory position");
    check(state.risk=="healthy","UI status uses dated projected stock");
    execute("insert into operationplan(reference,type,status,item_id,location_id,destination_id,origin_id,quantity,demand_id) values('M','MO','confirmed','I','DC',null,null,5,null),"
      "('L','DLVR','confirmed','I','DC',null,null,10,'D');"
      "insert into operationplanmaterial values('M','I','DC',5,default),('L','I','DC',-10,default),('P','I','DC',50,default)");
    state = loadInventoryPositions(scoped,current).at({"I","DC"});
    close(state.position,85,"receipts and allocated sales are counted once");
    execute("delete from operationplanmaterial;delete from operationplan where reference<>'P';"
            "update operationplan set quantity=200,enddate='2026-11-22' where reference='P';"
            "update buffer set onhand=100;"
            "update demand set quantity=150,due='2026-11-15';");
    state = loadInventoryPositions(scoped,current).at({"I","DC"});
    check(state.position>=100,"all-dates inventory position is sufficient");
    close(state.timing_shortage,70,"UI detects a dated shortage behind late supply");
    check(state.risk=="critical","late supply cannot paint the buffer healthy");
    execute("update safetystock_inventoryresult set details=details || "
            "'{\"replenishment_strategy\":\"mrp\",\"little_s\":20,\"big_s\":100}'::jsonb");
    state = loadInventoryPositions(scoped,current).at({"I","DC"});
    close(state.assessed_inventory,state.position,"MRP assessed inventory stays at currentdate");
    check(state.risk=="critical","MRP projected shortage remains visible");
    check(state.timing_shortage>0,"MRP timing shortage still tracks the plan minimum");
    execute("update safetystock_inventoryresult set details=details || "
            "'{\"replenishment_strategy\":\"distribution\"}'::jsonb;"
            "create table forecast(name text,item_id text,location_id text,customer_id text,planned boolean,method text);"
            "create table forecastplan(item_id text,location_id text,customer_id text,startdate timestamp,enddate timestamp,forecastnet numeric);"
            "insert into forecast values('F','I','DC','C',true,'automatic');"
            "insert into forecastplan values('I','DC','C','2026-11-14','2026-11-16',25)");
    state = loadInventoryPositions(scoped,current).at({"I","DC"});
    close(state.assessed_inventory,-75,"net forecast remains separate dated demand");
    close(state.replenishment,175,"net forecast and orders do not enter the stock target");
    execute("alter table operationplan add column forecast text;alter table operationplan add column due timestamp;"
            "insert into operationplan(reference,type,status,item_id,location_id,quantity,forecast,due,enddate) "
            "values('FD','DLVR','confirmed','I','DC',10,'F','2026-11-15','2026-11-15');"
            "insert into operationplanmaterial values('FD','I','DC',-10,'2026-11-15')");
    close(loadInventoryPositions(scoped,current).at({"I","DC"}).assessed_inventory,-75,
          "firm forecast delivery and remaining forecast counted once");
    execute("delete from operationplanmaterial;delete from operationplan where reference='FD';update forecast set planned=false");
    close(loadInventoryPositions(scoped,current).at({"I","DC"}).assessed_inventory,-50,
          "unplanned forecast does not pull stock");
    execute("create table common_parameter(name text,value text);"
            "insert into common_parameter values('distribution.rebalancing_part_cost_threshold','-1')");
    const double previous_supply=planned("PO");
    bool invalid_threshold=false;
    try { solver.solve(); } catch (const DataException&) { invalid_threshold=true; }
    check(invalid_threshold,"invalid monetary threshold rejected before changing plans");
    close(planned("PO"),previous_supply,"existing plans survive invalid monetary configuration");
    Plan::instance().setDBconnection("");
    execute("drop schema " + schema + " cascade");
  } catch (...) {
    execute("drop schema " + schema + " cascade");
    throw;
  }
}
}  // namespace

int main(int argc, char** argv) {
  try {
    Py_Initialize();
    ccAPPSInitialize(false);
    const std::string name = argc > 1 ? argv[1] : "math";
    if (name == "math") {
      close(inventoryReplenishmentQuantity(100,180,90),90,"below s replenishes to S");
      close(inventoryReplenishmentQuantity(100,180,100),0,"equal s does not replenish");
      close(inventoryReplenishmentQuantity(100,180,120),0,"above s does not replenish");
      close(inventoryReplenishmentQuantity(100,180,-10),190,"backlog counted once");
      close(inventoryPositionQuantity(60,{50,-20},10),80,"shared inventory position arithmetic");
      check(inventoryPositionState(110,100,180).risk=="healthy","inbound can cover low physical stock");
      check(inventoryPositionState(100,100,180).risk=="healthy","equal s does not warn");
      check(inventoryPositionState(190,100,180).risk=="excess","excess follows position rather than physical stock");
      check(inventoryPositionState(-1,0,0).risk=="critical","negative position with zero s is a shortage");
      bool rejected = false;
      try { inventoryReplenishmentQuantity(100,90,80); } catch (const DataException&) { rejected = true; }
      check(rejected,"invalid S rejected");
      auto p = policy();p.weekdays = (1u<<1)|(1u<<4);
      close(p.reviewInterval(Date("2026-11-16T00:00:00")),3,"Monday to Thursday");
      close(p.reviewInterval(Date("2026-11-19T00:00:00")),4,"Thursday to Monday");
      close(p.reviewInterval(Date("2026-11-17T00:00:00")),3,"Tuesday inherits Monday review interval");
      close(p.reviewInterval(Date("2026-11-20T00:00:00")),4,"Friday inherits Thursday review interval");
      check(!p.isReviewDay(Date("2026-11-17T00:00:00")),"closed review day");
      p.recalculate = true;p.mean = 10;p.deviation = 2;p.cost = 10;
      check(p.levelsAt(Date("2026-11-19T00:00:00")).little_s >
            p.levelsAt(Date("2026-11-16T00:00:00")).little_s,
            "native targets follow unequal review intervals");
      auto phased = policy();
      phased.recalculate = true;phased.mean = 10;phased.deviation = 2;phased.cost = 10;
      phased.profile[Date("2026-12-01T00:00:00")] = {20, 4};
      phased.profile[Date("2027-01-01T00:00:00")] = {5, 1};
      const auto base = phased.levelsAt(Date("2026-11-20T00:00:00"));
      const auto peak = phased.levelsAt(Date("2026-12-15T00:00:00"));
      const auto low = phased.levelsAt(Date("2027-03-01T00:00:00"));
      close(base.ss, inventoryPolicyCalculate(10,2,phased.leadtime_days,10,phased.params,1).ss,
            "before the profile the historical rate applies");
      check(peak.ss > base.ss && low.ss < base.ss,"targets follow the forecast profile");
      close(low.ss, inventoryPolicyCalculate(5,1,phased.leadtime_days,10,phased.params,1).ss,
            "the last profile rate persists");
    } else if (name == "database_read") {
      const char* connection = std::getenv("CCAPPS_TEST_DB_CONNECTION");
      check(connection && *connection,"CCAPPS_TEST_DB_CONNECTION is required");
      DatabaseReader db(connection);
      DatabaseStatement statement("select value from common_parameter where name='currentdate'");
      DatabaseResult row(db,statement);
      check(row.countRows()==1,"scenario business date exists");
      const auto day=row.getValueString(0,0).substr(0,10);
      auto policies=loadInventoryReplenishmentPolicies(connection,Date(day.c_str(),"%Y-%m-%d"));
      check(!policies.empty(),"real scenario inventory policies loaded");
      std::cout << "Loaded " << policies.size() << " native inventory policies for business date " << day << '\n';
    } else if (name == "database") {
      const char* connection = std::getenv("CCAPPS_TEST_DB_CONNECTION");
      check(connection && *connection,"CCAPPS_TEST_DB_CONNECTION is required");
      databaseTest(connection);
    } else if (name == "strategy_math") {
      InventoryPolicyParams p;
      p.roq_min_qty=20; p.roq_max_qty=20;
      auto dist=inventoryPolicyCalculate(10,2,5,10,p,3);
      close(dist.little_s,dist.ss,"expected demand is separate from distribution stock bounds");
      p.mrp=true;
      auto mrp=inventoryPolicyCalculate(10,2,5,10,p,3);
      close(mrp.little_s,mrp.ss,"MRP lower bound contains no duplicated demand");
      close(mrp.big_s,mrp.ss+20,"MRP upper bound");
      close(dist.ss,mrp.ss,"MRP and distribution protect the same review interval");
      auto continuous=inventoryPolicyCalculate(10,2,5,10,p,0);
      check(mrp.ss>continuous.ss,"MRP includes demand uncertainty during the review interval");
      close(mrp.roq,continuous.roq,"review risk does not increase the order lot");
      p.mrp=false;p.roq_max_qty=-1;p.order_multiple=12;p.storage_capacity=130;
      auto constrained=inventoryPolicyCalculate(10,0,5,10,p,3);
      close(constrained.roq,120,"capacity clips economic lot to whole cases");
      close(constrained.big_s,120,"capacity target");
      p.storage_capacity=10;
      bool rejected=false;
      try { inventoryPolicyCalculate(10,0,5,10,p,3); } catch(const DataException&) { rejected=true; }
      check(rejected,"infeasible capacity is rejected");
    } else {
      SolverDistribution solver;
      auto p = policy();
      if (name == "push_consumed_capacity") {
        auto xml=demand(20,"2026-11-15");
        xml.replace(xml.find("<location name='DC'/>") ,std::string("<location name='DC'/>").size(),"<location name='SHOP'/>");
        model(50,true,xml);
        p.safety_stock=0;p.little_s=0;p.big_s=0;p.params.storage_capacity=50;
        Buffer::find("I @ DC")->setMaximum(910);
        Buffer::find("I @ DC")->setBoolProperty("push_mode",true);
        auto routes=Item::find("I")->getDistributionIterator();
        routes.next()->setLeadTime(Duration(5L*86400));
      }
      else if (name == "rebalance_calendar") {
        model(100,true);
        Plan::instance().setCurrent(Date("2026-11-16T00:00:00"));
        p.weekdays=(1u<<1)|(1u<<4);p.recalculate=true;p.mean=0;p.deviation=10;p.cost=10;
        p.params.roq_min_qty=0;p.params.roq_max_qty=0;
      }
      else if (name == "forecast_bucket" || name == "forecast_with_order") {
        model(90,false,R"(<customers><customer name="C"/></customers><calendars><calendar name="FC">
          <buckets><bucket start="2026-11-19T00:00:00" end="2026-11-21T00:00:00" value="1"/></buckets>
          </calendar></calendars><demands><demand name="F" xsi:type="demand_forecast">
          <item name="I"/><location name="DC"/><customer name="C"/><calendar name="FC"/>
          <planned>true</planned></demand></demands>)");
        check(PyRun_SimpleString("import ccAPPS as c\nfrom datetime import datetime\n"
          "ctor=getattr(c,'demand_forecast',None) or c.emand_forecast\nf=ctor(name='F')\nf.set(datetime(2026,11,19),datetime(2026,11,21),forecastnet=100)\n") == 0,
          "native forecast fixture setup");
        if (name == "forecast_with_order") {
          auto xml=std::string("<plan>")+demand(100,"2026-11-20")+"</plan>";
          ccAPPSReadXMLData(xml.c_str(),false,false);
          check(PyRun_SimpleString("f.set(datetime(2026,11,19),datetime(2026,11,21),forecastnet=50)\n")==0,
                "remaining forecast is net of customer orders");
        }
      }
      else if (name == "dated_demand") { model(90,false,demand(100,"2026-11-20")); }
      else if (name == "two_demands") {
        auto first=demand(100,"2026-11-20");
        auto second=demand(100,"2026-11-25");
        second.replace(second.find("name='D'"),8,"name='D2'");
        first.replace(first.find("</demands>"),10,second.substr(9));
        model(90,false,first);
      }
      else if (name == "late_onorder") {
        model(100,false,confirmed(200).replace(confirmed(200).find("2026-11-14"),10,"2026-11-22") + demand(150,"2026-11-15"));
      }
      else if (name == "case_capacity") {
        model(0); p.params.order_multiple=12; p.params.storage_capacity=150;
      }
      else if (name == "capacity_onorder") {
        model(0,false,confirmed(50));p.params.order_multiple=12;p.params.storage_capacity=100;
      }
      else if (name == "mrp_policy") { model(120); p.params.mrp=true; }
      else if (name == "alert_minimum" || name == "alert_calendar") {
        model(90, false, demand(10, "2026-11-25"));
        Buffer::find("I @ DC")->setMinimum(150);
        if (name == "alert_calendar") {
          p.weekdays = (1u << 1) | (1u << 4);
          p.recalculate = true;
          p.mean = 0;
          p.deviation = 2;
          p.cost = 10;
        }
      }
      else if (name == "below") { model(90); }
      else if (name == "above") { model(120); }
      else if (name == "onorder") { model(60,false,confirmed(50)); }
      else if (name == "forecast_once") { model(90,false,demand(20,"2026-11-13")); }
      else if (name == "repeat_reviews") { model(120,false,demand(50,"2026-11-13")); }
      else if (name == "calendar") { model(10);p.weekdays=2; }
      else if (name == "calendar_future") { model(90,false,demand(100,"2026-11-20"));p.weekdays=2; }
      else if (name == "distribution") { model(10,true);p.leadtime_days=1; }
      else if (name == "batches") { model(10,false,"",50); }
      else if (name == "repeat_solve") { model(10); }
      else if (name == "network_policies") { model(10,true);p.leadtime_days=1;solver.setInventoryPolicy("I","DC",policy()); }
      else if (name == "network_policy_purchase") {
        model(10,true);p.leadtime_days=1;
        Buffer::find("I @ DC")->setOnHand(90);
        solver.setInventoryPolicy("I","DC",policy());
      }
      else if (name == "distribution_batches") {
        model(10,true);p.leadtime_days=1;
        auto routes = Item::find("I")->getDistributionIterator();
        routes.next()->setSizeMaximum(50);
      }
      else throw std::runtime_error("Unknown test " + name);
      solver.setInventoryPolicy("I",(name == "push_consumed_capacity" || name == "rebalance_calendar" || name == "distribution" || name == "network_policies" || name == "network_policy_purchase" || name == "distribution_batches") ? "SHOP" : "DC",p);
      if (name=="push_consumed_capacity") {
        solver.setLogLevel(0);solver.setRebalance(false);solver.setPushExcess(true);solver.solve();
      }
      else if (name=="rebalance_calendar") {
        solver.setLogLevel(0);solver.setRebalance(true);solver.setPushExcess(false);solver.solve();
      } else solve(solver);
      if (name == "alert_minimum" || name == "alert_calendar") {
        auto* buffer = Buffer::find("I @ DC");
        solve(solver);
        for (int i = 0; i < 14; ++i) {
          Date day = Plan::instance().getCurrent() + Duration(i * 86400L);
          close(buffer->getFlowPlans().getMin(day), p.levelsAt(day).ss,
                "shortage threshold follows the dated distribution safety stock");
        }
        close(planned("PO"), 0, "obsolete minimum must not generate replenishment");
      }
      else if (name=="push_consumed_capacity") {
        close(planned("DO"),20,"fulfilled demand must not create phantom storage headroom");
        check(Buffer::find("I @ SHOP")->getOnHand(Date("2026-11-17T00:00:00"))<=50+1e-5,"actual stock cannot exceed capacity after push");
        for (auto& operation:Operation::all()) if (operation.hasType<OperationItemDistribution>())
          for (auto plan=operation.getOperationPlans();plan!=OperationPlan::end();++plan)
            if (plan->getProposed()) check(plan->getRemark()==PooledString("推送"),"push transfer has an audit marker");
      }
      else if (name=="rebalance_calendar") {
        double safety=0;
        for(int offset=0;offset<7;++offset) safety=std::max(safety,p.levelsAt(Plan::instance().getCurrent()+Duration(offset*86400L)).ss);
        close(planned("DO"),std::floor(100-safety+1e-9),"future weekly safety stock and route multiple are protected without a demand event");
      }
      else if (name == "dated_demand" || name == "forecast_bucket") {
        Date first=Date::infiniteFuture;
        close(planned("PO",&first),110,"dated demand plus safety and batch");
        check(first>=Date("2026-11-18T00:00:00"),"forecast demand is not bought at today's review");
      } else if (name == "forecast_with_order") {
        close(planned("PO"),160,"100 orders plus 50 net forecast enter dated demand once");
        solve(solver);
        close(planned("PO"),160,"replanning does not duplicate forecast supply");
      } else if (name == "two_demands") {
        close(planned("PO"),210,"two dated deficits and generated receipts are counted once");
      } else if (name == "late_onorder") {
        close(planned("PO"),150,"dated deficit replenishes to safety plus batch despite late firm supply");
      } else if (name == "case_capacity") {
        close(planned("PO"),96,"case multiple stays within S and capacity, still restoring s");
      } else if (name == "capacity_onorder") {
        close(planned("PO"),48,"capacity includes existing inbound stock and case rounding");
      } else if (name == "mrp_policy") close(planned("PO"),0,"MRP target must not trigger distribution s/S");
      else if (name == "above" || name == "below" || name == "onorder") close(planned("PO"),0,name);
      else if (name == "forecast_once") close(planned("PO"),0,"covered dated demand does not trigger statistical s/S");
      else if (name == "repeat_reviews") close(planned("PO"),0,"no artificial review replenishment");
      else if (name == "distribution") close(planned("DO"),90,"projected safety deficit becomes a DO");
      else if (name == "network_policies") { close(planned("DO"),90,"child policy replenishment");close(planned("PO"),0,"upstream excess avoids purchase"); }
      else if (name == "network_policy_purchase") { close(planned("DO"),90,"child net policy request");close(planned("PO"),100,"upstream safety and child request counted once"); }
      else if (name == "distribution_batches") close(planned("DO"),90,"multiple DO batches reach inventory target");
      else if (name == "calendar_future") {
        Date first=Date::infiniteFuture;close(planned("PO",&first),110,"future demand with an open release date");
        check(first==Date("2026-11-16T00:00:00"),"future demand releases on Monday rather than closed Wednesday");
      }
      else if (name == "calendar") {
        Date first=Date::infiniteFuture;close(planned("PO",&first),90,"calendar order");
        check(first>=Date("2026-11-16T00:00:00"),"no release before Monday");
      } else close(planned("PO"),90,name);
      if (name == "repeat_solve") { solve(solver);close(planned("PO"),90,"no duplicate on replanning"); }
    }
    std::cout << "PASS " << name << '\n';
    return 0;
  } catch (const std::exception& error) {
    std::cerr << "FAIL " << error.what() << '\n';
    return 1;
  }
}
