"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { allColumns, coreColumns, formatMetric, metricLabel, metricOrder, type Discipline, type StatsRow } from "@/lib/stats";
import { seasonRange, type DisciplineProfile, type PlayerProfileData } from "@/lib/players";

type View = "overview" | Discipline;
type Breakdown = "seasons" | "teams" | "opposition" | "grounds" | "innings";
const breakdowns: { key: Breakdown; label: string; field: string }[] = [
  { key: "seasons", label: "Season", field: "season" },
  { key: "teams", label: "Team", field: "team" },
  { key: "opposition", label: "Opposition", field: "opposition" },
  { key: "grounds", label: "Ground", field: "ground" },
  { key: "innings", label: "Innings situation", field: "innings_number" },
];
const summaryMetrics: Record<Discipline, string[]> = {
  batting: ["runs", "average", "strike_rate", "highest", "hundreds", "fifties"],
  bowling: ["wickets", "average", "economy", "strike_rate", "best", "four_wicket_hauls"],
};
const chartMetrics: Record<Discipline, string[]> = {
  batting: ["runs", "average", "strike_rate", "hundreds", "fifties"],
  bowling: ["wickets", "average", "economy", "strike_rate", "four_wicket_hauls"],
};
const disciplineTitle = (value: Discipline) => value === "batting" ? "Batting" : "Bowling";

function CareerCard({ data, discipline, full = false }: { data: DisciplineProfile; discipline: Discipline; full?: boolean }) {
  const row = data.career;
  const columns = full ? allColumns[discipline] : summaryMetrics[discipline];
  return <section className={`profile-panel career-${discipline}${full ? " career-full" : ""}`}>
    <div className="section-heading"><h2>{disciplineTitle(discipline)} career</h2>
      {row && <span className="muted">{formatMetric(row.innings, "innings")} innings</span>}
    </div>
    {row ? <dl className="profile-metric-grid">{columns.map(metric =>
      <div key={metric}><dt>{metricLabel(metric, discipline)}</dt><dd>{formatMetric(row[metric], metric)}</dd></div>
    )}</dl> : <p className="profile-empty">No recorded {discipline} innings.</p>}
  </section>;
}

function SeasonChart({ data, discipline, onDisciplineChange }: { data: DisciplineProfile; discipline: Discipline; onDisciplineChange?: (value: Discipline) => void }) {
  const [metric, setMetric] = useState(chartMetrics[discipline][0]);
  const rows = data.seasons;
  const values = rows.map(row => typeof row[metric] === "number" ? Number(row[metric]) : null);
  const defined = values.filter((value): value is number => value !== null);
  const max = Math.max(1, ...defined);
  const flat = !defined.length || defined.every(value => value === 0);
  return <section className="profile-panel">
    <div className="section-heading profile-chart-heading">
      <div><h2>Season by season</h2><p className="muted">IPL {discipline} performance</p></div>
      <div className="profile-chart-controls">{onDisciplineChange && <div className="segmented" aria-label="Season chart discipline">
        {(["batting", "bowling"] as Discipline[]).map(d => <button key={d} className={discipline === d ? "selected" : ""} aria-pressed={discipline === d} onClick={() => onDisciplineChange(d)}>{disciplineTitle(d)}</button>)}
      </div>}<label className="profile-select">Metric<select value={metric} onChange={event => setMetric(event.target.value)} aria-label="Season chart metric">
        {chartMetrics[discipline].map(key => <option value={key} key={key}>{metricLabel(key, discipline)}</option>)}
      </select></label></div>
    </div>
    {rows.length ? <div className="season-chart-scroll" tabIndex={0} aria-label="Season chart, scroll horizontally">
      <div className={`season-chart${flat ? " flat-chart" : ""}`} style={{ minWidth: Math.max(285, rows.length * 58) }}>
        {rows.map((row, index) => {
          const value = values[index];
          return <div key={row.season} className="season-chart-point" aria-label={`${row.season}: ${formatMetric(row[metric], metric)} ${metricLabel(metric, discipline)}`}>
            <div className="season-bar-space"><div className="season-bar" style={{ height: value === null ? "0%" : `${100 * value / max}%` }}>
              <span>{formatMetric(row[metric], metric)}</span></div></div>
            <strong>{row.season}</strong>
          </div>;
        })}
      </div>
    </div> : <p className="profile-empty">No recorded {discipline} seasons.</p>}
    {rows.length > 0 && flat && <p className="muted profile-chart-note">{defined.length ? "All defined values are zero." : "No defined values for this metric."}</p>}
    <p className="muted profile-chart-note">Bars are scaled from zero. Only seasons with recorded {discipline} innings are shown; undefined averages and rates are marked —.</p>
  </section>;
}

function breakdownName(row: StatsRow, breakdown: Breakdown, field: string, discipline: Discipline): string {
  if (breakdown !== "innings") return String(row[field] ?? "Unknown");
  return discipline === "batting"
    ? row.innings_number === 1 ? "Batting first" : "Chasing"
    : row.innings_number === 1 ? "Bowled first" : "Bowled second";
}

function BreakdownTable({ data, discipline, definitions }: {
  data: DisciplineProfile; discipline: Discipline; definitions: Record<string, string>
}) {
  const [breakdown, setBreakdown] = useState<Breakdown>("seasons");
  const [showAll, setShowAll] = useState(false);
  const [sort, setSort] = useState<{ key: string; order: "asc" | "desc" } | null>(null);
  const dimension = breakdowns.find(item => item.key === breakdown)!;
  const columns = showAll ? allColumns[discipline] : coreColumns[discipline];
  const rows = [...data[breakdown]];
  if (sort) rows.sort((a, b) => {
    const x = a[sort.key], y = b[sort.key];
    if (x == null) return y == null ? 0 : 1;
    if (y == null) return -1;
    const difference = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
    return sort.order === "asc" ? difference : -difference;
  });
  function changeSort(key: string) {
    setSort(prev => ({ key, order: prev?.key === key ? (prev.order === "asc" ? "desc" : "asc") : key === dimension.field ? "asc" : metricOrder(key, discipline) }));
  }
  return <section className="profile-panel profile-breakdowns">
    <div className="section-heading"><h2>Performance breakdown</h2></div>
    <div className="profile-breakdown-tabs" aria-label="Breakdown">{breakdowns.map(item =>
      <button key={item.key} className={item.key === breakdown ? "active-chip" : ""} aria-pressed={item.key === breakdown}
        onClick={() => { setBreakdown(item.key); setSort(null); }}>{item.label}</button>)}</div>
    <div className="profile-table-controls">
      <p className="muted">By {dimension.label.toLowerCase()} · {rows.length} {rows.length === 1 ? "group" : "groups"}</p>
      <div className="segmented profile-stat-toggle" aria-label="Statistics columns">
        <button type="button" className={!showAll ? "selected" : ""} aria-pressed={!showAll} onClick={() => { setShowAll(false); if (sort && !coreColumns[discipline].includes(sort.key) && sort.key !== dimension.field) setSort(null); }}>Standard stats</button>
        <button type="button" className={showAll ? "selected" : ""} aria-pressed={showAll} onClick={() => setShowAll(true)}>All stats</button>
      </div>
    </div>
    {rows.length ? <div className="table-scroll profile-table" tabIndex={0} role="region" aria-label={`${disciplineTitle(discipline)} by ${dimension.label.toLowerCase()}`}>
      <table><thead><tr><th scope="col" className="profile-dimension" aria-sort={sort?.key === dimension.field ? (sort.order === "asc" ? "ascending" : "descending") : undefined}><button onClick={() => changeSort(dimension.field)}>{dimension.label}{sort?.key === dimension.field ? sort.order === "asc" ? " ↑" : " ↓" : ""}</button></th>
        {columns.map(key => <th scope="col" key={key} className={sort?.key === key ? "sorted" : ""} aria-sort={sort?.key === key ? (sort.order === "asc" ? "ascending" : "descending") : undefined}><button disabled={key === "best"} title={definitions[key]} onClick={() => changeSort(key)}>{metricLabel(key, discipline)}{sort?.key === key ? sort.order === "asc" ? " ↑" : " ↓" : ""}</button></th>)}</tr></thead>
        <tbody>{rows.map(row => <tr key={String(row[dimension.field])}><th scope="row" className="profile-dimension">{breakdownName(row, breakdown, dimension.field, discipline)}</th>
          {columns.map(key => <td key={key} className={sort?.key === key ? "sorted" : ""}>{formatMetric(row[key], key)}</td>)}</tr>)}</tbody>
      </table>
    </div> : <p className="profile-empty">No recorded {discipline} innings for this breakdown.</p>}
  </section>;
}

function ProfileContent({ data }: { data: PlayerProfileData }) {
  const [view, setView] = useState<View>("overview");
  const [chartDiscipline, setChartDiscipline] = useState<Discipline>(data.batting.career ? "batting" : "bowling");
  const player = data.player;
  return <>
    <header className="profile-hero">
      <div><p className="kicker">IPL PLAYER PROFILE</p><h1>{player.name}</h1><p className="profile-team-line">{player.teams.length ? player.teams.join(" · ") : "No recorded team listings"}</p></div>
      <dl className="profile-hero-facts"><div><dt title="Number of matches in the recorded team player lists, including possible substitutes">Listed matches</dt><dd>{player.listed_matches.toLocaleString("en-IN")}</dd></div><div><dt>Recorded seasons</dt><dd>{seasonRange(player.first_season, player.last_season)}</dd></div></dl>
    </header>
    <nav className="profile-tabs" aria-label="Player profile sections">
      {(["overview", "batting", "bowling"] as View[]).map(tab => <button key={tab} aria-pressed={view === tab} className={tab === view ? "profile-tab-active" : ""} onClick={() => setView(tab)}>{tab === "overview" ? "Overview" : disciplineTitle(tab)}</button>)}
    </nav>
    {view === "overview" ? <>
      <div className="profile-career-grid"><CareerCard discipline="batting" data={data.batting}/><CareerCard discipline="bowling" data={data.bowling}/></div>
      <div className="overview-chart"><SeasonChart key={chartDiscipline} discipline={chartDiscipline} data={data[chartDiscipline]} onDisciplineChange={setChartDiscipline}/></div>
    </> : <div className="profile-detail" key={view}>
      <CareerCard data={data[view]} discipline={view} full/>
      <SeasonChart key={view} discipline={view} data={data[view]}/>
      <BreakdownTable data={data[view]} discipline={view} definitions={data.metrics[view]}/>
    </div>}
    <details className="profile-definitions">
      <summary>How are these stats calculated?</summary>
      <p>Listed matches count appearances in Cricsheet&apos;s recorded team player lists. Those lists can include substitutes; the count may differ from official caps. Batting and bowling innings only count recorded participation in that discipline. Team names follow the site&apos;s franchise mappings.</p>
      <p>Super overs are excluded from batting and bowling figures. Bowling dot percentage means legal balls without bat runs. A dash means no defined value (for example, batting average without a dismissal). Highest score does not include a not-out asterisk.</p>
      {(view === "overview" ? (["batting", "bowling"] as Discipline[]) : [view]).map(d => <div key={d}><h3>{disciplineTitle(d)}</h3><dl>{Object.entries(data.metrics[d]).map(([key,desc]) => <div key={key}><dt>{metricLabel(key,d)}</dt><dd>{desc}</dd></div>)}</dl></div>)}
    </details>
  </>;
}

export default function PlayerProfile({ playerId }: { playerId: string }) {
  const [load, setLoad] = useState<{ data: PlayerProfileData | null; error: string; missing?: boolean }>({ data: null, error: "" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    async function get() {
      try {
        const response = await fetch(`/api/players/${encodeURIComponent(playerId)}`, { signal: controller.signal, cache: "no-store" });
        if (response.status === 404) { if (!controller.signal.aborted) setLoad({ data: null, error: "This player could not be found in the IPL database.", missing: true }); return; }
        if (!response.ok) throw new Error("Could not load the player profile. Check that the statistics API is running.");
        const data: PlayerProfileData = await response.json();
        if (!controller.signal.aborted) setLoad({ data, error: "" });
      } catch (error) {
        if (!controller.signal.aborted) setLoad({ data: null, error: error instanceof Error ? error.message : "The profile is unavailable." });
      }
    }
    void get();
    return () => controller.abort();
  }, [playerId, attempt]);
  return <div className="site-shell player-profile">
    <Link href="/explore" className="profile-back">← Stats Explorer</Link>
    {load.data ? <ProfileContent data={load.data}/> : load.error ?
      <div className="empty-state" role="alert"><h1>{load.missing ? "Player not found" : "Profile unavailable"}</h1><p>{load.error}</p>
        {load.missing ? <Link href="/explore" className="button secondary">Back to Explorer</Link> : <button className="button secondary" onClick={() => { setLoad({ data: null, error: "" }); setAttempt(v => v+1); }}>Try again</button>}</div>
      : <div className="empty-state" role="status"><div className="loader"/><h2>Loading player profile</h2></div>}
  </div>;
}
