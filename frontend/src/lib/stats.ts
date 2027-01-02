export type Discipline = "batting" | "bowling";
export type Outcome = "won" | "lost" | "tied" | "no result";
export type Filters = {
  season_from?: number; season_to?: number; team?: string; opposition?: string;
  ground?: string; innings?: 1 | 2; results?: Outcome[]; playoffs?: boolean; positions?: number[];
};
export type Minimum = { innings?: number; runs?: number; balls?: number; wickets?: number };
export type StatsQuery = {
  discipline: Discipline; group_by: "player" | "player_season"; filters: Filters; minimum: Minimum;
  sort_by: string; order: "asc" | "desc"; limit: number; offset: number;
};
export type Meta = {
  coverage: { first_season: number; last_season: number; latest_match: string; source: string; matches?: number; players?: number; deliveries?: number };
  teams: string[]; grounds: string[];
  metrics: Record<Discipline, Record<string, string>>;
};
export type StatsRow = { player_id: string; player: string; rank: number; season?: number } &
  Record<string, string | number | null | undefined>;
export type StatsResult = { total: number; rows: StatsRow[] };

export const labels: Record<string, string> = {
  innings: "Innings", not_outs: "Not outs", runs: "Runs", balls: "Balls", highest: "High score",
  average: "Average", strike_rate: "Strike rate", hundreds: "100s", fifties: "50s", ducks: "Ducks",
  fours: "4s", sixes: "6s", dot_percentage: "Dot %", boundary_run_percentage: "Boundary run %",
  balls_per_boundary: "Balls / boundary", non_boundary_strike_rate: "Non-boundary SR",
  wickets: "Wickets", economy: "Economy", four_wicket_hauls: "4+ wickets", best: "Best figures",
};
export const coreColumns: Record<Discipline, string[]> = {
  batting: ["innings", "runs", "average", "strike_rate", "highest", "hundreds", "fifties"],
  bowling: ["innings", "wickets", "runs", "average", "economy", "strike_rate", "best"],
};
export const allColumns: Record<Discipline, string[]> = {
  batting: ["innings", "not_outs", "runs", "balls", "highest", "average", "strike_rate", "hundreds", "fifties", "ducks", "fours", "sixes", "dot_percentage", "boundary_run_percentage", "balls_per_boundary", "non_boundary_strike_rate"],
  bowling: ["innings", "balls", "runs", "wickets", "average", "economy", "strike_rate", "four_wicket_hauls", "dot_percentage", "best"],
};
export function defaultQuery(discipline: Discipline = "batting"): StatsQuery {
  return { discipline, group_by: "player", filters: {}, minimum: {},
    sort_by: discipline === "batting" ? "runs" : "wickets", order: "desc", limit: 20, offset: 0 };
}
export const presets: { id: string; title: string; detail: string; query: StatsQuery }[] = [
  { id: "chases", title: "Fastest successful chasers", detail: "Strike rate in wins while chasing · 1,000+ runs",
    query: { ...defaultQuery(), filters: { innings: 2, results: ["won"] }, minimum: { runs: 1000 }, sort_by: "strike_rate" } },
  { id: "boundary", title: "Boundary hitters", detail: "Fewest balls per boundary · 1,000+ runs",
    query: { ...defaultQuery(), minimum: { runs: 1000 }, sort_by: "balls_per_boundary", order: "asc" } },
  { id: "playoffs", title: "Playoff run scorers", detail: "Most runs in knockout and playoff matches",
    query: { ...defaultQuery(), filters: { playoffs: true } } },
  { id: "economy", title: "Most economical bowlers", detail: "Lowest economy · 600+ legal balls",
    query: { ...defaultQuery("bowling"), minimum: { balls: 600 }, sort_by: "economy", order: "asc" } },
];
export function metricLabel(key: string, discipline: Discipline) {
  if (key === "runs" && discipline === "bowling") return "Runs conceded";
  return labels[key] ?? key.replaceAll("_", " ");
}
export function metricOrder(key: string, discipline: Discipline): "asc" | "desc" {
  return (["balls_per_boundary", "ducks"].includes(key) ||
    (discipline === "batting" && key === "dot_percentage") ||
    (discipline === "bowling" && ["economy", "average", "strike_rate", "runs"].includes(key))) ? "asc" : "desc";
}
export function formatMetric(value: StatsRow[string], key: string): string {
  if (value == null) return "—";
  if (typeof value !== "number") return String(value);
  const decimals = ["average", "strike_rate", "economy", "dot_percentage", "boundary_run_percentage", "balls_per_boundary", "non_boundary_strike_rate"].includes(key);
  return value.toLocaleString("en-IN", { minimumFractionDigits: decimals ? 2 : 0, maximumFractionDigits: decimals ? 2 : 0 }) +
    (key.endsWith("_percentage") ? "%" : "");
}
export function summarize(q: StatsQuery): string[] {
  const f = q.filters, m = q.minimum;
  const parts = [q.discipline === "batting" ? "Batting" : "Bowling", q.group_by === "player_season" ? "By season" : "By player"];
  if (f.season_from || f.season_to) parts.push(`${f.season_from ?? "First season"}–${f.season_to ?? "Latest season"}`);
  if (f.team) parts.push(f.team);
  if (f.opposition) parts.push("vs " + f.opposition);
  if (f.ground) parts.push(f.ground);
  if (f.innings) parts.push(q.discipline === "batting" ? (f.innings === 1 ? "Batting first" : "Chasing") : (f.innings === 1 ? "Bowled first" : "Bowled second"));
  if (f.results?.length) parts.push(f.results.join(", "));
  if (f.playoffs !== undefined) parts.push(f.playoffs ? "Playoffs" : "League stage");
  if (f.positions?.length) parts.push("Positions " + f.positions.join(", "));
  for (const [key, value] of Object.entries(m)) if (value !== undefined) parts.push(`${value.toLocaleString("en-IN")}+ ${metricLabel(key, q.discipline).toLowerCase()}`);
  return parts;
}
export function queryError(q: StatsQuery): string | null {
  if (q.filters.season_from && q.filters.season_to && q.filters.season_from > q.filters.season_to) return "The starting season must be no later than the ending season.";
  if (q.filters.team && q.filters.team === q.filters.opposition) return "Team and opposition must be different.";
  for (const value of Object.values(q.minimum)) if (value !== undefined && (!Number.isSafeInteger(value) || value < 0 || value > 2147483647)) return "Minimums must be whole numbers from zero to 2,147,483,647.";
  return null;
}

// Article-related queries are separate from the general discovery presets.
// These are ordinary Explorer queries, not the research model's shared-XI samples.
const rcbEra: Filters = { team: "Royal Challengers Bengaluru", season_from: 2011, season_to: 2017 };
export const researchPresets: typeof presets = [
  { id: "rcb-era", title: "RCB run scorers, 2011–2017", detail: "All recorded RCB batting innings in the era",
    query: { ...defaultQuery(), filters: rcbEra, sort_by: "runs" } },
  { id: "rcb-era-first", title: "RCB batting first, 2011–2017", detail: "All recorded batting-first innings in the era",
    query: { ...defaultQuery(), filters: { ...rcbEra, innings: 1 }, sort_by: "runs" } },
  { id: "rcb-era-chases", title: "RCB chasing, 2011–2017", detail: "All recorded chases in the era",
    query: { ...defaultQuery(), filters: { ...rcbEra, innings: 2 }, sort_by: "runs" } },
];
