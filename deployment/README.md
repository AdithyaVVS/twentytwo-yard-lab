# Deployment guide

The deployed V1 topology is a Next.js frontend, a single FastAPI worker and a hosted PostgreSQL database. The exact free tiers, region, account eligibility and usage limits must be verified with the provider before creating any resources. Do not attach a payment method, activate a trial, or enable paid overages. V1 is IPL-only, and it must work with no LLM credentials.

## API settings
- Build command: `pip install -r requirements-api.txt`
- Start command (POSIX hosted shell): `python -m uvicorn api.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-proxy-headers`
- `APP_ENV=production`; `DATABASE_URL` must be supplied as a provider secret (SSL as required by hosted Postgres); never commit it.
- `CACHE_TTL_SECONDS=300` (0 disables the cache). Restart the API after a data refresh to flush cached results immediately.
- Use `GET /health/live` for platform liveness, not frequent DB probes, to avoid keeping a serverless DB awake. `GET /health/ready` is an uncached DB check for a populated match table and both statistical views. Run the full data audit separately.
- Use only one worker with this implementation; the cache, fixed-window request limits and four DB connection slots are process-local.
- Request budgets: 180/minute per connecting peer, 360/minute total, 2,048 bounded peers. Behind a reverse proxy, multiple visitors may share a peer budget. This is not distributed DDoS protection or an authenticated user quota. It does not trust arbitrary X-Forwarded-For values; the recommended start command disables Uvicorn proxy-header rewriting. Apply provider-level controls if public traffic warrants them.
- JSON POST body limit: 16 KiB. Query filters, result size and page offsets are bounded.
- DB connection timeout 5 seconds and per-statement timeout 5 seconds; four concurrent cache-miss connections. Complex profiles execute multiple statements. Duplicate simultaneous cache misses may compute independently (no request coalescing).
- Cache stores only successful encoded public responses; LRU limits 512 entries, 16 MiB response payloads, 256 KiB per response, 5 minute TTL. No shared cache, no Redis. Restart clears local cache. The API uses read-only transactions; prefer a dedicated hosted read-only PostgreSQL user.

**Optional container:** `Dockerfile.api` builds an API-only image; use `docker build -f Dockerfile.api -t yardlab-api .`. Supply the hosted database URL at runtime as an environment secret, never as a build argument. The image is untested in this cloud environment (Docker daemon not available); the native API was exercised against PostgreSQL.

## Frontend settings
Use `frontend` as the root. Build with the existing npm lockfile. Set `API_BASE_URL` to the HTTPS API origin at build time (not a browser-facing secret). The frontend relays the existing /api endpoints through Next rewrites. Articles and static glossary are independent of the live API.

## Database
The existing loader rebuilds tables/materialized views in one transaction; do not run it indiscriminately on a shared/production database. Use an isolated database/project, validate the source audit, and run `python -m pipeline.validate` before allowing reads. After ingestion, use a read-only API role with CONNECT, USAGE on the schema and SELECT on the required tables and materialized views; keep ingestion credentials separate. A managed service may have connection/time/storage/role restrictions; confirm before loading. Use a database snapshot/backup before future refreshes. Only the owner has the complete IPL ZIP; no source archive or credentials are bundled in this update.

## Prelaunch checklist
1. Confirm free hosting terms and non-commercial eligibility (particularly if the channel/site may later monetise). Check usage limits and reject paid overages.
2. Load and validate the actual dataset on the isolated hosted DB; verify counts, dataset dates and independent RCB cross-check.
3. Deploy API; test live/ready and a representative query. Confirm no error discloses credentials.
4. Deploy frontend with API_BASE_URL; verify UI against the real deployed backend, including cold starts and offline research.
5. Check CI and usage dashboard. See the live deployment status below.

## Live deployment status ? 2027-01-02

| Component | Configuration |
|---|---|
| Frontend | https://twentytwo-yard-lab.vercel.app/ |
| Backend | https://twentytwo-yard-lab-api.onrender.com |
| Database | Neon PostgreSQL |
| API database role | yardlab_api |
| Frontend root | frontend |
| Frontend install | npm ci |
| Frontend build | npm run build |
| API Python version | 3.13.7 |
| API workers | 1 |
| Health check path | /health/live |
| Deployment plans | Free tiers |

Neon import and all eight validation checks passed.
Backend health and metadata checks passed.
Core frontend functionality passed a live browser smoke test.

Credentials are managed separately from source control.
The ingestion/owner role must not be substituted for the API role.

Owner confirmed satisfactory mobile testing and successful GitHub Actions.
Pending: explicit cold-start testing, load testing and continued monitoring of provider quotas.
