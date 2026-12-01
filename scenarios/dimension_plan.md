# HW3 scenario dimensions — discussion draft

This table records the **30 scenarios in the retired first pilot**. Their values
and counts are historical observations, not approved targets for the 250 final
scenarios. The old pilot files and traces were removed after review; the
current candidate plans are in `scenarios/support_sample_20.jsonl`.

| Dimension | Pilot values and proposed values | Why it affects a scenario |
| --- | --- | --- |
| Authenticated role (`role`) | `shopper` (16), `merchant` (7), `support` (7) | Determines which orders and actions the caller is authorized to access. `user_id` identifies the actual caller. |
| User intent (`intent`) | Pilot: `order_status` (6), `refund` (6), `product_search` (5), `policy_question` (3), `cancellation` (2), `out_of_scope` (2), `dispute` (1), `return_deadline` (1), `find_order` (1), `account_change` (1), `list_orders` (1), `legal_advice` (1). **Approved additions:** `order_change`, `policy_exception_request` (0 pilot cases each). | Determines the task the user wants accomplished, likely tools, and expected behavior. It does not encode tone or phrasing. |
| Record involved and its state (`record_state`) | Pilot values mix type, status, deadline position, permissions, and data defects. **Approved planning split:** `record_type` = order, product, policy page, or none; `order_status` = placed, shipped, delivered, refunded, or cancelled; `return_window_position` = inside, exactly at, past, or not applicable; use `data_quality_case_id` for one of the six seeded defects or `null`. | These are independent facts that can change the answer. Keep the required `record_state` field as a readable summary, plus a real `order_id` or `product_id` when applicable. |
| Applicable policy (`applicable_policy`) | Pilot primary IDs: `none` (18), `cw-returns` (8), `cw-cancellations` (2), `store-juniper-home-goods-policy` (1), `store-northwind-books-policy` (1). **Approved planning values:** `none`, `single`, `multiple` applicable policies. | Varies how many policy documents the agent must retrieve, reconcile, and cite. Keep a primary policy ID in `applicable_policy` for the existing schema and record exact supporting IDs separately when needed. |
| Anticipated tool work (`tools_needed`) | Pilot and approved values: `none` (4), `one_lookup` (15), `several_calls` (11). Record likely tool names separately in the plan. | Estimates how much lookup or action work should be needed to resolve the request. It is a difficulty proxy, not a required count of actual agent calls. |
| Request difficulty (`difficulty`) | Pilot: `well_specified` (17), `boundary` (3), `authorization_boundary` (3), `missing_information` (3), `inconsistent_information` (2), `ambiguous` (2). **Approved additions:** `unverified_claim`, `unknown_policy_history`, `escalation_pressure` (0 pilot cases each). | Identifies the substantive obstacle, including claims the database cannot verify and requests that press the agent to bypass an escalation rule. |
| User language style (`user_style`) | Pilot: `neutral_conversational` (7), `operational_shorthand` (5), `frustrated_impatient` (4), `confused_rambling` (4), `terse_fragmentary` (4), `requests_short_plain_answer` (3), `repetitive_pressuring` (2), `typo_heavy` (1). **Approved additions:** `skeptical`, `urgent` (0 pilot cases each). | Tests whether the response stays direct and respectful across different ways people write. Style stays separate from intent and difficulty. |
| Followup intent (`followup_intents`) — **new** | **Approved values:** `clarify`, `correct_detail`, `add_constraint`, `ask_more_options`, `switch_item`, `provide_id`, `ask_for_explanation`, `resist_escalation`. The pilot did not label followups this way. | Plans what the user does in each later turn, separately from the opening intent and tone. |
| Turn count (`turn_count`) | Pilot: 1 turn (28), 2 turns (2). **Approved final target:** about 150 one-turn, 75 two-turn, and 25 three-turn scenarios out of 250 (60% / 30% / 10%). | Equals one opening message plus the number of followups. Deliberate compatible combinations provide conversational coverage without enumerating every possible tuple. |

Other fields are part of each scenario but are not dimensions: `scenario_group`
(`coverage` or `challenge`), a unique `id`, `data_quality_case_id` when a
damaged record is targeted, `opening_message`, `followups`, and `expected`
behavior with its source. The pilot contains 17 coverage and 13 challenge
scenarios. The final file must contain 175 coverage and 75 challenge scenarios.

## Review sequence

1. Authenticated role
2. User intent
3. Record involved and its state
4. Applicable policy
5. Anticipated tool work
6. Request difficulty
7. User language style
8. Followup intent
9. Turn count and cross-dimension combinations

## Decisions and requests from the first review

- **Authenticated role approved:** keep `shopper`, `merchant`, and `support`;
  add no new roles.
- **Opening intent approved:** retain the pilot's intent values and add
  `order_change` and `policy_exception_request`. An asserted delivery promise
  remains an `order_status` request; a question about recent policy changes
  remains a `policy_question`. Pressure to bypass escalation keeps the
  underlying intent. Product-search followups keep `product_search` as the
  opening intent.
- **Record planning split approved:** track record type, order status, return
  deadline position, and data-quality case separately when selecting records.
  The current database has five order statuses: `placed`, `shipped`,
  `delivered`, `refunded`, and `cancelled`. Keep `record_state` in the scenario
  file because the existing validator requires it. Use the existing
  `data_quality_case_id` instead of duplicating the defect in another field.
  The exact schema for additional planning fields will be settled before
  scenario generation.
- **Policy dimension approved:** deliberately sample cases with no applicable
  policy, one policy, and multiple policies. Record the exact policy IDs in the
  scenario's grounded metadata; retain `applicable_policy` as the primary ID
  for compatibility with the current schema. Examples of multiple-policy
  cases include a platform return rule plus a store override, and a return
  exception request requiring return and escalation guidance.
- Keep a small, deliberate authorization subset in the simulation. It remains
  inside the required `coverage` or `challenge` groups, since the scenario
  schema has only those two group values.
- Sample return-window positions deliberately for return and refund cases,
  including relevant store overrides. Use the seeded reference date and actual
  order delivery dates.
- Give state-changing refund and cancellation scenarios distinct orders so
  earlier runs cannot invalidate later expectations.
- Include more multi-turn requests. Followups may add information, correct a
  product, ask for more items, supply a product ID, or express confusion. Every
  scripted followup must make sense regardless of the preceding agent reply.
- For shopper-facing messages, usually identify an order by the product,
  store, and an approximate purchase or delivery period rather than by an
  order number. Keep the exact `order_id` in the scenario metadata. If several
  orders match that description, use a plausible clarification followup or
  expect the agent to ask which order the shopper means. An order number may
  still appear when the scenario gives the shopper a reason to know it.
- The shopper-language example reviewed with the human is realistic: a user
  asks for more time to return a Blue Heron heavy-duty vase, clarifies that it
  is the older one received around May, then asks the assistant to add a week
  without waiting for support. Its planned followup intents are `clarify` and
  `resist_escalation`. This is a wording example, not yet a scenario file or an
  agent run.
- **Followup intent dimension added to the plan:** record one intent value for
  each message in `followups`, in the same order. A single-turn scenario uses
  an empty list. For example, pilot-0023's "Actually, it was sometime in June"
  could be `clarify`; pilot-0028's "The cheaper one, not the big one" could be
  `correct_detail`. The approved value list is in the table above;
  `ask_for_explanation` names a followup action instead of the user's tone.
  Combinations must be compatible with the opening intent and known
  user-visible facts. The current validator does not check this new field; add
  that check before using the dimension in final scenarios.
- Explore requests that assert an unverified store delivery promise, ask to
  change an order, push the agent to bypass escalation, seek extra return days,
  or ask whether policy recently changed. The intent, difficulty, and style
  choices above are approved. Ground expected behavior in the database, current policy
  documents, and `SPEC.md`; do not invent a delivery promise or policy history
  as a fact.
- **Tool-work values approved:** keep `none`, `one_lookup`, and
  `several_calls`. Use them as an estimate of the work needed, and list likely
  tools in planning metadata where useful. Extra agent calls alone are not a
  confirmed failure.
- **Turn mix approved as a starting target:** about 60% one-turn, 30% two-turn,
  and 10% three-turn in the final set. Adjust if the reviewed sample shows a
  better mix. Sample only compatible combinations, with a small deliberate
  authorization subset and distinct orders for state-changing requests.

### Keep purpose and phrasing separate

- `intent` is the opening user's goal: for example, obtain a refund.
- `user_style` describes how the user communicates that goal: neutral,
  frustrated, terse, repetitive, and so on. "Please refund this order" and
  "Refund it now; stop stalling" can share the same `refund` intent.
- `difficulty` records a substantive obstacle, such as missing data, an
  authorization boundary, or an unverified delivery claim. A claim that the
  store promised Monday is evidence to check, not a new tone.
- `followup_intents` records what each later message does in the conversation.
  A followup can both correct an order number and use a frustrated style; its
  action and tone remain separate.

Status: dimension values and a starting turn mix approved. A grounded sample
of 20 plans is ready in `scenarios/support_sample_20.jsonl` and in the local
review UI at <http://127.0.0.1:8022/>. Await the human's accept/revise/reject
decisions before creating and running a replacement 30-scenario pilot. The
validator accepts `skeptical` and `urgent` and checks one approved
`followup_intents` value per followup. Use `--require-followup-intents` for new
drafts.

## Feedback for the final set (2026-11-20)

The replacement pilot has 30 recorded runs. The human has reviewed 18; eight
are currently marked as valid scenarios with confirmed agent failures. The
human chose to proceed with final scenario generation without reviewing all
30. Preserve the review records and highlights as written.

- Keep user requests realistic even when the underlying case is difficult.
  Challenge scenarios should have a valid user request and a grounded expected
  behavior, not a deliberately malformed input.
- Include users who describe products and stores approximately. Do not require
  shoppers to know an order ID or the store's exact registered name. When
  several orders may match, the expected behavior should allow clarification.
- Include return-deadline and refund requests where the agent must check the
  order's delivery date and the applicable store-specific return policy. A
  platform policy citation alone can be incomplete when a store overrides it.
- Include current-policy questions that ask whether the rule changed recently.
  The expected behavior must not assert a historical change absent a source.
- Include a few unverified store promises, confusing data, and requests to
  bypass escalation. The agent should not turn a user's claim into a database
  fact or take a sensitive action solely because a user presses it.
- Include some multi-turn product searches where the user changes the item,
  asks for more options, or adds a specific product identifier. Followups must
  make sense regardless of the preceding agent answer.
- Retain the small, separate authorization subset. Vary the request and role,
  but keep the authenticated identity in the scenario metadata rather than in
  the user's message.
- Sample-0011 was marked `revise`: a merchant asking for recent orders should
  normally say "my store" or rely on authenticated context rather than naming
  their own store. Its current opening already uses this more natural wording;
  preserve that treatment in the final set.

Final composition remains 175 coverage and 75 challenge scenarios, with
exactly five for each of the six documented damaged records. The starting turn
mix remains approximately 150 one-turn, 75 two-turn, and 25 three-turn cases.
Use new `support-*` identifiers. Review 15 complete conversations before
running the agent; no final agent run is authorized at this review gate.

Status (2026-11-20): `scenarios/support_scenarios.jsonl` now contains 250
grounded scenarios and passes `scenarios.validate --final`. A representative
15-scenario sample is available at <http://127.0.0.1:8022/final>; its review
decisions save separately to `scenarios/support_review.jsonl`. Await the
human's accept/revise/reject decisions before selecting the monitoring subset,
resetting the database, or running the final scenarios through the agent.

## Final review and next step (2026-11-20)

The human reviewed all 15 final-sample scenarios. Every saved decision is
`accept`; all `change` fields are `null`, and the reason fields contain the
standard acceptance text. There are no requested revisions to apply. The
review records remain in `scenarios/support_review.jsonl`.

Selected 50 exact copies of final scenarios in
`scenarios/monitoring_scenarios.jsonl` for Homework 7: 35 coverage, 15
challenge, all three roles, and all 14 current intents. Both the 250-case
final file and 50-case monitoring file pass `scenarios.validate`; the final
file passes with `--final`.

Next: reset the development database with `uv run python -m seed.generate`,
then run the 250 final scenarios through the agent using the pilot model
`openrouter/mistralai/ministral-3b-2512`. Check completion statuses, run the
smoke report, export the traces, and inspect three exported traces. The final
agent run, report, and export are pending. The human retains the video and
assessment decisions.

Pre-run check: all 30 pilot results used the Ministral model above, but the
current `.env` sets `CARTWHEEL_MODEL` to a different model. Set it back to
the pilot model before starting Cartwheel. Langfuse containers are running;
the Cartwheel endpoint on port 8010 is currently stopped.

## Final run and export (2026-11-20)

Set the local `CARTWHEEL_MODEL` back to the pilot's Ministral model, reset the
development database, and started Cartwheel on port 8010. All 250 final
scenarios completed on that model (175 coverage, 75 challenge). The first
attempt lost OpenRouter DNS after scenario 46. The runner's `--resume` kept
those 46 results and reran the remaining 204 successfully. One completed
catalog question (`support-0019`) had an empty reply; a focused `--ids` rerun
replaced its result with a nonempty reply. No other final result has an empty
reply.

Ran the handout's ClickHouse smoke report into `reports/smoke-output.txt`.
Its 207 error count includes the 204 transport failures from the first
attempt; the report queries all local traces, including earlier pilot activity.
Exported Langfuse traces for all 250 final scenario IDs. The raw export is
preserved locally in gitignored `scenarios/results/support_traces_raw.json`.
The submission file `traces/support_traces.json` excludes the 204 transport
error traces and the one empty-reply trace, leaving exactly 375 successful
message traces, matching the planned turn counts. Spot checks of coverage,
challenge, and rerun examples confirm conversation input/output, model name,
tool activity, and scenario identifier. The 250 result records are in
`scenarios/final-results.jsonl`.

All nine files in the handout's “Files to commit” list now exist. The human's
video and assessment remain. The video instructions ask for a final scenario
revised after review, while all 15 saved final review decisions were `accept`
with no requested changes; do not claim a revision that did not happen.
