"""Example 2: a stateful support agent with policy-based approvals.

The agent uses explicit phases, session memory, and a policy engine to handle
tracking requests and returns with different approval requirements.
"""

import argparse
import json
import re
from dataclasses import dataclass, field
from typing import Any


ORDERS = {
    "ORD-1001": {
        "status": "in_transit",
        "amount": 350,
        "eligible_for_return": True,
        "tracking": {
            "location": "Regional sorting hub",
            "eta": "Tomorrow",
            "carrier": "Local Express",
        },
    },
    "ORD-1002": {
        "status": "delivered",
        "amount": 450,
        "eligible_for_return": False,
        "tracking": {
            "location": "Customer address",
            "eta": "Delivered yesterday",
            "carrier": "Local Express",
        },
    },
    "ORD-1003": {
        "status": "delivered",
        "amount": 650,
        "eligible_for_return": True,
        "tracking": {
            "location": "Customer address",
            "eta": "Delivered 2 days ago",
            "carrier": "Priority Parcel",
        },
    },
    "ORD-1004": {
        "status": "delivered",
        "amount": 450,
        "eligible_for_return": True,
        "tracking": {
            "location": "Customer address",
            "eta": "Delivered yesterday",
            "carrier": "Local Express",
        },
    },
}


@dataclass
class TicketState:
    request: str
    phase: str = "INTAKE"
    order_id: str | None = None
    action: str | None = None
    approved: bool = False
    reviewed: bool = False
    amount: float | None = None
    policy_decision: str | None = None
    reason: str | None = None
    memory: dict[str, Any] = field(default_factory=dict)
    trace: list[dict[str, Any]] = field(default_factory=list)
    answer: str = ""


class SupportAgent:
    def handle(
        self,
        request: str,
        approved: bool = False,
        reviewed: bool = False,
    ) -> TicketState:
        state = TicketState(
            request=request,
            approved=approved,
            reviewed=reviewed,
        )
        self._intake(state)
        self._validate(state)
        if state.phase == "ERROR":
            return state
        self._plan(state)
        if state.phase == "ERROR":
            return state
        self._policy(state)
        if state.phase in {"ERROR", "WAITING_APPROVAL", "WAITING_REVIEW"}:
            return state
        self._act(state)
        if state.phase in {"WAITING_APPROVAL", "WAITING_REVIEW"}:
            return state
        self._review(state)
        return state

    def _intake(self, state: TicketState) -> None:
        match = re.search(r"\bORD-\d+\b", state.request.upper())
        state.order_id = match.group(0) if match else None
        lowered = state.request.lower()
        if "track" in lowered or "where" in lowered or "status" in lowered:
            state.action = "tracking"
        elif "return" in lowered:
            state.action = "return"
        else:
            state.action = "unsupported"
        state.trace.append({"phase": state.phase, "event": "request_received"})
        state.phase = "VALIDATE"

    def _validate(self, state: TicketState) -> None:
        state.trace.append({"phase": state.phase, "event": "validate_order"})
        if state.order_id is None or state.order_id not in ORDERS:
            state.phase = "ERROR"
            state.answer = "I need a valid order ID such as ORD-1001."
            return
        state.phase = "PLAN"

    def _plan(self, state: TicketState) -> None:
        state.trace.append({"phase": state.phase, "event": "create_plan"})
        if state.action == "unsupported":
            state.phase = "ERROR"
            state.answer = "I can track an order or process a return."
            return
        state.memory["last_order"] = state.order_id
        state.memory["last_action"] = state.action
        state.phase = "ACT"

    def _policy(self, state: TicketState) -> None:
        order = ORDERS[state.order_id]
        state.phase = "POLICY"
        if state.action == "tracking":
            state.phase = "ACT"
            return
        if not order["eligible_for_return"]:
            state.phase = "ERROR"
            state.answer = f"{state.order_id} is not eligible for a return."
            return
        state.amount = order["amount"]
        state.reason = self._extract_reason(state.request)
        if not state.reason:
            state.phase = "ERROR"
            state.answer = "Please include a return reason such as damaged or wrong item."
            return
        state.policy_decision = self._return_policy(state.amount)
        state.trace.append(
            {
                "phase": "POLICY",
                "event": "apply_return_policy",
                "amount": state.amount,
                "decision": state.policy_decision,
            }
        )
        if state.policy_decision == "AUTO_APPROVED":
            state.phase = "ACT"
            return
        if state.policy_decision == "MANUAL_REVIEW":
            if not state.reviewed:
                state.phase = "WAITING_REVIEW"
                state.answer = (
                    f"Return for {state.order_id} needs support review because "
                    f"Rs {state.amount} is between Rs 400 and Rs 500."
                )
                return
            state.phase = "ACT"
            return
        if not state.approved:
            state.phase = "WAITING_APPROVAL"
            state.answer = (
                f"Human approval is required for {state.order_id}: "
                f"Rs {state.amount} is above Rs 500."
            )
            return
        state.phase = "ACT"

    def _act(self, state: TicketState) -> None:
        order = ORDERS[state.order_id]
        state.trace.append({"phase": state.phase, "event": "execute_action"})
        if state.action == "tracking":
            tracking = order["tracking"]
            state.answer = (
                f"{state.order_id} is {order['status']}. "
                f"Carrier: {tracking['carrier']}; location: {tracking['location']}; "
                f"ETA: {tracking['eta']}."
            )
            state.memory["tracking"] = tracking
            state.phase = "REVIEW"
            return
        if state.policy_decision == "AUTO_APPROVED":
            state.answer = (
                f"Return auto-approved for {state.order_id}: "
                f"Rs {state.amount} is below Rs 400."
            )
        elif state.policy_decision == "MANUAL_REVIEW":
            state.answer = (
                f"Return reviewed and approved for {state.order_id}: "
                f"Rs {state.amount} is in the review range."
            )
        else:
            state.answer = (
                f"Return approved for {state.order_id}: "
                f"Rs {state.amount} is above Rs 500."
            )
        state.phase = "REVIEW"

    @staticmethod
    def _return_policy(amount: float) -> str:
        if amount < 400:
            return "AUTO_APPROVED"
        if amount <= 500:
            return "MANUAL_REVIEW"
        return "HUMAN_APPROVAL"

    @staticmethod
    def _extract_reason(request: str) -> str | None:
        reasons = ("damaged", "wrong item", "not needed", "defective", "size issue")
        lowered = request.lower()
        return next((reason for reason in reasons if reason in lowered), None)

    def _review(self, state: TicketState) -> None:
        state.trace.append({"phase": state.phase, "event": "review_answer"})
        state.phase = "DONE"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a stateful local support agent.")
    parser.add_argument("--request", default="Where is order ORD-1001?")
    parser.add_argument("--approve", action="store_true", help="Approve a return action.")
    parser.add_argument(
        "--review",
        action="store_true",
        help="Complete support review for a return in the Rs 400-500 range.",
    )
    args = parser.parse_args()
    state = SupportAgent().handle(
        args.request,
        approved=args.approve,
        reviewed=args.review,
    )
    print(json.dumps(state.__dict__, indent=2))


if __name__ == "__main__":
    main()
