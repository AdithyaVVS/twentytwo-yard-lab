# The 22 Yard Lab

> Beyond the scorecard ? cricket, through data.

An independent cricket analytics platform for exploring IPL statistics,
investigating cricket debates and publishing reproducible statistical research.

## Live application

- [Website](https://twentytwo-yard-lab.vercel.app/)
- [Stats Explorer](https://twentytwo-yard-lab.vercel.app/explore)
- [Research & Analysis](https://twentytwo-yard-lab.vercel.app/research)
- [Data & Methodology](https://twentytwo-yard-lab.vercel.app/methodology)
- [API documentation](https://twentytwo-yard-lab-api.onrender.com/docs)

## Dataset

| Metric | Coverage |
|---|---:|
| IPL seasons | 2008?2026 |
| Matches | 1,243 |
| Deliveries | 295,732 |
| Player IDs | 809 |
| Franchises | 15 |
| Grounds | 36 |

Latest recorded match: 31 May 2026.

Ball-by-ball data from [Cricsheet](https://cricsheet.org), licensed under
the [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/).

## Features

### Stats Explorer
- Dynamic batting and bowling leaderboards
- Season, franchise, opposition, venue and match-situation filters
- Custom minimum-qualification criteria
- Advanced metrics, sortable columns and pagination
- Preset statistical queries

### Player profiles
- Player search with registry-based identity
- Batting and bowling career statistics
- Season-wise charts and performance breakdowns

### Research and analysis
- Original statistical investigations
- Interactive comparison models
- Transparent methodology and reproducible research snapshots

### Backend engineering
- Normalized PostgreSQL database and materialized statistical views
- Validated query specifications and parameterized SQL
- Read-only database access
- Bounded response caching and request rate limiting
- Health checks, automated tests and CI/CD

## Architecture

```mermaid
flowchart TD
    A[Website visitor] --> B[Next.js / Vercel]
    B --> C[FastAPI / Render]
    C --> D[Validated statistical query engine]
    D --> E[(PostgreSQL / Neon)]
    F[Cricsheet JSON archive] --> G[Python ingestion and validation]
    G --> E
    H[Frozen research snapshots] --> B
    I[GitHub Actions] --> J[Automated checks]
    J --> B
    J --> C
```

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, Psycopg |
| Database | PostgreSQL |
| Data pipeline | Python, Cricsheet JSON |
| Testing | Pytest, frontend lint and type checking |
| Local infrastructure | Docker Compose |
| Hosting | Vercel, Render, Neon |
| CI/CD | GitHub Actions |

## Engineering validation

- 45 automated backend tests passed on the development laptop.
- All eight dataset validation checks passed locally and on Neon.
- Frontend lint, TypeScript checks and production build passed in CI.
- Representative production statistical queries matched local results.

### Local caching benchmark

| Query | Initial request | Median cached request |
|---|---:|---:|
| Batting career | 181.61 ms | 15.62 ms |
| Bowling career | 67.25 ms | 20.64 ms |
| Successful chases | 46.10 ms | 14.19 ms |
| Batting season leaders | 61.92 ms | 15.02 ms |

These measurements were taken serially on the development laptop.
They are not cloud latency measurements or load-testing results.

## Local development

Requirements: Python 3.13, Node.js, npm and Docker Desktop.

### Database and backend setup

From the repository root in Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt

docker compose up -d --wait

$env:DATABASE_URL = "postgresql://ipl:ipl@127.0.0.1:5433/ipl"
```

The above connection string is for the local Docker database only.

Download the IPL JSON archive from Cricsheet, then import it:

```powershell
.\.venv\Scripts\python -m pipeline.load "PATH_TO_IPL_ZIP"
.\.venv\Scripts\python -m pipeline.validate
```

The loader rebuilds database tables and materialized views.
Do not run it against an existing production database without a verified backup
and an explicit migration or refresh plan.

Start the backend:

```powershell
.\.venv\Scripts\python -m uvicorn api.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

### Frontend setup

In a separate terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Website: http://localhost:3000

### Testing

From the repository root, with the local database available:

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m scripts.export_metrics --check
.\.venv\Scripts\python research/rcb-batting-importance/build_snapshot.py --check
```

The independent RCB analysis cross-check is available through:

```powershell
.\.venv\Scripts\python -m query.crosscheck
```

The full dataset validation and research cross-check expect the reference
IPL data snapshot.

Frontend checks:

```powershell
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

## Deployment

See [Deployment documentation](deployment/README.md).

The current website uses free hosting plans. Cold starts, usage quotas and
non-commercial hosting restrictions apply. No database credentials belong
in frontend code or source control.

## Roadmap

- V1.0: Core statistical platform, research articles and cloud deployment.
- V1.1: Natural-language statistical assistant using validated query specifications.
- V1.2: Evidence-grounded research assistant and additional research articles.

AI capabilities will use the deterministic statistical engine for calculations
rather than inventing numerical answers.

## Disclaimer

The 22 Yard Lab is an independent cricket analytics project, not an official
IPL or ESPNcricinfo service. Statistics reflect the available Cricsheet
dataset and the documented statistical conventions.
