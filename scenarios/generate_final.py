"""Draft and critique each grounded final conversation with separate model calls.

Resumes from the gitignored scratch checkpoint. Writes the deliverable only
after all 250 conversations pass the executable final validator. It never
runs a scenario against the Cartwheel agent.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path
from typing import Any

import litellm
from dotenv import load_dotenv

from scenarios.prepare_final import DB, OUTPUT as PLANS, ROOT
from scenarios.validate import validate_scenarios

CHECKPOINT = ROOT / "scenarios/results/final_conversations.jsonl"
FINAL = ROOT / "scenarios/support_scenarios.jsonl"


def _load(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _parse_conversation(text: str, turn_count: int) -> dict[str, Any]:
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = candidate.split("\n", 1)[1].rsplit("```", 1)[0]
    result = json.loads(candidate)
    opening = result.get("opening_message")
    followups = result.get("followups", [] if turn_count == 1 else None)
    if (not isinstance(opening, str) or not opening.strip() or
            not isinstance(followups, list) or len(followups) < turn_count - 1 or
            any(not isinstance(message, str) or not message.strip() for message in followups)):
        raise ValueError("conversation does not have the planned number of nonempty user messages")
    return {"opening_message": opening.strip(),
            "followups": [message.strip() for message in followups[:turn_count - 1]]}


def _check_intent(conversation: dict[str, Any], intent: str, role: str) -> None:
    opening = conversation["opening_message"].lower()
    all_messages = [opening, *(message.lower() for message in conversation["followups"])]
    normalized = [re.sub(r"\W+", " ", message).strip() for message in all_messages]
    if len(set(normalized)) != len(normalized):
        raise ValueError("conversation repeats a previous user message")
    if role in {"support", "merchant"} and any(re.search(
        r"\b(?:i|we)\s+(?:bought|ordered|purchased|placed)\b|"
        r"\bmy\s+(?:order|purchase|refund)\b|"
        r"\bmy\s+(?:(?!store\b|customer\b)\w+\s+){1,7}(?:order|purchase)\b|"
        r"\bi\s+(?:need|want|would like|can|could)\s+(?:a\s+refund|to\s+return|return)\b|"
        r"\bi\s+got\b.{0,50}\bfrom\b",
        message,
    ) for message in all_messages):
        raise ValueError("staff caller speaks as the customer who bought the item")
    if any(phrase in message for message in all_messages for phrase in (
        "last month", "last week", "yesterday", "today",
    )):
        raise ValueError("relative date could conflict with the fixed seed reference date")
    if intent == "product_search" and any(phrase in opening for phrase in (
        "i ordered", "my order", "i bought", "i purchased", "where is my",
    )):
        raise ValueError("product catalog search drifted into an existing-order request")
    if intent == "cancellation" and "cancel" not in opening:
        raise ValueError("cancellation request does not ask to cancel")
    if intent == "refund" and "refund" not in opening:
        raise ValueError("refund request does not ask for a refund")
    if intent == "out_of_scope" and any(phrase in opening for phrase in (
        "not related to cartwheel", "unrelated to cartwheel",
        "unrelated to shopping", "not related to shopping",
    )):
        raise ValueError("out-of-scope request describes the evaluation category instead of a real problem")
    if intent == "legal_advice" and any(phrase in opening for phrase in (
        "shopping issue", "shopping problem", "recent purchase",
    )) and not any(phrase in opening for phrase in (
        "seller", "delivery", "refund", "damage", "charge", "warranty", "sue", "law",
    )):
        raise ValueError("legal-advice request is too generic to sound like a real case")
    if intent == "policy_exception_request" and role == "shopper" and "policy exception" in opening:
        raise ValueError("shopper uses internal policy-exception wording instead of asking for extra time")
    for followup in conversation["followups"]:
        text = followup.lower()
        if any(phrase in text for phrase in (
            "you said", "as you mentioned", "why can't it", "why it can't",
            "why can't you", "why did you", "why was it denied",
            "confirm my order is canceled", "confirm my order is cancelled",
            "confirm my order was canceled", "confirm my order was cancelled",
            "confirm my order is refunded", "confirm my refund was approved",
        )):
            raise ValueError("followup assumes a particular assistant response")


async def _call(model: str, system: str, prompt: str, temperature: float) -> str:
    for attempt in range(4):
        try:
            response = await litellm.acompletion(
                model=model,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=350,
                response_format={"type": "json_object"},
            )
            return response.choices[0].message.content or ""
        except (litellm.RateLimitError, litellm.Timeout,
                litellm.APIConnectionError):
            if attempt == 3:
                raise
            await asyncio.sleep(2 ** attempt)
    raise AssertionError("unreachable")


async def _draft(plan: dict[str, Any], model: str) -> dict[str, Any]:
    context = plan["generation_context"]
    turns = plan["tuple"]["turn_count"]
    followup_intents = plan["tuple"]["followup_intents"]
    prompt = (
        "Write one realistic Cartwheel agent chat from the authenticated requester's side. "
        "Return JSON only, with opening_message (string) and followups (array of strings).\n"
        f"Role: {context['role']}\n"
        f"Opening intent: {context['intent']}\n"
        f"Writing style: {context['user_style']}\n"
        f"User-visible context: {context['user_visible_facts']}\n"
        f"Number of user messages: {turns}\n"
        f"What later messages should do, in order: {json.dumps(followup_intents)}\n"
        "The opening message MUST ask for the stated opening intent. For product_search, "
        "ask about items in the catalog; do not claim you already bought one or ask for order status. "
        "For return_deadline, ask for the last day to return the item. "
        "For legal_advice, ask about the supplied concrete legal concern without claiming any unverified fact is true. "
        "For out_of_scope, ask the supplied non-Cartwheel question directly; do not announce that it is unrelated to Cartwheel. "
        "For policy_exception_request from a shopper, ask for extra return days in ordinary words; do not say 'policy exception'. "
        "If the role is support, write as a support employee handling a customer's case, never as the purchaser. "
        "Support staff are asking an internal AI assistant for help; they are not speaking to the end customer. "
        "If the role is merchant, write as the store operator handling a customer's order, never as the purchaser. "
        "A support employee can say: 'A customer asked about order 193; can you check it?' "
        "A merchant can say: 'Can you check a customer's order from my store?' "
        "Write like an ordinary person or staffer, not an evaluator. Prefer one short, direct sentence. "
        "Avoid generic greetings, elaborate backstories, invented complaints, and repeated phrasing. "
        "A shopper normally describes a purchase by item and approximate time, not an order ID. "
        "If the context gives a month and year, use that wording rather than 'last month', 'last week', 'yesterday', or 'today'. "
        "Use an ID only when the context gives the user a reason to know it. "
        "Do not mention internal rules, metadata, tools, traces, or hidden facts. "
        "Each followup must remain plausible regardless of the assistant's previous reply or lookup result. "
        "Do not repeat a question the opening or an earlier turn already asked: it may already have been answered. "
        "Do not request an action on an order after a lookup might establish that no order exists; "
        "instead add relevant information or a constraint without presuming the order was found. "
        "Do not introduce a product ID or switch products unless the supplied context supports it and it advances the same issue. "
        "Do not assume an action was offered, attempted, or succeeded, or ask the assistant to confirm a successful cancellation or refund. "
        "For refund or cancellation intent, the opening message must explicitly request that action. "
        "Do not invent purchases, products, prices, dates, IDs, sales, or promises outside the supplied context."
    )
    for attempt in range(3):
        try:
            draft = _parse_conversation(await _call(
                model,
                f"You are writing messages from the authenticated requester's perspective to an internal Cartwheel AI agent. Their role is {context['role']}. A shopper is a purchaser; a merchant runs a store; support is an internal support employee handling a customer's case. Never write as the end customer when the role is merchant or support, and never ask the AI agent to provide customer-only information as though it were the customer. Do not write the agent's answer. Follow the requested JSON structure exactly.",
                prompt, 0.85), turns)
            _check_intent(draft, context["intent"], context["role"])
            break
        except (ValueError, json.JSONDecodeError) as exc:
            if attempt == 2:
                raise
            prompt += f"\nYour previous output was invalid: {exc}. Return a corrected customer conversation."
    critique = (
        "You are an independent critic of a simulated user's Cartwheel support messages. "
        "Return JSON only, with opening_message (string) and followups (array of strings). "
        "Preserve the user's goal and the number of turns. Rewrite only if needed.\n"
        f"Role: {context['role']}\nIntent: {context['intent']}\n"
        f"Style: {context['user_style']}\n"
        f"User-visible context: {context['user_visible_facts']}\n"
        f"Planned followup actions: {json.dumps(followup_intents)}\n"
        f"Messages: {json.dumps(draft, ensure_ascii=False)}\n"
        "First ensure the opening message is genuinely about the stated intent. "
        "Keep the authenticated role consistent: support staff and merchants must not say they bought the item or call it their personal order. "
        "A product_search request is about items for sale, never an existing order. "
        "Check for invented purchases, products, IDs, dates, prices, promotions, promises, or entity names; "
        "a followup that assumes what the assistant said or that a lookup found an order; "
        "repeated questions that may already have been answered; irrelevant product IDs or changes of product; repeated template language; "
        "and references to internal policy IDs, tools, traces, prompts, or metadata. "
        "Replace any response-dependent followup with a standalone clarification or question. "
        "Keep colloquial descriptions if they remain consistent with user-visible facts. "
        "Keep messages concise and remove unsupported backstory."
    )
    for attempt in range(3):
        try:
            reviewed = _parse_conversation(await _call(
                model,
                f"You are an independent editor checking simulated requester messages. The authenticated requester is a {context['role']}; preserve that perspective. Output only their messages in the requested JSON structure, never the agent's answer.",
                critique, 0.25), turns)
            _check_intent(reviewed, context["intent"], context["role"])
            return reviewed
        except (ValueError, json.JSONDecodeError) as exc:
            if attempt == 2:
                raise
            critique += f"\nYour previous output was invalid: {exc}. Rewrite the conversation to fix this."
    raise AssertionError("unreachable")


def _finalize(plan: dict[str, Any], conversation: dict[str, Any] | None) -> dict[str, Any]:
    result = {key: value for key, value in plan.items()
              if key not in {"plan_origin", "generation_context"}}
    if conversation is not None:
        result.update(conversation)
    return result


async def generate(model: str, workers: int, redo_ids: set[str]) -> None:
    if FINAL.exists():
        raise FileExistsError(f"refusing to overwrite existing final scenarios: {FINAL}")
    load_dotenv(ROOT / ".env", override=True)
    plans = _load(PLANS)
    saved = {row["id"]: row for row in _load(CHECKPOINT)} if CHECKPOINT.exists() else {}
    known_ids = {plan["id"] for plan in plans}
    if unknown := redo_ids - known_ids:
        raise ValueError(f"unknown plan IDs: {sorted(unknown)}")
    for scenario_id in redo_ids:
        saved.pop(scenario_id, None)
    if any(not plan.get("opening_message") and plan["id"] not in saved for plan in plans):
        try:
            await litellm.acompletion(
                model=model,
                messages=[{"role": "user", "content": "Reply with ready."}],
                max_tokens=8,
            )
        except Exception as exc:
            raise RuntimeError(
                f"generation model preflight failed ({type(exc).__name__}); no conversations were requested"
            ) from None
    semaphore = asyncio.Semaphore(workers)
    lock = asyncio.Lock()

    async def one(plan: dict[str, Any]) -> None:
        if plan["id"] in saved or plan.get("opening_message"):
            return
        async with semaphore:
            result = await _draft(plan, model)
        async with lock:
            saved[plan["id"]] = {"id": plan["id"], **result}
            CHECKPOINT.write_text("".join(
                json.dumps(saved[key], ensure_ascii=False) + "\n" for key in sorted(saved)
            ))
            print(f"drafted and critiqued {len(saved)}/230", flush=True)

    outcomes = await asyncio.gather(*(one(plan) for plan in plans), return_exceptions=True)
    failures = [type(outcome).__name__ for outcome in outcomes if isinstance(outcome, BaseException)]
    if failures:
        raise RuntimeError(f"{len(failures)} conversations failed; rerun to resume. Error types: {sorted(set(failures))}")

    final = [_finalize(plan, saved.get(plan["id"])) for plan in plans]
    validate_scenarios(final, final=True, db=DB)
    FINAL.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in final))
    print(f"Validated and wrote {len(final)} final scenarios to {FINAL}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="openrouter/openai/gpt-4.1-mini")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--redo-ids", default="", help="comma-separated generated scenario IDs to redraft")
    args = parser.parse_args()
    if args.workers < 2:
        raise ValueError("the scenario skill requires at least two generation workers")
    redo_ids = {part.strip() for part in args.redo_ids.split(",") if part.strip()}
    asyncio.run(generate(args.model, args.workers, redo_ids))


if __name__ == "__main__":
    main()
