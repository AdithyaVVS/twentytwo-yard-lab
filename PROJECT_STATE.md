# PROJECT_STATE

Last updated: 2027-01-02. Stage: **V1.0 deployed and release baseline verified, including owner mobile testing and successful GitHub Actions.**

## Vision (confirmed by owner)
Public IPL cricket website with two equal pillars: **Stats Explorer** and **Research & Analysis**.
Nav: Home / Stats Explorer / Research & Analysis. Simple to use, rigorous underneath.
Flagship resume project. Possible tie-in with the owner's videos, The 22 Yard Lab.

## Constraints
- V1 costs ₹0: no trials, no paid overages. AI quota exhaustion must not break stats or articles.
- Men's IPL only. Tests/ODIs deferred (incomplete historical coverage).
- Calculations are deterministic; the LLM never produces numbers itself.
- Windows, PowerShell, Python. Owner runs scripts locally and shares output.
- Skills: Python, FastAPI/Flask, React/Next.js, Tailwind, PostgreSQL, Pandas, Groq/Gemini, Docker, Git.

## Data
- Local: `C:\Users\Adithya\Downloads\ipl_analysis` (`ipl_json.zip`)
- Code: `C:\Users\Adithya\Downloads\twentytwo-yard-lab`
- 1,243 IPL matches, 2008-2026 (owner's count; matches Cricsheet's listing on 2026-12-31).
- JSON licence: Open Data Commons Attribution. The site must credit Cricsheet.
- Data is a zip inside that folder (no need to extract). Audit: `py .\inspect_ipl.py (Get-Item .\*.zip).FullName`.

### Audit results (2026-12-31)
- 1,243 files, 295,732 deliveries, data_version 1.3.0, none unreadable or missing registry ids.
- No mismatches in batter+extras=total, or in run/wicket margins for two-innings non-D/L matches.
  This is internal consistency only; not yet compared with official records.
- 16 ties, 9 no results, 23 D/L, 6 one-innings matches, 34 super over innings.
- 4 overs with 7 legal balls (keep as recorded; count balls, never infer from overs).
- 6 squads of 13 (presumably substitutes). 29 deliveries flagged non_boundary. 2 penalty-run balls.
- 19 team names (15 franchises after merging renames). 46 venue strings (about 36 grounds).
- 809 player ids. "Harmeet Singh" is two ids; 3 ids have two names each. Key players on id.

## Scope and stack (release split agreed 2026-12-31; stack still provisional)
- V1.0: ingestion + validation; batting/bowling Explorer; light player profiles; leaderboards as saved
  queries; 1 article (Gayle/Kohli/de Villiers); coverage and metric page; tests, CI, deployment.
- V1.1: statistical assistant. V1.2: research assistant + 2 more articles.
- AI path: LLM -> validated query spec -> same query compiler as the Explorer. No free-form SQL in V1.
- Stack: Next.js (Vercel Hobby, non-commercial only), FastAPI (Render free, ~1 min cold start),
  Neon Postgres (free: 1 GB storage, 100 CU-hours/month per project). No Redis, no LangGraph in V1.
- Groq docs on 2026-12-31 list 10 RPM, 100 RPD, 8K TPM, 200K TPD for gpt-oss models (the page does not
  clearly say which plan). Confirm on the account's limits page.

## Past research: RCB 2011-2017 (reviewed 2026-12-31)
Scripts: `rcb_importance.py`, `rcb_full_analysis.py` (both read `ipl_json.zip`). Output: `rcb_results\rankings.csv`.
Weights: volume 15, efficiency 15, consistency 10, match-winning 20, dependency 15, pressure 15, phase 10.

| Version | Gayle | Kohli | de Villiers |
|---|---|---|---|
| Shared XI (76) | 97.45 | 76.98 | 71.91 |
| Full period (104) | 94.81 | 86.38 | 76.13 |
| Shared, standard matches (70) | 97.03 | 73.06 | 75.30 |
| Role adjusted (70) | 96.00 | 74.13 | 90.72 |

- Scores reproduce from rankings.csv category columns (scripts not re-run here).
- `sensitivity.py`: with each weight varied +/-50%, Gayle is first in every simulation; second place depends on version.
- Before publishing: show all four versions; explain max-of-three scaling; address overlap between volume,
  wins and dependency; full-period team-based metrics include matches a player missed; role adjustment covers
  only 4 of 7 categories.

## Statistical conventions (team and ground merges, super overs agreed 2026-12-31)
- Merge renames (Delhi, Punjab, Bengaluru, Rising Pune Supergiant/s). Deccan Chargers != Sunrisers;
  Pune Warriors != Rising Pune.
- Merge ground aliases and renames, including Kotla/Arun Jaitley, Motera/Narendra Modi, both Pune MCA names.
- Exclude super overs from career statistics.
- Retired hurt is not a dismissal; retired out is.

## To verify
- Whether the suspended and replayed 2025 Punjab v Delhi match (Dharamsala) is included.

## Open decisions
- Will the site or channel be monetised (affects hosting choice)?
- Hours per week and target date (suggested: V1.0 live before IPL 2027).

## Implemented (Milestone 1)
- `docker-compose.yml`: PostgreSQL 17 on 127.0.0.1:5433 (owner has Docker Desktop, Python 3.13.7).
- `db/schema.sql`: franchises, grounds, players, matches, match_players, innings, deliveries, wickets.
  Rebuilt on every load; no migrations yet.
- `db/views.sql`: materialized views batting_innings, bowling_innings (super overs excluded).
- `pipeline/`: normalize (unknown team/venue raises), load (one transaction), validate.
- Setup commands: see README.md. No API endpoints yet.

## Statistical definitions
- Balls faced exclude wides. Batter dot: a ball faced with no run off the bat. run 4/6 are not boundaries.
- Bowler balls exclude wides and no-balls; runs exclude byes, leg byes, penalties.
- Bowler wickets: bowled, caught, caught and bowled, lbw, stumped, hit wicket.
- Batting position: order of first appearance at the crease.

## Tests
- 9 tests pass on owner's laptop (Docker PostgreSQL 17) and in the cloud workspace (PostgreSQL 16).
- Real load: 1,243 matches, 295,732 deliveries, 27,909 match_players, 2,514 innings, 14,705 wickets,
  15 franchises, 36 grounds, 809 players. All 8 validate checks OK.
- Top 5 run and wicket totals match published third-party lists (web, 2026-12-31). Not yet checked
  against iplt20.com.

## Milestone 2: query engine and API (verified on owner's laptop 2026-12-31)
- GitHub (private): https://github.com/AdithyaVVS/twentytwo-yard-lab (Milestone 1 pushed).
- `query/spec.py` (StatsQuery), `query/metrics.py`, `query/engine.py` (parameterised SQL only).
- `api/main.py`: POST /stats/query, GET /meta. Read-only connection, 5 s statement timeout.
- Minimums apply to the filtered figures. "won"/"lost" exclude ties. Positions are batting only.
- CI: `.github/workflows/tests.yml` (first run not yet seen).
- 26 tests pass on owner's laptop and in the cloud workspace (one Starlette httpx deprecation warning).
- Crosscheck OK on real data: Gayle, Kohli, de Villiers match the earlier pandas research exactly.
- Sample result, strike rate in successful chases (min 1,000 runs in them; 27 players qualify):
  Sehwag 174.30, SA Yadav 166.83, YK Pathan 159.92, Buttler 156.93, Ishan Kishan 155.15.
- `python -m query.crosscheck`: compares RCB 2011-2017 figures with the owner's research.

## Milestones 3–4 (owner verified and committed)
- Next.js Stats Explorer with preset queries, filters, pagination, sortable results, metric definitions, player search and player profiles; 32 backend tests passed on the owner's laptop.
- Research landing page and first RCB article with four model comparisons, methodology, original research tables, live Explorer links and mobile layout.
- Research CSV exports frozen under research/rcb-batting-importance; snapshot builder checks weights and match-level exports. 61.52% of team runs in shared XI came from trio. All four model variants favour Gayle, but Kohli leads full-era leave-2012-out.
- Milestone 4 Git commit 5a9c4c1, pushed successfully. Source ZIP tracked to allow public download.

## Milestone 5: production readiness (verified)
- Process-local bounded LRU 5-minute cache for successful stats/meta/search/profile replies; cache hits open no database connection. Limits 512 entries, 16 MiB payload, 256 KiB per reply; disable with CACHE_TTL_SECONDS=0.
- Process-local fixed window request limits (180/peer/minute, 360 total/minute), 16 KiB POST body, bounded query spec, 4 DB slots, 5 s connection and statement timeouts. Proxy clients may share a rate budget.
- /health/live independent of PostgreSQL; /health/ready checks nonempty matches and views, uncached.
- /meta now supplies live match, player and delivery counts. /methodology shows coverage and searchable static glossary, formula notes; glossary remains accessible when API is unavailable.
- Fixed pagination total on a page beyond the end. Added safe API error messages and shared frontend request handling.
- CI includes frontend lint, type-check, production build, glossary and reproducibility checks; both GitHub Actions workflows passed after the cross-platform checksum fix.
- Serial benchmark script reports HIT/MISS timings and checks repeated output equality. Workspace ran on tiny 3-match fixture, not complete IPL data; owner should run on actual 1,243-match DB.
- Local development unchanged; deployment/README.md, requirements-api.txt and optional Dockerfile.api prepare portable deployment. No hosted accounts/resources created. Docker image not built in workspace.
- Workspace verification: 45 tests passed on PostgreSQL 16, actual frontend npm lock install, lint, TypeScript, production build and Chromium integration (real fixture API and DB). Two non-blocking Python dependency warnings plus existing ESLint peer-dependency warning.


## Milestone 6: cloud deployment

Completed on 2027-01-02.

- Frontend: https://twentytwo-yard-lab.vercel.app/
- Backend: https://twentytwo-yard-lab-api.onrender.com
- Neon PostgreSQL: all 1,243 matches imported successfully.
- All eight cloud validation checks passed.
- Dedicated SQL-created yardlab_api role has read access to application
  tables and materialized views; checked write and schema-create privileges
  were absent. Read-only transaction setting and fresh login verified.
- API deployed to Render using requirements-api.txt and one Uvicorn worker.
- Frontend deployed to Vercel from the frontend subdirectory.
- API_BASE_URL points to Render. No database secret is supplied to Vercel.
- Owner verified backend health and metadata endpoints.
- Live browser smoke test: homepage, batting and bowling queries, sorting,
  pagination, all-metrics toggle, custom season/team filters, full-name
  player search, player profile, research article model switching and
  methodology glossary passed.
- Successful chases: 27 qualified players; all five leading strike rates
  reproduced exactly.
- RCB 2016 run leaders: Kohli 973, de Villiers 687, Rahul 397.
- Kohli career profile: 9,336 runs and average 40.42.
- Local PostgreSQL size: 56 MB.
- Owner confirmed satisfactory mobile testing and passing GitHub Actions.
- Explicit cold-start testing and simultaneous-user load testing remain outstanding.
- Production is on free hosting plans. Do not activate paid overages
  or assume the current plans are suitable for commercial use.

## Known limitations
- Explorer does not expose a matches-played metric; profiles show recorded listed matches, not confirmed participation. No fielding, team or partnership statistics.
- Cache and quotas are single-process only, not distributed. Cache staleness is up to TTL unless server is restarted after ingestion. Concurrent identical misses can repeat computation.
- Need official IPL record crosscheck and suspended match audit; hosted costs/limits and monetisation decision remain open.
- AI statistical and research assistants not yet implemented. Free quota exhaustion must not break non-AI features.

## Next steps

1. Create the v1.0.0 Git release from the verified baseline.
2. V1.1: implement natural-language statistics through validated StatsQuery
   specifications and deterministic tool execution, not unrestricted LLM SQL.
3. Build a statistical assistant evaluation suite using known query results
   and unsupported-question cases.
4. V1.2: evidence-based research assistant with retrieval and evaluations.
5. Add more research articles and improve interaction based on user feedback.

## V1.1 Development Checkpoint — 2027-01-02

- V1.0 remains deployed and operational.
- Working branch: feat/ai-statistical-assistant.
- Milestone 1.1.1: deterministic assistant foundation completed.
- Milestone 1.1.2: Groq GPT-OSS 120B tool calling implemented.
- Automated tests: 115 passed in development workspace.
- Live AI evaluation improved from 4/10 to 10/10.
- Action-specific tool schemas resolved validation failures.
- LLM interprets questions; PostgreSQL calculates statistics.
- Assistant identity proposed: The Lab Analyst.
- Feature name proposed: Ask the Lab.
- No public AI endpoint or frontend integration yet.

NEXT: Milestone 1.1.3
- Assistant API endpoint
- Separate AI quota protection
- Caching
- Grounded statistical insights
- Expanded evaluation
- Frontend integration afterwards

Constraints remain: zero-cost deployment, IPL only,
no unrestricted SQL, no fabricated statistics.

