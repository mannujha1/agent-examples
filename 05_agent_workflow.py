"""Example 5: a role-based workflow with MCP, state, memory, and review.

The planner, executor, and reviewer are local deterministic roles. The
orchestrator controls transitions and stops for human approval when needed.
"""

import argparse
import importlib.util
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

MCP_MODULE_PATH = Path(__file__).with_name("04_mcp_agent.py")
MCP_SPEC = importlib.util.spec_from_file_location("local_mcp_agent", MCP_MODULE_PATH)
if MCP_SPEC is None or MCP_SPEC.loader is None:
    raise RuntimeError(f"Could not load MCP client from {MCP_MODULE_PATH}")
MCP_MODULE = importlib.util.module_from_spec(MCP_SPEC)
MCP_SPEC.loader.exec_module(MCP_MODULE)
MCPClient = MCP_MODULE.MCPClient
MCPError = MCP_MODULE.MCPError


@dataclass
class WorkflowState:
    request: str
    phase: str = "RECEIVED"
    action: str | None = None
    order_id: str | None = None
    approved: bool = False
    plan: list[str] = field(default_factory=list)
    tool_result: dict[str, Any] | None = None
    answer: str = ""
    trace: list[dict[str, Any]] = field(default_factory=list)


class MemoryStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict[str, Any]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Malformed memory file: {self.path}") from exc

    def save(self, values: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(values, indent=2), encoding="utf-8")

    def save_workflow(self, state: WorkflowState) -> None:
        if state.order_id is None:
            return
        memory = self.load()
        orders = memory.get("orders", {})
        if not isinstance(orders, dict):
            raise RuntimeError(f"Malformed memory file: {self.path}")
        record: dict[str, Any] = {
            "action": state.action,
            "latest_status": state.phase,
            "answer": state.answer,
            "approved": state.approved,
        }
        if state.tool_result is not None:
            content = state.tool_result.get("structuredContent", {})
            if "status" in content:
                record["order_status"] = content["status"]
            if "eligible" in content:
                record["eligible"] = content["eligible"]
        orders[state.order_id] = record
        memory["orders"] = orders
        memory["last_order"] = state.order_id
        self.save(memory)


class PlannerAgent:
    def plan(self, state: WorkflowState) -> None:
        state.trace.append({"agent": "planner", "event": "planning"})
        order_match = re.search(r"\bORD-\d+\b", state.request.upper())
        state.order_id = order_match.group(0) if order_match else None
        state.action = "return" if "return" in state.request.lower() else "status"
        if state.order_id is None:
            state.phase = "REJECTED"
            state.answer = "A valid order ID is required."
            return
        state.plan = (
            ["verify_order", "create_return", "review"]
            if state.action == "return"
            else ["verify_order", "lookup_order", "review"]
        )
        state.phase = "PLANNED"


class ExecutorAgent:
    def execute(self, state: WorkflowState, client: MCPClient) -> None:
        state.trace.append({"agent": "executor", "event": "executing"})
        client.read_resource("local://policies/return-policy")
        if state.action == "return" and not state.approved:
            state.phase = "WAITING_APPROVAL"
            state.answer = "Human approval is required before create_return."
            return
        lookup = client.call_tool("lookup_order", {"order_id": state.order_id})
        if lookup["isError"]:
            state.phase = "REJECTED"
            state.answer = lookup["structuredContent"]["error"]
            return
        if state.action == "return":
            state.tool_result = client.call_tool(
                "create_return",
                {"order_id": state.order_id, "reason": "Customer requested a return"},
            )
        else:
            state.tool_result = lookup
        state.phase = "EXECUTING"


class ReviewerAgent:
    def review(self, state: WorkflowState) -> None:
        state.trace.append({"agent": "reviewer", "event": "reviewing"})
        result = state.tool_result
        if result is None or result["isError"]:
            state.phase = "REJECTED"
            state.answer = "The tool result was invalid."
            return
        content = result["structuredContent"]
        if content.get("order_id") != state.order_id:
            state.phase = "REJECTED"
            state.answer = "The tool result did not match the requested order."
            return
        state.answer = (
            f"Return {content['return_id']} created."
            if state.action == "return"
            else f"Order status is {content['status']}."
        )
        state.phase = "DONE"


class WorkflowOrchestrator:
    def __init__(self, memory: MemoryStore) -> None:
        self.memory = memory
        self.planner = PlannerAgent()
        self.executor = ExecutorAgent()
        self.reviewer = ReviewerAgent()

    def run(self, request: str, approved: bool) -> WorkflowState:
        state = WorkflowState(request=request, approved=approved)
        memory = self.memory.load()
        state.trace.append({"event": "loaded_memory", "keys": list(memory)})
        self.planner.plan(state)
        if state.phase == "REJECTED":
            return state
        with MCPClient() as client:
            self.executor.execute(state, client)
        if state.phase == "WAITING_APPROVAL":
            self.memory.save_workflow(state)
            return state
        if state.phase == "REJECTED":
            self.memory.save_workflow(state)
            return state
        self.reviewer.review(state)
        self.memory.save_workflow(state)
        return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a local MCP agent workflow.")
    parser.add_argument("--request", default="Where is order ORD-1001?")
    parser.add_argument("--approve", action="store_true")
    parser.add_argument(
        "--memory-file",
        type=Path,
        default=Path(__file__).with_name("agent_memory.json"),
    )
    args = parser.parse_args()
    try:
        state = WorkflowOrchestrator(MemoryStore(args.memory_file)).run(
            args.request, args.approve
        )
    except (MCPError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(asdict(state), indent=2))


if __name__ == "__main__":
    main()
