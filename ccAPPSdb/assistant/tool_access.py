"""Server-side role and Django permission checks for assistant tools."""
from deploy.mcp.tool_policy import allowed, check, role

PERMISSIONS={
'query_buffers':'input.view_buffer','query_demands':'input.view_demand',
'query_problems':'output.view_problem_report','query_constraints':'output.view_constraint_report',
'query_operationplans':'input.view_manufacturingorder','query_resources':'output.view_resource_report',
'query_task_status':'execute.view_task',
}
ROLE_PERMISSION={'quote':'input.view_demand','forecast':'forecast.view_forecast','inventory':'safetystock.view_inventoryresult','supply':'input.view_manufacturingorder','schedule':'input.view_manufacturingorder'}


def validate_role(agent,user):
    agent=role(agent)
    if agent!='overview' and not user.has_perm(ROLE_PERMISSION[agent]):raise ValueError('没有访问该智能体的权限')
    return agent


def authorize(agent,name,arguments,scenario,user=None):
    if name == 'run_plan':raise ValueError('请使用当前智能体专属的业务执行工具')
    check(agent,name,arguments,scenario)
    if user is not None:
        validate_role(agent,user)
        permission=PERMISSIONS.get(name)
        if permission and not user.has_perm(permission):raise ValueError('没有访问该业务数据的权限')
        if name=='run_business_operation' and not user.has_perm('auth.auth.generate_plan'):raise ValueError('没有执行计划的权限')


def schemas_for(agent,user=None):
    from .agent_tools import TOOL_SCHEMAS
    result=[]
    for schema in TOOL_SCHEMAS:
        try:authorize(agent,schema['name'],{},None,user)
        except ValueError:continue
        result.append(schema)
    return result
