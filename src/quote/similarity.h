// Similar-order commercial calibration. All scoring and monetary math lives here.
#include <ctime>
#include <iomanip>
#include <sstream>

static Real quoteDay(const std::string& value) {
  std::tm date = {};
  std::istringstream stream(value.substr(0, 10));
  stream >> std::get_time(&date, "%Y-%m-%d");
  if (stream.fail()) throw std::runtime_error("历史报价日期格式无效");
  return static_cast<Real>(timegm(&date)) / 86400;
}
static bool quoteTrue(const Value& value, const char* key) {
  return value.HasMember(key) && value[key].IsBool() && value[key].GetBool();
}
static Real quoteMedian(std::vector<Real> values) {
  std::sort(values.begin(), values.end());
  const size_t n = values.size();
  return n % 2 ? values[n/2] : (values[n/2-1]+values[n/2])/2;
}
static std::string calibrateSimilar(const Value& data) {
  if (!data.HasMember("base") || !data["base"].IsObject() ||
      !data.HasMember("samples") || !data["samples"].IsArray() ||
      !data.HasMember("policy") || !data["policy"].IsObject())
    throw std::runtime_error("相似订单修正输入不完整");
  const auto& base = data["base"];
  const auto& policy = data["policy"];
  if (!base.HasMember("price") || !base["price"].IsObject() || !base.HasMember("input") || !base["input"].IsObject() || !base["input"].HasMember("settings") || !base["input"]["settings"].IsObject() || !base["input"].HasMember("quote_context"))
    throw std::runtime_error("请先生成当前BOM报价");
  const auto& original = base["price"];
  const auto& input = base["input"];
  const auto& settings = input["settings"];
  const Real qty = num(input,"quantity"), net = num(original,"total_cost"), cost = num(original,"cost_total");
  if (qty <= 0 || net <= 0 || cost <= 0 || !quoteTrue(original,"cost_complete") ||
      str(original,"calculation_method") != "bom_routing")
    throw std::runtime_error("当前报价成本不完整或金额无效，请先重新报价");
  const Real minSamples = num(policy,"min_samples",3), maxSamples = num(policy,"max_samples",20);
  const Real maxAge = num(policy,"max_age_days",730), maxQtyRatio = num(policy,"max_quantity_ratio",4);
  const Real maxAdjustment = num(policy,"max_adjustment_pct",15)/100;
  if (minSamples != std::floor(minSamples) || maxSamples != std::floor(maxSamples) || minSamples < 3 || maxSamples < minSamples || maxSamples > 100 || maxAge <= 0 ||
      maxQtyRatio <= 1 || maxAdjustment <= 0 || maxAdjustment > .5L)
    throw std::runtime_error("相似订单修正参数无效");
  const Real today = quoteDay(str(data,"as_of"));
  struct Match { const Value* sample; Real ratio, score, quantitySimilarity, costSimilarity, recency; bool customer, location; };
  std::vector<Match> matches;
  std::set<std::string> orders;
  for (const auto& sample : data["samples"].GetArray()) {
    if (!sample.IsObject() || str(sample,"status") != "confirmed" ||
        str(sample,"quote_id") == str(base,"quote_id") || !sample.HasMember("price") ||
        !sample.HasMember("input") || !sample["input"].IsObject() || !sample["price"].IsObject()) continue;
    const auto& price = sample["price"];
    const auto& historical = sample["input"];
    if (!historical.HasMember("settings") || !historical["settings"].IsObject() || !historical.HasMember("quote_context") || !historical["quote_context"].IsObject()) continue;
    const auto& rules = historical["settings"];
    const auto& context = historical["quote_context"];
    if (!quoteTrue(price,"cost_complete") || str(price,"calculation_method") != "bom_routing" ||
        historical.HasMember("referenced_snapshot_id") || price.HasMember("adjustment_method") ||
        price.HasMember("referenced_snapshot_id") ||
        str(historical,"item") != str(input,"item") ||
        str(historical,"operation") != str(input,"operation") ||
        str(rules,"batch_cost_allocation","inventory_credit") != str(settings,"batch_cost_allocation","inventory_credit") ||
        quoteTrue(rules,"operation_cost_includes_resources") != quoteTrue(settings,"operation_cost_includes_resources")) continue;
    Real amount, historicalCost, count, age;
    try {
      amount = num(price,"total_cost"); historicalCost = num(price,"cost_total");
      count = num(historical,"quantity"); age = today - quoteDay(str(sample,"at"));
    } catch (const std::exception&) { continue; }
    if (amount <= 0 || historicalCost <= 0 || count <= 0 || age < 0 || age > maxAge) continue;
    const Real distance = std::abs(std::log(count/qty));
    const Real costRatio = (historicalCost/count)/(cost/qty);
    if (distance > std::log(maxQtyRatio)+1e-12L || costRatio < .5L || costRatio > 2) continue;
    if (!orders.insert(str(sample,"quote_id")).second) continue;
    const bool sameCustomer = str(context,"customer") == str(input["quote_context"],"customer");
    const bool sameLocation = str(historical,"location") == str(input,"location");
    const Real quantitySimilarity = std::exp(-distance), costSimilarity = std::exp(-std::abs(std::log(costRatio)));
    const Real recency = std::exp(-age/365);
    const Real score = .40L*quantitySimilarity + .20L*(sameCustomer ? 1 : .5L) +
        .10L*(sameLocation ? 1 : .6L) + .15L*recency + .15L*costSimilarity;
    matches.push_back({&sample,amount/historicalCost,score,quantitySimilarity,costSimilarity,recency,sameCustomer,sameLocation});
  }
  const size_t comparableCount = matches.size();
  if (!matches.empty()) {
    std::vector<Real> ratios, deviations;
    for (const auto& match: matches) ratios.push_back(match.ratio);
    const Real center = quoteMedian(ratios);
    for (Real ratio: ratios) deviations.push_back(std::abs(ratio-center));
    const Real threshold = std::max(3*quoteMedian(deviations), center*.25L);
    matches.erase(std::remove_if(matches.begin(),matches.end(),[&](const Match& match){return std::abs(match.ratio-center)>threshold;}),matches.end());
  }
  const size_t outliers = comparableCount-matches.size();
  std::stable_sort(matches.begin(),matches.end(),[](const Match& a,const Match& b){return a.score>b.score;});
  if (matches.size() > static_cast<size_t>(maxSamples)) matches.resize(static_cast<size_t>(maxSamples));
  const bool enough = matches.size() >= static_cast<size_t>(minSamples);
  Real weights=0, weightedRatio=0;
  for (const auto& match: matches) { weights+=match.score; weightedRatio+=match.score*match.ratio; }
  const Real targetRatio = weights > 0 ? weightedRatio/weights : 1;
  Real precision=num(settings,"rounding_precision",2), increment=num(settings,"rounding_increment",.01L);
  if (precision<0 || precision>8 || increment<=0) throw std::runtime_error("金额舍入参数无效");
  const Real step=std::max(increment,1/std::pow(Real(10),precision));
  auto rounded=[&](Real value){Real result=std::floor(value/step+.5L+1e-12L)*step;if(!std::isfinite(result))throw std::runtime_error("修正金额超出范围");return result;};
  const Real lower=std::ceil(std::max(cost,net*(1-maxAdjustment))/step-1e-10L)*step;
  const Real upper=std::floor(net*(1+maxAdjustment)/step+1e-10L)*step;
  const bool available=enough && lower<=upper;
  const Real rawTarget=cost*targetRatio;
  const Real suggested=available ? std::max(lower,std::min(upper,rounded(rawTarget))) : net;
  rapidjson::Document output; output.SetObject(); auto& allocator=output.GetAllocator();
  auto number=[&](const char* key,Real value){output.AddMember(rapidjson::StringRef(key),static_cast<double>(value),allocator);};
  output.AddMember("available",available,allocator);
  output.AddMember("engine","C++ similar orders v1",allocator);
  output.AddMember("method","cost_normalized_weighted_markup",allocator);
  output.AddMember("reason",rapidjson::Value(available ? "已自动匹配相似订单并生成修正建议" : !enough ? "相似的已确认订单不足，保留当前报价" : "当前报价低于成本且超出自动修正范围，请核准基础报价",allocator),allocator);
  number("sample_count",matches.size()); number("comparable_count",comparableCount); number("outlier_count",outliers);
  number("minimum_samples",minSamples); number("max_adjustment_pct",maxAdjustment*100);
  number("baseline_total",net); number("before_total",num(base,"current_total",net)); number("suggested_total",suggested); number("adjustment_amount",rounded(suggested-num(base,"current_total",net)));
  number("adjustment_pct",(suggested/net-1)*100); number("weighted_markup",targetRatio);
  output.AddMember("limited",available && (rawTarget<lower || rawTarget>upper),allocator);
  rapidjson::Value evidence(rapidjson::kArrayType);
  for (const auto& match: matches) {
    const auto& sample=*match.sample;
    rapidjson::Value row(rapidjson::kObjectType);
    for (const char* key: {"id","quote_id","name","at"}) row.AddMember(rapidjson::StringRef(key),rapidjson::Value(str(sample,key).c_str(),allocator),allocator);
    auto metric=[&](const char* key,Real value){row.AddMember(rapidjson::StringRef(key),static_cast<double>(value),allocator);};
    metric("quantity",num(sample["input"],"quantity")); metric("net_total",num(sample["price"],"total_cost"));
    metric("score",match.score); metric("weight",match.score/weights);
    metric("quantity_similarity",match.quantitySimilarity); metric("cost_similarity",match.costSimilarity); metric("recency",match.recency);
    metric("markup",match.ratio); row.AddMember("same_customer",match.customer,allocator); row.AddMember("same_location",match.location,allocator);
    evidence.PushBack(row,allocator);
  }
  output.AddMember("samples",evidence,allocator);
  rapidjson::Value price; price.CopyFrom(original,allocator);
  if (available) {
    auto money=[&](const char* key,Real value){const double result=static_cast<double>(rounded(value));if(price.HasMember(key))price[key].SetDouble(result);else price.AddMember(rapidjson::StringRef(key),result,allocator);};
    const Real discountRate=num(original,"discount_applied")/100, taxRate=num(original,"tax_rate")/100;
    if (discountRate<0 || discountRate>=1 || taxRate<0) throw std::runtime_error("当前报价税率或折扣无效");
    const Real beforeDiscount=suggested/(1-discountRate), profit=beforeDiscount-cost;
    money("total_cost",suggested); money("profit_amount",profit); money("discount_amount",beforeDiscount-suggested);
    money("tax_amount",suggested*taxRate); money("total_with_tax",suggested+rounded(suggested*taxRate)); money("unit_price",suggested/qty);
    const Real productionCost=cost-num(original,"transport_cost");
    if (price.HasMember("profit_margin_applied"))price["profit_margin_applied"].SetDouble(static_cast<double>(productionCost>0?profit/productionCost*100:0));
    if(price.HasMember("adjustment_method"))price["adjustment_method"].SetString("similar_orders",allocator);else price.AddMember("adjustment_method","similar_orders",allocator);
  }
  output.AddMember("price",price,allocator);
  rapidjson::StringBuffer buffer;rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);output.Accept(writer);return buffer.GetString();
}
