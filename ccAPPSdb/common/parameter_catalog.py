"""Business labels for stable parameter keys; engine identifiers remain unchanged."""

GROUPS = {
    "all": "全部参数",
    "quote": "智能报价",
    "forecast": "需求预测",
    "inventory": "库存管理",
    "distribution": "供应链计划",
    "supply": "生产计划",
    "schedule": "排产调度",
}
BUILTIN_DEFAULTS = {
    "plan.allow_qty_change": {
        "value": "false",
        "description": "默认关闭，保留非目标订单的计划编号和数量。开启后 FAS/MRP 可以重建建议计划。",
    },
}
LABELS = {
    "assistant.workspace.enabled_features": "场景启用功能",
    "currentdate": "当前计划日期",
    "last_currentdate": "最近计划执行日期",
    "currency": "币种显示",
    "date_format": "日期显示格式",
    "display_time": "显示时分秒",
    "excel_duration_in_days": "Excel时长使用天",
    "import_skips_audit_log": "导入时跳过审计日志",
    "loading_time_units": "资源负荷显示单位",
    "NewStyleOrderEditing": "启用新版计划编辑",
    "archive.duration": "历史归档保留天数",
    "archive.frequency": "历史归档频率",
    "allowsplits": "允许订单拆单",
    "WIP.consume_capacity": "在制订单占用产能",
    "WIP.consume_material": "在制订单消耗物料",
    "COMPLETED.consume_material": "已完成订单消耗物料",
    "plan.solver": "供应计划算法",
    "plan.scheduler": "排产调度算法",
    "plan.calendar": "计划对齐日历",
    "plan.loglevel": "供应计划日志级别",
    "plan.webservice": "启用计划后台服务",
    "plan.planSafetyStockFirst": "优先补足安全库存",
    "plan.rotateResources": "均衡分配备选资源",
    "plan.administrativeLeadtime": "管理提前期",
    "plan.autoFenceOperations": "自动设置工序冻结期",
    "plan.deliveryDuration": "交付作业时长",
    "plan.fixBrokenSupplyPath": "自动修复断开的供应路径",
    "plan.individualPoolResources": "使用资源池独立成员",
    "plan.minimumdelay": "最小重排延迟",
    "plan.move_approved_early": "允许已批准订单提前",
    "plan.allow_qty_change": "允许重调度变更建议计划",
    "fas.lot_split": "FAS允许拆分批次",
    "cp.objective_method": "CP求解目标(throughput/weighted/lexicographic)",
    "cp.planning_mode": "CP规划窗口(由objective推导)",
    "cp.first_day_min_orders": "首日按期单数下限",
    "cp.throughput_objective": "短期排程目标",
    "ga.objective_profile": "GA优化目标组合",
    "ga.population": "遗传算法种群规模",
    "ga.generations": "遗传算法最大迭代代数",
    "ga.time_limit_seconds": "遗传算法求解时限（秒）",
    "ga.stage2_solutions": "GA第二阶段精修方案数",
    "ga.enable_vns": "遗传算法追加邻域搜索",
    "distribution.fair_share": "短缺时按比例分配",
    "distribution.rebalance": "启用库存再平衡",
    "distribution.rebalancing_burnout_threshold": "旧覆盖天数阈值（已停用）",
    "distribution.rebalancing_part_cost_threshold": "再平衡最低物料单价",
    "distribution.rebalancing_total_cost_threshold": "再平衡最低调拨货值",
    "inventoryplanning.bom_horizon_days": "原料BOM需求统计天数",
    "inventoryplanning.calendar": "库存目标计算日历",
    "inventoryplanning.fixed_order_cost": "每次订货固定成本",
    "inventoryplanning.plan_horizon_days": "库存计划展望天数",
    "inventoryplanning.history_days": "历史需求统计天数",
    "inventoryplanning.holding_cost": "库存持有成本率",
    "inventoryplanning.horizon_end": "库存目标未来计算天数",
    "inventoryplanning.horizon_start": "库存目标历史计算天数",
    "inventoryplanning.leadtime_days": "默认补货提前期（天）",
    "inventoryplanning.loglevel": "库存计算日志级别",
    "inventoryplanning.max_cover_days": "安全库存最大覆盖天数",
    "inventoryplanning.min_cover_days": "安全库存最小覆盖天数",
    "inventoryplanning.raw_demand_source": "原料需求估算来源",
    "inventoryplanning.demand_mode": "订单与预测使用模式",
    "inventoryplanning.order_coverage_days": "订单充足判断覆盖天数",
    "inventoryplanning.order_volume_ratio": "订单量达标比例（%）",
    "inventoryplanning.order_check_days": "订单充足检查区间（天）",
    "inventoryplanning.service_level": "目标服务水平（%）",
    "inventoryplanning.service_level_on_average_inventory": "按平均库存估计服务水平",
    "quote.supplier_selection": "报价供应商选择方式",
    "quote.batch_cost_allocation": "报价批量成本分摊方式",
    "quote.material_scrap_rate": "默认材料损耗率（%）",
    "quote.overhead_rate": "间接费用率（%）",
    "quote.profit_margin": "默认利润加成率（%）",
    "quote.tax_rate": "报价税率（%）",
    "quote.rounding_precision": "金额保留小数位",
    "quote.rounding_increment": "金额舍入步长",
    "quote.operation_cost_includes_resources": "工艺成本已包含资源费",
    "quote.validity_days": "报价有效天数",
    "quote.similarity_min_samples": "历史修正最少样本数",
    "quote.similarity_max_samples": "历史修正最多样本数",
    "quote.similarity_max_age_days": "历史修正样本最长账龄（天）",
    "quote.similarity_max_quantity_ratio": "历史修正最大数量比",
    "quote.similarity_max_adjustment_pct": "历史修正最大调整幅度（%）",
    "forecast.calendar": "预测时间桶日历",
    "forecast.loglevel": "预测计算日志级别",
    "forecast.DeadAfterInactivity": "无需求后停止预测的天数",
    "forecast.DueWithinBucket": "预测需求在时间桶内的日期",
    "forecast.Horizon_future": "未来预测天数",
    "forecast.Horizon_history": "历史需求取数天数",
    "forecast.Iterations": "预测参数调优迭代次数",
    "forecast.MovingAverage_order": "移动平均窗口数",
    "forecast.Net_CustomerThenItemHierarchy": "净算优先匹配客户层级",
    "forecast.Net_IgnoreLocation": "净算忽略订单地点",
    "forecast.Net_MatchUsingDeliveryOperation": "净算匹配交付操作",
    "forecast.Net_NetEarly": "预测净算提前窗口（天）",
    "forecast.Net_NetLate": "预测净算延后窗口（天）",
    "forecast.Net_PastDemand": "净算考虑历史订单",
    "forecast.Outlier_maxDeviation": "异常需求标准差倍数",
    "forecast.Skip": "预测初始化跳过桶数",
    "forecast.SmapeAlfa": "预测误差时间权重",
    "forecast.populateForecastTable": "自动补充预测记录",
    "metrics.demand_window": "需求指标统计窗口",
    "odoo.allowSharedOwnership": "ERP允许共享数据归属",
    "odoo.calendar": "ERP工作日历",
    "odoo.company": "ERP公司名称",
    "odoo.db": "ERP数据库名称",
    "odoo.delta": "ERP增量同步范围",
    "odoo.loglevel": "ERP同步日志级别",
    "odoo.password": "ERP连接密码",
    "odoo.singlecompany": "ERP单公司模式",
    "odoo.url": "ERP服务器地址",
    "odoo.user": "ERP连接用户名",
}
METHODS = {
    "Croston": "间歇需求",
    "DoubleExponential": "双指数平滑",
    "SingleExponential": "单指数平滑",
    "Seasonal": "季节性预测",
}
SUFFIXES = {
    "initialAlfa": "初始α",
    "maxAlfa": "最大α",
    "minAlfa": "最小α",
    "initialBeta": "初始β",
    "maxBeta": "最大β",
    "minBeta": "最小β",
    "initialGamma": "初始γ",
    "maxGamma": "最大γ",
    "minGamma": "最小γ",
    "dampenTrend": "趋势阻尼系数",
    "gamma": "季节平滑系数γ",
    "minIntermittence": "最小零需求比例",
    "maxAutocorrelation": "最大自相关系数",
    "minAutocorrelation": "最小自相关系数",
    "maxPeriod": "最大季节周期",
    "minPeriod": "最小季节周期",
}


def parameter_group(name):
    if name.startswith("forecast."):
        return "forecast"
    if name.startswith(
        ("inventoryplanning.", "inventory.", "safetystock.")
    ):
        return "inventory"
    if name.startswith("quote."):
        return "quote"
    if name in ("plan.scheduler", "loading_time_units") or name.startswith(
        ("cp.", "ga.", "schedule.")
    ):
        return "schedule"
    if name == "plan.webservice":
        return "common"
    if name.startswith("distribution."):
        return "distribution"
    if (
        name.startswith(
            ("plan.", "fas.", "mrp.", "WIP.", "COMPLETED.")
        )
        or name == "allowsplits"
    ):
        return "supply"
    return "common"


def parameter_label(name):
    if name in LABELS:
        return LABELS[name]
    if name.startswith("forecast."):
        method, separator, suffix = name[9:].partition("_")
        if separator and method in METHODS and suffix in SUFFIXES:
            return METHODS[method] + " · " + SUFFIXES[suffix]
    return name


FORECAST_SECTIONS = [
    ("基础与预测范围", ["calendar", "Horizon_future", "Horizon_history", "populateForecastTable", "DueWithinBucket"]),
    ("订单抵扣", ["runnetting", "Net_NetEarly", "Net_NetLate", "Net_PastDemand", "Net_IgnoreLocation", "Net_CustomerThenItemHierarchy", "Net_MatchUsingDeliveryOperation"]),
    ("需求清洗与误差", ["DeadAfterInactivity", "Outlier_maxDeviation", "Skip", "SmapeAlfa"]),
    ("模型调优", ["MovingAverage_order", "Iterations"]),
]

PARAMETER_SECTIONS = {
    "quote": [
        ("成本与计价", ["quote.supplier_selection", "quote.batch_cost_allocation", "quote.operation_cost_includes_resources", "quote.material_scrap_rate", "quote.overhead_rate"]),
        ("利润与税费", ["quote.profit_margin", "quote.tax_rate"]),
        ("金额与有效期", ["quote.rounding_precision", "quote.rounding_increment", "quote.validity_days"]),
        ("历史相似订单修正", ["quote.similarity_min_samples", "quote.similarity_max_samples", "quote.similarity_max_age_days", "quote.similarity_max_quantity_ratio", "quote.similarity_max_adjustment_pct"]),
    ],
    "inventory": [
        ("订单与预测选择", ["inventoryplanning.demand_mode", "inventoryplanning.order_coverage_days", "inventoryplanning.order_volume_ratio", "inventoryplanning.order_check_days"]),
        ("服务水平与库存保护", ["inventoryplanning.service_level", "inventoryplanning.leadtime_days", "inventoryplanning.min_cover_days", "inventoryplanning.max_cover_days", "inventoryplanning.service_level_on_average_inventory"]),
        ("需求来源与统计范围", ["inventoryplanning.raw_demand_source", "inventoryplanning.history_days", "inventoryplanning.bom_horizon_days"]),
        ("计算日历与范围", ["inventoryplanning.plan_horizon_days", "inventoryplanning.calendar", "inventoryplanning.horizon_end", "inventoryplanning.horizon_start"]),
        ("订货与持有成本", ["inventoryplanning.fixed_order_cost", "inventoryplanning.holding_cost"]),
        ("诊断日志", ["inventoryplanning.loglevel"]),
    ],
    "distribution": [
        ("短缺分配与供应路径", ["distribution.fair_share"]),
        ("库存再平衡", ["distribution.rebalance", "distribution.rebalancing_part_cost_threshold", "distribution.rebalancing_total_cost_threshold"]),
        ("已停用配置", ["distribution.rebalancing_burnout_threshold"]),
    ],
    "supply": [
        ("算法与计划日历", ["plan.solver", "plan.calendar"]),
        ("库存与在制订单", ["plan.planSafetyStockFirst", "WIP.consume_material", "WIP.consume_capacity", "COMPLETED.consume_material"]),
        ("交期与冻结控制", ["plan.administrativeLeadtime", "plan.autoFenceOperations", "plan.deliveryDuration", "plan.minimumdelay", "plan.move_approved_early"]),
        ("重调度保护", ["plan.allow_qty_change"]),
        ("短缺分配与供应路径", ["distribution.fair_share", "plan.fixBrokenSupplyPath"]),
        ("库存再平衡", ["distribution.rebalance", "distribution.rebalancing_part_cost_threshold", "distribution.rebalancing_total_cost_threshold"]),
        ("资源与批次调优", ["allowsplits", "fas.lot_split", "plan.rotateResources", "plan.individualPoolResources"]),
        ("诊断日志", ["plan.loglevel"]),
        ("已停用配置", ["distribution.rebalancing_burnout_threshold"]),
    ],
    "schedule": [
        ("排产算法", ["plan.scheduler"]),
        ("约束求解目标", ["cp.objective_method", "cp.planning_mode", "cp.throughput_objective", "cp.first_day_min_orders"]),
        ("遗传算法调优", ["ga.objective_profile", "ga.population", "ga.generations", "ga.time_limit_seconds", "ga.enable_vns", "ga.stage2_solutions"]),
        ("负荷显示", ["loading_time_units"]),
    ],
    "common": [
        ("计划日期", ["currentdate", "last_currentdate"]),
        ("界面与显示", ["currency", "date_format", "display_time", "loading_time_units", "NewStyleOrderEditing"]),
        ("导入与导出", ["excel_duration_in_days", "import_skips_audit_log"]),
        ("运行与指标", ["plan.webservice", "metrics.demand_window"]),
        ("历史归档", ["archive.frequency", "archive.duration"]),
        ("外部系统连接", ["odoo.url", "odoo.db", "odoo.company", "odoo.singlecompany", "odoo.user", "odoo.password", "odoo.calendar", "odoo.delta", "odoo.allowSharedOwnership", "odoo.loglevel"]),
    ],
}


def parameter_section_order(name):
    if name.startswith("forecast."):
        suffix = name[9:]
        for section_index, (section, keys) in enumerate(FORECAST_SECTIONS):
            if suffix in keys:
                return section, 10000 + section_index * 100 + keys.index(suffix)
        for index, (method, label) in enumerate(METHODS.items()):
            if suffix.startswith(method + "_"):
                return label + "模型", 10400 + index * 100
        return "诊断与其他", 10900
    group = parameter_group(name)
    base = {"quote": 0, "forecast": 10000, "inventory": 20000,
            "distribution": 25000, "supply": 30000, "schedule": 40000, "common": 50000}[group]
    for section_index, (section, keys) in enumerate(PARAMETER_SECTIONS.get(group, [])):
        if name in keys:
            return section, base + section_index * 100 + keys.index(name)
    for prefix, section, rank in [
        ("cp.", "约束求解调优", 150),
        ("ga.", "遗传算法调优", 250),
    ]:
        if name.startswith(prefix):
            return section, base + rank
    return "其他配置", base + 950


def parameter_queryset(request):
    from django.db.models import Case, When, Value, TextField, IntegerField, F
    from django.http import Http404
    from .models import Parameter

    for name, defaults in BUILTIN_DEFAULTS.items():
        Parameter.objects.using(request.database).get_or_create(
            name=name, defaults=defaults
        )
    group = request.GET.get("group", "all")
    if group not in GROUPS:
        raise Http404("未知参数分组")
    names = list(
        Parameter.objects.using(request.database).values_list("name", flat=True)
    )
    # Historical scenarios can retain the retired option in the database.
    query = Parameter.objects.exclude(name="distribution.bom_mode")
    if group != "all":
        query = query.filter(
            name__in=[name for name in names if parameter_group(name) == group]
        )
    return query.annotate(
        parameter_section=Case(
            *[When(name=name, then=Value(parameter_section_order(name)[0])) for name in names],
            default=Value("通用设置"), output_field=TextField(),
        ),
        parameter_priority=Case(
            *[When(name=name, then=Value(parameter_section_order(name)[1])) for name in names],
            default=Value(1000), output_field=IntegerField(),
        ),
        display_name=Case(
            *[When(name=name, then=Value(parameter_label(name))) for name in names],
            default=F("name"),
            output_field=TextField(),
        ),
        parameter_group=Case(
            *[
                When(
                    name=name, then=Value(GROUPS.get(parameter_group(name), "通用设置"))
                )
                for name in names
            ],
            default=Value("通用设置"),
            output_field=TextField(),
        ),
    )
