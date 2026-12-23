# Local Agent Learning Lab

A five-step Python course for learning agent patterns, MCP, state, memory,
guardrails, and workflow orchestration. Every example runs locally with Python
and the standard library only. No API key, model download, package install, or
internet connection is required.

## Learning path

| Example | Concept | Real-use scenario |
| --- | --- | --- |
| `01_basic_agent.py` | Agent loop, tool registry, trace | Expense categorization with category-specific tax |
| `02_stateful_agent.py` | Explicit state, policy engine, memory, guardrails | Order tracking and return approval |
| `03_mcp_server.py` | MCP server, JSON-RPC, tools/resources/prompts | Local order capability server |
| `04_mcp_agent.py` | MCP host/client, subprocess transport, policy | Order lookup and approved return |
| `05_agent_workflow.py` | Planner/executor/reviewer roles, persistence, review | End-to-end order workflow |

Run from this directory:

```bash
python3 01_basic_agent.py
python3 02_stateful_agent.py
python3 04_mcp_agent.py
python3 05_agent_workflow.py
```

Use custom requests:

```bash
python3 01_basic_agent.py --request "Expense Rs 2500 for hotel"
python3 02_stateful_agent.py --request "Return order ORD-1001" --approve
python3 04_mcp_agent.py --request "Create return for ORD-1001" --approve
python3 05_agent_workflow.py --request "Create return for ORD-1001" --approve
```

Example 2 has a more detailed support scenario:

```bash
# Tracking is allowed without approval.
python3 02_stateful_agent.py --request "Track order ORD-1001"

# Rs 350 is below Rs 400, so the return is auto-approved.
python3 02_stateful_agent.py --request "Return order ORD-1001 because damaged"

# Rs 450 is in the support-review range.
python3 02_stateful_agent.py --request "Return order ORD-1004 because wrong item"
python3 02_stateful_agent.py --request "Return order ORD-1004 because wrong item" --review

# Rs 650 is above Rs 500, so human approval is required.
python3 02_stateful_agent.py --request "Return order ORD-1003 because defective"
python3 02_stateful_agent.py --request "Return order ORD-1003 because defective" --approve
```

Example 4 can be tested with these requests:

```bash
# Successful order lookup.
python3 04_mcp_agent.py --request "Where is order ORD-1001?"

# Tracking does not require approval.
python3 04_mcp_agent.py --request "Track order ORD-1002"

# A return is blocked until the host receives human approval.
python3 04_mcp_agent.py --request "Create return for ORD-1001"

# Approval allows a return for an eligible order.
python3 04_mcp_agent.py --request "Create return for ORD-1001" --approve

# An approved return for an ineligible order returns a tool-level error.
python3 04_mcp_agent.py --request "Return order ORD-1002" --approve

# An unknown order returns a tool-level error.
python3 04_mcp_agent.py --request "Where is order ORD-9999?"
python3 04_mcp_agent.py --request "Create return for ORD-9999" --approve

# Missing or unsupported order actions are rejected by the host.
python3 04_mcp_agent.py --request "Where is my order?"
python3 04_mcp_agent.py --request "Cancel order ORD-1001"
python3 04_mcp_agent.py --request "Create a return" --approve
```

Example 5 runs a three-role workflow: the planner creates a plan, the executor
uses MCP tools, and the reviewer validates the result. It also persists every
processed order in `agent_memory.json`, replacing each order's record with its
latest workflow status.

```bash
# Run the default status workflow.
python3 05_agent_workflow.py

# Successful status lookup without approval.
python3 05_agent_workflow.py --request "Where is order ORD-1001?"
python3 05_agent_workflow.py --request "Track order ORD-1002"

# A return is blocked at the human approval boundary.
python3 05_agent_workflow.py --request "Create return for ORD-1001"

# Approve a return for an eligible order.
python3 05_agent_workflow.py --request "Create return for ORD-1001" --approve

# An approved return for an ineligible order is rejected by the server.
python3 05_agent_workflow.py --request "Return order ORD-1002" --approve

# Unknown orders fail during the executor's lookup step.
python3 05_agent_workflow.py --request "Where is order ORD-9999?"
python3 05_agent_workflow.py --request "Create return for ORD-9999" --approve

# A valid order ID is required.
python3 05_agent_workflow.py --request "Where is my order?"
python3 05_agent_workflow.py --request "Create a return" --approve

# Use a separate memory file to test persistence without changing the default.
# Run multiple orders; the file retains both records.
python3 05_agent_workflow.py \
  --request "Track order ORD-1001" \
  --memory-file /tmp/example5-memory.json
python3 05_agent_workflow.py \
  --request "Track order ORD-1002" \
  --memory-file /tmp/example5-memory.json

# Inspect all persisted orders and the most recently processed order.
cat /tmp/example5-memory.json
```

The memory file has an `orders` map keyed by order ID. Each order stores its
latest action, workflow phase, answer, approval flag, and any order status
returned by the MCP server. `last_order` identifies the most recently
processed order:

```json
{
  "orders": {
    "ORD-1001": {
      "action": "status",
      "latest_status": "DONE",
      "answer": "Order status is in_transit.",
      "approved": false,
      "order_status": "in_transit",
      "eligible": true
    }
  },
  "last_order": "ORD-1001"
}
```

The workflow recognizes:

- Requests containing `return` as return actions.
- All other requests with a valid order ID as status actions.
- Order IDs in the format `ORD-<digits>`.

The test cases exercise:

- Planner phases and plan creation.
- Executor policy reading and MCP tool calls.
- Human approval blocking for return actions.
- Reviewer validation of the returned order ID.
- Tool-level errors for unknown and ineligible orders.
- Rejection when an order ID is missing.
- Persistent memory containing every processed order and its latest status.
- `last_order` identifying the most recently processed order.
- A custom memory file through `--memory-file`.

Example 4 recognizes:

- Track/status requests containing `status`, `where`, or `track`.
- Return requests containing `return`.
- Order IDs in the format `ORD-<digits>`.

The test cases exercise:

- Successful lookup for `ORD-1001`, which is in transit.
- Successful lookup for `ORD-1002`, which is delivered but not eligible.
- Host-side approval blocking for all return requests.
- A successful approved return for eligible `ORD-1001`.
- Tool-level errors for ineligible and unknown orders.
- Host-side rejection of missing order IDs and unsupported actions.
- Policy resource reading, tool discovery, tool invocation, and prompt retrieval.

The server is normally launched by the MCP client:

```bash
python3 04_mcp_agent.py
```

You can also send a raw MCP request to the server:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  | python3 03_mcp_server.py
```

## Core concepts

### 1. Agent loop

An agent is a control loop, not a specific model:

```text
observe -> decide -> call tool -> observe result -> repeat -> answer
```

Example 1 makes this visible with a trace. It parses an amount, chooses
`categorize_expense`, then chooses `calculate_total`. The trace is the
foundation of observability: it lets you explain why a result occurred.
The categorizer also selects a tax rate: travel uses 18%, meals use 15%,
hospital expenses use 5%, and other categories use an 18% default.

### 2. Tools and schemas

A tool is a named, validated capability. A schema tells the caller what input
shape to send. Example 1 has a local tool registry. Example 3 publishes MCP
tool schemas so a host can discover them dynamically.

Interview point: a model proposing a tool call is not the same as a tool
executing. The host should validate, authorize, and apply policy before
execution.

### 3. State and state machines

Example 2 uses explicit phases:

```text
INTAKE -> VALIDATE -> PLAN -> POLICY -> ACT -> REVIEW -> DONE
```

Explicit state is easier to test and debug than an unstructured chain of
variables. It also lets a workflow stop at `WAITING_APPROVAL` or
`WAITING_REVIEW` and resume later.

Example 2 uses a real support-policy pattern:

| Order amount | Policy decision | Required action |
| --- | --- | --- |
| Below Rs 400 | `AUTO_APPROVED` | Return can proceed without approval |
| Rs 400-Rs 500 | `MANUAL_REVIEW` | Support review is required |
| Above Rs 500 | `HUMAN_APPROVAL` | Human approval is required |

The boundaries are explicit: Rs 400 and Rs 500 enter the manual-review range.
Tracking requests are a separate action and never require approval.

### 4. Memory

Memory is information retained across calls:

- **Session memory**: data retained while one conversation is active.
- **Persistent memory**: data saved to disk and loaded later.
- **Working memory**: the current task state and intermediate results.

Example 2 uses session memory. Example 5 uses `agent_memory.json` for
persistence. A real system would use a database and define retention policies.

### 5. Guardrails and human-in-the-loop

Guardrails constrain behavior. Example 2 applies the amount policy before
allowing a return. Low-value returns are auto-approved, mid-range returns wait
for support review, and high-value returns wait for human approval. Tracking
is allowed without approval. Example 4 also enforces a host-side approval
boundary. The server does not trust a caller to be safe; it validates inputs
and can return tool-level errors.

Human approval is useful for irreversible or high-impact actions. The host
chooses whether to ask for approval; MCP does not automatically provide
authorization.

### 6. MCP mental model

MCP separates responsibilities:

```text
Host / agent
  -> MCP client
     -> MCP server
        -> local tools/resources/prompts
```

- **Host**: the application that decides which capability to use.
- **Client**: protocol component that sends requests and receives responses.
- **Server**: capability provider.
- **Transport**: how messages travel. This lab uses newline-delimited JSON over
  local `stdio`.

MCP is a protocol, not a model and not an agent framework. The host still
decides how to plan and whether to execute.

### 7. MCP primitives

The server exposes three primitives:

| Primitive | Purpose | Example |
| --- | --- | --- |
| Tool | An action | `lookup_order`, `create_return` |
| Resource | Context to read | `local://policies/return-policy` |
| Prompt | Reusable template | `customer_reply` |

The host reads the policy resource before acting. The prompt primitive returns
a template; this lab does not call an LLM to fill it.

### 8. JSON-RPC

MCP messages use JSON-RPC. A request has:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{}}
```

The server returns a result or an error. A tool-level failure is represented
by `isError: true`, while a protocol failure uses a JSON-RPC `error`.

Example 3 implements:

- `initialize`
- `notifications/initialized`
- `tools/list`
- `tools/call`
- `resources/list`
- `resources/read`
- `prompts/list`
- `prompts/get`

This is an educational subset. It is intentionally not a replacement for the
official MCP SDK. The existing `MCP/` folder in this workspace contains the
official SDK course and production-oriented examples.

### 9. Role-based agents and orchestration

Example 5 uses three deterministic roles:

- **Planner**: parses intent and creates a plan.
- **Executor**: reads policy and calls MCP tools.
- **Reviewer**: validates that the result matches the request.

The orchestrator controls the sequence. This is role separation, not multiple
models or processes. In a production system, one or more roles could use a
model, but they would still need schemas, policy, validation, and observability.

### 10. Reliability and observability

The examples show several reliability patterns:

- Validate order IDs and tool inputs.
- Keep a trace of decisions and events.
- Check tool-level failures.
- Match a tool result to the requested order.
- Stop at a human approval boundary.
- Limit workflow scope to a small set of supported actions.

For production, add retries with backoff only for transient failures, timeout
and cancellation handling, structured logs, metrics, correlation IDs, and
tests for success and failure paths.

## Interview questions to rehearse

**What is the difference between an agent and a workflow?**  
A workflow has a predefined sequence. An agent can choose actions or tools
dynamically. Example 5 is workflow-like because the sequence is fixed; the
planner, executor, and reviewer are roles.

**What is MCP?**  
A protocol for standardized discovery and invocation of tools, resources, and
prompts. It does not decide when a model should use a tool.

**What is the host's responsibility?**  
The host owns user interaction, model calls, policy, approval, tool selection,
and connection lifecycle.

**Why use explicit state?**  
It makes transitions, failure handling, and resume behavior testable.

**How do you prevent unsafe tool calls?**  
Validate schemas, enforce authorization in the server, apply host policy,
require approval for impact, and never rely only on a prompt.

**Why use policy tiers instead of one approval rule?**  
Policy tiers reduce friction for low-risk actions while reserving review or
approval for higher-risk actions. They should be explicit, testable, and
auditable.

**What is context versus memory?**  
Context is the information available in the current model/request window.
Memory is persisted or retained information that can be selected into context.

**What is a tool-level error versus a JSON-RPC error?**  
A tool-level error means the protocol request reached the tool but the tool
failed. A JSON-RPC error means the protocol request itself failed.

**How would you test an MCP server?**  
Test initialization, discovery, schema validation, success paths, tool errors,
unknown methods/resources, and process lifecycle. The raw server command above
is a simple protocol smoke test.

## File map

```text
01_basic_agent.py      Basic loop and local tools
02_stateful_agent.py   State machine, policy engine, memory, guardrails
03_mcp_server.py       Minimal MCP-compatible server
04_mcp_agent.py        MCP host/client and subprocess transport
05_agent_workflow.py   Orchestrated role-based workflow
README.md              Concepts and interview reference
```
