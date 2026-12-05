# Homework 9 decisions and lessons

Recorded December 5, 2026. This file records the student's decisions separately
from the assignment handout in `hw9.md`.

## Decisions

- **Customer agent configuration:** Keep the fresh HW9 baseline in
  `optimize/results/development-hw9-baseline-openrouter_mistralai_ministral-3b-2512-20261203-214018.json`.
  Its development score was 0.666667, `write_pass_5` was 1, and estimated cost
  was $0.075111 per 100 conversations. The Part B and Part C agent changes were
  reverted. The current agent prompt hash matches the baseline, and policy
  search again defaults to three results.
- **Judge cascade:** Threshold 0.96 met the 95% oracle-agreement target on the
  one-time test check (46/48). Keep the result as an HW9 experiment; do not use
  this cascade in production in its current form. The estimated saving was
  about $0.029 per 1,000 verdicts before malformed-response retries.
- **Video:** The student chose to skip it. The video remains an unmet handout
  deliverable; do not present it as completed.

## Lesson to carry forward

Human labels are the quality reference. The frozen GPT-4o mini judge is an
imperfect oracle: it matched 39/48 Homework 5 held-out human labels. Before
optimizing a judge for cost, measure and improve its agreement with human
labels. For a production candidate, label a fresh sample of ordinary and
difficult conversations, inspect false alarms and missed failures, revise the
judge on development data, and check it once on untouched held-out data. Only
after the oracle meets the chosen quality requirement should a proxy's
self-reported confidence be assessed as a routing signal. A cheap cascade that
reproduces an unreliable oracle is not a quality improvement. Audit both
human-label agreement and cost periodically after deployment.

Do not tune the current 0.96 threshold against the already-used test set. Any
new judge or confidence-calibration experiment needs a fresh held-out sample.

## Production-readiness planning estimate

This is a suggestion, not a Homework 9 requirement or an approved project.
Plan for about **800 new labels**: 200 development examples (100 Pass/100 Fail),
400 locked balanced evaluation examples (200/200), and 200 randomly sampled
operational examples for an initial real-world alert-frequency and precision
check. If alerts are rare, more random examples will be needed for a stable
precision estimate.
The existing 120 Homework 5 labels can inform development but are no longer
an untouched test for a revised judge.

Assuming 3–5 minutes to read and label each conversation, 800 labels take
40–67 hours. A second review of 10% of labels adds 4–7 hours; setup, error
review, and analysis add roughly 6–10 hours. Budget **50–84 hours of human
work**. At an illustrative $50 per hour opportunity cost, that is
**$2,500–$4,200**. This estimate depends on actual trace length and review
speed; time the first 25 labels and revise it.

At the saved average token usage and current list rates, one oracle and one
proxy pass over 800 examples would cost about $0.52 in model calls. Three
additional oracle prompt trials on the 200 development examples would add
about $0.26. A **$5 API allowance** covers this narrow plan with room for
retries; it does not cover a different, more expensive model or a much larger
search. Human review dominates the cost.
