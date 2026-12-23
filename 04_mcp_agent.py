"""Example 4: a local MCP host/client that launches the server subprocess."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


class MCPError(RuntimeError):
    pass


class MCPClient:
    def __init__(self, server_path: Path | None = None) -> None:
        self.server_path = server_path or Path(__file__).with_name("03_mcp_server.py")
        self.process: subprocess.Popen[str] | None = None
        self.next_id = 1

    def __enter__(self) -> "MCPClient":
        self.start()
        self.initialize()
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def start(self) -> None:
        self.process = subprocess.Popen(
            [sys.executable, str(self.server_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

    def initialize(self) -> dict[str, Any]:
        result = self.request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "Local Study Host", "version": "1.0"},
            },
        )
        self.notify("notifications/initialized", {})
        return result

    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if self.process is None or self.process.stdin is None or self.process.stdout is None:
            raise MCPError("MCP client has not started.")
        request_id = self.next_id
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            error = self.process.stderr.read() if self.process.stderr else ""
            raise MCPError(f"MCP server exited unexpectedly: {error.strip()}")
        response = json.loads(line)
        if response.get("id") != request_id:
            raise MCPError("MCP response ID did not match request ID.")
        if "error" in response:
            raise MCPError(str(response["error"]))
        return response["result"]

    def notify(self, method: str, params: dict[str, Any]) -> None:
        if self.process is None or self.process.stdin is None:
            raise MCPError("MCP client has not started.")
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def list_tools(self) -> list[dict[str, Any]]:
        return self.request("tools/list", {})["tools"]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.request("tools/call", {"name": name, "arguments": arguments})

    def read_resource(self, uri: str) -> dict[str, Any]:
        return self.request("resources/read", {"uri": uri})

    def get_prompt(self, name: str, arguments: dict[str, str]) -> dict[str, Any]:
        return self.request("prompts/get", {"name": name, "arguments": arguments})

    def close(self) -> None:
        if self.process is None:
            return
        if self.process.stdin:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=2)
        if self.process.stdout:
            self.process.stdout.close()
        if self.process.stderr:
            self.process.stderr.close()


def choose_action(request: str) -> tuple[str, str | None]:
    order_match = re.search(r"\bORD-\d+\b", request.upper())
    order_id = order_match.group(0) if order_match else None
    lowered = request.lower()
    if "return" in lowered:
        return "create_return", order_id
    if any(word in lowered for word in ("status", "where", "track")):
        return "lookup_order", order_id
    return "none", order_id


def run_host(request: str, approved: bool) -> dict[str, Any]:
    output: dict[str, Any] = {"request": request}
    with MCPClient() as client:
        output["policy"] = client.read_resource(
            "local://policies/return-policy"
        )["contents"][0]["text"]
        output["tools"] = [tool["name"] for tool in client.list_tools()]
        action, order_id = choose_action(request)
        output["chosen_action"] = action
        output["order_id"] = order_id
        if action == "none" or order_id is None:
            output["answer"] = "I could not determine a supported order action."
            return output
        if action == "create_return" and not approved:
            output["answer"] = "Blocked: return actions require human approval."
            return output
        arguments = {"order_id": order_id}
        if action == "create_return":
            arguments["reason"] = "Customer requested a return"
        output["tool_result"] = client.call_tool(action, arguments)
        output["prompt"] = client.get_prompt(
            "customer_reply", {"action": action, "order_id": order_id}
        )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a local MCP host/client.")
    parser.add_argument("--request", default="Where is order ORD-1001?")
    parser.add_argument("--approve", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run_host(args.request, args.approve), indent=2))


if __name__ == "__main__":
    main()
