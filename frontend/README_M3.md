# The 22 Yard Lab — Milestone 3.2

This overlay is for the existing `frontend` created with Next.js App Router,
TypeScript, src directory and the default @/* alias. It replaces the placeholder
home and shared layout and adds Explorer and Research routes. It does not change
backend code, next.config.ts, .env.local, package.json, or lockfiles.

## Install

1. Stop the Next.js dev server (Ctrl+C). Keep Docker and FastAPI running.
2. Extract the archive into the existing `twentytwo-yard-lab/frontend` folder,
   allowing replacement of the existing starter files.
3. If present, remove the default Next.js starter favicon at `src/app/favicon.ico`
   (the overlay contains an original replacement SVG icon).
4. From frontend run `npm run dev`. Open http://localhost:3000.
5. The same-origin proxy configured in Milestone 3.1 must already forward
   /api/meta and /api/stats/query to the FastAPI backend.

## Verify with real data

- Home: both pillars are visible; all four question cards lead to Explorer.
- Explorer: default batting list shows live career rankings.
- Click Fastest successful chasers: 27 qualifying players in the verified
  dataset; V Sehwag 1,065 runs at 174.30, SA Yadav 1,348 at 166.83.
- Switch to Bowling and check wickets, average, economy, strike rate.
- Pick season range, team, opposition, innings, result; apply filters.
- In More filters, check ground, stage, combinations of outcomes, batting positions.
- Click All metrics, sort a column, paginate, and view metric explanations.
- Try a qualification minimum so high that nobody qualifies.
- Check mobile by narrowing the browser; tables scroll horizontally.
- Research & Analysis currently has an honest first-study preview, not a
  published article. The full article will be implemented later.

## Checks

From frontend:
    npx eslint src
    npm run build

No new application dependencies are required. This version uses native React
controls, CSS and the existing API. Every statistic comes from the API; client
calculation is limited to chart display, pagination and formatting.

## Known limitations

The player profile/search endpoints, phases, match counts, partnerships, AI and
full articles are not yet part of the backend/frontend. The chart displays the
first five rows of the selected ranking; lower values are better when low-to-high
is selected. Query minimums apply to the filtered sample. Bowling dots are balls
with no bat runs, not necessarily team dot balls. Sort direction can be switched
explicitly. The source's numeric highest score is shown without a not-out mark.
The site is still local; CI for frontend and public deployment are later steps.
