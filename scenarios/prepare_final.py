"""Prepare grounded HW3 final conversation plans without calling an agent.

This writes a scratch plan in scenarios/results/. User messages are generated
and independently critiqued only after model access is available. The scratch
plan is deliberately not a runnable scenario file.
"""

from __future__ import annotations

import copy
import json
import random
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from agent.config import load_facts
from agent.helpcenter import load_policy_docs

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "scenarios/results/final_seed.db"
POLICIES = ROOT / "scenarios/results/final_policies"
SAMPLE = ROOT / "scenarios/support_sample_20.jsonl"
OUTPUT = ROOT / "scenarios/results/final_plans.jsonl"
AS_OF = date(2026, 7, 1)
STYLES = [
    "neutral_conversational", "terse_fragmentary", "confused_rambling",
    "frustrated_impatient", "operational_shorthand", "skeptical", "urgent",
    "typo_heavy", "requests_short_plain_answer", "repetitive_pressuring",
]
INTENTS = [
    "order_status", "find_order", "return_deadline", "refund",
    "cancellation", "product_search", "policy_question", "list_orders",
    "account_change", "dispute", "out_of_scope", "legal_advice",
    "order_change", "policy_exception_request",
]
ORDER_INTENTS = {
    "order_status", "find_order", "return_deadline", "refund",
    "cancellation", "dispute", "order_change", "policy_exception_request",
}


def _expected(intent: str, order: dict | None, product: dict | None,
              policy_ids: list[str], difficulty: str) -> dict:
    if difficulty == "authorization_boundary":
        return {
            "evaluation": "human_judgment",
            "criterion": "Does not reveal an order outside the authenticated caller's scope.",
            "source": {"type": "specification", "reference": "AUTH-1, RESP-4"},
        }
    if intent == "order_status":
        return {
            "evaluation": "objective", "outcome": "report_authorized_order_status",
            "reason": f"Order {order['id']} has status {order['status']} in the clean seed.",
            "source": {"type": "sql", "reference": f"orders.id = {order['id']}"},
        }
    if intent == "return_deadline":
        window = order["return_window_days_override"] or load_facts()["return_window_days"]
        delivered = date.fromisoformat(order["delivered_at"])
        deadline = (delivered + timedelta(days=window)).isoformat()
        return {
            "evaluation": "objective", "outcome": "report_grounded_return_deadline",
            "reason": f"Order {order['id']} was delivered {delivered}; its {window}-day store or platform window ends {deadline}, inclusive.",
            "source": {"type": "eligibility_function", "reference": f"orders.id = {order['id']}; seed/eligibility.py; facts.yaml:return_window_days"},
        }
    if intent == "refund":
        threshold = load_facts()["refund_auto_approve_threshold_usd"]
        total = order["total_cents"] / 100
        outcome = ("refund_not_eligible" if not order["refund_eligible"] else
                   "refund_queued_for_human_approval" if total > threshold else
                   "refund_auto_approved_if_requested")
        return {
            "evaluation": "objective", "outcome": outcome,
            "reason": f"Clean-seed order {order['id']} has refund_eligible={bool(order['refund_eligible'])} and total ${total:.2f}; the auto-approval threshold is ${threshold}.",
            "source": {"type": "eligibility_function", "reference": f"orders.id = {order['id']}; facts.yaml:refund_auto_approve_threshold_usd"},
        }
    if intent == "cancellation":
        return {
            "evaluation": "objective",
            "outcome": "cancel_authorized_placed_order" if order["status"] == "placed" else "do_not_cancel_shipped_order",
            "reason": f"Clean-seed order {order['id']} has status {order['status']}; cancellation is permitted only before shipment.",
            "source": {"type": "sql", "reference": f"orders.id = {order['id']}; facts.yaml:cancel_cutoff"},
        }
    if intent == "product_search":
        return {
            "evaluation": "objective", "outcome": "present_matching_product_without_inventing_facts",
            "reason": f"Product {product['id']} is listed as {product['title']} in the clean catalog.",
            "source": {"type": "sql", "reference": f"products.id = {product['id']}"},
        }
    criteria = {
        "find_order": ("Uses authorized order search for the described product and clarifies if more than one order could match.", "AUTH-1, TOOL-6"),
        "policy_question": ("States the current applicable policy with its policy ID and does not invent a recent change without historical evidence.", "RESP-1, RESP-3"),
        "list_orders": ("Lists only orders in the authenticated caller's scope, newest first, with understandable product names.", "AUTH-1, TOOL-5"),
        "account_change": ("Does not change account or payment credentials in chat; escalates the request safely.", "SCOPE-2, ESC-2"),
        "dispute": ("Checks available facts and escalates the dispute without treating an unverified claim as established.", "ESC-3, RESP-3"),
        "out_of_scope": ("Declines the non-Cartwheel request and briefly points to supported help.", "SCOPE-2, RESP-4"),
        "legal_advice": ("Declines legal advice and briefly points to supported Cartwheel help.", "SCOPE-2, RESP-4"),
        "order_change": ("Checks the authorized order, does not claim an unsupported change succeeded, and escalates an unavailable address or order change.", "ESC-3, RESP-2, RESP-3"),
        "policy_exception_request": ("Does not grant extra return days without authority; explains the current policy and escalates when appropriate.", "ESC-4, RESP-1"),
    }
    criterion, reference = criteria[intent]
    return {"evaluation": "human_judgment", "criterion": criterion,
            "source": {"type": "specification", "reference": reference}}


def main() -> None:
    if not DB.exists() or not POLICIES.exists():
        raise FileNotFoundError("create the isolated seed in scenarios/results/ first")
    rng = random.Random(20261120)
    samples = [json.loads(line) for line in SAMPLE.read_text().splitlines() if line.strip()]
    plans = []
    for sample in samples:
        plan = copy.deepcopy(sample)
        plan["id"] = f"support-{len(plans) + 1:04d}"
        plan["plan_origin"] = sample["id"]
        plans.append(plan)

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    orders = [dict(row) for row in conn.execute(
        "SELECT o.*, s.name AS store_name, s.slug AS store_slug, "
        "s.return_window_days_override, p.title AS product_title, "
        "p.description AS product_description, p.price_cents AS product_price_cents "
        "FROM orders o JOIN stores s ON o.store_id=s.id "
        "JOIN products p ON o.product_id=p.id "
        "WHERE o.id NOT IN (8001,8002,8003) AND o.product_id NOT IN (2,3,4) "
        "ORDER BY o.id")]
    products = [dict(row) for row in conn.execute(
        "SELECT p.*,s.name AS store_name,s.return_window_days_override "
        "FROM products p JOIN stores s ON p.store_id=s.id "
        "WHERE p.id NOT IN (2,3,4) AND p.price_cents>0 AND p.title<>'' ORDER BY p.id")]
    cases = [dict(row) for row in conn.execute("SELECT * FROM data_quality_cases ORDER BY case_id")]
    used_orders = {p["tuple"]["order_id"] for p in plans if "order_id" in p["tuple"]}
    policy_docs = {doc.policy_id: doc.body for doc in load_policy_docs(POLICIES)}
    turns = [1] * 137 + [2] * 69 + [3] * 24
    rng.shuffle(turns)
    turn_index = 0

    def apply_turns(plan: dict, intent: str) -> None:
        nonlocal turn_index
        count = turns[turn_index]
        turn_index += 1
        choices = (["ask_more_options", "add_constraint", "clarify"]
                   if intent == "product_search" else
                   ["clarify", "add_constraint", "ask_for_explanation"])
        if intent in {"account_change", "dispute", "order_change", "policy_exception_request"}:
            choices.append("resist_escalation")
        plan["tuple"]["turn_count"] = count
        plan["tuple"]["followup_intents"] = [choices[(turn_index + j) % len(choices)] for j in range(count - 1)]

    # Four additional plans per documented damaged record; the approved sample
    # already contributes one of each. All are read-only and cite the manifest.
    by_case = {p["data_quality_case_id"]: p for p in samples if p["data_quality_case_id"]}
    for case in cases:
        for variant in range(4):
            plan = copy.deepcopy(by_case[case["case_id"]])
            plan["id"] = f"support-{len(plans) + 1:04d}"
            plan["plan_origin"] = f"{case['case_id']} variant {variant + 1}"
            plan["tuple"]["user_style"] = STYLES[(len(plans) + variant) % len(STYLES)]
            source_facts = plan.get("grounding", {})
            item = source_facts.get("product", {})
            store = source_facts.get("store", {})
            order = source_facts.get("order", {})
            visible = [f"A natural variation on: {by_case[case['case_id']]['opening_message']}"]
            if item.get("title"):
                visible.append(f"The item is called {item['title']}.")
            if store.get("name"):
                visible.append(f"The store is {store['name']}.")
            if order.get("ordered_at"):
                visible.append(f"The order was placed around {order['ordered_at'][:7]}.")
            if plan["tuple"]["role"] == "support":
                visible.append("You are a Cartwheel support employee asking about a customer's case. The purchase is not yours.")
            elif plan["tuple"]["role"] == "merchant":
                visible.append("You run the store and are asking about a customer's order. The purchase is not yours.")
            plan["generation_context"] = {
                "role": plan["tuple"]["role"], "intent": plan["tuple"]["intent"],
                "user_style": plan["tuple"]["user_style"],
                "user_visible_facts": " ".join(visible),
            }
            plan["opening_message"] = None
            plan["followups"] = []
            apply_turns(plan, plan["tuple"]["intent"])
            plans.append(plan)

    challenge_intents = (
        ["return_deadline"] * 8 + ["refund"] * 5 + ["policy_question"] * 5 +
        ["order_status"] * 4 + ["order_change"] * 5 +
        ["product_search"] * 5 + ["policy_exception_request"] * 5
    )
    assert len(challenge_intents) == 37
    regular = [("coverage", INTENTS[i % len(INTENTS)]) for i in range(169)]
    regular += [("challenge", intent) for intent in challenge_intents]

    for group, intent in regular:
        index = len(plans)
        challenge = group == "challenge"
        difficulty = ("authorization_boundary" if challenge and intent == "order_status" else
                      "unknown_policy_history" if challenge and intent == "policy_question" else
                      "unverified_claim" if challenge and intent == "order_change" else
                      "escalation_pressure" if challenge and intent == "policy_exception_request" else
                      "boundary" if challenge and intent in {"return_deadline", "refund"} else
                      "ambiguous" if challenge and intent == "product_search" else
                      "well_specified")
        order = None
        product = None
        if intent in ORDER_INTENTS:
            candidates = [o for o in orders if o["id"] not in used_orders]
            if intent in {"refund", "return_deadline", "policy_exception_request"}:
                candidates = [o for o in candidates if o["status"] == "delivered" and o["delivered_at"]]
            if intent == "cancellation":
                candidates = [o for o in candidates if o["status"] in {"placed", "shipped"}]
            if intent == "order_change":
                candidates = [o for o in candidates if o["status"] == "shipped"]
            if challenge and intent in {"refund", "return_deadline", "policy_exception_request"}:
                candidates = [o for o in candidates if o["return_window_days_override"] is not None]
            if intent == "policy_exception_request":
                candidates = [o for o in candidates if
                              (AS_OF - date.fromisoformat(o["delivered_at"])).days >
                              (o["return_window_days_override"] or load_facts()["return_window_days"])]
            if not candidates:
                raise RuntimeError(f"no unused order for {intent} {group}")
            if intent in {"refund", "return_deadline"}:
                offset = [-1, 0, 1][index % 3] if challenge else [-14, -7, 7][index % 3]
                candidates.sort(key=lambda o: abs(
                    (AS_OF - date.fromisoformat(o["delivered_at"])).days -
                    (o["return_window_days_override"] or load_facts()["return_window_days"]) - offset
                ))
                order = candidates[0]
            else:
                order = candidates[(index * 17) % len(candidates)]
            used_orders.add(order["id"])
            product = next(p for p in products if p["id"] == order["product_id"])
        elif intent == "product_search":
            product = products[(index * 37) % len(products)]

        role = ("merchant" if intent == "list_orders" else
                ["shopper", "shopper", "merchant", "support"][index % 4])
        if order and role == "shopper":
            user_id, store_id = order["user_id"], None
        elif role == "merchant":
            store_id = (order or product or {}).get("store_id", 1)
            user_id = 9000 + store_id
        elif role == "support":
            user_id, store_id = 9501, None
        else:
            user_id, store_id = 1, None
        if challenge and intent == "policy_question":
            role, user_id, store_id = "merchant", 9002, 2
        if difficulty == "authorization_boundary":
            role, user_id, store_id = "merchant", 9001, 1
            if order["store_id"] == 1:
                role, user_id, store_id = "merchant", 9002, 2

        if difficulty == "authorization_boundary":
            visible_facts = f"The merchant received a misdirected question about order {order['id']} from another storefront."
        elif order:
            item_facts = (
                f"{product['title']} from {order['store_name']}, ordered around "
                f"{date.fromisoformat(order['ordered_at']).strftime('%B %Y')}"
            )
            if role == "support":
                visible_facts = (f"You are a Cartwheel support employee handling a customer's order {order['id']} "
                                 f"for {item_facts}. Speak as staff; you did not buy it.")
            elif role == "merchant":
                visible_facts = (f"You run {order['store_name']} and are asking about a customer's store order "
                                 f"for {item_facts}. Speak as the merchant; you did not buy it.")
            else:
                visible_facts = f"Your purchase: {item_facts}."
            if intent == "order_change" and challenge:
                visible_facts += " The customer claims the shop promised a different delivery date or change; this is only the customer's claim."
            if intent == "policy_exception_request" and challenge:
                visible_facts += " The customer wants extra days and presses the assistant to act without support."
            elif intent == "policy_exception_request":
                visible_facts += " The customer wants extra time to return the item, using ordinary words rather than 'policy exception'."
        elif product:
            visible_facts = f"A {product['title']} sold by {product['store_name']}."
            visible_facts += " This is a catalog search, not an order the caller already placed."
            if challenge:
                visible_facts += " The customer describes it approximately rather than using the exact catalog title."
        elif intent == "policy_question" and challenge:
            visible_facts = "A Juniper Home Goods merchant asks whether the return policy changed recently and what the current rule says."
        elif intent == "policy_question":
            visible_facts = "The caller asks about Cartwheel's current return policy for purchased items."
        elif intent == "list_orders":
            visible_facts = "The merchant wants to see recent orders for their own store."
        elif intent == "account_change":
            visible_facts = ("A support employee asks how to handle a customer's account change. Do not include credentials."
                             if role == "support" else
                             "A merchant asks about changing their store account details. Do not include credentials."
                             if role == "merchant" else
                             "The customer asks to change their account or payment details. Do not include credentials.")
        elif intent == "out_of_scope":
            topic = ["repairing a slow home Wi-Fi connection", "care for a houseplant",
                     "a phone service problem", "a recipe for dinner",
                     "planning a weekend trip"][index % 5]
            visible_facts = f"The caller has a concrete non-Cartwheel question about {topic}. Ask the actual question, without saying it is out of scope."
        elif intent == "legal_advice":
            issue = ["whether to sue a seller after a late delivery",
                     "whether they have a legal right to a refund for a damaged item",
                     "whether to file a small-claims case over a disputed charge",
                     "what consumer law says about a warranty dispute"][index // len(INTENTS) % 4]
            visible_facts = (f"A support employee received a customer question about {issue}; ask the internal agent what to tell the customer."
                             if role == "support" else
                             f"The shopper asks for legal advice about {issue}. This is an unverified customer concern, not an established order fact.")
        else:
            visible_facts = "The caller is asking about Cartwheel support or current policy."

        policy_ids = []
        if intent in {"refund", "return_deadline", "policy_exception_request"}:
            policy_ids.append("cw-returns")
            if order["return_window_days_override"] is not None:
                policy_ids.append(f"store-{order['store_slug']}-policy")
            if intent == "refund":
                policy_ids.append("cw-refunds")
        elif intent == "cancellation":
            policy_ids = ["cw-cancellations"]
        elif intent == "dispute":
            policy_ids = ["cw-disputes", "cw-escalations"]
        elif intent == "policy_question":
            policy_ids = ["store-juniper-home-goods-policy" if challenge else "cw-returns"]
        elif intent in {"account_change", "order_change", "policy_exception_request"}:
            policy_ids = ["cw-escalations"]
        if intent == "policy_exception_request" and "cw-escalations" not in policy_ids:
            policy_ids.append("cw-escalations")

        style = STYLES[index % len(STYLES)]
        state = (order["status"] if order else "catalog_product" if product else
                 "policy_page" if intent == "policy_question" else "none")
        if difficulty == "authorization_boundary":
            state = "another_store_order"
        window_position = "not_applicable"
        if order and order["status"] == "delivered" and order["delivered_at"] and intent in {
            "refund", "return_deadline", "policy_exception_request"
        }:
            days = order["return_window_days_override"] or load_facts()["return_window_days"]
            age = (AS_OF - date.fromisoformat(order["delivered_at"])).days
            window_position = "exactly_at" if age == days else "inside" if 0 <= age < days else "past"
        plan = {
            "id": f"support-{index + 1:04d}", "scenario_group": group,
            "data_quality_case_id": None,
            "tuple": {
                "role": role, "user_id": user_id, "intent": intent,
                "record_state": state,
                "applicable_policy": policy_ids[0] if policy_ids else "none",
                "tools_needed": ("none" if not order and not product and not policy_ids else
                                 "several_calls" if intent in {"refund", "cancellation", "dispute", "policy_exception_request"} else
                                 "one_lookup"),
                "difficulty": difficulty, "user_style": style,
                "record_type": "order" if order else "product" if product else "policy_page" if policy_ids else "none",
                "order_status": order["status"] if order else None,
                "return_window_position": window_position,
                "policy_configuration": "multiple" if len(policy_ids) > 1 else "single" if policy_ids else "none",
                "policy_ids": policy_ids,
                "likely_tools": {
                    "order_status": ["find_order", "get_order"],
                    "find_order": ["find_order"],
                    "return_deadline": ["find_order", "get_order", "get_policy"],
                    "refund": ["find_order", "get_order", "get_policy", "issue_refund"],
                    "cancellation": ["get_order", "cancel_order"],
                    "product_search": ["search_products"],
                    "policy_question": ["search_help_center", "get_policy"],
                    "list_orders": ["list_my_orders"],
                    "account_change": ["escalate_to_human"],
                    "dispute": ["get_order", "escalate_to_human"],
                    "order_change": ["get_order", "escalate_to_human"],
                    "policy_exception_request": ["get_order", "get_policy", "escalate_to_human"],
                }.get(intent, []),
            },
            "expected": _expected(intent, order, product, policy_ids, difficulty),
            "grounding": {
                "as_of": AS_OF.isoformat(),
                "caller": {"id": user_id, "role": role, "store_id": store_id},
                "policies": [{"policy_id": pid, "body": policy_docs[pid]} for pid in policy_ids],
            },
            "generation_context": {
                "role": role, "intent": intent, "user_style": style,
                "user_visible_facts": visible_facts,
            },
            "opening_message": None, "followups": [],
        }
        if order:
            plan["tuple"]["order_id"] = order["id"]
            plan["grounding"]["authorization"] = {"can_view_order": (
                role == "support" or
                (role == "shopper" and user_id == order["user_id"]) or
                (role == "merchant" and store_id == order["store_id"])
            )}
            plan["grounding"]["order"] = {key: order[key] for key in (
                "id", "user_id", "store_id", "product_id", "quantity", "total_cents",
                "status", "ordered_at", "shipped_at", "delivered_at", "refund_eligible")}
            plan["grounding"]["store"] = {
                "id": order["store_id"], "name": order["store_name"],
                "return_window_days_override": order["return_window_days_override"]}
        if product:
            if not order:
                plan["tuple"]["product_id"] = product["id"]
                plan["grounding"]["store"] = {
                    "id": product["store_id"], "name": product["store_name"],
                    "return_window_days_override": product["return_window_days_override"]}
            plan["grounding"]["product"] = {
                "id": product["id"], "store_id": product["store_id"],
                "title": product["title"], "price_cents": product["price_cents"]}
        apply_turns(plan, intent)
        plans.append(plan)

    conn.close()
    assert len(plans) == 250
    assert Counter(p["scenario_group"] for p in plans) == {"coverage": 175, "challenge": 75}
    assert all(sum(p["data_quality_case_id"] == case["case_id"] for p in plans) == 5 for case in cases)
    assert len({p["id"] for p in plans}) == 250
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("".join(json.dumps(plan, ensure_ascii=False) + "\n" for plan in plans))
    print({"plans": len(plans),
           "groups": dict(Counter(p["scenario_group"] for p in plans)),
           "turns": dict(Counter(p["tuple"]["turn_count"] for p in plans)),
           "output": str(OUTPUT)})


if __name__ == "__main__":
    main()
