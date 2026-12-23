"""Example 1: the smallest useful agent loop.

This agent uses deterministic tools to handle an expense request. It does not
use a model; the goal is to learn the core loop: understand -> choose tool ->
execute -> observe -> answer.
"""

import argparse
import json
import re
from dataclasses import dataclass
from typing import Callable


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    execute: Callable[..., dict]


def categorize_expense(text: str) -> dict:
    text = text.lower()
    if any(word in text for word in ("flight", "hotel", "taxi", "travel")):
        category = "travel"
    elif any(word in text for word in ("meal", "lunch", "dinner", "food")):
        category = "meals"
    elif any(word in text for word in ("hospital", "doctor", "medical", "clinic")):
        category = "hospital"
    elif any(word in text for word in ("software", "subscription", "cloud")):
        category = "software"
    else:
        category = "other"
    tax_rates = {
        "travel": 18,
        "meals": 15,
        "hospital": 5,
        "software": 18,
        "other": 18,
    }
    return {"category": category, "tax_rate": tax_rates[category]}


def calculate_total(amount: float, tax_rate: float) -> dict:
    tax = round(amount * tax_rate / 100, 2)
    return {"amount": amount, "tax": tax, "total": round(amount + tax, 2)}


class BasicAgent:
    def __init__(self) -> None:
        self.tools = {
            "categorize_expense": Tool(
                name="categorize_expense",
                description="Classify an expense description.",
                input_schema={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
                execute=categorize_expense,
            ),
            "calculate_total": Tool(
                name="calculate_total",
                description="Add tax to an expense amount.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "amount": {"type": "number"},
                        "tax_rate": {"type": "number"},
                    },
                    "required": ["amount", "tax_rate"],
                },
                execute=calculate_total,
            ),
        }

    def run(self, request: str) -> dict:
        trace = []
        amount_match = re.search(r"\b(?:rs\.?|usd)?\s*(\d+(?:\.\d{1,2})?)\b", request.lower())
        if not amount_match:
            return {"answer": "I could not find an expense amount.", "trace": trace}

        amount = float(amount_match.group(1))
        category_result = self.tools["categorize_expense"].execute(text=request)
        trace.append({"step": "tool", "tool": "categorize_expense", "result": category_result})

        total_result = self.tools["calculate_total"].execute(
            amount=amount,
            tax_rate=category_result["tax_rate"],
        )
        trace.append({"step": "tool", "tool": "calculate_total", "result": total_result})

        return {
            "answer": (
                f"Categorized as {category_result['category']}; "
                f"Rs {total_result['total']} including "
                f"{category_result['tax_rate']}% tax."
            ),
            "trace": trace,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a basic local expense agent.")
    parser.add_argument(
        "--request",
        default="Expense Rs 1200 for client travel",
        help="Expense request to process.",
    )
    args = parser.parse_args()
    print(json.dumps(BasicAgent().run(args.request), indent=2))


if __name__ == "__main__":
    main()
