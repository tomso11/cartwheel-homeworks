# Homework 1 progress

## Current status

- [x] Repository, README, `AGENTS.md`, HW1 handout, and `SPEC.md` reviewed.
- [x] OpenRouter-ready `.env` created; the API key was entered locally by the student.
- [x] Python 3.12.15 environment synced and deterministic course data generated.
- [x] Baseline HW1 contract tests: 18 passed, 3 skipped, 16 expected failures.
- [x] One live shopper-user-1 conversation run and assessed: order #4127 lookup met expectations.
- [x] Five required HW1 tools implemented and focused tests passing.
- [x] Required regression checks: 8 HW1 contract tests, 24 supplied tool/auth/eligibility tests, and 2 additional-tool/safety regression tests pass.
- [x] Additional tool: `get_order_product_details` returns an authorized order plus its purchased product's title, description, category, and price. It is registered for shopper, merchant, and support roles; scope is enforced in code.
- [x] Eleven observed live conversations recorded in `hw1-session.jsonl` (ten passes; one documented pre-revision prompt failure).
- [x] Prompt gap investigated: explicit account-change escalation instruction added and the identical request rerun successfully in a fresh session (ticket #151).
- [ ] Record the required continuous demonstration video (no more than five minutes).

## Session status

Implementation, live-conversation review, prompt investigation, and regression checks are complete. The only remaining Homework 1 deliverable is the student-recorded video.
