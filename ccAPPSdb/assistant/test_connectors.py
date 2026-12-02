import json
import os
import tempfile
import unittest
from unittest.mock import patch
from . import connectors


class ConnectorTests(unittest.TestCase):
    def test_parse_remote_and_reject_local_commands(self):
        with self.assertRaises(ValueError):
            connectors.parse(
                json.dumps(
                    {
                        "mcpServers": {
                            "x": {"url": "http://localhost/mcp", "command": "sh"}
                        }
                    }
                )
            )
        with self.assertRaises(ValueError):
            connectors.parse(
                json.dumps({"mcpServers": {"x": {"url": "file:///etc/passwd"}}})
            )
        self.assertIn(
            "x",
            connectors.parse(
                json.dumps({"mcpServers": {"x": {"url": "https://example.com/mcp"}}})
            ),
        )

    def test_private_storage(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(
                os.environ, {"CCAPPS_CONNECTORS_FILE": directory + "/connectors.json"}
            ),
        ):
            connectors.save(
                {
                    "test": {
                        "url": "http://localhost/mcp",
                        "headers": {"Authorization": "Bearer secret"},
                    }
                }
            )
            self.assertEqual(
                connectors.load()["test"]["headers"]["Authorization"], "Bearer secret"
            )
            self.assertEqual(os.stat(connectors.path()).st_mode & 0o777, 0o600)

    def test_model_can_call_discovered_tool(self):
        registry = {
            "test": {
                "url": "http://localhost/mcp",
                "enabled": True, "agent_tools": {"overview": ["lookup"]},
                "tools": [
                    {
                        "name": "lookup",
                        "description": "test tool",
                        "input_schema": {"type": "object", "properties": {}},
                        "readonly": True,
                    }
                ],
            }
        }
        count = 0

        def model(messages, tools, **kwargs):
            nonlocal count
            count += 1
            if count == 1:
                yield "content_block_start", {
                    "content_block": {
                        "type": "tool_use",
                        "id": "one",
                        "name": tools[0]["name"],
                    }
                }
                yield "content_block_delta", {
                    "delta": {"type": "input_json_delta", "partial_json": "{}"}
                }
            else:
                self.assertEqual(messages[-1]["content"][0]["tool_use_id"], "one")
                yield "content_block_delta", {
                    "delta": {"type": "text_delta", "text": "分析完成"}
                }

        async def invoke(*args):
            return {"records": 3}

        with (
            patch.object(connectors, "load", return_value=registry),
            patch.object(connectors, "invoke", side_effect=invoke) as call,
        ):
            output = list(
                connectors.tool_stream(
                    [], "system", 1, lambda event, data: (event, data), model
                )
            )
            call.assert_called_once()
            self.assertIn(("text", "分析完成"), output)

    def test_unapproved_tool_never_executes(self):
        registry = {
            "test": {
                "enabled": True, "agent_tools": {"quote": ["write"]},
                "tools": [
                    {
                        "name": "write",
                        "description": "write tool",
                        "input_schema": {"type": "object"},
                        "readonly": False,
                    }
                ],
            }
        }
        count = 0

        def model(messages, tools, **kwargs):
            nonlocal count
            count += 1
            if count == 1:
                yield "content_block_start", {
                    "content_block": {
                        "type": "tool_use",
                        "id": "one",
                        "name": tools[0]["name"],
                    }
                }
            else:
                yield "content_block_delta", {
                    "delta": {"type": "text_delta", "text": "未执行"}
                }

        with (
            patch.object(connectors, "load", return_value=registry),
            patch("threading.Event.wait", return_value=False),
            patch.object(connectors, "invoke") as call,
        ):
            output = list(
                connectors.tool_stream(
                    [], "system", 1, lambda event, data: (event, data), model, agent="quote"
                )
            )
            self.assertTrue(any(event == "mcp_confirm" for event, data in output))
            call.assert_not_called()
            self.assertFalse(connectors.pending)
