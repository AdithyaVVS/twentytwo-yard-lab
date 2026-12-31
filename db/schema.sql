-- Rebuilt from the source zip on every load, so there are no migrations yet.
DROP MATERIALIZED VIEW IF EXISTS batting_innings, bowling_innings;
DROP TABLE IF EXISTS wickets, deliveries, innings, match_players, matches, players, grounds, franchises;

CREATE TABLE franchises (
    franchise_id int PRIMARY KEY,
    name text NOT NULL UNIQUE
);
CREATE TABLE grounds (
    ground_id int PRIMARY KEY,
    name text NOT NULL UNIQUE,
    city text NOT NULL,
    country text NOT NULL
);
CREATE TABLE players (
    player_id text PRIMARY KEY,          -- Cricsheet registry id; names are not unique
    name text NOT NULL
);
CREATE TABLE matches (
    match_id int PRIMARY KEY,
    match_date date NOT NULL,
    season int NOT NULL,                 -- calendar year the match was played
    stage text,                          -- NULL for league matches
    ground_id int NOT NULL REFERENCES grounds,
    venue_as_recorded text NOT NULL,
    team1_id int NOT NULL REFERENCES franchises,
    team2_id int NOT NULL REFERENCES franchises,
    toss_winner_id int REFERENCES franchises,
    toss_decision text,
    result_type text NOT NULL CHECK (result_type IN ('runs', 'wickets', 'tie', 'no result', 'other')),
    winner_id int REFERENCES franchises, -- includes the super over winner of a tie
    margin int,
    method text,                         -- e.g. D/L
    is_shortened boolean NOT NULL
);
CREATE TABLE match_players (
    match_id int REFERENCES matches,
    player_id text REFERENCES players,
    franchise_id int NOT NULL REFERENCES franchises,
    PRIMARY KEY (match_id, player_id)
);
CREATE TABLE innings (
    match_id int REFERENCES matches,
    innings_no int,
    batting_id int NOT NULL REFERENCES franchises,
    bowling_id int NOT NULL REFERENCES franchises,
    is_super_over boolean NOT NULL,
    runs int NOT NULL,                   -- includes penalty runs
    wickets int NOT NULL,
    legal_balls int NOT NULL,
    target_runs int,
    PRIMARY KEY (match_id, innings_no)
);
CREATE TABLE deliveries (
    match_id int,
    innings_no int,
    seq int,                             -- order within the innings, counting wides and no-balls
    over_no int NOT NULL,                -- 0-based
    batter_id text NOT NULL REFERENCES players,
    bowler_id text NOT NULL REFERENCES players,
    non_striker_id text NOT NULL REFERENCES players,
    runs_batter int NOT NULL,
    runs_extras int NOT NULL,
    runs_total int NOT NULL,
    wides int NOT NULL,
    noballs int NOT NULL,
    byes int NOT NULL,
    legbyes int NOT NULL,
    penalty int NOT NULL,
    non_boundary boolean NOT NULL,       -- a 4 or 6 that was run, not hit to the rope
    PRIMARY KEY (match_id, innings_no, seq),
    FOREIGN KEY (match_id, innings_no) REFERENCES innings
);
CREATE TABLE wickets (
    match_id int,
    innings_no int,
    seq int,
    wicket_no int,                       -- order within one delivery
    player_out_id text NOT NULL REFERENCES players,
    kind text NOT NULL,
    fielders text[] NOT NULL,
    PRIMARY KEY (match_id, innings_no, seq, wicket_no),
    FOREIGN KEY (match_id, innings_no, seq) REFERENCES deliveries
);
