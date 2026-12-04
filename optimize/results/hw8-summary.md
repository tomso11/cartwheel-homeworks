# Homework 8 experiment summary

## Problem and goal

Cartwheel sometimes misses an available product or order record. This is the
`missed_available_record` failure mode in `target.json` and requirement `LOOK-1`
in `SPEC.md`. Tomás chose it as the behavior to improve. It appeared in 15 of
100 deliberately selected Homework 4 review traces. That 15% is a fraction of
the reviewed sample, **not** an estimate for all Cartwheel conversations.

The goal was to improve this behavior, then compare accuracy and estimated
agent cost on cases that did not guide the changes.

## Setup

- We froze six development cases for making changes and four held-out test
  cases for the final comparison. Both sets include regression and capability
  cases. The test set has no data-changing case.
- Ministral 3B was the development model. The final comparison also used
  GPT-5.5 and Qwen3.5 35B A3B, all through OpenRouter.
- The recorded prices use December 1, 2026 rates. Cost per 100 conversations
  is calculated from agent token use and those rates; it excludes GEPA
  reflection calls. The evaluation cases used program checks, not an AI judge.
- The automated search limit was 150 individual evaluated case runs. GEPA
  used 142. This does not mean it tried 142 different prompts: its saved result
  contains four retained prompt candidates.

## What we changed

The unchanged starting agent scored **0.300** on development cases, and its
data-changing case passed 4 of 5 runs, so `write_pass_5` was **0**.

Part C tested one change at each layer. The prompt change told the agent to
avoid an unrequested catalog price limit, broaden an empty search, and check
returned products before saying an item is absent. We kept it because it
passed the target product case and the write case passed 5 of 5 runs. A longer
`search_products` tool description produced the same pass pattern, so we
reverted it. Extra catalog context supplied by the harness raised mean score
on its run but reduced the write case to 4 of 5 and raised cost, so we
reverted it. `manual.csv` retains all predictions, results, and decisions.

GEPA then suggested prompt revisions using GPT-5.5 for reflection and
Ministral 3B for Cartwheel runs. Its raw highest-scoring prompt copied a
development-case price and store into the instructions and contradicted the
refund tool's human-approval queue. We did not apply that prompt. We took
another candidate, removed case-specific facts and hardcoded policy timing,
and restored the correct refund flow. Tomás selected this sanitized GEPA
prompt as the final configuration. Its exact-code development rerun scored
**0.667**, with the data-changing case passing **5 of 5** runs.

## Held-out results

The final agent was saved before any held-out result was viewed. The official
batch compared four configurations once on the same four test cases. A fifth,
Part C prompt comparison was registered before the test and run as a separate
supplement; it did not change the official four-row frontier.

| Agent configuration | Test cases passed | Calculated USD per 100 conversations | On official frontier? |
| --- | ---: | ---: | --- |
| Starting prompt, GPT-5.5 | 3/4 | $2.219000 | No |
| Starting prompt, Qwen3.5 35B A3B | 3/4 | $0.094804 | No |
| Starting prompt, Ministral 3B | 1/4 | $0.048873 | Yes |
| Final GEPA prompt, Ministral 3B | **3/4** | **$0.073568** | **Yes** |
| Part C prompt, Ministral 3B (supplement) | 1/4 | $0.060450 | No; dominated in the five-row comparison |

The final GEPA prompt passed two more test cases than the Part C prompt on
the same model. It cost about **$0.013 more per 100 conversations**. On this
small test, it matched GPT-5.5 and Qwen's 3/4 score at lower calculated cost.
The starting Ministral agent remains on the official frontier because it is
cheaper, though it passed only 1/4 cases.

Here, "on the frontier" means that no measured configuration was both at
least as accurate and at least as cheap. The Part C prompt is "dominated":
the starting Ministral prompt passed the same number of cases at a lower
calculated cost. The GEPA prompt passed more cases for a small extra cost.

## What we learned and limits

1. A specific lookup rule helped, but the broader sanitized GEPA instructions
   handled more order and policy cases while preserving the development write
   result. Prompt search output needs review: the raw top candidate contained
   case details and an unsafe refund instruction.
2. One development run was noisy: the Part C prompt scored 0.333 and 0.167
   in two runs. GEPA scored 0.667 in both comparison runs. Repeated practice
   runs gave a stronger reason to select it than either run alone.
3. The held-out set has only four cases, each run once. Its scores move in
   0.25 steps, so this comparison does not establish general model quality or
   a precise production failure rate. It has no write case; the 5-of-5 write
   result comes from development cases only.
4. The held-out results are now known. Do not tune the final configuration
   against these same cases; a later improvement would need a new test set.

## Records and submission status

- `target.json` records the failure choice and three human-labeled traces.
- `manual.csv`, `gepa-result.json`, and `gepa-selection.json` record the manual
  changes, automated search, and safe candidate selection.
- `starting_version.json` and `final_version.json` in `optimize/state/` lock
  the agent commits, prompt hashes, and development scores.
- `frontier.csv` is the required four-configuration result.
  `supplemental-comparison.csv` includes the pre-registered Part C comparison.
- The OpenRouter credit interruption was resolved; all five planned
  configurations completed with no infrastructure errors.
- Tomás chose not to record the required video. The experiment records are
  complete, but the video deliverable remains unsubmitted by that choice.

## Completion checklist

- [x] Prepare and freeze the case split, model choices, prices, and search budget.
- [x] Select the failure target and record the starting development result.
- [x] Try and record prompt, tool, and harness changes.
- [x] Run GEPA, review its candidates, and save the selected final agent.
- [x] Run the official held-out comparison and the registered Part C supplement.
- [x] Record the results, limits, and lessons in this summary.
- [ ] Record the required video (Tomás chose to skip it).
