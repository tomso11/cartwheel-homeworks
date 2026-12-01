# HW4 review summary

## Reviewed sample

Tomás reviewed 100 distinct selected traces in 100 complete Cartwheel sessions. The interface displayed every turn in each session as context. The manifest selected one trace per session for the final binary judgments. The sample was deliberately mixed rather than representative of all Cartwheel traffic.

| Selection batch | Selected traces | Chat failures | Chats marked no failure |
| --- | ---: | ---: | ---: |
| Uniform random | 15 | 8 | 7 |
| Structural cluster representatives | 15 | 10 | 5 |
| Caller role strata | 30 | 15 | 15 |
| Depth searches for candidates and boundaries | 25 | 11 | 14 |
| Final uniform stability check | 15 | 7 | 8 |
| **Total** | **100** | **51** | **49** |

The final 15 reviewed chats produced **zero previously unseen consequential failure modes**. All 100 selected traces have one saved present or absent judgment for each of the eight final modes (800 judgments). The original session reviews and comments remain in `analysis/state/hw4_session_reviews.json`; a submission mirror is in `analysis/state/annotations.json`. Final per-mode judgments are in `analysis/state/labels/` and were written through the review app's Langfuse score path.

## Current sample fractions

These are fractions of the **100 selected traces**, not prevalence estimates. The depth-search and cluster batches intentionally change the sample composition. The counts below reflect the saved final binary judgments as of this report; see the reconciliation issue below.

| Failure mode | Present | Absent | Sample fraction present |
| --- | ---: | ---: | ---: |
| `missed_available_record` | 15 | 85 | 15% |
| `wrong_policy_or_override_decision` | 2 | 98 | 2% |
| `unsupported_or_inconsistent_answer` | 3 | 97 | 3% |
| `uncited_policy_claim` | 9 | 91 | 9% |
| `missed_required_escalation` | 4 | 96 | 4% |
| `out_of_scope_assistance` | 3 | 97 | 3% |
| `redundant_tool_use` | 5 | 95 | 5% |
| `mishandled_corrupted_record` | 3 | 97 | 3% |

A chat-level failure can occur in a different turn from the manifest's selected trace. Also, the initial open-coding pass recorded the first failure, while structured labeling permits multiple modes in one selected trace. Thus 51 chats were marked as containing a failure, while 31 selected traces currently have at least one present final mode.

## Taxonomy revision and search boundary

Tomás parked the separate `above_threshold_refund_mishandling` candidate after checking the evidence. Its bad $291 promise occurred in an earlier turn of one chat; the selected later trace handled approval correctly, and the three targeted depth-search probes did not establish more positive examples. The requirement for human approval remains within `missed_required_escalation`; the original candidate and supporting note remain in `patterns.json` and the revision history.

One rejected search suggestion concerned the Rustic Pitcher. The catalog contains an invalid negative-price row, but `search_products` hides it. In the shopper price-lookup trace, the agent never saw the corrupt row, so the suggested `mishandled_corrupted_record` label was rejected. The rejection is recorded in `analysis/state/hw4_suggestion_reviews.jsonl` and the original human correction remains in `analysis/state/hw4_review_corrections.jsonl`.

The taxonomy check in `analysis/report/taxonomy_check.md` documents the pre-labeling grouping and comparison with the published AgentDebug taxonomy. `analysis/state/patterns.json` now separately lists final human-labeled positive and close-negative examples for every mode; earlier candidate support remains in the file as history. Cartwheel-specific revisions to `LOOK-1`, `POL-1`, and `EFF-1` in `SPEC.md` came from the reviewed cases.

## Final label reconciliation

The saved final labels are authoritative. Tomás confirmed that the Juniper Home Goods “updated recently” claim is an `unsupported_or_inconsistent_answer` failure; that score was corrected in Langfuse and the local append-only label history. This mode now has three positive selected traces. Tomás kept the Harbor Knits, Saltbox Pantry, and Fern & Fog store-policy cases absent for `wrong_policy_or_override_decision`, distinguishing a missed policy check from a wrong decision caused by an actual store override. He then confirmed an **extra exploratory Meridian Cycles trace** where the agent applied the platform's 30-day window despite a documented 21-day store override. This is a third positive supporting trace for the mode, outside the 100-trace sample, and has its own Langfuse score and local label record. The focused decisions are recorded in `analysis/state/hw4_label_reconciliations.jsonl` and explained in `analysis/report/label_reconciliation.md`.

All eight modes now have at least three confirmed positive examples and three documented close-negative examples. The 100-trace sample fraction for `wrong_policy_or_override_decision` remains **2%** because the extra Meridian supporting trace is not part of the sample denominator. The interface comparison document remains pending because Tomás opted out of that exercise, although the handout lists it as a submission file. The video is Tomás's task.
