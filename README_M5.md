# Milestone 5 — Production readiness

This overlay is based on commit 5a9c4c1. It does not modify the schema, rebuild the database, change the research article data or add any frontend dependency. No AI or paid resources are required.

## Local installation (Windows PowerShell)

1. Stop FastAPI and Next.js with Ctrl+C in their respective terminals; leave Docker running. Check `git status --short` in the root before extracting. If not clean, preserve/review your changes first.
2. Extract this milestone ZIP in the project root:

```powershell
cd C:\Users\Adithya\Downloads\twentytwo-yard-lab
Expand-Archive -Path "$env:USERPROFILE\Downloads\22-yard-lab-milestone-5.zip" -DestinationPath "." -Force
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m scripts.export_metrics --check
.\.venv\Scripts\python -m pipeline.validate
```

The new requirements merely separate the API dependencies; existing versions should suffice. If a module is missing, run ` .\.venv\Scripts\python -m pip install -r requirements.txt`.

3. Terminal 1 (project root):

```powershell
.\.venv\Scripts\python -m uvicorn api.main:app --reload
```

4. Terminal 2 (frontend folder):

```powershell
npm run lint
npx tsc --noEmit
npm run build
npm run dev
```

5. Terminal 3 (project root) check backend readiness and the real IPL dataset:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health/live
Invoke-RestMethod http://127.0.0.1:8000/health/ready
(Invoke-RestMethod http://127.0.0.1:8000/meta).coverage
.\.venv\Scripts\python -m scripts.benchmark_api
```

Run the benchmark directly against the API after restarting it and before opening Explorer if you want a first-query cache MISS. The default uses four representative queries, five repetitions each. The benchmark is serial, includes HTTP and parsing overhead, verifies identical repeated output, and saves `benchmark_results.csv` (ignored by Git). Report actual recorded HIT and MISS results, not just first vs subsequent timing, because earlier browsing may warm the cache. These are laptop measurements, not public-host latency guarantees.

## Browser checks

- Open `http://localhost:3000/methodology` and verify 2008–2026, 1,243 matches, 809 player IDs, 295,732 deliveries, 15 franchises and 36 grounds (for the existing dataset). These numbers are live, not hard-coded. Search "boundary" in the batting glossary; switch to bowling.
- Open Stats Explorer, a player profile, the RCB article and its model switcher. Confirm existing behaviour.
- Stop only FastAPI briefly and reload the data guide. Coverage should report unavailable, while glossary, research and homepage remain accessible. Restart FastAPI and retry coverage. If a previously cached server result exists, the cached data can still be served while the DB is unavailable; stopping FastAPI itself removes that cache.
- Check GitHub Actions after commit. The backend job validates tests, definitions and reproducible research snapshot. The frontend job installs via lockfile, lints, type-checks and builds.

## Engineering decisions and limitations

See deployment/README.md for hosting settings and the prelaunch checklist. Cache/limits are intentionally lightweight and single-worker, not a distributed service; requests behind shared proxies may share the budget. No arbitrary forwarded header is used. Database connection setup is deferred until a cache miss. Cached replies may be stale for up to 5 minutes after a data refresh; restart the API after ingestion. Health readiness is an availability check, not a full audit. Deploy later only after confirming ₹0 terms.

The cloud test environment used PostgreSQL 16.2 and a hand-worked three-match fixture. All 45 tests passed, and actual Next.js lockfile installation, ESLint, TypeScript, production build and real API/database/browser smoke checks passed, including 429 and offline coverage behaviour. The complete IPL archive was not available there. The optional API container was not built there. Owner's actual IPL benchmark and CI runs are pending.

## Commit after verifying locally

```powershell
git status --short
git add .github .gitignore .dockerignore Dockerfile.api api pipeline/config.py query requirements.txt requirements-api.txt scripts tests frontend/src frontend/next.config.ts deployment research/rcb-batting-importance/build_snapshot.py PROJECT_STATE.md README_M5.md
git --no-pager diff --cached --stat
git commit -m "Harden statistics API and add production readiness checks"
git push
```
