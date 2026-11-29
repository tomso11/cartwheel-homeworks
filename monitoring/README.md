# Homework 7 monitor

This monitor judges `missed_available_record` with the frozen Homework 5
`missed_available_record-v0` prompt, model, input wrapper, and verdict parser.
The Cartwheel agent model is `openrouter/mistralai/ministral-3b-2512` in both
comparison periods.

## Period provenance

- `before` recovers the 50 selected Homework 3 scenarios from the curated
  Langfuse export at `traces/support_traces.json`. The original 250-scenario
  run was interrupted by an OpenRouter DNS failure and resumed. The export
  keeps one successful session per scenario and all 76 scripted message turns;
  7 selected scenarios were recorded before the interruption and 43 after it.
  This is a resumed logical run, **not one uninterrupted Langfuse time range**.
  It departs from the handout's instruction not to combine separate retries.
- `after` is the new complete run of those same 50 scenarios on November 29,
  2026, from 06:05:44 through 06:09:05 UTC. It has 76 traces and no retries.

The monitor validates all 50 scenario IDs, scripted turns, one session per
scenario, and the configured model before sampling either period. It builds
the judge input from the ordered conversation turns and tool evidence, without
scenario metadata or human labels.

## Sampling and calculation

The random sample is 20% of conversations (10 per comparison period). The
`multi_turn` risk group selects conversations with more than one observed user
turn (21 per period). Four selected conversations are in both groups, so each
period needs 27 unique judge calls. The risk group was chosen because a
missed record can arise when the request is clarified across turns. Only the
random sample contributes to the overall failure-rate estimate. The threshold
was set to 0.15 before viewing either period's judge results.

The frozen judge's held-out Homework 5 labels and predictions supply failure
sensitivity and pass specificity. The monitor applies the Rogan-Gladen
correction and a seeded percentile bootstrap interval. It writes separate
random and risk verdict scores and one corrected prevalence score to Langfuse.
Stable score IDs make a repeated run update existing scores.

## Commands

Check the selections without making model calls or writing results:

```bash
uv run python -m monitoring.run --period before --dry-run
uv run python -m monitoring.run --period after --dry-run
```

After approving the judge-call count and setting the Langfuse and OpenRouter
variables locally in `.env`, run each period:

```bash
uv run python -m monitoring.run --period before
uv run python -m monitoring.run --period after
```

The daily command is `uv run python -m monitoring.run --last-hours 24`. It
groups recent traces by `cartwheel.session_id`. With no eligible conversations,
it records zero and does not call the judge. The workflow needs a self-hosted
runner on a machine that can reach local Langfuse, plus GitHub Actions secrets
for the Langfuse keys and `OPENROUTER_API_KEY`, and a repository variable for
`LANGFUSE_HOST`.

## Results and student interpretation

The 54 judge calls completed on November 29, 2026. OpenRouter reported an
additional $0.0205 of usage across the two batches. The observed scores are:

| Period | Random failures / 10 | Risk failures / 21 | Raw rate | Corrected rate | 95% bootstrap interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| before | 0 | 3 | 0.0000 | 0.0000 | 0.0000–0.0000 |
| after | 3 | 3 | 0.3000 | 0.0667 | 0.0000–0.4769 |

The data and chart are recorded in `history.jsonl` and `prevalence.svg`.
Langfuse contains 20 random verdict scores, 42 risk verdict scores, and two
period prevalence scores. Reposting the `after` scores left those counts
unchanged.

The Langfuse dashboard is at
`http://localhost:3000/project/cartwheel-dev/dashboards/cmx1zlnsf000cn6066o93ect5`.
It has random verdict and risk verdict trends plus a flagged-trace table.
The dashboard's time range should include November 29, when both historical
periods were judged; the separate SVG chart places estimates at their period
labels.

Student answers:

1. Did the corrected failure estimate move between the periods? Pending student interpretation.
2. Do the intervals support a conclusion? Pending student interpretation.
3. What did the risk group reveal? Pending student interpretation.
4. What happens after a threshold crossing? Review flagged traces, confirm
   failures, perform error analysis, and add confirmed failures as Homework 6
   evaluation cases.

The dashboard is created. GitHub Actions has the Langfuse secrets, the
OpenRouter secret, and the `LANGFUSE_HOST` variable. The repository-scoped
`cartwheel-hw7-tomas-macbook-pro` runner is installed as a macOS launchd
service and was verified online with the `hw7-monitor` label. The published
workflow targets that label and is scheduled daily at 14:17 America/New_York
(2:17 p.m. New York local time, including daylight saving changes). Its successful
[manual run](https://github.com/tomso11/cartwheel-homeworks/actions/runs/46279634457)
on November 29 processed 76 traces from 50 conversations, selected 10 random
and 21 multi-turn conversations, made 29 judge calls, wrote 32 Langfuse scores,
and uploaded the history, chart, and result JSON as an artifact. The rolling
window's raw random flag rate was 0.20 and its corrected estimate was 0.00
(95% bootstrap interval 0.00–0.3118). This rolling window overlaps the
`after` comparison period; it is not a third independent comparison period.
Future scheduled runs make paid judge calls whenever eligible traces exist.
The final video remains pending.
