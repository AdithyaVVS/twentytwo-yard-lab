# V1.1.1 — Statistical assistant contracts and deterministic tools

This is an additive change to the V1.0.0 baseline. No existing API routes,
frontend, ingestion code, database objects, runtime dependencies or hosted
configurations are changed. The new feature has no HTTP endpoint or live LLM
integration yet.

## Install the update

Extract the update ZIP into the repository root while on
`feat/ai-statistical-assistant`. It contains only new source and test files.
Use the existing Python virtual environment and local Docker PostgreSQL.

## Supported actions

| Action | Meaning |
|---|---|
| rankings | Batting/bowling leaderboard grouped by player or player-season |
| player_stats | One resolved player, with existing query filters and aggregations |
| metric_definition | Return one existing metric description, without SQL |
| clarify | Request a specific missing definition, discipline, filter or minimum |
| unsupported | Recognize questions the current engine cannot answer |

Team names, grounds, and explicit season bounds are checked against trusted
metadata obtained from the same database. Rate-based leaderboards require a
positive sample minimum; no hidden minimum is invented. Player lookups use the
existing registry-based search and report duplicate/ambiguous identities instead
of guessing. Each successful statistical result exposes the applied query, source
coverage, qualifying row count and unmodified engine rows. Empty results are
returned as such.

## Trust boundary

`AssistantRequest` limits question length. A provider-neutral `Planner`
proposes a single JSON object, parsed through a Pydantic discriminated union.
`StatsQuery` remains the shared execution contract. Unknown action and extra
fields, arbitrary SQL, incompatible metrics, wrong filters, bounds violations,
invalid JSON and nonzero offset are rejected. Assistant responses are limited
to 20 rows and one statistical query per plan (player lookup may require an
additional SELECT). Invalid, clarification, unsupported and definition plans
do not execute a statistical query. The planner cannot assert result values
or supply arbitrary player IDs. The application supplies the connection; keep
it read-only and retain the existing database timeout protections.

For a future provider adapter, `plan_schema()` exports the structural
contract. Provider schema compliance is not sufficient: server-side validation
still runs. `Catalog.from_meta()` derives trusted metadata from the existing
meta service. The provider should never see credentials.

These tests establish structural validation and execution correctness, not
natural-language understanding or prompt-injection immunity. A model can still
choose a semantically wrong but structurally valid query; later evaluation and
visible query interpretation are required. Queries involving multiple players
or periods, death-over phases, partnership/fielding, custom research indices,
current live scores, other formats, and external knowledge are not supported.
Player ambiguity includes profile candidates; a conversational identity
selection mechanism will be designed separately.

## Verification

Without a database:
```powershell
.\.venv\Scripts\python -m pytest tests/test_assistant_contracts.py
```

Full suite (local Docker database running):
```powershell
.\.venv\Scripts\python -m pytest
```

Run five manually authored examples against your full local IPL data:
```powershell
.\.venv\Scripts\python -m scripts.demo_assistant
```

The demo uses a fixed-plan mock, not an AI model. It intentionally refuses a
non-local connection. No Groq/Gemini key or quota is required.

## Initial test results

In the workspace, all 83 tests passed (45 existing, 32 new offline contract
cases, 6 new real PostgreSQL fixture cases) on Python 3.12 and PostgreSQL 16.2.
There is an existing non-blocking Starlette/httpx deprecation warning. The
owner's Windows Python 3.13/PostgreSQL 17 regression run and full-IPL demo are
still required. No actual LLM calls or Windows demo were executed in the workspace.

Next: provider adapter and a representative natural-language evaluation suite,
followed by an endpoint with separate AI quota protections and a frontend.
