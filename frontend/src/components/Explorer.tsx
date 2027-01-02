"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { profileHref } from "@/lib/players";
import {
  type Discipline, type Filters, type Minimum, type Meta, type Outcome, type StatsQuery, type StatsResult,
  allColumns, coreColumns, defaultQuery, formatMetric, metricLabel, metricOrder, presets, researchPresets, summarize, queryError,
} from "@/lib/stats";

const outcomes: Outcome[] = ["won", "lost", "tied", "no result"];
const capitalize = (s: string) => s[0].toUpperCase() + s.slice(1);
const numberOrUndefined = (s: string) => s === "" ? undefined : Number(s);
async function jsonRequest<T>(path: string, options: RequestInit): Promise<T> {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = "";
    try {
      const data = await response.json();
      detail = typeof data.detail === "string" ? data.detail : "";
    } catch { /* upstream may respond with HTML */ }
    throw new Error(detail || `Request failed (HTTP ${response.status}). Check that the statistics API is running.`);
  }
  return response.json() as Promise<T>;
}
export default function Explorer({ initialPreset }: { initialPreset?: string }) {
  const initial = [...presets, ...researchPresets].find(p => p.id === initialPreset)?.query ?? defaultQuery();
  const [draft, setDraft] = useState<StatsQuery>(initial);
  const [applied, setApplied] = useState<StatsQuery>(initial);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [metaError, setMetaError] = useState("");
  const [metaRetry, setMetaRetry] = useState(0);
  const [result, setResult] = useState<StatsResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [validation, setValidation] = useState("");
  const [allMetrics, setAllMetrics] = useState(false);
  const [showDefinitions, setShowDefinitions] = useState(false);
  const [requestId, setRequestId] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    jsonRequest<Meta>("/api/meta", { signal: controller.signal, cache: "no-store" })
      .then(value => { if (!controller.signal.aborted) { setMeta(value); setMetaError(""); } })
      .catch(err => { if (!controller.signal.aborted) setMetaError(err.message); });
    return () => controller.abort();
  }, [metaRetry]);
  useEffect(() => {
    const controller = new AbortController();
    jsonRequest<StatsResult>("/api/stats/query", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(applied), signal: controller.signal,
    }).then(value => { if (!controller.signal.aborted) { setResult(value); setLoading(false); } })
      .catch(err => { if (!controller.signal.aborted) { setError(err.message); setLoading(false); } });
    return () => controller.abort();
  }, [applied, requestId]);

  function run(query: StatsQuery) {
    const issue = queryError(query);
    if (issue) { setValidation(issue); return; }
    setValidation(""); setError(""); setLoading(true); setResult(null); setApplied(query); setRequestId(v => v + 1);
    if (window.matchMedia("(max-width: 760px)").matches) document.getElementById("query-results")?.scrollIntoView({block: "start", behavior: "instant"});
  }
  function preset(query: StatsQuery) { setDraft(query); run(query); }
  function changeFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setDraft(prev => ({ ...prev, filters: { ...prev.filters, [key]: value } }));
    setValidation("");
  }
  function changeMinimum<K extends keyof Minimum>(key: K, value: Minimum[K]) {
    setDraft(prev => ({ ...prev, minimum: { ...prev.minimum, [key]: value } }));
    setValidation("");
  }
  function changeDiscipline(discipline: Discipline) {
    if (draft.discipline === discipline) return;
    const next = defaultQuery(discipline);
    const { positions, ...filters } = draft.filters;
    void positions;
    preset({ ...next, filters, group_by: draft.group_by, limit: draft.limit });
  }
  function sort(key: string) {
    if (key === "best" || loading || dirty) return;
    const order = key === applied.sort_by ? (applied.order === "asc" ? "desc" : "asc") : metricOrder(key, applied.discipline);
    const next = { ...applied, sort_by: key, order, offset: 0 };
    setDraft(next); run(next);
  }
  function toggleOutcome(outcome: Outcome) {
    const existing = draft.filters.results ?? [];
    const next = existing.includes(outcome) ? existing.filter(r => r !== outcome) : [...existing, outcome];
    changeFilter("results", next.length ? next : undefined);
  }
  function togglePosition(position: number) {
    const existing = draft.filters.positions ?? [];
    const next = existing.includes(position) ? existing.filter(p => p !== position) : [...existing, position].sort((a,b) => a-b);
    changeFilter("positions", next.length ? next : undefined);
  }

  const dirty = JSON.stringify({ ...draft, offset: 0 }) !== JSON.stringify({ ...applied, offset: 0 });
  const discipline = applied.discipline, metrics = meta?.metrics[discipline] ?? {};
  const cols = allMetrics ? allColumns[discipline] : [...new Set([...coreColumns[discipline], applied.sort_by])];
  const rows = result?.rows ?? [];
  const top = applied.offset === 0 ? rows.slice(0, 5).filter(r => typeof r[applied.sort_by] === "number") : [];
  const max = Math.max(1, ...top.map(r => Number(r[applied.sort_by])));
  const years = meta ? Array.from({ length: meta.coverage.last_season - meta.coverage.first_season + 1 }, (_, i) => meta.coverage.first_season + i) : [];
  const draftMetrics = allColumns[draft.discipline].filter(k => k !== "best");
  const page = Math.floor(applied.offset / applied.limit) + 1;
  const pages = Math.ceil((result?.total ?? 0) / applied.limit);
  const isBatting = draft.discipline === "batting";

  return <div className="site-shell explorer">
    <div className="page-heading explorer-heading"><div><p className="kicker">IPL STATISTICS</p><h1>Stats Explorer<span className="accent">.</span></h1><p>Choose a situation, compare the numbers, find the outliers.</p></div>
      <div className="coverage-box">{meta ? <><strong>{meta.coverage.first_season}–{meta.coverage.last_season}</strong><span>IPL · through {meta.coverage.latest_match}</span></> : <span>{metaError ? "Coverage unavailable" : "Loading coverage…"}</span>}</div>
    </div>
    {metaError && <div className="message error" role="alert">Could not load filter options. {metaError} <button onClick={() => { setMetaError(""); setMetaRetry(v => v + 1); }}>Retry metadata</button></div>}
    <div className="preset-grid explorer-presets">{presets.map(p => <button className="preset-card" key={p.id} onClick={() => preset(p.query)}><strong>{p.title}</strong><span>{p.detail}</span><span className="preset-arrow" aria-hidden="true">→</span></button>)}</div>
    <div className="explorer-grid">
      <aside className="filter-panel">
        <div className="section-heading"><h2>Build your query</h2><button className="link-button" onClick={() => preset(defaultQuery(draft.discipline))}>Reset</button></div>
        <div className="segmented" aria-label="Discipline">{(["batting","bowling"] as Discipline[]).map(d => <button className={draft.discipline === d ? "selected" : ""} key={d} aria-pressed={draft.discipline === d} onClick={() => changeDiscipline(d)}>{capitalize(d)}</button>)}</div>
        <form onSubmit={event => { event.preventDefault(); run({ ...draft, offset: 0 }); }}>
          <label>Season range</label><div className="two-inputs"><select aria-label="Starting season" value={draft.filters.season_from ?? ""} onChange={e => changeFilter("season_from", numberOrUndefined(e.target.value))}><option value="">From all</option>{years.map(y => <option key={y} value={y}>{y}</option>)}</select><select aria-label="Ending season" value={draft.filters.season_to ?? ""} onChange={e => changeFilter("season_to", numberOrUndefined(e.target.value))}><option value="">To latest</option>{years.map(y => <option key={y} value={y}>{y}</option>)}</select></div>
          <label>Team<select aria-label="Team" value={draft.filters.team ?? ""} onChange={e => changeFilter("team", e.target.value || undefined)}><option value="">All teams</option>{meta?.teams.map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Opposition<select aria-label="Opposition" value={draft.filters.opposition ?? ""} onChange={e => changeFilter("opposition", e.target.value || undefined)}><option value="">All opponents</option>{meta?.teams.map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Innings situation<select aria-label="Innings situation" value={draft.filters.innings ?? ""} onChange={e => changeFilter("innings", e.target.value ? Number(e.target.value) as 1 | 2 : undefined)}><option value="">Either innings</option><option value="1">{isBatting ? "Batting first" : "Bowled first"}</option><option value="2">{isBatting ? "Chasing" : "Bowled second"}</option></select></label>
          <label>Match result<select aria-label="Match result" value={draft.filters.results?.length === 1 ? draft.filters.results[0] : draft.filters.results?.length ? "multiple" : ""} onChange={e => { if (e.target.value !== "multiple") changeFilter("results", e.target.value ? [e.target.value as Outcome] : undefined); }}><option value="">Any result</option>{outcomes.map(o => <option value={o} key={o}>{capitalize(o)}</option>)}{(draft.filters.results?.length ?? 0) > 1 && <option value="multiple">Multiple results</option>}</select></label>
          <details className="advanced"><summary>More filters</summary>
            <label>Ground<select aria-label="Ground" value={draft.filters.ground ?? ""} onChange={e => changeFilter("ground", e.target.value || undefined)}><option value="">All grounds</option>{meta?.grounds.map(g => <option key={g}>{g}</option>)}</select></label>
            <label>Competition stage<select aria-label="Competition stage" value={draft.filters.playoffs === undefined ? "" : String(draft.filters.playoffs)} onChange={e => changeFilter("playoffs", e.target.value === "" ? undefined : e.target.value === "true")}><option value="">All matches</option><option value="true">Playoffs</option><option value="false">League stage</option></select></label>
            <fieldset><legend>Combine results</legend><div className="check-wrap">{outcomes.map(o => <label className="check" key={o}><input type="checkbox" checked={draft.filters.results?.includes(o) ?? false} onChange={() => toggleOutcome(o)}/>{capitalize(o)}</label>)}</div></fieldset>
            {isBatting && <fieldset><legend>Batting positions</legend><div className="position-grid">{Array.from({length:11},(_,i)=>i+1).map(p => <button type="button" className={draft.filters.positions?.includes(p) ? "active-chip" : ""} aria-pressed={draft.filters.positions?.includes(p) ?? false} key={p} onClick={() => togglePosition(p)}>{p}</button>)}</div><small>None selected includes all positions.</small></fieldset>}
          </details>
          <fieldset className="qualification"><legend>Minimum qualification</legend><div className="two-inputs"><label>{isBatting ? "Runs" : "Wickets"}<input aria-label={isBatting ? "Minimum runs" : "Minimum wickets"} type="number" min="0" step="1" placeholder="Any" value={(isBatting ? draft.minimum.runs : draft.minimum.wickets) ?? ""} onChange={e => changeMinimum(isBatting ? "runs" : "wickets", numberOrUndefined(e.target.value))}/></label><label>Innings<input aria-label="Minimum innings" type="number" min="0" step="1" placeholder="Any" value={draft.minimum.innings ?? ""} onChange={e => changeMinimum("innings", numberOrUndefined(e.target.value))}/></label></div>
            <label>{isBatting ? "Balls faced" : "Legal balls bowled"}<input aria-label="Minimum balls" type="number" min="0" step="1" placeholder="Any" value={draft.minimum.balls ?? ""} onChange={e => changeMinimum("balls", numberOrUndefined(e.target.value))}/></label>
            {!isBatting && <label>Runs conceded<input aria-label="Minimum runs conceded" type="number" min="0" step="1" placeholder="Any" value={draft.minimum.runs ?? ""} onChange={e => changeMinimum("runs", numberOrUndefined(e.target.value))}/></label>}
            <small>Minimums apply after filtering.</small>
          </fieldset>
          <label>Group results by<select aria-label="Group results by" value={draft.group_by} onChange={e => setDraft(p => ({...p, group_by:e.target.value as StatsQuery["group_by"]}))}><option value="player">Player</option><option value="player_season">Player and season</option></select></label>
          <label>Rank by<select aria-label="Rank by" value={draft.sort_by} onChange={e => setDraft(p => ({...p, sort_by:e.target.value, order:metricOrder(e.target.value,p.discipline)}))}>{draftMetrics.map(k => <option value={k} key={k}>{metricLabel(k,draft.discipline)}</option>)}</select></label>
          <div className="segmented order-buttons"><button type="button" className={draft.order === "desc" ? "selected" : ""} aria-pressed={draft.order === "desc"} onClick={() => setDraft(p => ({...p, order:"desc"}))}>High to low</button><button type="button" className={draft.order === "asc" ? "selected" : ""} aria-pressed={draft.order === "asc"} onClick={() => setDraft(p => ({...p, order:"asc"}))}>Low to high</button></div>
          {validation && <p className="validation" role="alert">{validation}</p>}
          <button className="button primary run-button" type="submit">Show results <span aria-hidden="true">→</span></button>
        </form>
      </aside>
      <section id="query-results" className="results-area" aria-label="Query results" aria-busy={loading}>
        <div className="results-top"><div><p className="kicker">{applied.group_by === "player" ? "PLAYER RANKINGS" : "PLAYER–SEASON RANKINGS"}</p><h2>{metricLabel(applied.sort_by, discipline)} <span className="muted sort-direction">{applied.order === "desc" ? "↓" : "↑"}</span></h2></div><span role="status" className="result-count">{loading ? "Loading…" : error ? "Unavailable" : `${(result?.total ?? 0).toLocaleString("en-IN")} qualifying ${applied.group_by === "player" ? "players" : "player-seasons"}`}</span></div>
        <div className="applied-tags" aria-label="Applied filters">{summarize(applied).map((s,i)=><span key={i}>{s}</span>)}</div>
        {dirty && <div className="message pending">Filters changed. Select “Show results” to apply them.</div>}
        {loading ? <div className="empty-state" role="status"><div className="loader"/><h3>Querying IPL records</h3><p>Fetching the requested figures from the statistics API.</p></div>
        : error ? <div className="empty-state" role="alert"><h3>Couldn’t load results</h3><p>{error}</p><button className="button secondary" onClick={() => run(applied)}>Retry query</button></div>
        : !rows.length ? <div className="empty-state"><h3>No matching results</h3><p>Try a wider season range, fewer filters or lower minimums.</p><button className="button secondary" onClick={() => preset(defaultQuery(discipline))}>Reset filters</button>{applied.offset > 0 && <button className="button secondary" onClick={() => run({...applied,offset:0})}>First page</button>}</div>
        : <>
          {top.length > 0 && <div className="leader-panel"><div className="section-heading"><h3>Top {top.length} · {metricLabel(applied.sort_by,discipline)}</h3><span className="muted">{applied.order === "asc" ? "Lowest first" : "Highest first"}</span></div><div className="leader-bars">{top.map(row => <div className="leader-row" key={row.player_id + ":" + (row.season ?? "")}><span className="leader-name">{row.player}{row.season ? ` · ${row.season}` : ""}</span><div className="bar-track"><div className="bar-fill" style={{width:`${100*Number(row[applied.sort_by])/max}%`}}/></div><strong>{formatMetric(row[applied.sort_by],applied.sort_by)}</strong></div>)}</div></div>}
          <div className="table-panel"><div className="table-toolbar"><h3>Full results</h3><div className="toolbar-controls"><label className="inline-check"><input type="checkbox" checked={allMetrics} onChange={e => setAllMetrics(e.target.checked)}/>All metrics</label><label className="rows-control"><span>Rows</span><select aria-label="Rows per page" value={applied.limit} disabled={dirty} onChange={e => { const next = {...applied,limit:Number(e.target.value),offset:0};setDraft(next);run(next); }}><option>10</option><option>20</option><option>50</option><option>100</option></select></label></div></div>
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Statistics table, scroll horizontally for more metrics"><table><thead><tr><th scope="col" className="rank-cell">#</th><th scope="col" className="player-cell">Player</th>{applied.group_by === "player_season" && <th scope="col">Season</th>}{cols.map(k => <th key={k} scope="col" aria-sort={k === applied.sort_by ? (applied.order === "asc" ? "ascending" : "descending") : undefined} className={k === applied.sort_by ? "sorted" : ""}><button type="button" disabled={k === "best" || dirty} onClick={() => sort(k)} title={metrics[k] ?? metricLabel(k,discipline)}>{metricLabel(k,discipline)}{k === applied.sort_by && (applied.order === "asc" ? " ↑" : " ↓")}</button></th>)}</tr></thead>
            <tbody>{rows.map(row => <tr key={row.player_id + ":" + (row.season ?? "")}><td className="rank-cell">{row.rank}</td><th scope="row" className="player-cell"><Link className="player-name-link" href={profileHref(row.player_id)}>{row.player}</Link></th>{applied.group_by === "player_season" && <td>{row.season}</td>}{cols.map(k => <td key={k} className={k === applied.sort_by ? "sorted" : ""}>{formatMetric(row[k],k)}</td>)}</tr>)}</tbody></table></div>
          <div className="table-bottom"><span>Showing {applied.offset+1}–{applied.offset+rows.length} of {result?.total}</span><div className="pagination"><button disabled={page<=1 || dirty} onClick={() => run({...applied,offset:Math.max(0,applied.offset-applied.limit)})}>Previous</button><span>{page} / {pages}</span><button disabled={page>=pages || dirty} onClick={() => run({...applied,offset:applied.offset+applied.limit})}>Next</button></div></div></div>
        </>}
        <div className="definitions"><button className="link-button" aria-expanded={showDefinitions} onClick={() => setShowDefinitions(v => !v)}>{showDefinitions ? "Hide metric definitions −" : "What do these metrics mean? +"}</button>
          {showDefinitions && <dl>{allColumns[discipline].map(k => <div key={k}><dt>{metricLabel(k,discipline)}</dt><dd>{metrics[k] ?? "Definition unavailable until metadata loads."}</dd></div>)}</dl>}
          <p>Source: <a href="https://cricsheet.org/" target="_blank" rel="noreferrer">Cricsheet</a>. Super overs are excluded. Wins and losses exclude matches recorded as ties, even if decided by a super over. Bowling dots mean no runs off the bat, not necessarily zero team runs. A dash means a metric is undefined; high score is numeric (no not-out asterisk).</p>
        </div>
      </section>
    </div>
  </div>;
}
