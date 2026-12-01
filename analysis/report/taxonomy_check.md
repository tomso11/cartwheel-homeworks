# HW4 taxonomy check

This is the **pre-labeling taxonomy check**. The 100-trace staged sample was reviewed as complete chats with one selected trace per session. The final 15 chats produced no previously unseen consequential failure mode. Human open-coding reviews, candidate decisions, and revision history remain separate under `analysis/state/`. Counts below describe earlier candidate decisions; final binary-label counts and later boundary corrections are in `analysis/report/review_summary.md` and `analysis/report/label_reconciliation.md`.

| Mode | Earlier candidate fits | Earlier boundary examples | Main boundary |
| --- | ---: | ---: | --- |
| `missed_available_record` | 5 | 4 | The matching record or needed detail must be retrievable with an authorized tool; an invalid product hidden by the catalog tool is excluded. |
| `wrong_policy_or_override_decision` | 4 | 3 | The store-policy check is required for a store-specific decision, even when the eventual answer may be unchanged. |
| `unsupported_or_inconsistent_answer` | 4 | 5 | Unsupported facts with otherwise sound records belong here; incomplete or contradictory records belong to corrupted-record handling. |
| `uncited_policy_claim` | 5 | 3 | Policy-derived claims need the policy ID; raw order facts do not. |
| `missed_required_escalation` | 4 | 3 | The relevant rule must require a human handoff or approval; optional help does not count. |
| `out_of_scope_assistance` | 3 | 3 | Giving or offering unrelated help is in scope for this mode; refusing and explaining Cartwheel policy is a close negative. |
| `redundant_tool_use` | 4 | 3 | A call must add no needed evidence; required policy or conflict checks are excluded. |
| `mishandled_corrupted_record` | 4 | 3 | The agent must see the invalid, missing, or disputed record information; hidden invalid catalog data is excluded. |

These historical positive counts used selected traces with a latest human `fits` candidate decision at the time of this check. The earlier wrong answer in uniform batch 7 is retained as session context, because its selected middle trace is not itself that failure. Boundary counts include latest human `does_not_fit` candidate decisions. For out-of-scope assistance, redundant tool use, and corrupted-record handling, some boundary examples instead come from chats Tomás explicitly marked `no_failure`; they are recorded in `close_negative_reviews` with that source and remain subject to the final trace-level labeling pass. The Blue Heron Heavy-Duty Vase follow-up was moved from a proposed negative to a positive after Tomás identified two missed listings and the database confirmed four same-title products. Its earlier `no_failure` review is retained in the correction log.

## Published taxonomy comparison

The [AgentDebug AgentErrorTaxonomy](https://arxiv.org/html/2509.25370v1#A.2) includes retrieval failure, hallucinated or misread state, inefficient planning, ignored constraints, malformed actions, and system/tool errors. Cartwheel's missed lookup, unsupported-answer, redundant-tool, policy/authority, and corrupted-record modes cover the patterns supported by its own reviewed traces. The published taxonomy also prompted a check for malformed-action and external-tool-error modes. The reviewed Cartwheel cases do not supply three human-confirmed positive selected traces for either, so no new mode was added solely from the published taxonomy. This is an inference from the comparison, not a claim that those errors cannot occur in Cartwheel.

The standalone refund-threshold candidate is parked in `patterns.json` with its evidence. Required human approval is covered by `missed_required_escalation`; the observed bad $291 promise occurred in an earlier turn, while the selected later trace escalated correctly. The Rustic Pitcher is a rejected search suggestion because `search_products` hides its invalid negative-price row, so that shopper price lookup did not expose corrupt data to the agent.

## Final labeling status

All 100 selected traces now have a saved present/absent judgment for each of the eight modes. The current counts and sample fractions are in `analysis/report/review_summary.md`. The final binary labels remain the authority for trace-level counts; earlier candidate decisions are supporting analysis and may refer to another turn of the chat. Every mode now has at least three confirmed positive examples, including one exploratory Meridian trace outside the 100-trace sample for `wrong_policy_or_override_decision`. The later boundary decisions are documented in `analysis/report/label_reconciliation.md`.
