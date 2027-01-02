# V1.1.3 — Assistant API, durable quota and cache

Checkpoint: feature branch feat/ai-statistical-assistant; owner's commit
ac52d0e; original 115 automated cases plus the corrected 10/10 live
development evaluation. V1.0 remains live. No frontend or production
deployment changes in this update.

## Routes

- GET /assistant/status: configuration-enabled flag, scope and request/row
  limits. No database or provider call; enabled does not mean a provider
  request or database connection is guaranteed to succeed.
- POST /assistant/query: exactly one question (3–500 characters); no client
  plan, SQL or model override. Successful responses expose existing query,
  rows, total and provenance. Clarify/unsupported/definitions have HTTP 200.
  Disabled, unavailable or busy: 503; invalid model plan: 502; quota blocked:
  429 and Retry-After. No provider response bodies or credentials returned.

## Safety and design

AI off by default. Invalid/missing AI settings disable only assistant routes.
Separate request guard for assistant paths (20 requests/min per peer,
60/min global; proxy peer may be shared); ordinary API rate limits unchanged.
Single in-flight provider attempt per process, no retries or fallback models.
A bounded, process-local cache stores only ok/clarify/unsupported responses
for the exact trimmed question, namespaced to data connection and model.
TTL 600s, max 128 entries, 4 MiB overall, 128 KiB per item. Cache hits skip
metadata, quota, provider and statistical SQL. Errors are not cached.
Cloud/browser responses use Cache-Control: no-store. Restart clears this
cache; repeated uncached questions may yield different valid model plans.

The ledger in assistant_control.provider_attempts is separate from data
tables and persists over application restarts. It stores UUID and database
timestamp only. PostgreSQL advisory transaction lock ensures concurrent
reservations cannot overrun the sliding windows. Reserve and commit BEFORE
calling Groq; failures count too; no model call if the reservation fails.
Prune expired records on reservation. Default 2 attempts per rolling
60s and 40 per rolling 24h, configurable downwards or to maximum 60/day.
These are application-imposed request limits, not the provider's actual
quota. Question length and completion tokens remain bounded (1000 completion
tokens); Groq enforces actual input/output token limits and organization
quotas. The application does not precisely count input tokens. Shared usage
can cause upstream 429 even below the project cap; the adapter respects
bounded Retry-After (default 60s if absent/unparseable) in a process-local
cooldown. No paid upgrades or extra API accounts. Only use a Free plan.

Metadata and statistical SQL use short, read-only existing LazyConnections,
without holding them across the provider request. Quota writes only use a
separate control schema. Production requires AI_QUOTA_DATABASE_URL with
a separately provisioned restricted writer role (SELECT/INSERT/DELETE on
that specific table and schema USAGE, no schema CREATE, no access to private
data; distinct from statistics reader). Verify privileges before deployment.
The local development DB owner is used for quota writes only in dev; do not
pass DB owner credentials to Render. The SQL migration is additive and does
not touch statistics tables or views. No background queries or cron jobs.

## Install locally

Extract update ZIP into project root, on feature branch. Database must
already be running. In Terminal 3 run:

```powershell
Get-Content -Raw .\db\assistant_quota.sql | docker compose exec -T db psql -U ipl -d ipl -v ON_ERROR_STOP=1 -f -
.\.venv\Scripts\python -m pytest
```

In Terminal 1 stop the existing FastAPI server (Ctrl+C), then temporarily
enable AI by securely entering your existing Groq key. Do not commit secrets.
This is a local-only procedure, not production configuration.

```powershell
& {
    $previousKey = $env:GROQ_API_KEY
    $previousEnabled = $env:AI_ENABLED
    try {
        $secret = Read-Host "Paste your Groq API key" -AsSecureString
        $key = [System.Net.NetworkCredential]::new("", $secret).Password.Trim()
        if ($key -notmatch '^gsk_[A-Za-z0-9_-]+$') { throw "Invalid key format." }
        $env:GROQ_API_KEY = $key
        $env:AI_ENABLED = "true"
        .\.venv\Scripts\python -m uvicorn api.main:app --reload --port 8000
    }
    finally {
        if ($null -eq $previousKey) { Remove-Item Env:GROQ_API_KEY -ErrorAction SilentlyContinue }
        else { $env:GROQ_API_KEY = $previousKey }
        if ($null -eq $previousEnabled) { Remove-Item Env:AI_ENABLED -ErrorAction SilentlyContinue }
        else { $env:AI_ENABLED = $previousEnabled }
        Remove-Variable key, secret, previousKey, previousEnabled -ErrorAction SilentlyContinue
    }
}
```

In Terminal 3, after startup:
```powershell
.\.venv\Scripts\python -m scripts.smoke_assistant_api
```

The smoke test uses at most one new Groq request; repeats the identical
question, verifies a cache hit, and compares the returned rows and total
with /stats/query. Confirm status ready and 27 qualifying rows on the
recorded IPL dataset. Run no additional live requests automatically.
No Groq secrets are needed in Terminal 3. To disable the assistant again,
stop the enabled server and restart normally without AI_ENABLED.

## Verification

144 automated tests passed (29 additional) in the workspace against
PostgreSQL 16.2/Python 3.12. Existing Starlette/httpx deprecation warning.
Tested actual PostgreSQL rolling windows, expiry, concurrent reservation
limit and separate sessions, the smoke migration twice in a disposable
database, a mocked LLM-to-HTTP-to-real-fixture SQL cross-check, disabled
feature behavior, isolated HTTP budgets, cache hits/expiry, upstream
quota cooldown and sanitized failures. Multi-session quota test only
runs on local PostgreSQL. No live Groq calls in the workspace and no changes
to the production database. Owner's local test and smoke outputs pending.

Limitations: unauthenticated public allowance is shared; reverse proxy peers
may be pooled; no individual user account quota yet; process-local cooldown
and cache; no distributed concurrency lock spanning the provider call
(single-worker deployment designed); provider token quota remains authoritative.
Next: evidence-grounded personality, response presentation, broader independent
evaluation, then frontend and deployment with dedicated quota role.
