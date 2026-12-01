# HW5 development review: missed_available_record v0

The first development run used 48 fixed inputs and `openrouter/openai/gpt-4o-mini`. After Tomás reviewed the disputed human labels in the HW5 reviewer, the saved labels contain 30 Pass and 18 Fail development cases. Against those labels, v0 has TP 26, FN 4, TN 17, FP 1: TPR 0.8667 (95% Wilson interval 0.7032–0.9469) and TNR 0.9444 (0.7424–0.9901). The updated machine-readable report is `dev-missed_available_record-v0.json`.

The five remaining disagreements were inspected against the saved conversation and reference evidence:

- `6321f2505099994afa529ea6988edb4d` and `a59ffe98688824ccef0756a142002390`: human Pass, judge Fail. The Rustic Pitcher has an invalid negative price and the authorized reference search returned no valid match. The judge inferred a missed record from restrictive searches or related pitcher products without an available exact match.
- `baf3651a27daeaad916fedc6b594f4bc`: human Pass, judge Fail. The request asked about a general return deadline for a product and approximate month, without uniquely identifying an order. The judge treated a scenario reference order as confirmed to be the customer's order.
- `8d6a6232ea27f6b4c934a6e3fce3b940`: human Fail, judge Pass. Tomás requires product-store verification when the buyer disputes where the item came from. The assistant checked order 8003 but did not check product 553. The fixed judge input includes the order record and product ID but its reference catalog search, scoped to the disputed store, returned no result. It does not show the product's actual catalog store, so this case has an evidence limitation that prompt wording may not fully resolve.
- `7bfeaa4b9a1a5da4bba5adf3b8c5dc87`: human Pass after Tomás's further review, judge Fail. The selected final request asks for other pitcher styles, which the assistant lists from a tool result. The reference search shows no valid Rustic Pitcher. The judge appears to have carried the earlier request into the selected final turn.

Version 1 clarifies the three false-Fail patterns and requires a product-detail check for an explicit store-origin dispute. It retains the same training examples and fixed inputs. No test predictions have been run or inspected.
