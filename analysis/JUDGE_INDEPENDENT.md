# Independent judging (ledger #66 rule R2, Phase 0 step 0.4)

**Rule.** No agent grades its own build. Scoreboard numbers come from the calibrated API judge; daily checks come
from a separate judging session. A build's photo-vs-CAD answers (`analysis/compare/answers.json`) now say who gave
them, and the job and the scoreboard refuse an answer that does not.

## 1. The answers format (backward compatible)

`{design: {sheet_sha: {photo, cad, notes, judge, judge_id, ...}}}`. `photo`, `cad` and `notes` are unchanged; readers
that ignore the new keys work as before. New keys:

| key | values |
|---|---|
| `judge` | `session` (a separate judging session), `anthropic-v3` (the API judge), `unverified-self` (recorded before R2) |
| `judge_id` | the judging session's id, normalised to `session_<id>` (`cse_X` and `session_X` are one session), or `anthropic-v3:<model>:<run id>`; `null` for `unverified-self` |
| `rubric`, `rubric_version`, `response_id` | API judge only: engine/judge.py rubric v3 scores on the same sheet, plus the engine's own `engine_verdict` and `weighted` score |

**Migration.** The 121 answers recorded before R2 (7 designs) are marked `judge: "unverified-self"`, `judge_id: null`
(`compare.migrate_unverified`). None of them decides a build any more: each sheet must be judged again by a separate
session or the API.

## 2. Refusal

`engine/cad/compare.py: accepted(rec, builder_id) -> (ok, why)` is the one rule, used by the job and meant for the
scoreboard (agent 21). It refuses:

- `unverified-self`;
- a missing or unknown `judge`;
- an empty `judge_id`;
- a `judge_id` equal to the building session's id.

`compare.session_id()` gives the running session's id (`JC_SESSION_ID` overrides, else Claude Code's
`CLAUDE_CODE_REMOTE_SESSION_ID`). `SessionProvider` takes the builder's id (default: this session). A refused answer
is treated as no answer: the job stops the compare loop with `compare/request.json`, which now carries `builder_id`
and `refused: <why>`, and the compare step's report says the recorded answer was refused. The compare step's report
also carries `answered_by: {judge, judge_id}`.

## 3. Daily checks: the separate-session protocol

1. The building session runs its job. A sheet with no accepted answer leaves `compare/request.json` (with its
   `builder_id`) and stops.
2. A different session (the coordinator assigns it) opens the sheet and answers the questions in the request, for
   the photo and for the CAD.
3. It records them with
   `uv run python tools/cad_compare.py record KEY SHEET_SHA ANSWERS.json --request <job>/compare/request.json`.
   The judge id defaults to the recording session's own id; the command refuses when it equals the request's
   `builder_id`, and when there is no builder id.
4. The building session runs the job again; the answer is accepted.

## 4. Scoreboard numbers: the API judge (`judge.yml`)

`tools/judge_sheets.py` + `.github/workflows/judge.yml` (dispatch only, `ubuntu-latest`, never Namespace):

1. A session packs the waiting sheets: `tools/judge_sheets.py pack <job dirs> --out compare_sheets.zip`
   (each request.json and its sheet, with `manifest.json`).
2. The coordinator puts the zip on a release and dispatches `judge` with `release`, `sheets`, `dry_run` and
   `max_calls`.
3. One API call per sheet (`claude-opus-5-6`, adaptive thinking, effort `high`, structured output): engine/judge.py's
   `RUBRIC` as the system prompt plus the compare `QUESTIONS`; the sheet is cut back into its tiles, the photo and
   its zooms sent as the rubric's REFERENCE, the CAD renders and the CAD zooms as the CANDIDATE. The answer is
   validated by `judge.parse_judgment` and scored by `judge.rubric_verdict` (the calibrated rules).
4. Output: `judgments_anthropic-v3_<run id>.json` (answers.json format) and its `_summary.json`, uploaded to the same
   release. A session merges them: `tools/judge_sheets.py merge <file>`.

Guards:

- **`dry_run` is the default** and makes no API call ($0). It builds and checks every request and prints the call
  count and the estimated cost. A dry run publishes nothing.
- **Hard cap**: at most `HARD_CAP = 60` calls per run, whatever `max_calls` says (default 10). The client runs with
  `max_retries=0`, so every HTTP call counts. Sheets over the cap are listed in the summary as skipped.
- The run prints the calls made, the tokens used (from the API's `usage`) and the cost at $4 / $20 per million
  input / output tokens.
- **No refusal fallback** to another model. A judgment from a model other than the calibrated one would not be
  calibrated, so a refused sheet is reported in `failed` and left unanswered.

**Estimated cost**: about 9,500 input tokens per sheet (12 tiles at about 550 tokens each, plus about 3,000 tokens of
rubric and questions) and an assumed 6,000 output tokens (thinking at effort high plus the JSON). That is about
**$0.16 per sheet**, and $1.60 for the default cap of 10 calls. The real usage is printed by every run.

**Tested locally with a fake client** (`tools/test_judge_sheets.py`, 0 calls, $0):

- tiles and request: 1 photo, 3 renders and 8 zooms; the schema; the model, effort and thinking;
- the dry run makes no call;
- the cap holds (3 of 4 sheets; 10,000 asked becomes 60);
- the output is the answers.json format, `anthropic-v3`, with the engine's rubric verdict;
- `merge` into answers.json; the job's `SessionProvider` accepts the API judgment over a migrated answer;
- a refusal is reported, not filled in.

The coordinator runs the real one.
