"""Shared deny-by-default business tool policy (no Django dependency)."""

ROLES = {'overview','quote','forecast','inventory','supply','schedule'}
BLOCKED = {'ccapps_request','run_command','empty_database','load_fixture','write_order'}
COMMON = {'list_scenarios','task_status','get_task_log','query_task_status'}
READ = {'list_demands','query_demands','list_problems','query_problems','list_constraints','query_constraints','list_operationplans','query_operationplans','get_inventory','query_buffers','query_resources'}
ALLOWED = {
 'overview': COMMON | READ | {'list_quote_orders','get_quote','generate_quote_html','get_business_data'},
 'quote': COMMON | {'list_quote_orders','get_quote','batch_quote','confirm_quote','generate_quote_html','list_demands','query_demands','get_inventory','query_buffers','list_constraints','query_constraints','set_parameter','get_business_data'},
 'forecast': COMMON | {'list_demands','query_demands','run_plan','run_business_operation','set_parameter','get_business_data'},
 'inventory': COMMON | {'get_inventory','query_buffers','list_demands','query_demands','list_operationplans','query_operationplans','run_plan','run_business_operation','set_parameter','get_business_data'},
 'supply': COMMON | {'list_demands','query_demands','list_operationplans','query_operationplans','get_inventory','query_buffers','list_constraints','query_constraints','list_problems','query_problems','run_plan','run_business_operation','set_parameter','get_business_data'},
 'schedule': COMMON | {'list_operationplans','query_operationplans','query_resources','list_constraints','query_constraints','list_problems','query_problems','run_reschedule','run_business_operation','set_parameter','get_business_data'},
}


def role(value):
    value=value or 'overview'
    if value not in ROLES:raise ValueError('未知智能体角色')
    return value


def parameter_role(name):
    if name.startswith('quote.'):return 'quote'
    if name.startswith('forecast.'):return 'forecast'
    if name.startswith(('inventoryplanning.','inventory.','safetystock.')):return 'inventory'
    if name=='plan.scheduler' or name.startswith(('cp.','ga.','schedule.')):return 'schedule'
    if name=='plan.webservice':return None
    if name.startswith(('plan.','distribution.','fas.','mrp.','WIP.','COMPLETED.')) or name=='allowsplits':return 'supply'
    return None


def allowed(agent,name):
    return name not in BLOCKED and name in ALLOWED[role(agent)]


def check(agent,name,arguments,scenario=None):
    agent=role(agent)
    if not allowed(agent,name):raise ValueError('当前智能体无权使用该工具')
    if not isinstance(arguments,dict):raise ValueError('工具参数必须为对象')
    if scenario and arguments.get('scenario') not in (None,'',scenario):raise ValueError('工具只能访问当前场景')
    if name=='set_parameter' and parameter_role(str(arguments.get('name','')))!=agent:raise ValueError('不能修改其他智能体或通用参数')
    if name=='run_plan':
        expected={'forecast':'fcst','inventory':'inventorypolicy','supply':'supply'}.get(agent)
        if not expected or arguments.get('env','supply')!=expected:raise ValueError('只能执行当前智能体对应的业务环节')
    if name in ('list_operationplans','query_operationplans') and agent=='schedule' and arguments.get('type','manufacturing') not in ('manufacturing','workorder','MO','WO'):
        raise ValueError('排产智能体只能访问生产单和工单')
