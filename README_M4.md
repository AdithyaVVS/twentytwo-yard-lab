# Milestone 4 — Research & Analysis

## What's included
- Editorial research index at `/research`.
- First article at `/research/rcb-batting-importance`, plus a direct link from the home page.
- Four-model toggle, raw totals, category breakdown, explanatory charts, season exclusions, expandable methodology, original research table download.
- Three live RCB Explorer presets. These query all recorded innings in the filters, not the article's shared-XI selection/model.
- Original research CSVs, original analysis script, and a deterministic snapshot validator under `research/rcb-batting-importance/`.

No changes to the database, API, schema, dependencies, environment variables, or existing deployment configuration. The research content is statically generated; the stats service can be offline and the article still loads.

## Install
Extract the milestone ZIP into the **project root**, replacing only the files included. Stop the Next frontend first; FastAPI and PostgreSQL can stay running.

From the project root:
```powershell
.\.venv\Scripts\python -m pytest
py .\research\rcb-batting-importance\build_snapshot.py
git status --short
```

In the frontend folder:
```powershell
npx eslint src
npm run build
npm run dev
```

Check:
1. Home links to the new research article; both main pillars remain accessible.
2. Research index → article; toggle Together / Full era / Standard games / Role adjusted.
3. Open the category table and methodology. Download the source ZIP.
4. Use each of the three Explorer links. Check RCB and 2011–2017 filters; batting first and chasing apply their respective innings filter.
5. Test a narrow/mobile viewport. Unknown article slugs should return 404.
6. Check the existing player profile, player search and general Explorer still work.

## Research provenance and limits
The frozen snapshot uses the supplied `rcb_results.zip`, generated 2026-12-29. Rebuild with `py .\research\rcb-batting-importance\build_snapshot.py`; it validates sample counts, match-level raw totals and score calculations, checks all corners of the +/-50% weight range, and creates the JSON imported by the article. Its CSV checksums record exact inputs. It does not rerun league-wide estimation. The original Python research script is preserved for reference; to rerun, copy it to an isolated directory alongside the full `ipl_json.zip` and execute with numpy and pandas. Do not run it in place over the frozen CSVs.

Important result: Gayle is first in all four main variants and all shared-XI leave-one-season-out tests. In the full-era exclusion of 2012, Kohli leads. This is explicitly disclosed in the article. The minimum role-adjusted margin over the weight interval is only about 0.22 points. Scores are relative, weights/thresholds are chosen assumptions, and no causal replacement effect is established.

## Verification in the development workspace
Next production build, ESLint, snapshot audit and Chromium smoke checks passed. Explorer preset integration was exercised with mocked API responses validating the outgoing JSON query; real database/API integration should be checked on the owner's laptop. The complete IPL source ZIP was not available in the development workspace, so the original model was not rerun there.

## Suggested commit after local verification
```powershell
git add frontend/src frontend/public/research research README_M4.md
git --no-pager diff --cached --stat
git commit -m "Add research hub and reproducible RCB batting importance study"
git push
```
