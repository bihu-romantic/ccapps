"""Read-only deployment check, using credentials from run.sh's environment."""

import asyncio
import os
import sys
from fastmcp import Client


async def main():
    token = os.environ.get("MCP_TOKEN", "")
    if not token or token.startswith("REPLACE_"):
        raise ValueError("请填写 MCP_TOKEN")
    url = os.environ.get(
        "MCP_REMOTE_URL",
        "http://127.0.0.1:" + os.environ.get("MCP_PORT", "9011") + "/mcp",
    )
    async with Client(url, auth=token) as client:
        tools = await client.list_tools()
        print(f"HTTP 握手成功，发现 {len(tools)} 个工具")
        from agent_profiles import normalize_profile, profile_operations
        profile = normalize_profile(os.environ.get("MCP_AGENT_PROFILE"))
        if profile:
            from agent_profiles import profile_tools
            if any(tool.name not in profile_tools(profile) for tool in tools):
                raise RuntimeError("工具列表超出当前智能体范围")
        arguments = {"scenario": os.environ.get("DEFAULT_SCENARIO", "scenario2")}
        tool = "list_business_operations"
        if profile and profile not in ("overview", "full"):
            tool = "get_operation_results"
            arguments["operation"] = next(iter(profile_operations(profile)))
        result = await client.call_tool(tool, arguments)
        if result.is_error:
            raise RuntimeError("ccAPPS 功能列表读取失败，请检查后台账号权限和 API 地址")
        print("ccAPPS 认证和功能列表读取成功；未提交计算任务")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(
            f"检查失败（{type(exc).__name__}），请检查网络、令牌、服务日志及后台账号。",
            file=sys.stderr,
        )
        sys.exit(1)
