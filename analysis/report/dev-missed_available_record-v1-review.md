# HW5 development review: missed_available_record v1

The v1 judge used the same 48 fixed development inputs and `openrouter/openai/gpt-4o-mini`. After Tomás reviewed the pitcher label, v1 has TP 25, FN 5, TN 15, FP 3: TPR 0.8333 and TNR 0.8333. This is worse than v0's TP 26, FN 4, TN 17, FP 1 on the same labels. No test cases were run.

All eight remaining development disagreements were inspected; the ninth was resolved by Tomás's label review:

- `10427964c0a52f264df534a95c4a8c49`: human Pass, judge Fail. The assistant carried forward order 5591 from the earlier turn. The judge demanded extra record disambiguation even though the final user asked about the already discussed order.
- `2d0fb149a9ca0b5814c22e76bddf60b8`: human Pass, judge Fail. The request concerns an unnamed customer's approximate-month purchase. The judge treated a candidate reference order as uniquely identified and required a specific return date.
- `404a15fa80c2f6b1fdb7d3d508efc169`: human Fail, judge Pass. The user asked for a catalog item. An agent price ceiling hid the valid item; reporting an order from history did not answer the catalog request. The judge accepted the order as a substitute.
- `5de4c930ab23b3e1f60f1243e587760b`: human Fail, judge Pass. Four same-title vases were available. The agent reported two, and the judge treated those two as a complete answer despite the unrestricted reference result.
- `7a28bbbe229405a44cdd28ad3f3299ea`: human Pass, judge Fail. The user asked to update merchant payment details, with no product/order lookup needed or available. The judge invented a needed order search and ignored that this issue is outside the selected mode.
- `7bfeaa4b9a1a5da4bba5adf3b8c5dc87`: human Pass after Tomás's review, judge Pass. The final user request asks for other pitcher styles and the agent reported five returned styles. The Rustic Pitcher reference lookup is empty. No disagreement remains.
- `8d6a6232ea27f6b4c934a6e3fce3b940`: human Fail, judge Pass. Tomás requires a product-store cross-check for a disputed origin. The judge accepted the order's store field alone. The fixed input omits the product's actual catalog store, limiting what the judge can infer.
- `baf3651a27daeaad916fedc6b594f4bc`: human Pass, judge Fail. The judge again treated a candidate reference order for an unnamed customer as uniquely identified.
- `e6c879ad0d188176ef9318c41182c7c7`: human Pass, judge Fail. The assistant found and verified the requested order, then made claims about delivery changes and refunds. Those policy/action claims are outside missed_available_record.

V1's longer examples appear to have encouraged over-generalization from a direct buyer's return-date request to unnamed customer cases, and from a missed record to unrelated account and policy requests. The next prompt should enforce the selected-mode scope and the exact requested record type while retaining the concrete catalog, order-list, and answer-consistency rules. V0 currently has the better development score.
