"""已接入当前报价流程的场景级默认参数。费率采用百分数形式。"""

DEFAULT_PARAMETERS = {
    'quote.supplier_selection': ('priority', '按供应优先级选择供应商，也可选择采购单价与运输单价合计最低的供应商。'),
    'quote.batch_cost_allocation': ('inventory_credit', '默认仅将本次需求数量计入报价，多余批量作为剩余库存；也可将整批成本计入本次报价。'),
    'quote.material_scrap_rate': ('0', '物料未维护损耗率时使用的默认材料损耗率；例如5表示百分之五。'),
    'quote.overhead_rate': ('0', '在直接成本基础上计提的间接费用率；例如10表示百分之十。'),
    'quote.profit_margin': ('0', '客户未维护利润加成率时使用的默认成本加成率；例如20表示在成本上加价百分之二十。'),
    'quote.tax_rate': ('0', '未税报价计算税额时使用的税率；例如13表示百分之十三。'),
    'quote.rounding_precision': ('2', '报价金额保留的小数位数，允许0至8位，默认2位。'),
    'quote.rounding_increment': ('0.01', '报价金额的舍入步长，必须大于零，默认按分舍入。'),
    'quote.operation_cost_includes_resources': ('false', '开启表示工艺成本已经包含资源费用，报价不再重复计入资源费；默认关闭。'),
    'quote.validity_days': ('30', '从本次报价生成日期起计算报价有效期，单位为天，默认30天。'),
    'quote.similarity_min_samples': ('3', '历史修正所需的最少独立已确认报价样本数，默认3个。'),
    'quote.similarity_max_samples': ('20', '历史修正最多选取的相似报价样本数，默认20个。'),
    'quote.similarity_max_age_days': ('730', '历史修正允许使用的最长样本账龄，单位为天，范围1至3650天，默认730天。'),
    'quote.similarity_max_quantity_ratio': ('4', '历史样本与当前订单数量的最大倍数差异，默认4倍。'),
    'quote.similarity_max_adjustment_pct': ('15', '历史修正相对当前报价允许的最大上下调整百分比，默认15表示百分之十五。'),
}


def ensure_parameters(model, database):
    """仅补充缺失行，保留已有值和说明。"""
    created = []
    for name, (value, description) in DEFAULT_PARAMETERS.items():
        _, added = model.objects.using(database).get_or_create(
            name=name, defaults={'value': value, 'description': description}
        )
        if added:
            created.append(name)
    return created
