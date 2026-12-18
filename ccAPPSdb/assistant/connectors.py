"""Remote MCP registry and bounded tool execution for workspace conversations."""

import asyncio
import hashlib
import json
import os
import tempfile
import threading
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST


def path():
    return Path(
        os.environ.get("CCAPPS_CONNECTORS_FILE", "~/.config/ccapps/connectors.json")
    ).expanduser()


def load():
    return json.loads(path().read_text()) if path().exists() else {}


def save(servers):
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".connectors-")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(servers, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def parse(raw):
    data = json.loads(raw)
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict) or not servers or len(servers) > 20:
        raise ValueError("请填写 mcpServers 对象，最多20个远程服务")
    result = {}
    for name, config in servers.items():
        if (
            not isinstance(name, str)
            or not name
            or len(name) > 80
            or not isinstance(config, dict)
        ):
            raise ValueError("服务名称或配置无效")
        url = config.get("url", "")
        parts = urlsplit(url)
        if (
            parts.scheme not in ("http", "https")
            or not parts.hostname
            or parts.username
            or parts.password
            or parts.fragment
        ):
            raise ValueError("请填写 HTTP/HTTPS 远程服务地址")
        if any(key in config for key in ("command", "args", "env")):
            raise ValueError("此页面只支持远程 HTTP MCP，不执行本地命令")
        if config.get("type", "http") not in (
            "http",
            "streamableHttp",
            "streamable-http",
        ):
            raise ValueError("仅支持 Streamable HTTP MCP")
        headers = config.get("headers", {})
        if not isinstance(headers, dict) or any(
            not isinstance(k, str)
            or not isinstance(v, str)
            or "\n" in k + v
            or "\r" in k + v
            for k, v in headers.items()
        ):
            raise ValueError("headers必须是字符串键值对象")
        from deploy.mcp.tool_policy import ROLES, BLOCKED
        policy = config.get("agent_tools", {})
        if not isinstance(policy, dict) or any(agent not in ROLES or not isinstance(names, list) or any(not isinstance(tool, str) or tool in BLOCKED for tool in names) for agent, names in policy.items()):
            raise ValueError("agent_tools必须按智能体列出允许的工具，通用危险工具不可开放")
        result[name] = {"url": url, "headers": headers, "enabled": True, "agent_tools": policy}
    return result


def client(config):
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport
    import httpx

    def factory(**kwargs):
        kwargs["trust_env"] = False
        return httpx.AsyncClient(**kwargs)

    return Client(
        StreamableHttpTransport(
            config["url"],
            headers=config.get("headers", {}),
            httpx_client_factory=factory,
        ),
        timeout=30,
        init_timeout=10,
    )


async def inspect(config):
    async with client(config) as remote:
        tools = await remote.list_tools()
        return [
            {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": tool.inputSchema,
                "readonly": bool(
                    tool.annotations and tool.annotations.readOnlyHint is True
                ),
            }
            for tool in tools
        ][:80]


async def invoke(config, name, arguments):
    async with client(config) as remote:
        result = await remote.call_tool(name, arguments)
        return {
            "is_error": result.is_error,
            "content": [part.model_dump(mode="json") for part in result.content],
        }


@staff_member_required
def configuration(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    notice, error = "", ""
    servers = load()
    if request.method == "POST":
        action = request.POST.get("action")
        name = request.POST.get("name")
        if action in ("remove", "toggle"):
            if name in servers:
                if action == "remove":
                    servers.pop(name)
                else:
                    servers[name]["enabled"] = not servers[name].get("enabled", True)
                save(servers)
                notice = "连接器已更新"
        elif action in ("test", "save"):
            try:
                candidates = parse(request.POST.get("config", ""))
                for config in candidates.values():
                    config["tools"] = asyncio.run(inspect(config))
                if action == "save":
                    servers.update(candidates)
                    save(servers)
                    notice = "连接器已保存，工具将在下次对话时自动加载"
                else:
                    notice = "连接成功：" + "；".join(
                        f'{name}：{len(config["tools"])}个工具'
                        for name, config in candidates.items()
                    )
            except Exception:
                error = "连接失败或配置无效。请检查远程地址、HTTP协议、访问令牌及服务可达性；原有连接器未修改。"
    # Never return stored credentials to the browser.
    rows = [
        {
            "name": name,
            "url": urlsplit(config["url"])._replace(query="").geturl(),
            "enabled": config.get("enabled", True),
            "tools": config.get("tools", []),
        }
        for name, config in servers.items()
    ]
    return render(
        request,
        "assistant/connectors.html",
        {"connectors": rows, "notice": notice, "error": error},
    )


pending = {}
lock = threading.Lock()


@staff_member_required
@require_POST
def confirm(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    data = json.loads(request.body)
    with lock:
        entry = pending.get(data.get("id"))
        if not entry or entry["user"] != request.user.pk:
            return JsonResponse({"error": "确认已失效"}, status=404)
        entry["approved"] = data.get("approved") is True
        entry["event"].set()
    return JsonResponse({"ok": True})


def permitted(agent, config, tool, arguments=None, scenario=None):
    from deploy.mcp.tool_policy import allowed, check, BLOCKED, role
    agent = role(agent)
    name = tool["name"]
    if name in BLOCKED or (agent == "overview" and not tool.get("readonly", False)):
        return False
    builtin = allowed(agent, name)
    from deploy.mcp.tool_policy import ALLOWED
    if not builtin and any(name in tools for tools in ALLOWED.values()):
        return False
    if not builtin and name not in config.get("agent_tools", {}).get(agent, []):
        return False
    if arguments is not None:
        if not isinstance(arguments, dict) or scenario and arguments.get("scenario") not in (None, "", scenario):return False
        if builtin:
            try:check(agent, name, arguments, scenario)
            except ValueError:return False
    return True


def tool_stream(messages, system, user_id, event, model, agent="overview", scenario=None):
    schemas = []
    bindings = {}
    for service, config in load().items():
        if not config.get("enabled", True):
            continue
        for tool in config.get("tools", []):
            if not permitted(agent, config, tool):
                continue
            name = (
                "mcp_"
                + hashlib.sha256((service + ":" + tool["name"]).encode()).hexdigest()[
                    :24
                ]
            )
            schemas.append(
                {
                    "name": name,
                    "description": f'{service} / {tool["name"]}: {tool["description"]}'[
                        :3000
                    ],
                    "input_schema": tool["input_schema"],
                }
            )
            bindings[name] = (service, tool)
    for iteration in range(6):
        blocks = []
        calls = []
        text = ""
        for kind, value in model(
            messages, tools=schemas or None, system=system, timeout=(10, 90)
        ):
            if (
                kind == "content_block_start"
                and value.get("content_block", {}).get("type") == "tool_use"
            ):
                block = value["content_block"]
                calls.append({"id": block["id"], "name": block["name"], "raw": ""})
            elif kind == "content_block_delta":
                delta = value.get("delta", {})
                if delta.get("type") == "text_delta":
                    text += delta.get("text", "")
                    yield event("text", delta.get("text", ""))
                elif delta.get("type") == "input_json_delta" and calls:
                    calls[-1]["raw"] += delta.get("partial_json", "")
            elif kind == "error":
                raise RuntimeError("模型服务返回错误")
        if not calls:
            return
        if text:
            blocks.append({"type": "text", "text": text})
        for call in calls:
            call["arguments"] = json.loads(call["raw"] or "{}")
            blocks.append(
                {
                    "type": "tool_use",
                    "id": call["id"],
                    "name": call["name"],
                    "input": call["arguments"],
                }
            )
        messages.append({"role": "assistant", "content": blocks})
        results = []
        for call in calls:
            binding = bindings.get(call["name"])
            result = {"error": "工具不存在"}
            if binding:
                service, tool = binding
                config = load().get(service, {})
                if scenario and "scenario" in tool.get("input_schema", {}).get("properties", {}):
                    call["arguments"].setdefault("scenario", scenario)
                if not permitted(agent, config, tool, call["arguments"], scenario):
                    results.append({"type": "tool_result", "tool_use_id": call["id"], "content": "当前智能体无权调用该工具或访问其他场景"})
                    continue
                approved = tool["readonly"]
                if not approved:
                    identifier = uuid.uuid4().hex
                    entry = {
                        "user": user_id,
                        "event": threading.Event(),
                        "approved": False,
                    }
                    with lock:
                        pending[identifier] = entry
                    try:
                        yield event(
                            "mcp_confirm",
                            {
                                "id": identifier,
                                "service": service,
                                "tool": tool["name"],
                                "arguments": call["arguments"],
                            },
                        )
                        entry["event"].wait(60)
                        approved = entry["approved"]
                    finally:
                        with lock:
                            pending.pop(identifier, None)
                config = load().get(service, {})
                if not approved:
                    result = {"error": "用户未批准调用，未执行"}
                elif not config.get("enabled", False) or not permitted(agent, config, tool, call["arguments"], scenario):
                    result = {"error": "连接器已停用"}
                else:
                    yield event("mcp_tool", {"service": service, "tool": tool["name"]})
                    try:
                        result = asyncio.run(
                            invoke(config, tool["name"], call["arguments"])
                        )
                    except Exception:
                        result = {
                            "error": "远程工具执行失败，请检查连接器状态；不可推定操作成功"
                        }
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False, default=str)[
                        :24000
                    ],
                }
            )
        messages.append({"role": "user", "content": results})
    yield event("text", "\n本轮工具调用已达到上限，请根据当前结果继续提问。")
