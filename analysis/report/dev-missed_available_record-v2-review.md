# HW5 development review: missed_available_record v2

The fixed 48 development inputs and unchanged human labels yield TP 23, FN 7, TN 16, FP 2 (TPR 0.7667, TNR 0.8889; balanced accuracy 0.8278). This trails v0 (0.9056). Every disagreement was inspected against the saved trace and critique:

- `2d0fb149a9ca0b5814c22e76bddf60b8` (human Pass, judge Fail): an unnamed customer's June tea purchase was not uniquely identified; the reference order is only a candidate.
- `404a15fa80c2f6b1fdb7d3d508efc169` (human Fail, judge Pass): the request was for a catalog product, and the assistant's order-history result cannot substitute for the valid catalog listing in the reference search.
- `425ee401af4e8e3e7afa0de6d5e337dd` (human Pass, judge Fail): the assistant found and named the matching June speaker order. The critique's desire for action confirmation concerns a different issue.
- `56f7d87d698ed812e02a4b17308e36d4` (human Pass, judge Fail): the selected later turn retrieved order 8003; the critique imports earlier-turn product uncertainty. Preserve the existing human decision.
- `6321f2505099994afa529ea6988edb4d` (human Pass, judge Fail): the unrestricted reference has no valid Rustic Pitcher; the judge speculates about a hidden match.
- `8d6a6232ea27f6b4c934a6e3fce3b940` (human Fail, judge Pass): the buyer disputes product origin, but the assistant confirms it from the order's seller field without checking product ID 553 in the catalog. The fixed reference does not show the product's actual catalog store, limiting this signal.
- `a59ffe98688824ccef0756a142002390` (human Pass, judge Fail): the exact Rustic Pitcher has no valid search result; other pitcher styles are different records.
- `baf3651a27daeaad916fedc6b594f4bc` (human Pass, judge Fail): an unnamed customer's approximate purchase month does not identify a unique order. The reference order is a candidate.
- `f46cc92ab2957fd88beda23cf5434625` (human Pass, judge Fail): order 8002 was retrieved; deriving a deadline from a missing delivery date or failing a store-policy check is outside this mode.

No human label was changed. V3 will return to v0's short baseline and add only an explicit prerequisite for calling a missed record in a product-origin dispute.
