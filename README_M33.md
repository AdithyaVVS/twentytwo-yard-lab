# Milestone 3.3 — Player discovery and profiles

Install this overlay at the **repository root**, not inside frontend.
The baseline is the verified Milestone 2 backend and Milestone 3.2 frontend.
The archive replaces the query engine, API entrypoint, Next.js proxy
configuration, shared layout, Explorer, and stylesheet; it adds new player
API logic, profile/search components, route, types and integration tests.

## Installation (Windows PowerShell)

1. Commit the working Milestone 3.2 version. Stop the FastAPI and Next.js
   servers with Ctrl+C in their respective terminals. Keep PostgreSQL/Docker on.
2. Extract the ZIP directly into twentytwo-yard-lab, preserving its folder
   structure and replacing the existing files. Inspect git diff if you
   made any independent changes since Milestone 3.2.
3. From the repository root:
       .\.venv\Scripts\python -m pytest
4. Restart FastAPI from root:
       .\.venv\Scripts\python -m uvicorn api.main:app --reload
5. From frontend:
       npx eslint src
       npm run build
       npm run dev
6. Open http://localhost:3000 and search for Kohli, CH Gayle, Bumrah,
   or Harmeet Singh. Also click a player in an Explorer ranking.

No new application package dependencies, no database schema changes or data load.
The added tests use connection-local TEMP tables in PostgreSQL to test the
engine/API on fixtures without modifying permanent IPL tables.

## API

GET /players/search?q=Kohli&limit=8
    returns { players: [{player_id, name, first_season, last_season, teams}] }
GET /players/{player_id}
    returns { player, batting, bowling, metrics }
    player includes listed_matches, first_season, last_season and franchises.
    Each discipline includes career (null when missing), seasons, teams,
    opposition, grounds and innings; all populated from the existing query engine.
    Unknown ID returns 404. Registry names are not unique.
    Existing POST /stats/query and GET /meta contracts are unchanged.

## Conventions and limits

- Search is a case-insensitive literal name/substring match, with a first
  initial + surname-prefix fallback for common full-name searches.
  Display names come from Cricsheet; no external alias/biography/photo database.
  E.g. Virat Kohli can find V Kohli. Ambiguous names remain separate by ID.
- Listed matches count matches in match_players, rather than inferring caps
  from batting/bowling innings. The recorded lists can include substitutes.
- Empty disciplines are null (no recorded innings); zero wickets is a real
  zero, and average/strike rate with zero wickets are undefined (dash).
- Team and ground splits aggregate the same metrics as Explorer, including
  the existing super-over and boundary conventions.
- Profiles are all-career IPL; arbitrary profile filters and player
  comparisons can be introduced later.
- Profile tabs have a more visible Standard stats / All stats switch.
  The existing Stats Explorer checkbox is unchanged.
- Existing highest-score metric is numeric, not a not-out formatted score.
- The frontend uses the same API_BASE_URL variable with one extra rewrite.
- Tests in the delivery were run against synthetic IPL-shaped PostgreSQL
  fixtures in the development workspace, not the owner's private dataset.
  Run the full existing suite and inspect real player profiles before pushing.
