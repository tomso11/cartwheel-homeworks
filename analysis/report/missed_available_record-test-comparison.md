# HW5 held-out test comparison: missed_available_record

Primary judge selected before test: `missed_available_record-v0`. All seven prompts were frozen and evaluated on the same 48 held-out conversations (36 human Pass, 12 human Fail) with `openrouter/openai/gpt-4o-mini`. The selection record contains hashes of the fixed input, split, labels, and prompt versions. Those inputs were unchanged during testing.

| Judge | TP | FN | TN | FP | TPR (95% Wilson CI) | TNR (95% Wilson CI) | Balanced accuracy |
| --- | ---: | ---: | ---: | ---: | --- | --- | ---: |
| v0 (primary) | 27 | 9 | 12 | 0 | 0.7500 (0.5893–0.8625) | 1.0000 (0.7575–1.0000) | 0.8750 |
| v1 | 21 | 15 | 11 | 1 | 0.5833 (0.4220–0.7286) | 0.9167 (0.6461–0.9851) | 0.7500 |
| v2 | 20 | 16 | 12 | 0 | 0.5556 (0.3958–0.7046) | 1.0000 (0.7575–1.0000) | 0.7778 |
| v3 | 25 | 11 | 12 | 0 | 0.6944 (0.5314–0.8200) | 1.0000 (0.7575–1.0000) | 0.8472 |
| v4 | 26 | 10 | 12 | 0 | 0.7222 (0.5601–0.8415) | 1.0000 (0.7575–1.0000) | 0.8611 |
| v5 | 28 | 8 | 12 | 0 | 0.7778 (0.6191–0.8828) | 1.0000 (0.7575–1.0000) | 0.8889 |
| v6 | 19 | 17 | 12 | 0 | 0.5278 (0.3701–0.6801) | 1.0000 (0.7575–1.0000) | 0.7639 |

These are aggregate metrics only. No individual held-out cases or critiques were inspected, and no labels, prompts, split, or judge selection were changed after the test. V5 has the highest observed aggregate test score, but v0 remains the preselected primary judge. The comparison across six additional prompts is exploratory; it is not a reason to select a different judge from the held-out results.
