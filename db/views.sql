-- One row per batter per innings. Super overs are excluded from career statistics.
CREATE MATERIALIZED VIEW batting_innings AS
WITH appearances AS (
    SELECT match_id, innings_no, batter_id AS player_id, seq * 2 AS ord FROM deliveries
    UNION ALL
    SELECT match_id, innings_no, non_striker_id, seq * 2 + 1 FROM deliveries
),
order_of_entry AS (
    SELECT match_id, innings_no, player_id,
           row_number() OVER (PARTITION BY match_id, innings_no ORDER BY min(ord))::int AS position
    FROM appearances
    GROUP BY match_id, innings_no, player_id
),
scoring AS (
    SELECT match_id, innings_no, batter_id AS player_id,
           sum(runs_batter)::int AS runs,
           count(*) FILTER (WHERE wides = 0)::int AS balls,
           count(*) FILTER (WHERE wides = 0 AND runs_batter = 0)::int AS dots,
           count(*) FILTER (WHERE runs_batter = 4 AND NOT non_boundary)::int AS fours,
           count(*) FILTER (WHERE runs_batter = 6 AND NOT non_boundary)::int AS sixes
    FROM deliveries
    GROUP BY match_id, innings_no, batter_id
),
dismissals AS (
    SELECT match_id, innings_no, player_out_id AS player_id, min(kind) AS kind
    FROM wickets
    WHERE kind NOT IN ('retired hurt', 'retired not out')
    GROUP BY match_id, innings_no, player_out_id
)
SELECT o.match_id, o.innings_no, o.player_id, i.batting_id, i.bowling_id, o.position,
       coalesce(s.runs, 0) AS runs, coalesce(s.balls, 0) AS balls, coalesce(s.dots, 0) AS dots,
       coalesce(s.fours, 0) AS fours, coalesce(s.sixes, 0) AS sixes,
       d.player_id IS NOT NULL AS is_out, d.kind AS dismissal
FROM order_of_entry o
JOIN innings i USING (match_id, innings_no)
LEFT JOIN scoring s USING (match_id, innings_no, player_id)
LEFT JOIN dismissals d USING (match_id, innings_no, player_id)
WHERE NOT i.is_super_over;

-- One row per bowler per innings.
CREATE MATERIALIZED VIEW bowling_innings AS
WITH bowling AS (
    SELECT match_id, innings_no, bowler_id AS player_id,
           count(*) FILTER (WHERE wides = 0 AND noballs = 0)::int AS balls,
           sum(runs_batter + wides + noballs)::int AS runs,   -- not byes, leg byes or penalties
           count(*) FILTER (WHERE wides = 0 AND noballs = 0 AND runs_batter = 0)::int AS dots,
           sum(wides)::int AS wides, sum(noballs)::int AS noballs
    FROM deliveries
    GROUP BY match_id, innings_no, bowler_id
),
credited AS (
    SELECT d.match_id, d.innings_no, d.bowler_id AS player_id, count(*)::int AS wickets
    FROM wickets w
    JOIN deliveries d USING (match_id, innings_no, seq)
    WHERE w.kind IN ('bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket')
    GROUP BY d.match_id, d.innings_no, d.bowler_id
)
SELECT b.match_id, b.innings_no, b.player_id, i.bowling_id, i.batting_id,
       b.balls, b.runs, coalesce(c.wickets, 0) AS wickets, b.dots, b.wides, b.noballs
FROM bowling b
JOIN innings i USING (match_id, innings_no)
LEFT JOIN credited c USING (match_id, innings_no, player_id)
WHERE NOT i.is_super_over;

CREATE INDEX ON batting_innings (player_id);
CREATE INDEX ON bowling_innings (player_id);
