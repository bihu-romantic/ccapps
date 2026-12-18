#include "ccAPPSinterface.h"
#include "ccAPPS/inventorybom.h"
#include "ccAPPS/database.h"
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <unistd.h>

using namespace ccAPPS;
using namespace ccAPPS::utils;
namespace {
void check(bool condition,const std::string& message) {if(!condition)throw std::runtime_error(message);}
void close(double actual,double expected,const std::string& message) {
  check(std::abs(actual-expected)<1e-6,message+": "+std::to_string(actual)+" != "+std::to_string(expected));
}
InventoryBomFlow flow(std::string item,double quantity) {
  InventoryBomFlow result;result.point={item,"factory"};result.quantity=quantity;return result;
}
InventoryBomModel model() {
  InventoryBomModel m;
  InventoryBomOperation chair;chair.name="assemble";chair.type="fixed_time";
  chair.output={"chair","factory"};chair.duration=86400;
  chair.flows={flow("chair",1),flow("leg",-4),flow("cushion",-1),flow("screws",-4)};
  InventoryBomOperation legs;legs.name="saw";legs.type="fixed_time";
  legs.output={"leg","factory"};legs.duration=86400;
  legs.flows={flow("leg",1),flow("beam",-1)};
  m.operations[chair.name]=chair;m.operations[legs.name]=legs;
  m.producers[chair.output]={chair.name};m.producers[legs.output]={legs.name};
  m.raw_points={{"beam","factory"},{"cushion","factory"},{"screws","factory"}};
  return m;
}
void units() {
  Date start("2026-11-13T00:00:00"),due("2026-11-20T00:00:00"),end=start+Duration(30L*86400);
  auto m=model();m.stock[{"leg","factory"}][start]=30;m.stock[{"beam","factory"}][start]=999;
  auto result=projectInventoryBom(m,{{{"chair","factory"},due,100}},start,end);
  close(result.at({"beam","factory"}).total,370,"net intermediate stock before deeper BOM");
  close(result.at({"cushion","factory"}).total,100,"raw consumption stays gross");
  close(result.at({"screws","factory"}).total,400,"BOM coefficients");
  close(result.at({"beam","factory"}).stats.mean,370.0/30,"zeros included over configured horizon");
  check(result.at({"beam","factory"}).quantities.begin()->first==due-Duration(2L*86400),"dates shifted to consuming operation start");
  InventoryPolicyParams params;
  auto levels=inventoryPolicyCalculate(result.at({"beam","factory"}).stats.mean,
      result.at({"beam","factory"}).stats.deviation,7,10,params,1);
  check(levels.big_s>levels.little_s && levels.little_s>0,"BOM series produces native s/S");
  std::cout<<"PASS multilevel, intermediate netting, raw gross, dates, statistics, s/S\n";
  auto table=m.operations.at("assemble");table.name="assemble table";table.output={"table","factory"};
  table.flows={flow("table",1),flow("leg",-4),flow("screws",-10)};
  m.operations[table.name]=table;m.producers[table.output]={table.name};
  result=projectInventoryBom(m,{{{"chair","factory"},due,100},{{"table","factory"},due,10}},start,end);
  close(result.at({"beam","factory"}).total,410,"shared intermediate stock is consumed once");
  close(result.at({"screws","factory"}).total,500,"shared raw consumption aggregates products");
  std::cout<<"PASS shared materials and one-time stock allocation\n";
  m=model();m.stock[{"chair","factory"}][start]=100;
  result=projectInventoryBom(m,{{{"chair","factory"},due,100}},start,end);
  close(result.at({"beam","factory"}).total,0,"finished stock prevents unnecessary production");
  std::cout<<"PASS finished stock coverage\n";
  m=model();InventoryBomRoute purchase;purchase.destination={"chair","factory"};purchase.priority=1;
  m.purchases.push_back(purchase);
  result=projectInventoryBom(m,{{{"chair","factory"},due,100}},start,end);
  close(result.at({"beam","factory"}).total,0,"buy route does not also explode manufacturing");
  std::cout<<"PASS make/buy route selection\n";
  m=model();m.operations.at("assemble").flows={flow("chair",2),flow("cushion",-3)};
  result=projectInventoryBom(m,{{{"chair","factory"},due,5}},start,end);
  close(result.at({"cushion","factory"}).total,7.5,"output yield normalization");
  m.operations.at("assemble").flows[1].fixed=-2;
  result=projectInventoryBom(m,{{{"chair","factory"},due,5}},start,end);
  close(result.at({"cushion","factory"}).total,9.5,"fixed material consumption");
  std::cout<<"PASS yields and fixed material\n";
  m=model();InventoryBomRoute transfer;transfer.destination={"chair","shop"};transfer.origin="factory";transfer.leadtime=86400;
  m.transfers.push_back(transfer);
  result=projectInventoryBom(m,{{{"chair","shop"},due,1}},start,end);
  check(result.at({"beam","factory"}).quantities.begin()->first==due-Duration(3L*86400),"transfer and production lead-time offsets");
  std::cout<<"PASS upstream location and lead-time propagation\n";
  m=model();m.operations.at("saw").flows.push_back(flow("chair",-1));
  bool rejected=false;
  try {projectInventoryBom(m,{{{"chair","factory"},due,1}},start,end);}catch(const DataException&){rejected=true;}
  check(rejected,"cyclic BOM rejected");std::cout<<"PASS cycle detection\n";
  m=model();m.operations.at("assemble").type="split";rejected=false;
  try {projectInventoryBom(m,{{{"chair","factory"},due,1}},start,end);}catch(const DataException&){rejected=true;}
  check(rejected,"unsupported estimate requires real production flows");
  std::cout<<"PASS unsupported split estimate fails explicitly\n";
}
void database() {
  const char* base=std::getenv("CCAPPS_TEST_DB_CONNECTION");
  check(base&&*base,"CCAPPS_TEST_DB_CONNECTION required");
  DatabaseReader db(base);
  const auto schema="bom_native_test_"+std::to_string(getpid());
  auto sql=[&](const std::string& query){DatabaseStatement statement(query);db.executeSQL(statement);};
  sql("create schema "+schema);
  try {
    sql("set search_path="+schema);
    sql("create table common_parameter(name text,value text);"
      "create table item(name text,owner_id text);"
      "create table operation(name text,type text,item_id text,location_id text,owner_id text,priority integer,duration interval,duration_per interval,sizeminimum numeric,sizemultiple numeric,effective_start timestamp,effective_end timestamp);"
      "create table operationmaterial(id integer,operation_id text,item_id text,location_id text,quantity numeric,quantity_fixed numeric,type text,name text,priority integer,effective_start timestamp,effective_end timestamp,\"offset\" interval);"
      "create table itemsupplier(id integer,item_id text,location_id text,priority integer,leadtime interval,effective_start timestamp,effective_end timestamp);"
      "create table itemdistribution(id integer,item_id text,origin_id text,location_id text,priority integer,leadtime interval,effective_start timestamp,effective_end timestamp);"
      "create table operationplan(reference text,type text,status text,operation_id text,quantity numeric,startdate timestamp,enddate timestamp,demand_id text);"
      "create table operationplanmaterial(id integer,operationplan_id text,item_id text,location_id text,quantity numeric,flowdate timestamp);"
      "create table buffer(item_id text,location_id text,onhand numeric,batch text,type text);"
      "create table demand(name text,item_id text,location_id text,quantity numeric,due timestamp,status text);"
      "create table forecast(item_id text,location_id text,customer_id text,planned boolean,method text);"
      "create table forecastplan(item_id text,location_id text,customer_id text,startdate timestamp,enddate timestamp,forecastnet numeric,forecasttotal numeric,forecastbaseline numeric,ordersopen numeric)");
    sql("insert into common_parameter values('inventoryplanning.raw_demand_source','auto'),('inventoryplanning.bom_horizon_days','10');"
      "insert into item values('FG',null),('R',null);"
      "insert into operation values('make','fixed_time','FG','factory',null,1,interval '1 day',null,0,0,null,null);"
      "insert into operationmaterial values(1,'make','FG',null,1,0,'end',null,1,null,null,null),"
      "(2,'make','R',null,-2,0,'start',null,1,null,null,null);"
      "insert into itemsupplier values(1,'R','factory',1,interval '2 days',null,null);"
      "insert into buffer values('FG','factory',0,'','default'),('R','factory',1000,'','default');"
      "insert into operationplan values('M','MO','proposed','make',10,'2026-11-14','2026-11-15',null);"
      "insert into operationplanmaterial values(1,'M','R','factory',-16,'2026-11-14');"
      "insert into demand values('D','FG','factory',10,'2026-11-20','open');"
      "insert into forecast values('FG','factory','all',true,'automatic'),('FG','factory','child',false,'automatic');"
      "insert into forecastplan values('FG','factory','all','2026-11-20','2026-11-23',5,15,15,10),"
      "('FG','factory','child','2026-11-20','2026-11-23',999,999,999,0)");
    const std::string connection=std::string(base)+" options='-c search_path="+schema+"'";
    const Date date("2026-11-13T00:00:00");
    auto result=loadInventoryBomDemand(connection,date);
    close(result.at({"R","factory"}).total,16,"actual ledger wins over BOM fallback");
    check(result.at({"R","factory"}).source=="production_plan","auto uses existing production plan");
    result=loadInventoryBomDemand(connection,date,10,"forecast_bom");
    close(result.at({"R","factory"}).total,30,"net forecast plus orders; old proposed production not added twice");
    sql("update operationplan set status='confirmed';insert into operationplanmaterial values(2,'M','FG','factory',10,'2026-11-15')");
    result=loadInventoryBomDemand(connection,date,10,"forecast_bom");
    close(result.at({"R","factory"}).total,26,"firm production netted and firm raw requirements included once");
    sql("delete from operationplanmaterial");
    result=loadInventoryBomDemand(connection,date,10,"production_plan");
    close(result.at({"R","factory"}).total,20,"missing ledger falls back to operation BOM once");
    check(!result.at({"R","factory"}).warnings.empty(),"fallback provenance shown");
    check(loadInventoryBomDemand(connection,date,10,"history").empty(),"history mode leaves old source untouched");
    bool rejected=false;
    try{loadInventoryBomDemand(connection,date,1,"auto");}catch(const DataException&){rejected=true;}
    check(rejected,"invalid horizon rejected");
    sql("drop schema "+schema+" cascade");
    std::cout<<"PASS native DB sources, net forecast, planned-flow precedence, firm/proposed dedup, fallback, settings\n";
  }catch(...){sql("drop schema "+schema+" cascade");throw;}
}

}
int main(int argc,char** argv) {
  try {
    Py_Initialize();ccAPPSInitialize(false);
    if(argc==1) units();
    else if(std::string(argv[1])=="database") database();
    else {
      const char* connection=std::getenv("CCAPPS_TEST_DB_CONNECTION");
      check(connection&&*connection,"CCAPPS_TEST_DB_CONNECTION required");
      DatabaseReader db(connection);DatabaseStatement statement("select value from common_parameter where name='currentdate'");
      DatabaseResult rows(db,statement);check(rows.countRows()==1,"business date exists");
      std::string date=rows.getValueString(0,0);
      Date current=date=="today"?Date(Date::now().toString("%Y-%m-%d").c_str(),"%Y-%m-%d"):Date(date.c_str());
      std::string source=argv[1];
      auto result=loadInventoryBomDemand(connection,current,90,source);
      for(const auto& entry:result)
        std::cout<<entry.first.first<<" @ "<<entry.first.second<<" source="<<entry.second.source
                 <<" gross="<<entry.second.total<<" mean="<<entry.second.stats.mean
                 <<" days="<<entry.second.stats.days<<" operations="<<entry.second.operations.size()<<'\n';
      check(!result.empty(),"manufacturing scenario has raw BOM demand results");
      check(result.at({"wooden beam","factory"}).total>0,"scenario1 wooden beam demand");
      check(result.at({"cushion","factory"}).total>0,"scenario1 cushion demand");
      std::cout<<"PASS scenario1 "<<source<<" read-only native BOM demand\n";
    }
    return 0;
  }catch(const std::exception& error){std::cerr<<"FAIL "<<error.what()<<'\n';return 1;}
}
