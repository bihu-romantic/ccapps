"""Shared persisted MCP tool policy for the admin UI and MCP server."""

import json
import os
import tempfile
from pathlib import Path

if __package__:
    from .agent_profiles import profile_tools
else:
    from agent_profiles import profile_tools

TOOLS = [
    ("forecast_agent", "需求预测概览", "需求预测", "职责说明与推荐工具流"),
    ("inventory_agent", "库存管理概览", "库存管理", "职责说明与推荐工具流"),
    ("distribution_agent", "供应链计划概览", "供应链计划", "职责说明与推荐工具流"),
    ("supply_agent", "生产计划概览", "生产计划", "职责说明与推荐工具流"),
    ("schedule_agent", "排产调度概览", "排产调度", "职责说明与推荐工具流"),
    ("quotation_agent", "报价概览", "报价", "职责说明与推荐工具流"),
    ("open_forecast_workspace", "打开预测工作区", "需求预测", "登录后进入预测 workspace"),
    ("get_forecast_inputs", "读取预测输入", "需求预测", "当前预测输入与上游样本"),
    ("get_forecast", "读取预测结果", "需求预测", "当前有效预测结果样本"),
    ("submit_forecast", "提交预测", "需求预测", "生成/刷新需求预测"),
    ("get_forecast_task", "预测任务进度", "需求预测", "查询预测相关任务状态"),
    ("open_inventory_workspace", "打开库存工作区", "库存管理", "登录后进入库存 workspace"),
    ("get_inventory_inputs", "读取库存输入", "库存管理", "当前库存输入与上游样本"),
    ("get_inventory", "读取库存结果", "库存管理", "当前有效库存结果样本"),
    ("submit_inventory", "提交库存", "库存管理", "生成/刷新库存计划"),
    ("get_inventory_task", "库存任务进度", "库存管理", "查询库存相关任务状态"),
    ("open_distribution_workspace", "打开供应链计划工作区", "供应链计划", "登录后进入供应链计划 workspace"),
    ("get_distribution_inputs", "读取供应链计划输入", "供应链计划", "当前供应链计划输入与上游样本"),
    ("get_distribution", "读取供应链计划结果", "供应链计划", "当前有效供应链计划结果样本"),
    ("submit_distribution", "提交供应链计划", "供应链计划", "生成/刷新供应链计划"),
    ("get_distribution_task", "供应链计划任务进度", "供应链计划", "查询供应链计划相关任务状态"),
    ("open_supply_workspace", "打开生产计划工作区", "生产计划", "登录后进入供应 workspace"),
    ("get_supply_inputs", "读取生产计划输入", "生产计划", "当前供应输入与上游样本"),
    ("get_supply", "读取生产计划结果", "生产计划", "当前有效供应结果样本"),
    ("submit_supply", "提交生产计划", "生产计划", "生成/刷新生产计划"),
    ("get_supply_task", "生产计划任务进度", "生产计划", "查询供应相关任务状态"),
    ("open_schedule_workspace", "打开排产工作区", "排产调度", "登录后进入排产 workspace"),
    ("get_schedule_inputs", "读取排产输入", "排产调度", "当前排产输入与上游样本"),
    ("get_schedule", "读取排产结果", "排产调度", "当前有效排产结果样本"),
    ("submit_schedule", "提交排产", "排产调度", "生成/刷新排产计划"),
    ("get_schedule_task", "排产任务进度", "排产调度", "查询排产相关任务状态"),
    ("open_quote_workspace", "打开报价工作区", "报价", "登录后进入报价 workspace"),
    ("list_quote_orders", "列出报价订单", "报价", "询价单与金额摘要"),
    ("get_quote", "读取单笔报价", "报价", "含成本分项明细"),
    ("batch_quote", "批量计价", "报价", "重算待报价订单金额"),
    ("confirm_quote", "确认报价", "报价", "确认当前报价版本"),
    ("get_quote_task", "报价任务进度", "报价", "查询报价相关任务状态"),
    (
        "open_business_dashboard",
        "打开业务看板",
        "总览导航",
        "总览只打开业务总览；综合业务可按 operation 打开业务工作区",
    ),
    ("list_business_operations", "查询功能列表", "数据查询", "查询五类功能及依赖关系"),
    ("get_operation_inputs", "读取业务输入", "数据查询", "总览：查询当前功能和上游数据"),
    ("get_operation_results", "读取业务结果", "数据查询", "总览：查询结果样本和看板地址"),
    ("get_business_task", "查询任务进度", "数据查询", "总览：读取任务状态和错误信息"),
    (
        "submit_business_operation",
        "提交业务任务",
        "执行操作",
        "总览外保留：按 operation 提交（业务智能体请用各自 submit_*）",
    ),
]
NAMES = {row[0] for row in TOOLS}


def config_path():
    return Path(
        os.environ.get("MCP_TOOL_CONFIG_FILE", "~/.config/ccapps/mcp_tools.json")
    ).expanduser()


def enabled_tools():
    path = config_path()
    if not path.exists():
        selected = set(NAMES)
    else:
        try:
            data = json.loads(path.read_text())
            selected = data["enabled_tools"]
            if not isinstance(selected, list) or any(
                not isinstance(name, str) or name not in NAMES for name in selected
            ):
                raise ValueError("无效的工具配置")
            selected = set(selected)
        except (ValueError, KeyError, TypeError):
            raise ValueError("MCP工具配置文件无效，请由管理员重新保存")
    # Optional per-agent split: MCP_AGENT_PROFILE=overview|quote|forecast|...
    scoped = profile_tools(os.environ.get("MCP_AGENT_PROFILE"))
    if scoped is not None:
        selected &= scoped
    return selected


def save_tools(selected):
    if any(name not in NAMES for name in selected):
        raise ValueError("包含未知的MCP工具")
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".mcp-tools-")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(
                {"enabled_tools": sorted(set(selected))},
                stream,
                ensure_ascii=False,
                indent=2,
            )
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
