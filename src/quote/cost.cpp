// Standalone quotation costing. Reads a model snapshot; never writes a plan.
#include <rapidjson/document.h>
#include <rapidjson/stringbuffer.h>
#include <rapidjson/writer.h>
#include <algorithm>
#include <cmath>
#include <iostream>
#include <iterator>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
using rapidjson::Value;
using Real = long double;
std::string str(const Value& v,const char* k,const std::string& fallback="") {
 return v.HasMember(k)&&v[k].IsString()?v[k].GetString():fallback;
}
Real num(const Value& v,const char* k,Real fallback=0) {
 if(!v.HasMember(k)||v[k].IsNull())return fallback;
 Real n;
 if(v[k].IsNumber())n=v[k].GetDouble();
 else if(v[k].IsString()){std::string s=v[k].GetString();size_t used=0;n=std::stold(s,&used);if(used!=s.size())throw std::runtime_error("金额或数量格式无效");}
 else throw std::runtime_error("金额或数量格式无效");
 if(!std::isfinite(n))throw std::runtime_error("金额或数量必须为有限数值");return n;
}
bool missing(const Value& v,const char* k){return !v.HasMember(k)||v[k].IsNull();}
class Cost {
 const Value& data;const Value& settings;
 std::map<std::string,const Value*> items,ops,resources;
 std::map<std::string,std::vector<const Value*>> children,flows,loads;
 std::set<std::string> active;
 std::set<std::pair<std::string,std::string>> points;
 std::map<std::pair<std::string,std::string>,Real> childPriority;
 std::string location,selection,allocation;
 Real material=0,resource=0,operation=0,transport=0,surplus=0;
 std::map<std::string,Real> materialBD,resourceBD,operationBD,transportBD;
 std::vector<std::string> warnings;
 bool resourceIncluded=false;
 void warn(const std::string& text){if(std::find(warnings.begin(),warnings.end(),text)==warnings.end())warnings.push_back(text);}
 static Real charge(Real qty,const Value& v){Real minimum=num(v,"sizeminimum"),multiple=num(v,"sizemultiple");qty=std::max(qty,minimum);if(multiple>0)qty=std::ceil(qty/multiple-1e-12L)*multiple;return qty;}
 int specificity(const std::string& configured,const std::string& requested) const {
  std::string current=requested;std::set<std::string> seen;int depth=0;
  while(!current.empty()&&seen.insert(current).second){if(current==configured)return depth;auto it=items.find(current);if(it==items.end())break;current=str(*it->second,"owner_id");++depth;}return -1;
 }
 const Value* preferred(const std::string& item,const std::string& loc){
  const Value* best=nullptr;
  for(const auto& pair:ops){const auto& op=*pair.second;if(str(op,"item_id")!=item||!str(op,"owner_id").empty()||num(op,"priority",1)<=0)continue;
   if(!best||(str(op,"location_id")==loc&&str(*best,"location_id")!=loc)||((str(op,"location_id")==loc)==(str(*best,"location_id")==loc)&&num(op,"priority",1)<num(*best,"priority",1)))best=&op;
  }return best;
 }
 void purchase(const std::string& item,Real qty,const std::string& loc){
  auto found=items.find(item);if(found==items.end())throw std::runtime_error("缺少物料："+item);
  const Value* supplier=nullptr;
  for(const auto& s:data["suppliers"].GetArray()){
   if(specificity(str(s,"item_id"),item)<0||num(s,"priority",1)<=0)continue;
   const std::string sloc=str(s,"location_id");if(!sloc.empty()&&sloc!=loc)continue;
   if(!supplier){supplier=&s;continue;}
   bool exact=sloc==loc,bestExact=str(*supplier,"location_id")==loc;
   Real a=selection=="lowest_cost"?num(s,"cost",1e30L)+num(s,"transport_cost_per_unit"):num(s,"priority",1);
   Real b=selection=="lowest_cost"?num(*supplier,"cost",1e30L)+num(*supplier,"transport_cost_per_unit"):num(*supplier,"priority",1);
   int depth=specificity(str(s,"item_id"),item),bestDepth=specificity(str(*supplier,"item_id"),item);if(depth<bestDepth||(depth==bestDepth&&((exact&&!bestExact)||(exact==bestExact&&a<b))))supplier=&s;
  }
  const auto& itemData=*found->second;
  if((!supplier||missing(*supplier,"cost"))&&missing(itemData,"cost"))warn("缺少物料采购价或标准成本："+item);
  Real price=supplier&&!missing(*supplier,"cost")?num(*supplier,"cost"):num(itemData,"cost");
  if(price<0)throw std::runtime_error("物料成本不能为负数："+item);
  Real charged=supplier?charge(qty,*supplier):qty,allocated=allocation=="full_batch"?charged:qty;
  Real cost=price*allocated;material+=cost;materialBD[item]+=cost;surplus+=(charged-allocated)*price;
  if(supplier){Real rate=num(*supplier,"transport_cost_per_unit");if(rate<0)throw std::runtime_error("运输成本不能为负数");Real fee=rate*allocated;transport+=fee;transportBD[str(*supplier,"supplier_id")]+=fee;surplus+=(charged-allocated)*rate;}
 }
 void expandItem(const std::string& item,Real qty,const std::string& loc){
  if(!points.insert({item,loc}).second)throw std::runtime_error("BOM或供货路径存在循环："+item);
  const Value* op=preferred(item,loc);
  if(op&&str(*op,"location_id")==loc)expand(*op,qty,item);
  else {
   const Value* route=nullptr;
   if(data.HasMember("distributions"))for(const auto& candidate:data["distributions"].GetArray())if(specificity(str(candidate,"item_id"),item)>=0&&str(candidate,"location_id")==loc&&num(candidate,"priority",1)>0&&(!route||specificity(str(candidate,"item_id"),item)<specificity(str(*route,"item_id"),item)||(specificity(str(candidate,"item_id"),item)==specificity(str(*route,"item_id"),item)&&num(candidate,"priority",1)<num(*route,"priority",1))))route=&candidate;
   if(route){Real charged=charge(qty,*route),allocated=allocation=="full_batch"?charged:qty,rate=num(*route,"cost");if(missing(*route,"cost"))warn("缺少调拨运输成本："+item);if(rate<0)throw std::runtime_error("调拨运输成本不能为负数");transport+=allocated*rate;transportBD[str(*route,"origin_id")+" → "+loc]+=allocated*rate;surplus+=(charged-allocated)*rate;expandItem(item,allocated,str(*route,"origin_id"));}
   else if(op){warn("缺少制造地点至报价地点的供货路径："+item);expand(*op,qty,item);}
   else purchase(item,qty,loc);
  }
  points.erase({item,loc});
 }
 void expand(const Value& op,Real qty,const std::string& outputItem=""){
  const auto name=str(op,"name");if(active.count(name))throw std::runtime_error("BOM或工艺存在循环："+name);
  if(active.size()>100)throw std::runtime_error("BOM层级过深");active.insert(name);
  std::string type=str(op,"type"),loc=str(op,"location_id",location);if(loc.empty())loc=location;
  auto childrenIt=children.find(name);
  if(childrenIt!=children.end()&&!childrenIt->second.empty()&&(type=="routing"||type=="alternate")){
   const auto& list=childrenIt->second;
   if(type=="routing")for(const Value* child:list)expand(*child,qty);else expand(*list.front(),qty,outputItem);
   active.erase(name);return;
  }
  if(!outputItem.empty())for(const Value* flow:flows[name])if(str(*flow,"item_id")==outputItem&&num(*flow,"quantity")>0){qty=std::max(Real(0),qty-std::max(Real(0),num(*flow,"quantity_fixed")))/num(*flow,"quantity");break;}
  Real charged=charge(qty,op),allocated=allocation=="full_batch"?charged:qty,ratio=charged>0?allocated/charged:0;
  Real rate=num(op,"cost");if(rate<0)throw std::runtime_error("工艺成本不能为负数："+name);
  if(missing(op,"cost"))warn("缺少工艺成本："+name);
  operation+=rate*allocated;operationBD[name]+=rate*allocated;surplus+=(charged-allocated)*rate;
  Real hours=(num(op,"duration")+num(op,"duration_per")*charged)/3600;
  std::set<std::string> loadGroups;
  for(const Value* load:loads[name]){
   auto group=str(*load,"name");if(!group.empty()&&!loadGroups.insert(group).second)continue;
   const auto id=str(*load,"resource_id");auto it=resources.find(id);if(it==resources.end())throw std::runtime_error("缺少资源："+id);
   if(resourceIncluded)continue;
   if(missing(*it->second,"cost"))warn("缺少资源费率："+id);
   Real full=num(*it->second,"cost")*std::abs(num(*load,"quantity",1))*hours;
   if(full<0)throw std::runtime_error("资源成本不能为负数："+id);
   resource+=full*ratio;resourceBD[id]+=full*ratio;surplus+=full*(1-ratio);
  }
  std::set<std::string> groups;
  for(const Value* flow:flows[name]){
   if(num(*flow,"quantity")>=0&&num(*flow,"quantity_fixed")>=0)continue;
   const auto group=str(*flow,"name");if(!group.empty()&&!groups.insert(group).second)continue;
   Real required=std::abs(num(*flow,"quantity"))*allocated+std::abs(num(*flow,"quantity_fixed"))*ratio;
   if(required>0)expandItem(str(*flow,"item_id"),required,loc);
  }
  active.erase(name);
 }
 public:
 explicit Cost(const Value& input):data(input),settings(input["settings"]){
  location=str(data,"location");selection=str(settings,"supplier_selection","priority");allocation=str(settings,"batch_cost_allocation","inventory_credit");resourceIncluded=settings.HasMember("operation_cost_includes_resources")&&settings["operation_cost_includes_resources"].IsBool()&&settings["operation_cost_includes_resources"].GetBool();
  for(const auto& item:data["items"].GetArray())items[str(item,"name")]=&item;
  for(const auto& op:data["operations"].GetArray())ops[str(op,"name")]=&op;
  for(const auto& r:data["resources"].GetArray())resources[str(r,"name")]=&r;
  std::set<std::pair<std::string,std::string>> links;
  for(const auto& link:data["suboperations"].GetArray()){if(num(link,"priority",1)<0)continue;auto it=ops.find(str(link,"suboperation_id"));if(it!=ops.end()&&links.insert({str(link,"operation_id"),it->first}).second){children[str(link,"operation_id")].push_back(it->second);childPriority[{str(link,"operation_id"),it->first}]=num(link,"priority",1);}}
  for(const auto& pair:ops){const auto owner=str(*pair.second,"owner_id");if(!owner.empty()&&links.insert({owner,pair.first}).second)children[owner].push_back(pair.second);}
  for(auto& pair:children)std::stable_sort(pair.second.begin(),pair.second.end(),[&](const Value* a,const Value* b){const auto priority=[&](const Value* value){auto it=childPriority.find({pair.first,str(*value,"name")});return it==childPriority.end()?num(*value,"priority",1):it->second;};return priority(a)<priority(b);});
  for(const auto& flow:data["flows"].GetArray())if(num(flow,"priority",1)>0)flows[str(flow,"operation_id")].push_back(&flow);
  for(const auto& load:data["loads"].GetArray())if(num(load,"priority",1)>0)loads[str(load,"operation_id")].push_back(&load);
  auto order=[](const Value* a,const Value* b){return num(*a,"priority",1)<num(*b,"priority",1);};
  for(auto& pair:flows)std::stable_sort(pair.second.begin(),pair.second.end(),order);
  for(auto& pair:loads)std::stable_sort(pair.second.begin(),pair.second.end(),order);
 }
 std::string run(){
  Real qty=num(data,"quantity");if(qty<=0)throw std::runtime_error("报价数量必须大于零");
  auto item=items.find(str(data,"item"));if(item==items.end())throw std::runtime_error("物料不存在");
  const auto root=str(data,"operation");if(!root.empty()){auto op=ops.find(root);if(op==ops.end())throw std::runtime_error("交付操作不存在");expand(*op->second,qty,str(data,"item"));}else expandItem(str(data,"item"),qty,location);
  Real scrapRate=missing(*item->second,"scrap_rate")?num(settings,"scrap_rate"):num(*item->second,"scrap_rate"),margin=num(settings,"margin_rate"),discountRate=num(settings,"discount_rate"),taxRate=num(settings,"tax_rate"),overheadRate=num(settings,"overhead_rate");
  if(scrapRate<0||margin<0||taxRate<0||overheadRate<0||discountRate<0||discountRate>100)throw std::runtime_error("报价费率无效");
  Real scrap=material*scrapRate/100,direct=material+scrap+resource+operation,overhead=direct*overheadRate/100,cost=direct+overhead,profit=cost*margin/100,discount=(cost+profit+transport)*discountRate/100,total=cost+profit+transport-discount,tax=total*taxRate/100;
  Real precision=num(settings,"rounding_precision",2);if(precision<0||precision>8)throw std::runtime_error("金额小数位必须介于0和8之间");Real increment=num(settings,"rounding_increment",.01L);if(increment<=0)throw std::runtime_error("金额舍入步长必须大于零");
  auto roundMoney=[&](Real n){Real step=std::max(increment,1/std::pow(Real(10),precision));Real rounded=std::floor(n/step+.5L+1e-12L)*step;if(!std::isfinite(rounded))throw std::runtime_error("报价金额超出范围");return static_cast<double>(rounded);};
  rapidjson::StringBuffer buffer;rapidjson::Writer<rapidjson::StringBuffer>w(buffer);w.StartObject();
  auto money=[&](const char* key,Real n){w.Key(key);w.Double(roundMoney(n));};
  w.Key("engine");w.String("C++ BOM and routing cost");w.Key("calculation_method");w.String("bom_routing");
  w.Key("cost_complete");w.Bool(warnings.empty());money("material_cost",material);money("scrap_cost",scrap);money("resource_cost",resource);money("operation_cost",operation);money("overhead_cost",overhead);money("transport_cost",transport);money("profit_amount",profit);money("discount_amount",discount);money("cost_total",cost+transport);money("total_cost",total);money("tax_amount",tax);money("total_with_tax",total+tax);money("unit_price",total/qty);money("batch_inventory_value",surplus);
  w.Key("tax_rate");w.Double(static_cast<double>(taxRate));w.Key("profit_margin_applied");w.Double(static_cast<double>(margin));w.Key("discount_applied");w.Double(static_cast<double>(discountRate));
  auto breakdown=[&](const char* key,const std::map<std::string,Real>& m){w.Key(key);w.StartObject();for(const auto& p:m){w.Key(p.first.c_str());w.Double(roundMoney(p.second));}w.EndObject();};
  breakdown("material_breakdown",materialBD);breakdown("resource_breakdown",resourceBD);breakdown("operation_breakdown",operationBD);breakdown("transport_breakdown",transportBD);
  w.Key("quote_warnings");w.StartArray();for(const auto& message:warnings)w.String(message.c_str());w.EndArray();w.EndObject();return buffer.GetString();
 }
};
std::string aggregatePrices(const Value& data){
 if(!data.HasMember("lines")||!data["lines"].IsArray()||data["lines"].Empty()||data["lines"].Size()>50)throw std::runtime_error("报价明细必须为1至50行");
 const std::vector<std::string> fields={"material_cost","scrap_cost","resource_cost","operation_cost","overhead_cost","transport_cost","profit_amount","discount_amount","cost_total","total_cost","tax_amount","total_with_tax","batch_inventory_value"};
 std::map<std::string,Real> totals;std::vector<std::string> warnings;bool complete=true;
 for(const auto& line:data["lines"].GetArray()){
  if(!line.IsObject()||!line.HasMember("price")||!line["price"].IsObject())throw std::runtime_error("报价明细金额无效");
  const auto& price=line["price"];
  if(missing(price,"total_cost")||missing(price,"total_with_tax"))throw std::runtime_error("存在尚未计算金额的明细");
  for(const auto& field:fields)totals[field]+=num(price,field.c_str());
  if(!price.HasMember("cost_complete")||!price["cost_complete"].IsBool()||!price["cost_complete"].GetBool())complete=false;
  if(price.HasMember("quote_warnings")&&price["quote_warnings"].IsArray())for(const auto& warning:price["quote_warnings"].GetArray())if(warning.IsString())warnings.push_back(str(line,"name")+"："+warning.GetString());
 }
 Real precision=num(data,"rounding_precision",2);if(precision<0||precision>8)throw std::runtime_error("金额小数位无效");const Real scale=std::pow(Real(10),precision);
 rapidjson::StringBuffer buffer;rapidjson::Writer<rapidjson::StringBuffer>w(buffer);w.StartObject();
 w.Key("engine");w.String("C++ multi-line quotation");w.Key("calculation_method");w.String("bom_routing");w.Key("cost_complete");w.Bool(complete);w.Key("line_count");w.Uint(data["lines"].Size());
 for(const auto& pair:totals){Real amount=std::round(pair.second*scale)/scale;if(!std::isfinite(amount))throw std::runtime_error("合计金额超出范围");w.Key(pair.first.c_str());w.Double(static_cast<double>(amount));}
 w.Key("quote_warnings");w.StartArray();for(const auto& warning:warnings)w.String(warning.c_str());w.EndArray();w.EndObject();return buffer.GetString();
}
#include "similarity.h"
int main(){try{std::string input((std::istreambuf_iterator<char>(std::cin)),{});rapidjson::Document data;data.Parse(input.c_str());if(data.HasParseError()||!data.IsObject())throw std::runtime_error("报价输入格式无效");if(str(data,"action")=="similar_orders"){std::cout<<calibrateSimilar(data)<<std::endl;return 0;}if(str(data,"action")=="aggregate"){std::cout<<aggregatePrices(data)<<std::endl;return 0;}for(const char* key:{"settings","items","operations","resources","suboperations","flows","loads","suppliers"})if(!data.HasMember(key))throw std::runtime_error("报价数据不完整");std::cout<<Cost(data).run()<<std::endl;return 0;}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}}
