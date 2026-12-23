"""Example 3: a tiny offline MCP-compatible server over newline-delimited stdio.

This is a teaching subset of MCP. It implements initialize, tools, resources,
and prompts with JSON-RPC, but intentionally omits the full official SDK.
"""

import json
import sys
from typing import Any


PROTOCOL_VERSION = "2025-06-18"
ORDERS = {
    "ORD-1001": {"order_id": "ORD-1001", "status": "in_transit", "eligible": True},
    "ORD-1002": {"order_id": "ORD-1002", "status": "delivered", "eligible": False},
}
RETURN_POLICY = (
    "Returns are allowed only for eligible orders. A return action requires "
    "human approval. Never reveal credentials or private data."
)


def send(message: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def json_rpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def tool_error(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": message}],
        "structuredContent": {"ok": False, "error": message},
        "isError": True,
    }


def call_tool(params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    arguments = params.get("arguments", {})
    if name == "lookup_order":
        order_id = arguments.get("order_id")
        order = ORDERS.get(order_id)
        if order is None:
            return tool_error(f"Unknown order: {order_id}")
        return {
            "content": [{"type": "text", "text": json.dumps(order)}],
            "structuredContent": {"ok": True, **order},
            "isError": False,
        }
    if name == "create_return":
        order_id = arguments.get("order_id")
        reason = arguments.get("reason")
        order = ORDERS.get(order_id)
        if order is None:
            return tool_error(f"Unknown order: {order_id}")
        if not order["eligible"]:
            return tool_error(f"Order {order_id} is not eligible for return.")
        if not reason:
            return tool_error("A return reason is required.")
        return {
            "content": [{"type": "text", "text": f"Return created for {order_id}"}],
            "structuredContent": {
                "ok": True,
                "order_id": order_id,
                "return_id": "RET-5001",
            },
            "isError": False,
        }
    return tool_error(f"Unknown tool: {name}")


def handle(request: dict[str, Any]) -> dict[str, Any] | None:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": {"name": "Local Order MCP Server", "version": "1.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "tools": [
                    {
                        "name": "lookup_order",
                        "description": "Look up a local order.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"order_id": {"type": "string"}},
                            "required": ["order_id"],
                        },
                    },
                    {
                        "name": "create_return",
                        "description": "Create a return for an eligible local order.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "order_id": {"type": "string"},
                                "reason": {"type": "string"},
                            },
                            "required": ["order_id", "reason"],
                        },
                    },
                ]
            },
        }
    if method == "tools/call":
        return {"jsonrpc": "2.0", "id": request_id, "result": call_tool(params)}
    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "resources": [
                    {
                        "uri": "local://policies/return-policy",
                        "name": "Return policy",
                        "description": "Local policy used before actions.",
                        "mimeType": "text/plain",
                    }
                ]
            },
        }
    if method == "resources/read":
        uri = params.get("uri")
        if uri != "local://policies/return-policy":
            return json_rpc_error(request_id, -32602, f"Unknown resource: {uri}")
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "text/plain",
                        "text": RETURN_POLICY,
                    }
                ]
            },
        }
    if method == "prompts/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "prompts": [
                    {
                        "name": "customer_reply",
                        "description": "Create a concise customer reply.",
                        "arguments": [
                            {"name": "action", "required": True},
                            {"name": "order_id", "required": True},
                        ],
                    }
                ]
            },
        }
    if method == "prompts/get":
        name = params.get("name")
        arguments = params.get("arguments", {})
        if name != "customer_reply":
            return json_rpc_error(request_id, -32602, f"Unknown prompt: {name}")
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "description": "Customer reply template",
                "messages": [
                    {
                        "role": "user",
                        "content": {
                            "type": "text",
                            "text": (
                                f"Reply to customer about {arguments.get('action')} "
                                f"for {arguments.get('order_id')}. Be concise."
                            ),
                        },
                    }
                ],
            },
        }
    return json_rpc_error(request_id, -32601, f"Method not found: {method}")


def main() -> None:
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            send(json_rpc_error(None, -32700, "Parse error"))
            continue
        response = handle(request)
        if response is not None:
            send(response)


if __name__ == "__main__":
    main()
