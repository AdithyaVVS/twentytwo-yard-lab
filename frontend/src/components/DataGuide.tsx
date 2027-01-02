"use client";
import { useEffect, useState } from "react";
import definitions from "@/content/metric-definitions.json";
import { statsRequest } from "@/lib/api";
import { metricLabel, type Discipline, type Meta } from "@/lib/stats";

const formulas: Record<Discipline, Record<string,string>> = {
  batting: {
    average: "Runs ÷ dismissals",
    strike_rate: "100 × runs ÷ balls faced",
    dot_percentage: "100 × balls faced with zero batter runs ÷ balls faced",
    boundary_run_percentage: "100 × (4 × fours + 6 × sixes) ÷ runs",
    balls_per_boundary: "Balls faced ÷ (fours + sixes)",
    non_boundary_strike_rate: "100 × (runs − boundary runs) ÷ (balls faced − boundaries)",
    balls: "Deliveries faced, including no-balls but excluding wides",
    fours: "Four-run boundary deliveries only; not four runs completed",
    sixes: "Six-run boundary deliveries only; not six runs completed",
  },
  bowling: {
    average: "Runs conceded ÷ credited wickets",
    economy: "6 × runs conceded ÷ legal balls",
    strike_rate: "Legal balls ÷ credited wickets",
    dot_percentage: "100 × legal balls with zero runs off the bat ÷ legal balls",
    runs: "Batter runs + wides + no-balls; no byes, leg byes or penalties",
    wickets: "Bowled, caught, caught and bowled, lbw, stumped and hit wicket",
    best: "Most wickets in an innings, then fewest runs conceded",
  },
};

function Coverage({ meta }: { meta: Meta }) {
  const coverage = meta.coverage;
  const number = (n: number | undefined) => n === undefined ? "—" : n.toLocaleString("en-IN");
  return <><div className="guide-coverage-grid">
    <div><strong>{coverage.first_season ?? "—"}–{coverage.last_season ?? "—"}</strong><span>Seasons recorded</span></div>
    <div><strong>{number(coverage.matches)}</strong><span>Matches</span></div>
    <div><strong>{number(coverage.players)}</strong><span>Player IDs</span></div>
    <div><strong>{number(coverage.deliveries)}</strong><span>Deliveries</span></div>
    <div><strong>{meta.teams.length}</strong><span>Franchises</span></div>
    <div><strong>{meta.grounds.length}</strong><span>Grounds</span></div>
  </div><p className="muted">Latest recorded match: {coverage.latest_match ?? "Not available"} · Source: {coverage.source}</p></>;
}

export default function DataGuide() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [discipline,setDiscipline]=useState<Discipline>("batting");
  const [filter,setFilter]=useState("");
  useEffect(()=>{
    const controller=new AbortController();
    statsRequest<Meta>("/api/meta",{signal:controller.signal})
      .then(data=>{if(!controller.signal.aborted){setMeta(data);setError("");}})
      .catch(e=>{if(!controller.signal.aborted)setError(e.message);});
    return ()=>controller.abort();
  },[attempt]);
  const entries=Object.entries(definitions[discipline]).filter(([key,meaning]) =>
    [key,metricLabel(key,discipline),meaning,formulas[discipline][key]??""].join(" ").toLowerCase().includes(filter.trim().toLowerCase()));
  return <>
    <section className="guide-panel" aria-label="Current data coverage">
      <h2>Current IPL dataset</h2>
      {meta ? <Coverage meta={meta}/> : error ? <div className="guide-status" role="status"><p>{error} Metric definitions below are still available.</p><button className="button secondary" onClick={()=>{setError("");setAttempt(n=>n+1);}}>Retry coverage</button></div> : <p className="guide-status" role="status">Loading live dataset coverage…</p>}
    </section>
    <section className="guide-panel guide-glossary">
      <div className="section-heading"><h2>Metric glossary</h2><span className="muted">{entries.length} metrics</span></div>
      <div className="guide-controls">
        <div className="segmented" role="group" aria-label="Metric discipline">{(["batting","bowling"] as const).map(d=><button key={d} className={d===discipline?"selected":""} aria-pressed={d===discipline} onClick={()=>setDiscipline(d)}>{d==="batting"?"Batting":"Bowling"}</button>)}</div>
        <input type="search" placeholder="Search metrics…" aria-label="Search metric definitions" value={filter} onChange={e=>setFilter(e.target.value)}/>
      </div>
      {entries.length ? <dl className="guide-metric-list">{entries.map(([key,meaning])=><div key={key}><dt>{metricLabel(key,discipline)}</dt><dd>{meaning}{formulas[discipline][key]&&<span className="guide-formula">{formulas[discipline][key]}</span>}</dd></div>)}</dl>:<p className="guide-status">No metrics match your search.</p>}
      <p className="muted">A bowler dot here means zero runs off the bat on a legal delivery; byes and leg byes may occur. This is not necessarily a scoreless team delivery. Batting non-boundary strike rate still counts dots.</p>
    </section>
  </>;
}
