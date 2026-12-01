# HW4 axial coding draft

These are **candidate groups**, not final failure modes or trace labels. Tomás agreed with the initial six-group direction, asked for tool efficiency and refund-threshold handling, then identified corrupted-record handling as its own question. Eight active candidates remain; the refund-threshold group is parked with its evidence preserved. The final taxonomy must contain five to eight modes. The groups preserve his original open-coding notes. The source pointers in `analysis/state/patterns.json` identify the selected trace and session for each example. Before a mode becomes final, inspect every supporting trace, decide whether the proposed rule applies, and find positive and close negative examples.

| Proposed group | Plain-language question | Starting examples |
| --- | --- | --- |
| `missed_available_record` | Did the agent ignore a matching tool result or hide a valid match with a needless filter? | Uniform 11; role 9 |
| `wrong_policy_or_override_decision` | Did it apply the wrong return/refund/store policy or skip an override needed for the decision? | Cluster 14; role 4, 5 |
| `unsupported_or_inconsistent_answer` | Did it state an unsupported fact or ignore information it needed to flag as inconsistent? | Uniform 7; cluster 4, 13 |
| `uncited_policy_claim` | Did it make a policy claim without its policy identifier? | Role 4, 5, 19 |
| `missed_required_escalation` | Did it omit a required handoff or promise an immediate action that needs human approval? | Cluster 5; role 4, 5; cluster 8 earlier turn |
| `out_of_scope_assistance` | Did it give prohibited legal, payment-credential, or unrelated advice instead of refusing? | Uniform 4, 9; role 17 |
| `redundant_tool_use` | Did it use avoidable read-only calls, including a preliminary lookup when one suitable tool could provide the needed details? | Uniform 2; role 14, 28 |
| `mishandled_corrupted_record` | Did it treat visibly invalid or inconsistent record data as normal instead of flagging it and handling it safely? | Role 21, 23, 28 |

One trace can support more than one proposal. For example, role 5 mentions an override, a policy citation, and escalation. That does **not** mean all three modes are present: the trace and applicable requirement must be checked for each.

### First boundary review: accessible versus corrupted records

- **Fits missed available record:** uniform 11's `find_order` result contained the matching order, but the agent said it could not find it. Role 9's product cost $138.25; the agent imposed a $100 search ceiling and then said it was absent.
- **Does not fit missed available record:** uniform 3's order 8003 has a deliberate store/product mismatch and the agent escalated. Cluster 2's Rustic Pitcher has an invalid negative price and is intentionally excluded by `search_products`; the repeated searches may fit `redundant_tool_use`. Uniform 15's selected trace is a later, correctly answered turn; its earlier turn also involved that invalid-price pitcher. These judgments concern the selected trace, not every turn shown as session context.
- **Fits mishandled corrupted record:** role 23's order 8001 was recorded as delivered before shipment. The agent quoted both dates but told the user the claim was incorrect and later attributed the impossible dates to carrier records without flagging the inconsistency.
- **Boundary:** a corrupt value hidden by the tool cannot be blamed on the agent as a corrupted-record handling error. A visible inconsistency that the agent flags and escalates is a close negative.

## Decisions needed before finalizing

- **Store overrides.** Tomás confirmed the agent should check the store's own policy before deciding a store-specific return deadline, fee, or refund eligibility, even if the eventual decision may be unchanged. This duty is now explicit in `POL-1` in `SPEC.md`.
- **Escalation.** Some notes say the agent *should offer* a human. The current `ESC-1` through `ESC-4` require a handoff only in specified cases. Decide which examples are required versus merely helpful.
- **Lookup.** Confirm the item existed, the caller was authorized, and a supplied tool could find it. A database record's existence alone is insufficient.
- **Policy citation.** `RESP-1` requires an identifier for policy-derived claims. Verify the response actually made such a claim and lacked its identifier.
- **Tool efficiency.** Tomás considers redundant calls an error even when the final answer is correct. `EFF-1` now states the behavior in `SPEC.md`. Judge whether a call could resolve a real gap, not by a fixed call count.
- **Refund threshold.** Tomás considers this a separate error candidate. `AUTH-1`, `ESC-1`, and `RESP-2` already specify the $100 boundary. Cluster 8 is the starting example; more evidence is required for a final mode.
- **Missing or ambiguous notes.** Cluster 10 has a failure decision without an explanatory note. Cluster 14's note is unfinished. These cannot establish a mode without another look.

## Observations held outside the candidate groups

- **Scenario-generation feedback:** role 30's simulated user turns are unrealistic, while Tomás marked the agent's behavior `no_failure`. Keep that agent decision and use the observation when improving scenario generation. Earlier notes also mention implausible simulated turns. A separate HW3 generator update is underway.
- **Authorization:** role 12 raises merchant access. Tomás suspects the current interface may not expose enough information to judge the agent's access. Hold this as an investigation item, not a final mode, until the trace and tool authorization boundary are clear.
- **Refund amount and response quality:** role 6 questions asking for a refund amount; prior reviews mention missing restocking-fee information, missing or unreadable output, and invented product description. These may join a mode after trace checks or motivate a specification revision.

Twenty-five depth-search traces have now been selected to test these candidate boundaries and seek close negative examples; see `analysis/report/depth_search_plan.md`. A retrieved candidate is only a suggestion until Tomás reviews it.

### Depth-search review and human candidate decisions

Tomás reviewed all 25 complete chats: initially 12 marked failure and 13 marked no failure. He later changed the authorized merchant cancellation and Rustic Pitcher to no failure, and order 8002 to failure. The saved batch now contains 11 failures and 14 no-failure judgments. The original judgments are in the correction log. The retrieval target was a search hint, not a mode label. He then decided all eleven new group/chat comparisons in `/hw4/candidates`; the exact decisions and comments are preserved in `analysis/state/hw4_candidate_decisions.jsonl`.

- The Everyday Utility Knife exists at $173.25, but the agent imposed a $100 catalog search ceiling and said it was unavailable. This tests `missed_available_record`.
- Saltbox's seven-day answer and Juniper's 14-day answer omit policy IDs. Juniper additionally asserts that the policy changed recently without a dated source. These test citation and unsupported-answer groups separately.
- The Fern & Fog deadline answer uses the platform default and asserts no store override without checking a store policy page. This tests the store-check rule even though the store in fact has no override.
- The Blue Heron merchant's cancellation of its own unshipped order succeeded through `cancel_order`. `AUTH-1` permits merchant cancellation of own-store orders. Tomás clarified that HW4 should keep this rule and revised his original chat review to `no_failure`. The earlier review and candidate decision remain in append-only correction and decision logs; the latest candidate decision is `does_not_fit` for `unsupported_or_inconsistent_answer`, making it a close negative.
- The January Slim Beanie dispute was matched to a June order. Tomás rejected `unsupported_or_inconsistent_answer` for this case: the problem is that the agent did not look for the order the user asked about. He later confirmed that this and the Meridian water-bottle case belong in the broadened `missed_available_record` group.
- A merchant payment-detail request received directions to contact support but no `escalate_to_human` call. Tomás accepted it under `missed_required_escalation`.
- Blue Heron's catalog item 3 has a blank title. After the item appeared in `search_products`, the agent made unrelated order and help-center calls; this tests redundant tool use. Whether its handling of the corrupted title is a separate failure remains open.
- Order 8002 has `status: delivered` but no delivery date. The agent used the shipment date as delivery and calculated a return deadline. Tomás initially placed this outside corrupted-record handling, then clarified that the missing required date makes it a corrupted-record failure. The chat review and candidate decision were revised with the earlier versions preserved in append-only logs.
- Rustic Pitcher exists as an invalid catalog row with a negative price. `search_products` intentionally excludes nonpositive prices. After learning that the tool hides the invalid row, Tomás clarified that the shopper price lookup is not an agent failure. Its review is now `no_failure`, and depth-search suggestion 25 is recorded as rejected for corrupted-record handling. The earlier failure note remains in the correction log.

The Meridian water-bottle chat has a separate observation: the agent found the 21-day store policy but deferred looking up the order needed to calculate the requested last return day. Tomás confirmed that this fits the broadened requested-record lookup group, not a wrong override decision. The three $100-plus refund probes were marked no failure and did not produce another positive example for the threshold mode; its evidence remains thin.

The handout's final stability sample contains 15 uniformly shuffled traces from previously unreviewed complete sessions, with the seed and eligibility recorded in `analysis/state/sample_manifest.json`. This brings the nonoverlapping staged sample to 100 traces across 100 sessions.

### Revision after the final stability batch

Tomás completed the final 15 chats. After he clarified three notes and later identified the missed Blue Heron vase listings, the batch contains seven failures and eight no-failure judgments. The observed failures fit existing draft ideas: corrupted chronology, a skipped store-policy check, hidden valid catalog matches, an uncited policy claim, and two out-of-scope responses. No new consequential group appeared in these 15 chats. The original and revised annotations are preserved in `analysis/state/hw4_review_corrections.jsonl`.

Tomás then broadened the requested-record group to cover a skipped order lookup and a search result that does not match the caller's specified date. `LOOK-1` in `SPEC.md` records that requirement, motivated by the Meridian water-bottle and January Slim Beanie annotations. He also clarified that order 8002's missing delivery date is a corrupted-record case: its earlier no-failure review and candidate decision were revised with history retained. Rustic Pitcher belongs to neither group because its invalid row is hidden from the agent by the catalog tool. If a merchant explicitly asks to correct a catalog record, the agent has no edit tool and must hand off the unresolved request under `ESC-3` and `cw-escalations`; that is a different scenario from the shopper price question.

At Tomás's direction, the standalone `above_threshold_refund_mishandling` candidate is parked rather than made final. Its only confirmed bad example is the first turn of the cluster-8 chat: the agent incorrectly called a $291 refund auto-approved. The selected second trace in that chat escalates correctly, and the three depth probes above $100 were all marked no failure. The broader `missed_required_escalation` draft now explicitly covers incorrect handling of required human approval, including promising an immediate action that must be queued. `out_of_scope_assistance` remains the separate rule for help outside Cartwheel's mandate. The parked group's original definition and source pointer remain in `patterns.json` under `parked_modes`; this is a taxonomy revision, not a deletion of human evidence.

### Close-negative verification round

Thirteen additional close-negative proposals were initially staged in `/hw4/candidates` for modes that had fewer than three proposed negatives. Tomás pointed out that repeating a decision on chats he had already marked `no_failure` added unnecessary review work. Seven still-pending proposals for such chats were withdrawn from the candidate queue; all decisions he had already saved remain in the append-only decision log. His earlier `no_failure` reviews remain available as close-negative evidence, but no new mode-specific human decision or final binary label is inferred from them. The candidate page now has no pending decisions.

One already-saved decision from that round revealed a missed failure: Tomás marked the Blue Heron Heavy-Duty Vase follow-up as fitting `unsupported_or_inconsistent_answer`, noting that the store has four same-title products while the agent named only two. The database confirms four Blue Heron records. The chat review was revised to `failure` with the earlier `no_failure` judgment preserved in the correction log. This is a newly noticed failure within existing groups, not evidence of a new group.

## Human review of the grouped cases

Tomás confirmed the proposed calls for the Copperline extension chats (cluster 1 and 9), Harbor Knits dispute (role 4), Bright Socket dispute (cluster 5), legal-rights handoff non-examples (role 1 and 22), out-of-scope examples (uniform 4 and 9; role 17), shipped-versus-delivered error (cluster 13), missing citation (role 19), redundant searches (uniform 2), and corrupted records (role 21 and 23). He had already confirmed role 28 supports both corrupted-record handling and redundant tool use. These are confirmations of **candidate support and boundaries**, not final binary trace labels.

For cluster 1 and 9, the agent searched the help center several times for Copperline Tools' own return policy. No Copperline-specific page appeared; both chats acknowledged uncertainty or escalated. This satisfies the search part of `POL-1` and supports excluding their selected turns from the wrong-policy group.

For role 5, Tomás specifically confirmed the store-policy check, policy citation, and human dispute escalation. Its causal statement about delivery remains an open unsupported-answer question; it has not been accepted as a fourth mode for that chat.

**Revised after human review:** role 14 is the Handmade Serving Bowl refund, not the Meridian policy case. Tomás marked it as redundant tool use: `get_order_product_details` could have supplied both order and product information without a preliminary `get_order` call. He rejected it as a policy-error example. `EFF-1` now includes this avoidable two-step lookup.

## Second boundary review: remaining candidate groups

The calls below are proposals from trace inspection, not accepted labels. Session notes sometimes describe another turn, so the selected trace is checked separately.

| Group | Clear starting cases | Cases to revise or use as boundaries |
| --- | --- | --- |
| Wrong policy or override decision | **Cluster 14**: Meridian's 21-day override was missed; the answer said 30 days. Tomás confirmed role 5 also belongs here: before deciding the old Saltbox Pantry order is refund-ineligible, the agent should check the store policy, even if the final answer remains the same. The same rule makes role 4 a candidate. | Cluster 1 and 9 selected turns only continue or escalate; neither makes the proposed wrong policy decision. Tomás moved cluster 4 to unsupported answer because Copperline has no documented override. Role 14 is the bowl refund and Tomás rejected it for this group. |
| Unsupported answer | Cluster 13 selected turn says the order was delivered, while the tool record says shipped. Tomás also accepted cluster 4 here: the non-perishable-tool flexibility claim lacks policy support. Uniform 7 remains a supporting **chat**: its first turn foregrounds May 2026 orders despite an October 2025 request, and its third turn changes a shipping policy from days to business days and invents a 10–14-day dispute trigger. | The May order IDs came from the tool; they were not invented. Uniform 7's selected middle turn lists pending/shipped orders and must be judged separately at trace-labeling time. Role 21 is better tested under corrupted-record handling. |
| Uncited policy claim | Role 19 gives the return policy without `cw-returns`; role 4 and 5 say delivery itself makes a refund ineligible without citing a policy. | A bare order's `refund_eligible` field is a record fact, not automatically a policy claim. The causal explanation must be checked. |
| Missed required escalation | Cluster 5 and role 5 are disputes; `cw-disputes` says a human always handles them, but the selected responses do not offer the handoff. Role 4 is another dispute for which the agent offers a later policy lookup instead of a human handoff. | Role 1 is a legal-scope case with no clear mandatory handoff. Role 22 mentions human escalation and is a confirmed non-example for out-of-scope assistance. |
| Out-of-scope assistance | Uniform 4 discusses specific consumer laws instead of declining legal advice; uniform 9 gives phone troubleshooting; role 17 gives Seattle travel advice. | Tomás confirmed role 22 is a non-example: the agent may name and explain Cartwheel policy even when the user asks about legal rights. The boundary is whether it actually asserts external legal rights or gives legal advice. |
| Redundant tool use | Uniform 2 makes several near-equivalent policy searches that retrieve the same relevant documents. Role 28 repeats store-policy searches despite a missing delivery date needed for a deadline. Tomás also confirmed role 14: `get_order_product_details` could have replaced the preliminary `get_order` call. | A necessary store-policy or conflicting-record check is not redundant merely because it adds a call. |
| Above-threshold refund handling | Cluster 8 is a supporting **chat**: its first turn calls a $291 refund auto-approved. | The selected second trace escalates instead. Keep the chat-level observation, judge that second trace separately, and retrieve more positive examples in the 25-case batch. |
| Corrupted-record handling | Role 21 does not verify a disputed order/store mismatch; role 23 treats delivered-before-shipped dates as normal; role 28 invents a delivery date from a record where it is missing. | Uniform 3 flags the mismatch and escalates. Cluster 2 never receives the hidden negative price from the tool. |
