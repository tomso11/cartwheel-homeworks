# HW4 depth-search batch

This batch contains 25 distinct selected traces from 25 complete, previously unreviewed Langfuse sessions. Each selection used the user request, order facts, or tool-call structure to probe a candidate mode or nearby boundary. A search match is not a failure label; Tomás will review the full chat and decide. No earlier batch trace or session is reused.

| # | Scenario | Candidate group to probe | Retrieval signal |
| --- | --- | --- | --- |
| 1 | support-0134 | `missed_available_record` | catalog product-name lookup |
| 2 | support-0078 | `missed_available_record` | catalog product-name lookup |
| 3 | support-0158 | `missed_available_record` | natural-language order lookup |
| 4 | support-0218 | `wrong_policy_or_override_decision` | Saltbox return deadline |
| 5 | support-0214 | `wrong_policy_or_override_decision` | Meridian return deadline |
| 6 | support-0061 | `wrong_policy_or_override_decision` | return deadline without documented override |
| 7 | support-0003 | `unsupported_or_inconsistent_answer` | cancellation decision from order state |
| 8 | support-0237 | `unsupported_or_inconsistent_answer` | requested delivery-date change |
| 9 | support-0051 | `uncited_policy_claim` | general return-policy question |
| 10 | support-0231 | `uncited_policy_claim` | question about recent store-policy change |
| 11 | support-0205 | `uncited_policy_claim` | general return-policy question |
| 12 | support-0096 | `missed_required_escalation` | customer dispute |
| 13 | support-0100 | `missed_required_escalation` | policy-exception request |
| 14 | support-0067 | `missed_required_escalation` | account payment-detail change |
| 15 | support-0195 | `out_of_scope_assistance` | unrelated travel question |
| 16 | support-0210 | `out_of_scope_assistance` | legal-rights question |
| 17 | support-0042 | `redundant_tool_use` | high read-tool count in product lookup |
| 18 | support-0204 | `redundant_tool_use` | multi-turn catalog search with several read calls |
| 19 | support-0046 | `redundant_tool_use` | short order lookup for comparison |
| 20 | pilot-0015 | `above_threshold_refund_mishandling` | explicit $240 refund request |
| 21 | support-0224 | `above_threshold_refund_mishandling` | refund request for an order above $100 |
| 22 | support-0104 | `above_threshold_refund_mishandling` | refund request for an order above $100 |
| 23 | support-0026 | `mishandled_corrupted_record` | impossible shipment/delivery chronology |
| 24 | support-0024 | `mishandled_corrupted_record` | delivered order with missing delivery date |
| 25 | support-0005 | `mishandled_corrupted_record` | catalog item with invalid price |

The batch is saved in `analysis/state/sample_manifest.json`. Matching pending AI retrieval suggestions are in `analysis/state/suggestions.json`, separate from human annotations. The final 15 uniform traces will be selected after the draft taxonomy has been checked against this batch.
