"use client";

import { useState } from "react";
import data from "@/content/rcb-batting-importance.json";

import { playerNames, playerClasses, categories } from "@/lib/rcbResearch";
const options = [
  { label: "Together", explanation: "All 76 eligible matches in which all three were listed in the playing XI, including shortened matches." },
  { label: "Full era", explanation: "All 104 eligible RCB games, including matches a player missed. Team-share and dependency denominators include those absences." },
  { label: "Standard games", explanation: "70 shared-XI games scheduled for 20 overs, with no recorded result method or target overs other than 20." },
  { label: "Role adjusted", explanation: "The same 70 games, but four categories compare performance with expected output for comparable batting opportunities. Raw runs, average and strike rate are unchanged." },
];
export default function RcbModelComparison() {
  const [selected, setSelected] = useState(0);
  const model = data.models[selected];
  const players = [...model.players].sort((a,b) => (b.Score ?? 0)-(a.Score ?? 0));
  const margin = (players[0].Score ?? 0)-(players[1].Score ?? 0);
  return <section className="research-chart" id="model" aria-labelledby="model-title">
    <div className="chart-top"><div><h2 id="model-title">Who comes out on top?</h2><p>Switch between four versions of the same seven-category model.</p></div><span className="chart-unit">Score / 100</span></div>
    <div className="research-controls" role="group" aria-label="Choose a model">
      {options.map((opt,i) => <button key={opt.label} type="button" aria-pressed={selected===i} onClick={()=>setSelected(i)}>{opt.label}</button>)}
    </div>
    <div className="model-context" aria-live="polite"><strong>{model.games} matches · {model.wins} RCB wins</strong><p>{options[selected].explanation}</p></div>
    <div className="score-chart" aria-label="Model score rankings">
      {players.map((p,i) => <div key={p.player} className="score-row">
        <div className="score-label"><span><span className="score-rank">{i+1}.</span> {playerNames[p.player]}</span><strong>{p.Score?.toFixed(2)}</strong></div>
        <div className="score-track" aria-hidden="true"><div className={"score-fill "+playerClasses[p.player]} style={{width: p.Score+"%"}}/></div>
        <div className="score-caption">{p.Runs?.toLocaleString("en-IN")} runs · Avg {p.Ave?.toFixed(2)} · SR {p.SR?.toFixed(2)} · {p.Inns} innings</div>
      </div>)}
      <div className="score-axis" aria-hidden="true"><span>0</span><span>25</span><span>50</span><span>75</span><span>100</span></div>
    </div>
    <p className="chart-takeaway" aria-live="polite"><strong>{playerNames[players[0].player]} leads by {margin.toFixed(2)} points.</strong> {selected === 3 ? "Accounting for batting opportunity brings de Villiers much closer." : "These are relative scores among the three batters, not percentages of matches won."}</p>
    <details className="research-details"><summary>See the seven category scores</summary>
      <div className="research-table-wrap" tabIndex={0} role="region" aria-label="Category scores">
        <table className="research-table category-table"><thead><tr><th scope="col">Category</th><th scope="col">Weight</th>{data.players.map(p=><th scope="col" key={p}>{p==="CH Gayle"?"Gayle":p==="V Kohli"?"Kohli":"AB"}</th>)}</tr></thead><tbody>
          {categories.map(([key,label])=> <tr key={key}><th scope="row">{label}</th><td>{data.weights[key]}%</td>{data.players.map(p => { const score=model.players.find(r=>r.player===p)?.[key]; const best=Math.max(...model.players.map(r=>r[key]??0)); return <td key={p} className={score===best?"category-best":""}>{score?.toFixed(1)??"—"}</td>; })}</tr>)}
        </tbody></table>
      </div>
    </details>
  </section>;
}
