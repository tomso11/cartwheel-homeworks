# Homework 3 scenario review

## Homework 7 flagged conversations

Open <http://127.0.0.1:8022/hw7> with the same local server. The page lists
all conversations in each run's random sample, plus judge-flagged risk-group
conversations from `monitoring/results/*.json`. It groups their ordered user,
assistant, and tool messages. The page shows whether the judge flagged each
conversation and whether it was selected randomly, by the multi-turn risk
group, or both. For a flagged conversation, mark a real failure or a false
alarm. For an unflagged random conversation, mark a correct pass or a failure
the judge missed. **Unsure** is available for either. Save an evidence note
with each definite decision. Decisions append to
`analysis/state/hw7_monitor_reviews.jsonl`; they do not modify the frozen judge,
the HW5 calibration labels, or the original Langfuse verdict score. Repeated
flags for the same conversation reuse your latest decision.

**Refresh GitHub results** imports recent successful daily-run artifacts into
the local ignored `monitoring/results/` directory. This reads saved results
and makes no model calls. A future run with no eligible conversations has no
flagged cases to review.

From the repository root, start the local review UI:

```bash
uv run python -m analysis.review_app.server
```

Open <http://127.0.0.1:8022/> to review the 20 candidate scenario **plans**
before running the agent. The page shows each simulated user message, the
scenario dimensions, database and policy facts from a clean seed, and the
expected behavior. Choose accept, revise, or reject; a saved decision appears
in the picker and persists in `scenarios/support_sample_20_review.jsonl`.
You can revise a saved decision later. No agent trace or failure judgment is
available at this stage.

After the plans are reviewed and revised, create and run a new 30-scenario
pilot. Its trace review UI is at <http://127.0.0.1:8022/pilot>. Start Langfuse
when running that pilot:

```bash
docker compose -f observability/docker-compose.yml up -d
```

The pilot page matches each scenario result to its Langfuse trace. It groups
multiple turns from one session on the same screen. The source panel shows
expected behavior and supporting policy, SPEC clause, or data-quality record.
An order row labeled **current** may have changed since the run. For observed
facts, read the tool result in the trace. Tool indicators and citation checks
are review hints, not automatic failure judgments.

For order tools, the **Order permission** section shows whether the tool
granted or denied access, then checks that outcome against the role rule using
the authenticated user and current order owner or store. The tool outcome is
historical evidence from the trace; the owner and store comparison uses the
current database and is labeled as such.

Select text in an agent reply or tool result to save an evidence highlight in
`scenarios/pilot_highlights.json`. The review form saves validity, failure,
evidence, and requested change to `scenarios/pilot_review.jsonl`. It does not
write HW4 taxonomy labels or Langfuse scores. The picker marks saved reviews.
For a correct result, **Mark correct and save** records a valid, no-failure
review without requiring other form fields.

The trace timestamp says when the agent ran. The seed world's fixed date
(July 1, 2026) is the reference used to stamp `refund_eligible` in the
database. Do not recalculate eligibility using the day the review UI opens.

## Homework 4 open coding

Open <http://127.0.0.1:8022/hw4> using the same server. The page shows one
chronological conversation per session, with trace IDs, tool calls and results.
The page opens on selected no-failure chats that still need final labels. Use
the selector for pending failure chats, the original sample batches, or sessions
with missing assistant outputs. Incomplete sessions carry a warning.

At the top, eight toggles show proposed final failure modes for the selected
trace. On means present; off means absent. The reviewer can change any toggle,
add one optional comment, and submit all eight judgments at once. **All eight
absent** saves an all-absent set in one click. Submitting advances to the next
pending chat. Accepted judgments go to Langfuse scores and matching local mode
files; comments go to `analysis/state/hw4_label_notes.jsonl`.

The earlier open-coding editor remains collapsed below the trace. Open it to
change an assessment, note, evidence highlight, or possible SPEC requirement.
Session reviews are stored in `analysis/state/hw4_session_reviews.json`.
The **No failure observed →** button saves that assessment in one click and
advances after the server confirms the save; any typed note or evidence is kept.
The earlier `analysis/state/hw4_open_coding.json` reviews remain preserved.
Their usable assessments were migrated to session reviews, with an audit in
`analysis/state/hw4_session_migration_audit.json`. The old per-trace review
block is not displayed on this page.

The page reads Langfuse when available and otherwise uses the Module 1 export
at `traces/support_traces.json`, retaining its trace IDs and displaying the
fallback reason. Draft groups are stored in `analysis/state/patterns.json`.

The HW4 batch selector starts with the staged uniform sample, followed by
structural cluster representatives and caller-role strata. The manifest at
`analysis/state/sample_manifest.json` records the seed, method, and one selected
trace per session. The entire chat is context; only the highlighted selected
trace counts toward its batch. The staged progress count reflects saved session
reviews and does not substitute for reviewing the selected trace. The 25
depth-search traces are available as batch 4. The page keeps each selected
trace distinct from the earlier batches. Search reasons are recorded in the
manifest and separately
under `analysis/state/suggestions.json`; they are retrieval hints, not
failure labels. The final 15 uniformly sampled traces are available as batch 5. Complete and
incomplete session views remain available.

### HW4 structured labeling

The same structured labeling workflow remains available at
<http://127.0.0.1:8022/hw4/labels> to label selected traces while seeing
all turns in their sessions. The list contains the 100 distinct manifest traces;
earlier exploratory reviews remain preserved outside this required sample.
Only modes marked `status: final` in `analysis/state/patterns.json` can be
labeled. The right panel shows eight proposed on/off judgments. Saved scores
take precedence, followed by earlier explicit human group decisions and the
open-coding no-failure review. A few additional on settings are suggested from
the reviewer's chat note and marked as requiring a check of the selected turn.
Other unconfirmed failure-chat modes start off and are clearly marked for
review. The reviewer can change any switch, add one
optional free-form note, and save all eight judgments with one click. **No
failure here** sets every switch absent and saves that trace. Both actions
advance to the next incomplete selected trace. The old judgments remain
visible and are never silently overwritten. Each changed judgment writes a
Langfuse score and a matching local JSONL record. A failed score write stops
the operation; retrying skips judgments already saved locally. The free-form
note is saved under `analysis/state/hw4_label_notes.jsonl`.

### HW4 candidate-group review

Open <http://127.0.0.1:8022/hw4/candidates> to check draft groups with the full
chat, proposed boundary, and original human note visible together. Each
candidate case has a separate human decision: fits, does not fit, or needs a
rule revision. The page shows saved decisions and starts with undecided cases.
These decisions are stored under
`analysis/state/hw4_candidate_decisions.jsonl`; they are not final trace
labels and do not write Langfuse scores. The earlier conversation-confirmed
decisions are preloaded, and new decisions append to the file so revisions
remain inspectable.
Suggestion acceptance or rejection is recorded separately in
`analysis/state/hw4_suggestion_reviews.jsonl` and never creates a label by itself.
The progress list identifies missing trace/mode judgments.
