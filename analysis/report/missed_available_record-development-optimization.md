# HW5 development optimization: missed_available_record

Five additional sequential paid development runs (v2–v6) used the same fixed 48 development conversations, saved split, human labels, and `openrouter/openai/gpt-4o-mini`. No labels were changed during these runs. V0 and v1 were pre-existing baselines. Each version's prompt, predictions, critiques, machine-readable metrics, and disagreement review is saved under `analysis/prompts/`, `analysis/state/judges/`, and `analysis/report/`.

| Judge | TP | FN | TN | FP | TPR | TNR | Balanced accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v0 | 26 | 4 | 17 | 1 | 0.8667 | 0.9444 | **0.9056** |
| v1 | 25 | 5 | 15 | 3 | 0.8333 | 0.8333 | 0.8333 |
| v2 | 23 | 7 | 16 | 2 | 0.7667 | 0.8889 | 0.8278 |
| v3 | 24 | 6 | 17 | 1 | 0.8000 | 0.9444 | 0.8722 |
| v4 | 26 | 4 | 15 | 3 | 0.8667 | 0.8333 | 0.8500 |
| v5 | 23 | 7 | 15 | 3 | 0.7667 | 0.8333 | 0.8000 |
| v6 | 16 | 14 | 17 | 1 | 0.5333 | 0.9444 | 0.7389 |

The development set contains 30 human Pass and 18 human Fail cases. V0's 95% Wilson intervals are 0.7032–0.9469 for TPR and 0.7424–0.9901 for TNR. The intervals remain wide; the development score is not a held-out estimate.

**Retained prompt:** `analysis/prompts/missed_available_record-v0.txt`

**Judge ID:** `missed_available_record-v0`

The later variants did not beat v0. V2's extra rules, v3's origin-dispute rule, v4's proof gate, v5's request-context rule, and v6's compact checklist each changed the model's behavior, often causing it to infer a missed record from a candidate reference order, an unavailable invalid product, or a different failure mode. The unresolved origin-dispute case has limited fixed input evidence: the order identifies the seller and product ID, but the input does not show the product's actual catalog store. A prompt alone may not solve that ambiguity.

The best judge is retained as an unfrozen development candidate. No held-out test predictions were generated or inspected, and no test metrics were calculated.
