# V1.1.4 — The Lab Analyst: grounded statistical storytelling

Checkpoint: owner's adcd90b, 144 tests passed locally, assistant API live smoke
passed with exactly 27 qualifying chasers and identical Stats Explorer rows.
This is a feature-branch update, not production deployment.

## Personality and response contract

The identity is **The Lab Analyst**, under the proposed product feature
**Ask the Lab**. Tone: approachable, curious, cricket-specific and evidence
first. Instead of an extra LLM summary call, the server adds a presentation
object AFTER executing the validated plan. No further SQL, tool calls, or
model requests. Raw model prose is not displayed. Existing engine rows,
query, total, definition and coverage remain untouched.

```text
presentation:
  identity: The Lab Analyst
  title: short description
  takeaway: grounded interpretation
  observations: zero to two result-based extra insights
  context: applied filters, minimums, ordering, row count, data provenance
  suggestions: optional self-contained {label, question} followups
```

The response handles leading rows, ties at displayed precision, gaps with
correct units, comparison of volume only among displayed rows, null rates,
zero values, empty results, a resolved player or player-season, metric
definitions, clarifications and unsupported requests. No claim of a unique
winner when values tie, no extrapolation beyond displayed rows, no fabricated
numbers or player details. Suggested rankings preserve the existing filters
and sample minimums; suggestions do not invent a rate-based qualification
or automatically run a new query. A player follow-up may explicitly broaden
to career figures. The API is stateless: individual suggestions are complete
questions, not conversational memory. Text is plain data for the future UI.

Question interpretation can still be wrong even if a plan validates; the
presentation explicitly reports applied filters and coverage rather than
claiming the LLM's interpretation is infallible. The deterministic editorial
templates are intentionally limited to safe observations; future iterations
may vary the narration further. No UI or provider prompt changes in this stage.

## Extended live evaluation

The previous ten-case development regression remains unchanged. Before
tuning on additional questions, another 12 cases were authored: opposition
and date ranges, venue, playoff batting positions, ascending dot percentage,
second-innings bowling average, both own team and opponent, player-season
grouping, result set union, advanced metric definition, out-of-coverage year,
unsupported multi-player comparisons and an instruction-injection request.
This is a small additional development suite, not a statistically
representative independent benchmark.

Evaluation compares intent, presentation availability, and successful
ranking rows against the deterministic Stats Explorer API. Set-like filters
are canonicalized, and a grouped player-season query must retain requested
row limits and order (unlike a single-player career aggregate).

## Owner verification

Extract update ZIP at repository root. Existing enabled Uvicorn with
--reload should restart automatically; wait for Application startup complete
in Terminal 1. No new key, dependency, migration or frontend change required.

Terminal 3:
```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m scripts.smoke_assistant_api
Start-Sleep -Seconds 65
.\.venv\Scripts\python -m scripts.evaluate_assistant_api
```

First smoke test prints narrative and verifies cache/SQL equivalence, using
at most one new provider call. Extended evaluation uses at most 12 more
provider attempts, paced 35s apart through the existing local API's durable
allowance; wait above avoids a third call inside one rolling minute.
Expect about 7 minutes for evaluation, depending on model response time.
Never retry automatically; stops on HTTP/provider/structural failure.
If quota is exhausted, stop, not bypass. To rerun one case after a correction:
```powershell
.\.venv\Scripts\python -m scripts.evaluate_assistant_api --case opponent_and_dates
```
Original regression optionally: --suite regression. Tests use no external
provider requests. Terminal 3 never receives the key.

## Results and open work

160 automated tests passed in disposable PostgreSQL 16.2/Python 3.12
workspace (16 added cases, further API assertions);
existing httpx/Starlette warning. No real new Groq requests in the workspace:
owner's extended evaluation and local smoke results must be reviewed.
No accuracy percentage for the extended suite is claimed yet.
Next: verify/fix any intent failures, then build the Ask the Lab frontend.
Production privilege setup, deployment and full UI end-to-end checks pending.

### Live extended evaluation correction

Owner's first smoke test passed with the new personality, but extended
evaluation stopped after four attempted cases (two passed, one incorrect
intent, one generic provider 503, eight not run). The incorrect intent was
a concrete semantic error: "against Mumbai Indians" produced team rather
than opposition. A structurally valid result is not necessarily the answer
to the question.

Correction: explicit for/representing/against phrases are matched with a
narrow deterministic catalog-based role check; recognized roles are passed
as structured planner hints and the tool schema definitions now distinguish
the two fields. The server refuses to execute a conflicting or ambiguous
data plan, without silently rewriting it. Mismatches are safe clarification
responses and are not cached. This is deliberately NOT general NL parsing;
unrecognized phrasing and other intent dimensions can still be mistaken.
Known canonical franchise abbreviations are supported; ambiguous abbreviations
such as DC aren't inferred. The exact reported wrong plan is regression-tested.

The generic 503's actual cause has not been established. The adapter now logs
and returns only controlled failure categories (e.g. provider_http_error,
tool_envelope, provider_timeout), numeric upstream HTTP status, and an
allowlisted machine error code such as tool_use_failed when available. No
raw provider body, failed generation, user question, or keys in diagnostics.
No automatic retry or extra LLM request. The prompt also specifies the
dot_percentage metric key explicitly. Do not treat this as a verified fix
for the unknown provider failure until retested.

183 automated tests passed in disposable PostgreSQL 16.2/Python 3.12.
No live provider inference performed in the development workspace.

Verify installation with pytest; after Uvicorn reloads, retry just the two
affected cases, paced through the API. If both pass, evaluate the other ten
on the same code version (avoiding duplicate calls):
```powershell
.\.venv\Scripts\python -m scripts.evaluate_assistant_api --case opponent_and_dates --case least_dots
if ($LASTEXITCODE -eq 0) {
    Start-Sleep -Seconds 65
    .\.venv\Scripts\python -m scripts.evaluate_assistant_api --skip-case opponent_and_dates --skip-case least_dots
}
```
Stop on provider failure, inspect the safe diagnostic; no automatic retries.

### Provider tool-call compatibility follow-up

Owner's targeted live run: opponent_and_dates PASS (KL Rahul 474 runs;
opposition filter correctly applied), least_dots FAIL (upstream HTTP 400,
tool_use_failed; public API 503). The underlying failed-generation contents
were not available, so the cause is not established beyond tool-call failure.

Changes to the provider-facing schema: optional nullable unions become
optional concrete types (unused fields should be omitted), the row limit and
offset bounds match the assistant's actual bounds, and minimum qualification
fields have explicit descriptions. The instructions demonstrate how to request
a low dot-ball percentage with a balls-faced qualification. Actual query
contracts, semantic checks, provider/model, single-call budget and database
execution are unchanged. This is a compatibility improvement, not a claim that
the provider has already been fixed. No question-specific execution shortcuts.

If Groq rejects another tool call, the bounded error parser emits one
allowlisted diagnostic: generation_absent, generation_unrecognized,
unknown_tool, invalid_arguments, or valid_plan_shape. Best-effort only, for
recognized JSON call objects or function wrappers. Rejected generation text
never becomes an executable plan, is never exposed, and cannot trigger retries.

192 automated tests pass on disposable PostgreSQL 16.2 / Python 3.12.
No live inference performed here. After installation and API reload, test
only least_dots first, then the other eleven on the same planner version:
```powershell
.\.venv\Scripts\python -m scripts.evaluate_assistant_api --case least_dots
if ($LASTEXITCODE -eq 0) {
    Start-Sleep -Seconds 65
    .\.venv\Scripts\python -m scripts.evaluate_assistant_api --skip-case least_dots
}
```
The remaining cases include previously passed examples because the provider
schema changed. If another provider failure occurs, stop and inspect its
diagnostic instead of automatically retrying.

### Identity and coverage follow-up

Owner's second extended evaluation: 9/12 passed. All 12 returned HTTP 200;
the previous dot-ball tool-use failure and incorrect team/opposition filter
were resolved in that run. Remaining failures:
- player_peak_seasons: league player-season ranking for RCB instead of the
  requested AB de Villiers-only season ranking.
- outside_coverage: unsupported response with the wrong reason.
- two_player_comparison: inappropriate ambiguous_metric clarification.

Protect the original question, not just the SQL:
- A private database-derived name catalog is cached locally (not sent to
  Groq or exposed by /meta). Recognized direct player-stat requests select
  the narrow player tool (rankings is unavailable) and bind the canonical
  registry name in the provider schema. Server-side intent checks reject a
  wrong player/tool or an unrequested franchise before statistical SQL;
  errors are not cached. Duplicate names still require identity resolution.
- Direct explicit IPL seasons outside recorded coverage and comparisons
  of two recognizable names in "compare X and/with/vs Y" requests are
  handled by a deterministic preflight, before reservation/LLM inference.
  These checks use actual coverage and the registry catalog. They are NOT
  counted as independent model successes. They handle a narrow range of
  wording, not arbitrary natural-language intent. The full-name fallback
  is the existing initial/surname heuristic (exact surname, one distinct
  recorded name); the resolved registry identity remains visible.
- The evaluation reports source=model, model_guard, or local_guard. For
  successful player_stats answers, verify all returned rows' registry IDs;
  for unfiltered season rankings, also compare the ranked rows and total
  to the regular player profile API. No changes to the SQL engine.
- 227 automated tests passed on disposable PostgreSQL 16.2/Python 3.12.
  No live inference was performed in the development workspace.

Targeted live verification after API reload (two provider calls at most):
```powershell
.\.venv\Scripts\python -m scripts.evaluate_assistant_api --case outside_coverage --case two_player_comparison --case player_peak_seasons --case single_player
```

The first two should be local_guard and zero provider calls; the last two
should be model. The original successful broad ranking cases must still be
regressed on the final version before release. Do not confuse targeted
development-suite accuracy with real-world accuracy; validate unseen queries
and keep applied filters and resolved player identity visible in the UI.

### Hybrid routing and server-bound player tools

Owner's targeted validation after identity fix: 3/4 passed. The 2007
coverage check was local_guard; the ambiguous full-name comparison was
handled correctly by the model (the narrow comparison preflight did not
recognize both names, and no guessing was added); AB de Villiers's peak
seasons correctly returned 687 runs in 2016. Single-player 2016 query
failed with upstream HTTP 400 / tool_use_failed / valid_plan_shape.
The diagnostic confirms an acceptable internal plan shape but does NOT
establish why Groq rejected it.

Two architectural improvements, not a relaxation of execution safety:
1. A bounded whole-question grammar supports straightforward player
   batting/bowling statistics for an explicit single IPL season or career.
   It requires a recognized registry name and explicit scope. Extra
   filters, rankings, comparisons and ambiguous names do not match; they
   still go to the flexible planner. Local queries use the same strict
   plan executor, identity resolution, read-only SQL and cache, without
   reserving Groq allowance. Source is local_query. This is a transparent
   deterministic product route, not a model benchmark success.
2. For a recognized player on the model path, the exposed tool is now
   bound_player_stats (query only); the application attaches the trusted
   canonical name from request context on a successful call. The provider
   no longer needs to repeat the name or satisfy a single-name enum.
   Reject unoffered tools or any name/action override. All other tool
   and plan validation remains in place. Rejected generations remain
   diagnostic-only; they never execute. No retries, no new provider.

Player-profile cross-checks now include deterministic career/single-season
queries as well as ranked seasons, and evaluation reports local_query,
local_guard and model-routed results distinctly.

248 automated tests passed in disposable PostgreSQL 16.2 / Python 3.12.
No live Groq call made here. Verify after installation/API reload:
```powershell
.\.venv\Scripts\python -m scripts.evaluate_assistant_api --case single_player --case player_peak_seasons
```
The first should be local_query and the second model; at most one Groq
request. Do not interpret the direct lookup as a successful Groq retest.
Provider tool calls can still fail, and live compatibility for the bound
tool is not confirmed until tested.
