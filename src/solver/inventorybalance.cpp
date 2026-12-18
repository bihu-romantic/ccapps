/* Daily inventory projection: material flows plus uncovered dated demands.
 * Delivery matching prevents consuming sales and net forecasts twice. */
#include "ccAPPS/inventoryreplenishment.h"
#include "ccAPPS/inventorybom.h"
#include "ccAPPS/database.h"
#include <algorithm>
#include <cmath>

namespace ccAPPS {
namespace {
struct BalanceFlow {
  Date date;
  double quantity;
  std::string kind;
  bool confirmed;
};
std::string fieldText(PyObject* dict,const char* key,const char* fallback="") {
  PyObject* value=PyDict_GetItemString(dict,key);
  if (!value || value==Py_None) return fallback;
  if (!PyUnicode_Check(value)) throw DataException(std::string(key)+" must be text");
  const char* text=PyUnicode_AsUTF8(value);
  if (!text) { PyErr_Clear(); throw DataException("Invalid inventory flow text"); }
  return text;
}
void setNumber(PyObject* dict,const char* key,double value) {
  PyObject* number=PyFloat_FromDouble(value);
  PyDict_SetItemString(dict,key,number);Py_DECREF(number);
}
struct RequirementEvent { Date date; double quantity; std::string type; std::string reference; };
struct DeliveryAllocation {
  std::string demand,forecast,item,location,reference;
  Date bucket,date;
  double quantity,matched=0;
  bool proposed=false;
};
using StockKey=std::pair<std::string,std::string>;
PyObject* inventoryUncoveredDemands(PyObject*,PyObject* args) {
  try {
    const char *connection=nullptr,*from=nullptr,*to=nullptr;
    if(!PyArg_ParseTuple(args,"sss:inventory_uncovered_demands",&connection,&from,&to)) return nullptr;
    const Date current(from),finish(to);
    auto demand_selection=loadInventoryDemandSelection(connection,current);
    const auto distribution = loadDistributionDemands(connection,current);
    for (const auto& point : distribution)
      demand_selection[point.first].use_forecast = point.second.use_forecast;
    DatabaseReader db(connection);
    auto number=[](const DatabaseResult& rows,int row,int field) {
      const auto value=rows.getValueString(row,field);
      double n=value.empty()?0:std::stod(value);
      if(!std::isfinite(n)) throw DataException("需求数量必须为有限数");
      return n;
    };
    DatabaseStatement column("select exists(select 1 from pg_attribute where attrelid='operationplan'::regclass and attname='forecast' and not attisdropped)");
    DatabaseResult has_forecast(db,column);
    const bool forecast_column=has_forecast.getValueBool(0,0);
    const std::string forecast_field=forecast_column?"coalesce(o.forecast,'')":"''";
    DatabaseStatement shipment(
      "select coalesce(o.demand_id,''),"+forecast_field+",m.item_id,m.location_id,"
      "o.reference,coalesce(o.due,o.enddate)::text,m.flowdate::text,-m.quantity,o.status "
      "from operationplanmaterial m join operationplan o on o.reference=m.operationplan_id "
      "where o.type='DLVR' and m.quantity<0 and o.status in ('proposed','approved','confirmed','completed') "
      "and m.flowdate<$2::timestamp and (m.flowdate>=$1::timestamp or o.status<>'proposed') "
      "order by m.flowdate,o.reference,m.id",current.toString("%Y-%m-%d %H:%M:%S"),finish.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult shipped(db,shipment);
    std::vector<DeliveryAllocation> allocations;
    for(int i=0;i<shipped.countRows();++i)
      allocations.push_back({shipped.getValueString(i,0),shipped.getValueString(i,1),shipped.getValueString(i,2),shipped.getValueString(i,3),shipped.getValueString(i,4),
        Date(shipped.getValueString(i,5).c_str(),"%Y-%m-%d %H:%M:%S"),Date(shipped.getValueString(i,6).c_str(),"%Y-%m-%d %H:%M:%S"),number(shipped,i,7),0,shipped.getValueString(i,8)=="proposed"});
    std::map<StockKey,std::vector<RequirementEvent>> events;
    auto add=[&](const StockKey& key,Date date,double quantity,const std::string& type,const std::string& reference) {
      if(quantity>ROUNDING_ERROR && date>=current && date<finish) events[key].push_back({date,quantity,type,reference});
    };
    for (const auto& point : distribution)
      for (const auto& day : point.second.history)
        add(point.first, day.first, day.second, "history", "历史日均补充需求");
    auto requirement=[&](const StockKey& key,const std::string& name,Date due,double quantity,
                        bool forecast,Date start,Date end) {
      due=std::max(current,due);
      double remaining=quantity,extra=quantity;
      for(auto& allocation:allocations) {
        if(remaining<=ROUNDING_ERROR) break;
        if(allocation.item!=key.first || allocation.location!=key.second) continue;
        const bool matches=forecast
            ? allocation.demand.empty() && allocation.forecast==name && allocation.bucket>=start && allocation.bucket<end
            : allocation.demand==name;
        if(!matches) continue;
        const double used=std::min(remaining,std::max(0.0,allocation.quantity-allocation.matched));
        allocation.matched+=used;remaining-=used;
        if(allocation.date<=due) extra-=used;
        else add(key,allocation.date,used,"coverage_credit",allocation.reference);
      }
      add(key,due,extra,forecast?"forecast":"sales",name);
    };
    DatabaseStatement orders(
      "select name,item_id,location_id,due::text,quantity from demand where status='open' and due<$1::timestamp order by due,name",
      finish.toString("%Y-%m-%d %H:%M:%S"));
    DatabaseResult sales(db,orders);
    for(int i=0;i<sales.countRows();++i)
      requirement({sales.getValueString(i,1),sales.getValueString(i,2)},sales.getValueString(i,0),Date(sales.getValueString(i,3).c_str(),"%Y-%m-%d %H:%M:%S"),number(sales,i,4),false,Date::infinitePast,Date::infiniteFuture);
    DatabaseStatement tables("select to_regclass('forecastplan') is not null and to_regclass('forecast') is not null");
    DatabaseResult forecast_present(db,tables);
    if(forecast_present.getValueBool(0,0)) {
      std::string due_setting="middle";
      DatabaseStatement setting("select value from common_parameter where name='forecast.DueWithinBucket'");
      DatabaseResult configured(db,setting);
      if(configured.countRows()) due_setting=configured.getValueString(0,0);
      const std::string due=due_setting=="start"?"p.startdate":due_setting=="end"?"p.enddate-interval '1 second'":"date_trunc('day',p.startdate+(p.enddate-p.startdate)/2)";
      DatabaseStatement forecast(
        "select f.name,p.item_id,p.location_id,p.startdate::text,p.enddate::text,("+due+")::text,coalesce(p.forecastnet,0) "
        "from forecastplan p join forecast f on f.item_id=p.item_id and f.location_id=p.location_id and f.customer_id=p.customer_id "
        "where f.planned and coalesce(f.method,'automatic')<>'aggregate' and p.enddate>$1::timestamp "
        "and "+due+"<$2::timestamp and coalesce(p.forecastnet,0)>0 order by p.startdate,f.name",
        current.toString("%Y-%m-%d %H:%M:%S"),finish.toString("%Y-%m-%d %H:%M:%S"));
      DatabaseResult forecasts(db,forecast);
      for(int i=0;i<forecasts.countRows();++i) {
        auto choice=demand_selection.find({forecasts.getValueString(i,1),forecasts.getValueString(i,2)});
        if(choice!=demand_selection.end() && !choice->second.use_forecast) continue;
        requirement({forecasts.getValueString(i,1),forecasts.getValueString(i,2)},forecasts.getValueString(i,0),Date(forecasts.getValueString(i,5).c_str(),"%Y-%m-%d %H:%M:%S"),number(forecasts,i,6),true,
          Date(forecasts.getValueString(i,3).c_str(),"%Y-%m-%d %H:%M:%S"),Date(forecasts.getValueString(i,4).c_str(),"%Y-%m-%d %H:%M:%S"));
      }
    }
    std::map<StockKey,double> excess;
    for(const auto& a:allocations)
      if(a.proposed && a.demand.empty() && !a.forecast.empty() && a.date>=current && a.quantity>a.matched+ROUNDING_ERROR)
        excess[{a.item,a.location}]+=a.quantity-a.matched;
    for(const auto& entry:excess) events[entry.first];
    PyObject* result=PyDict_New();
    for(auto& entry:events) {
      std::stable_sort(entry.second.begin(),entry.second.end(),[](const auto& a,const auto& b){return a.date<b.date;});
      PyObject* list=PyList_New(entry.second.size());
      for(size_t i=0;i<entry.second.size();++i) {
        const auto& e=entry.second[i];
        PyList_SET_ITEM(list,i,Py_BuildValue("{s:s,s:d,s:s,s:d,s:s}","date",e.date.toString("%Y-%m-%dT%H:%M:%S").c_str(),"quantity",e.quantity,"type",e.type.c_str(),"stock_change",e.type=="coverage_credit"?e.quantity:-e.quantity,"reference",e.reference.c_str()));
      }
      PyObject* key=Py_BuildValue("(ss)",entry.first.first.c_str(),entry.first.second.c_str());
      PyObject* value=Py_BuildValue("{s:O,s:d}","events",list,"excess_forecast_plan",excess[entry.first]);
      PyDict_SetItem(result,key,value);Py_DECREF(key);Py_DECREF(value);Py_DECREF(list);
    }
    return result;
  } catch(...) { PythonType::evalException();return nullptr; }
}

// Coverage is a presentation metric, separate from dated replenishment rules.
// Parse every bucket once instead of rescanning the whole series for each day.
PyObject* inventoryCoverage(PyObject*,PyObject* args,PyObject* kwargs) {
  try {
    double stock=0,mean=0;
    PyObject *buckets=Py_None,*sales=Py_None,*flows=Py_None;
    const char* asof=nullptr;int horizon=366;
    static const char* keys[]={"onhand","buckets","mean","asof","sales","flows","horizon",nullptr};
    if(!PyArg_ParseTupleAndKeywords(args,kwargs,"dOds|OOi:inventory_coverage",
        const_cast<char**>(keys),&stock,&buckets,&mean,&asof,&sales,&flows,&horizon))return nullptr;
    if(!std::isfinite(stock)||!std::isfinite(mean)||horizon>36600)
      throw DataException("库存覆盖天数的输入无效");
    if(stock<=0)return PyFloat_FromDouble(0);
    horizon=std::max(0,horizon);
    auto day=[](const std::string& value) {
      if(value.size()<10)throw DataException("库存覆盖日期无效");
      return Date((value.substr(0,10)+"T00:00:00").c_str());
    };
    auto dateField=[&](PyObject* row,const char* key){
      PyObject* value=PyDict_GetItemString(row,key);
      if(!value)throw DataException("库存覆盖记录缺少日期");
      PyObject* text=PyObject_Str(value);
      if(!text){PyErr_Clear();throw DataException("库存覆盖日期无效");}
      try{
        const char* raw=PyUnicode_AsUTF8(text);
        if(!raw){PyErr_Clear();throw DataException("库存覆盖日期无效");}
        Date result=day(raw);Py_DECREF(text);return result;
      }catch(...){Py_DECREF(text);throw;}
    };
    const Date start=day(asof);
    auto numeric=[](PyObject* row,const char* key) {
      PyObject* value=PyDict_GetItemString(row,key);
      const double n=(!value||value==Py_None)?0:PyFloat_AsDouble(value);
      if(PyErr_Occurred()){PyErr_Clear();throw DataException("库存覆盖数量无效");}
      if(!std::isfinite(n))throw DataException("库存覆盖数量必须为有限数");
      return n;
    };
    auto each=[](PyObject* rows,auto callback) {
      if(rows==Py_None)return;
      PyObject* sequence=PySequence_Fast(rows,"库存覆盖数据必须为列表");
      if(!sequence){PyErr_Clear();throw DataException("库存覆盖数据必须为列表");}
      try{
        for(Py_ssize_t i=0;i<PySequence_Fast_GET_SIZE(sequence);++i){
          PyObject* row=PySequence_Fast_GET_ITEM(sequence,i);
          if(!PyDict_Check(row))throw DataException("库存覆盖记录无效");
          callback(row);
        }
      }catch(...){Py_DECREF(sequence);throw;}
      Py_DECREF(sequence);
    };
    std::vector<double> forecast(horizon,0),orders(horizon,0),shipments(horizon,0);
    std::vector<bool> assigned(horizon,false);
    each(buckets,[&](PyObject* row){
      PyObject* value=PyDict_GetItemString(row,"forecasttotal");
      if(!value||value==Py_None)return;
      const Date from=dateField(row,"start"),to=dateField(row,"end");
      const long span=(to-from).getSeconds()/86400;
      if(span<=0)return;
      const long first=std::max(0L,static_cast<long>((from-start).getSeconds()/86400));
      const long last=std::min(static_cast<long>(horizon),static_cast<long>((to-start).getSeconds()/86400));
      if(first>=last)return;
      const double rate=numeric(row,"forecasttotal")/span;
      for(long offset=first;offset<last;++offset)if(!assigned[offset]){
        forecast[offset]=rate;assigned[offset]=true; // first matching bucket wins
      }
    });
    each(sales,[&](PyObject* row){
      const long offset=(dateField(row,"date")-start).getSeconds()/86400;
      if(offset>=0&&offset<horizon)orders[offset]+=numeric(row,"quantity");
    });
    each(flows,[&](PyObject* row){
      const double quantity=numeric(row,"quantity");
      if(quantity>=0)return; // incoming supply does not extend on-hand coverage
      const long offset=(dateField(row,"date")-start).getSeconds()/86400;
      if(offset>=0&&offset<horizon)shipments[offset]-=quantity;
    });
    double total=0;
    for(int i=0;i<horizon;++i){forecast[i]+=orders[i];forecast[i]+=shipments[i];total+=forecast[i];}
    if(total<=0){
      if(mean<=0)Py_RETURN_NONE;
      return PyFloat_FromDouble(stock/mean);
    }
    int last_demand=0;
    for(int i=0;i<horizon;++i){
      const double rate=forecast[i];if(rate<=0)continue;
      last_demand=i+1;
      if(stock<=rate)return PyFloat_FromDouble(i+stock/rate);
      stock-=rate;
    }
    if(mean<=0)Py_RETURN_NONE;
    return PyFloat_FromDouble(last_demand+stock/mean);
  }catch(...){PythonType::evalException();return nullptr;}
}
PyObject* inventoryBalance(PyObject*,PyObject* args,PyObject* kwargs) {
  try {
    double onhand=0,safety=0;
    const char* asof=nullptr;
    PyObject* flows=nullptr;
    PyObject* requirements=Py_None;
    int count=9, days=-1;
    static const char* keys[]={"onhand","safety","flows","asof","weeks","days","requirements",nullptr};
    if (!PyArg_ParseTupleAndKeywords(args,kwargs,"ddOs|iiO:inventory_balance",const_cast<char**>(keys),&onhand,&safety,&flows,&asof,&count,&days,&requirements)) return nullptr;
    const bool daily=days!=-1 || PyTuple_Size(args)>5 ||
        (kwargs && PyDict_GetItemString(kwargs,"days"));
    if (daily) count=days;
    if (!std::isfinite(onhand) || !std::isfinite(safety) || safety<0 || count<1 || count>(daily?365:520))
      throw DataException("Invalid opening stock, safety stock or plan window");
    const long step=(daily?1L:7L)*86400;
    Date start(asof),finish=start+Duration(static_cast<long>(count)*step);
    std::vector<BalanceFlow> material;
    double pipeline[6]={0,0,0,0,0,0};
    PyObject* sequence=PySequence_Fast(flows,"flows must be a sequence");
    if (!sequence) { PyErr_Clear(); throw DataException("Invalid inventory flows"); }
    try {
      for (Py_ssize_t index=0;index<PySequence_Fast_GET_SIZE(sequence);++index) {
        PyObject* row=PySequence_Fast_GET_ITEM(sequence,index);
        if (!PyDict_Check(row)) throw DataException("Inventory flow must be a dictionary");
        std::string kind=fieldText(row,"type"),status=fieldText(row,"status","proposed");
        if (kind=="STCK" || (status!="proposed" && status!="approved" && status!="confirmed" && status!="completed")) continue;
        Date date(fieldText(row,"date").c_str());
        if (date<start || !(date<finish)) continue;
        PyObject* amount=PyDict_GetItemString(row,"quantity");
        double quantity=amount && amount!=Py_None?PyFloat_AsDouble(amount):0;
        if (PyErr_Occurred()) { PyErr_Clear();throw DataException("Invalid inventory flow quantity"); }
        if (!std::isfinite(quantity)) throw DataException("Inventory flow quantity must be finite");
        bool firm=status!="proposed";
        material.push_back({date,quantity,kind,firm});
        if (quantity>0) {
          int slot=kind=="PO"?0:kind=="DO"?2:(kind=="MO" || kind=="WO")?4:-1;
          if (slot>=0) pipeline[slot+(firm?0:1)]+=quantity;
        }
      }
    } catch (...) { Py_DECREF(sequence);throw; }
    Py_DECREF(sequence);
    std::vector<RequirementEvent> pending;
    if(requirements!=Py_None) {
      PyObject* sequence=PySequence_Fast(requirements,"requirements must be a sequence");
      if(!sequence) {PyErr_Clear();throw DataException("Invalid inventory requirements");}
      try {
        for(Py_ssize_t i=0;i<PySequence_Fast_GET_SIZE(sequence);++i) {
          PyObject* row=PySequence_Fast_GET_ITEM(sequence,i);
          if(!PyDict_Check(row)) throw DataException("Invalid inventory requirement row");
          const std::string type=fieldText(row,"type");
          if(type!="sales" && type!="history" && type!="forecast" && type!="coverage_credit") throw DataException("Invalid inventory requirement type");
          PyObject* amount=PyDict_GetItemString(row,"quantity");
          double qty=amount?PyFloat_AsDouble(amount):0;
          if(PyErr_Occurred()) {PyErr_Clear();throw DataException("Invalid demand quantity");}
          if(!std::isfinite(qty) || qty<0) throw DataException("Invalid demand quantity");
          Date date(fieldText(row,"date").c_str());
          if(date>=start && date<finish) pending.push_back({date,qty,type});
        }
      } catch(...) {Py_DECREF(sequence);throw;}
      Py_DECREF(sequence);
    }
    PyObject* weeks=PyList_New(count);
    double stock=onhand,ledger_stock=onhand;
    for (int index=0;index<count;++index) {
      Date from=start+Duration(static_cast<long>(index)*step),until=from+Duration(step);
      double inbound[2]={0,0},outbound[2]={0,0};int transactions=0;
      for (const auto& flow:material) {
        if (flow.date<from || !(flow.date<until)) continue;
        const int slot=flow.confirmed?0:1;
        if (flow.quantity>=0) inbound[slot]+=flow.quantity;
        else outbound[slot]-=flow.quantity;
        ++transactions;
      }
      double sales=0,forecast=0,history=0,credit=0;
      for(const auto& event:pending) if(event.date>=from && event.date<until) {
        if(event.type=="sales") sales+=event.quantity;
        else if(event.type=="forecast") forecast+=event.quantity;
        else if(event.type=="history") history+=event.quantity;
        else credit+=event.quantity;
      }
      const double change=inbound[0]+inbound[1]-outbound[0]-outbound[1];
      const double ending=stock+change-sales-forecast-history+credit;
      const double ledger_ending=ledger_stock+change;
      PyObject* row=Py_BuildValue("{s:s,s:s,s:i,s:O}","start",from.toString("%Y-%m-%d").c_str(),"end",until.toString("%Y-%m-%d").c_str(),"transaction_count",transactions,"short",ending<safety?Py_True:Py_False);
      setNumber(row,"opening",stock);setNumber(row,"safety",safety);
      setNumber(row,"produced_confirmed",inbound[0]);setNumber(row,"produced_proposed",inbound[1]);
      setNumber(row,"consumed_confirmed",outbound[0]);setNumber(row,"consumed_proposed",outbound[1]);
      setNumber(row,"ending",ending);setNumber(row,"net_change",ending-stock);
      setNumber(row,"history",history);setNumber(row,"sales",sales);setNumber(row,"forecast",forecast);setNumber(row,"coverage_credit",credit);
      setNumber(row,"ledger_opening",ledger_stock);setNumber(row,"ledger_ending",ledger_ending);
      for (const char* key:{"order_backlog","forecast_backlog"}) setNumber(row,key,0);
      PyList_SET_ITEM(weeks,index,row);stock=ending;ledger_stock=ledger_ending;
    }
    PyObject* totals=PyDict_New();
    const char* names[]={"po_confirmed","po_proposed","do_confirmed","do_proposed","mo_confirmed","mo_proposed"};
    for (int index=0;index<6;++index) setNumber(totals,names[index],pipeline[index]);
    PyObject* result=Py_BuildValue("{s:s,s:s,s:s,s:O,s:O}","basis",requirements==Py_None?"plan_transactions":"plan_and_uncovered_demand","window_start",start.toString("%Y-%m-%d").c_str(),"window_end",finish.toString("%Y-%m-%d").c_str(),"periods",weeks,"pipeline",totals);
    PyDict_SetItemString(result,daily?"days":"weeks",weeks);
    PyObject* granularity=PyUnicode_FromString(daily?"day":"week");
    PyDict_SetItemString(result,"granularity",granularity);
    Py_DECREF(granularity);
    Py_DECREF(weeks);Py_DECREF(totals);
    return result;
  } catch (...) { PythonType::evalException();return nullptr; }
}
} // namespace
void registerInventoryBalancePython() {
  PythonInterpreter::registerGlobalMethod("inventory_coverage",reinterpret_cast<PyCFunction>(inventoryCoverage),METH_VARARGS|METH_KEYWORDS,
      "Compute on-hand coverage from forecast buckets, orders and shipments, parsing each bucket once.");
  PythonInterpreter::registerGlobalMethod("inventory_uncovered_demands",inventoryUncoveredDemands,METH_VARARGS,
      "Resolve dated orders and net forecasts against actual delivery material flows without double counting.");
  PythonInterpreter::registerGlobalMethod("inventory_balance",reinterpret_cast<PyCFunction>(inventoryBalance),METH_VARARGS|METH_KEYWORDS,
      "Reconcile dated material transactions into daily or weekly inventory balances; forecasts are separate demands.");
}
} // namespace ccAPPS
