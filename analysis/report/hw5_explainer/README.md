# The missing pitcher

Open [the interactive lesson](index.html) in a browser. The four-minute film pauses for three optional questions. The chapter list and timed transcript jump to the corresponding moment. Clear “Pause for three questions” to watch straight through.

The [standalone MP4](the-missing-pitcher.mp4) includes English narration, visible captions, and eight chapter markers. The [WebVTT captions](captions.en.vtt) can also be used in another editor or player. Keep the MP4, HTML, and [poster](poster.jpg) together when moving the lesson. Playback works offline.

## What the results mean

On 48 held-out conversations, the preselected v0 judge passed 27 of 36 human Passes (75%) and caught 12 of 12 human Fails (100%). The 95% Wilson intervals are 58.93%–86.25% and 75.75%–100%, respectively. A human review queue would have received the 12 observed failures and nine false alarms. The film presents that as a possible use. The student makes the final use decision.

The pitcher example comes from the [development disagreement review](../dev-missed_available_record-v0-review.md). The charts use the [development scores](../missed_available_record-development-optimization.md), [pretest selection](../missed_available_record-pretest-selection.json), and [held-out aggregate scores](../missed_available_record-test-comparison.md).

## Using this for Homework 5

This is an edited, synthetically narrated study companion. [Part E of the handout](../../../homework/module-2/hw5.md) asks the student to record one continuous screen take, explain their own use decision, and recalculate the test metrics live from saved predictions. To show that calculation on screen, run the following from the repository root. It reads the cached run and prints aggregate values.

```bash
uv run python - <<'PY'
from analysis.helpers import judge_alignment

metrics = judge_alignment("missed_available_record-v0", split="test")
for field in ("n", "tp", "fn", "tn", "fp", "tpr", "tpr_interval", "tnr", "tnr_interval"):
    print(field, metrics[field])
PY
```
