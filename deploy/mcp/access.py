"""MCP role is bound to server credentials, never a model-provided argument."""
import json
import os
from fastmcp.server.middleware import Middleware
from fastmcp.server.dependencies import get_http_request
from tool_policy import role, allowed, check


def profiles(default_scenario):
    result={}
    for token,profile in json.loads(os.environ.get('MCP_AGENT_TOKENS','{}')).items():
        if not isinstance(token,str) or not token or not isinstance(profile,dict):raise ValueError('Invalid MCP agent credentials')
        agent=role(profile.get('agent'))
        scenarios=profile.get('scenarios',[default_scenario])
        if not isinstance(scenarios,list) or not scenarios or any(not isinstance(item,str) or not item for item in scenarios):raise ValueError('Invalid MCP scenario scope')
        result[token]={'agent':agent,'scenarios':scenarios}
    legacy=os.environ.get('MCP_AUTH_TOKEN','').strip()
    if legacy:
        result.setdefault(legacy,{'agent':role(os.environ.get('MCP_AGENT_ROLE','overview')),'scenarios':[default_scenario]})
    return result


class ToolAccess(Middleware):
    def __init__(self,registry,default_scenario):
        self.registry=registry;self.default_scenario=default_scenario
    def profile(self):
        try:token=get_http_request().headers.get('authorization','').removeprefix('Bearer ')
        except RuntimeError:token=''
        if token in self.registry:return self.registry[token]
        if self.registry:raise ValueError('MCP访问凭证无效')
        return {'agent':'overview','scenarios':[self.default_scenario]}
    async def on_list_tools(self,context,call_next):
        profile=self.profile()
        return [tool for tool in await call_next(context) if allowed(profile['agent'],tool.name)]
    async def on_call_tool(self,context,call_next):
        profile=self.profile();args=dict(context.message.arguments or {})
        scenario=args.get('scenario') or self.default_scenario
        if scenario not in profile['scenarios']:raise ValueError('当前凭证无权访问该场景')
        check(profile['agent'],context.message.name,args)
        return await call_next(context)
