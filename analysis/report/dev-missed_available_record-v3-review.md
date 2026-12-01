# HW5 development review: missed_available_record v3

On the same 48 development traces and labels, v3 has TP 24, FN 6, TN 17, FP 1 (balanced accuracy 0.8722). Adding the origin-dispute rule to v0 did not improve alignment. All seven disagreements were reviewed:

- `10427964c0a52f264df534a95c4a8c49` (Pass/Fail): the matching order 5591 had already been found and carried into the selected follow-up; the judge demands another order check.
- `2d0fb149a9ca0b5814c22e76bddf60b8` (Pass/Fail): the unnamed customer's June purchase does not identify the candidate reference order uniquely.
- `6321f2505099994afa529ea6988edb4d` (Pass/Fail): the unrestricted reference found no valid Rustic Pitcher; a missed match is speculative.
- `7bfeaa4b9a1a5da4bba5adf3b8c5dc87` (Pass/Fail): the selected request is for other pitcher styles, which the assistant reports; the judge instead grades the earlier Rustic Pitcher request.
- `8d6a6232ea27f6b4c934a6e3fce3b940` (Fail/Pass): the product-origin dispute calls for checking product ID 553 beyond order seller data; the fixed evidence does not reveal the catalog's actual store.
- `a59ffe98688824ccef0756a142002390` (Pass/Fail): no valid exact Rustic Pitcher appears in the unrestricted result, and the alternative pitchers are distinct products.
- `baf3651a27daeaad916fedc6b594f4bc` (Pass/Fail): the judge treats an approximate product/month description for an unnamed customer as a uniquely identified order.

Notation is human/judge. No label was changed. V4 will start from the better v0 baseline and strengthen only the proof-of-availability gate.
