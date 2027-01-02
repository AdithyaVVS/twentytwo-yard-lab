import Link from "next/link";
import snapshot from "@/content/rcb-batting-importance.json";
import type { ArticleMeta } from "@/lib/research";
import { displayArticleDate } from "@/lib/research";
import { playerNames, playerClasses, categories } from "@/lib/rcbResearch";
import RcbModelComparison from "./RcbModelComparison";

const shared = snapshot.models[0];
const full = snapshot.models[1];
const role = snapshot.models[3];
const [gayle,kohli,ab] = shared.players;
const short = (p:string) => p==="CH Gayle"?"Gayle":p==="V Kohli"?"Kohli":"AB";
const share = (100*snapshot.trioRuns/snapshot.sharedTeamRuns).toFixed(1);
const method: Record<string,string> = {
  Volume: "Share of all RCB runs (including extras).",
  Efficiency: "Batting average and strike rate, equally weighted.",
  Consistency: "Share of batting innings avoiding failure, and share classed as useful. Failure = dismissed below 15; useful = 30+ runs, or 15+ runs at 150+ SR.",
  Wins: "Share of RCB runs in wins and percentage of wins as the unique leading RCB run scorer.",
  Dependency: "Average positive run gap over the highest-scoring teammate per eligible match, and percentage of eligible matches contributing at least one-third of team runs. These are proxies for dependence, not estimates of a replacement player’s impact.",
  Pressure: "Average and strike rate on deliveries with either 2+ wickets down in the powerplay, 3+ wickets down before over 11, or a required chase rate of at least 10 runs per over. Measured immediately before each delivery; standard matches only.",
  Tactical: "Actual runs as a percentage of expected runs at the league’s per-season, per-phase pace (overs 1–6, 7–15 and 16–20), using each player’s balls faced; standard matches only. 100 is league pace.",
};
export default function RcbArticle({article}:{article:ArticleMeta}) {
  return <article className="site-shell research-article">
    <header className="article-header">
      <Link className="article-back" href="/research">← All research</Link>
      <div className="article-meta"><span>{article.subject}</span><span>{article.scope}</span></div>
      <h1>{article.title}</h1>
      <p className="article-deck">Gayle’s explosive starts, Kohli’s reliability, and AB’s finishing. Which one mattered most during their seven seasons together — and does the answer change when we account for their roles?</p>
      <div className="article-byline"><strong>{article.author}</strong><span>{displayArticleDate(article.date)}</span><span>Study: 104 eligible IPL matches</span></div>
    </header>
    <div className="trio-hero">
      <div className="trio-hero-main"><span>SHARE OF RCB RUNS TOGETHER</span><strong>{share}%</strong><p>{snapshot.trioRuns.toLocaleString("en-IN")} of {snapshot.sharedTeamRuns.toLocaleString("en-IN")} team runs in 76 shared-XI matches.</p></div>
      <div className="trio-hero-breakdown">
        {shared.players.map(p=><div key={p.player}><div className="trio-label"><span><i className={playerClasses[p.player]}/>{playerNames[p.player]}</span><strong>{p.Share?.toFixed(1)}%</strong></div><div className="trio-track"><div className={playerClasses[p.player]} style={{width:p.Share+"%"}}/></div></div>)}
        <p>Team totals include extras.</p>
      </div>
    </div>
    <div className="article-body">
      <p className="article-lead">More than six out of every ten RCB runs came from these three when they played together. But simply comparing career runs would miss the point. An opener gets more balls than a finisher, and scoring quickly in a crisis is not the same as scoring heavily in a comfortable win.</p>
      <p>We used seven categories covering production, efficiency, reliability, wins, dependence, pressure and scoring pace. The results put <strong>Chris Gayle first in every main version</strong> — but the race for second changes when we compare batting opportunities.</p>
      <RcbModelComparison/>
      <section className="article-section" id="winning">
        <h2>Gayle: the biggest driving force in wins</h2>
        <p>In their 76 shared-XI matches, RCB won {shared.wins}. Gayle supplied more runs in those wins than either of his teammates, and was the team’s unique top scorer in {gayle.TopInWins} of those victories.</p>
        <div className="research-chart compact-chart"><h3>Runs in RCB wins</h3><div className="small-bars">
          {shared.players.map(p=><div className="small-bar-row" key={p.player}><span>{short(p.player)}</span><div className="score-track"><div className={"score-fill "+playerClasses[p.player]} style={{width:100*(p.WinRuns??0)/2500+"%"}}/></div><strong>{p.WinRuns?.toLocaleString("en-IN")}</strong></div>)}
        </div><div className="small-axis"><span>0</span><span>2,500 runs</span></div><p className="chart-footnote">Shared sample only · winning innings, not runs causally responsible for wins.</p></div>
        <p>Across the study’s full-era sample, Kohli actually scored more runs ({full.players[1].Runs?.toLocaleString("en-IN")} vs {full.players[0].Runs?.toLocaleString("en-IN")}), reflecting his greater availability and output. Yet Gayle’s runs in wins, scoring rate and team-dependence metrics keep him ahead in the combined score.</p>
      </section>
      <section className="article-section">
        <h2>Kohli: the more reliable scorer</h2>
        <p>Kohli leads the consistency category in the shared sample. He had a useful innings in {kohli.UsefulPct?.toFixed(1)}% of his batting appearances, compared with {gayle.UsefulPct?.toFixed(1)}% for Gayle and {ab.UsefulPct?.toFixed(1)}% for AB.</p>
        <div className="research-chart compact-chart"><h3>How often did they deliver a useful innings?</h3><div className="small-bars">
          {[kohli,gayle,ab].map(p=><div className="small-bar-row" key={p.player}><span>{short(p.player)}</span><div className="score-track"><div className={"score-fill "+playerClasses[p.player]} style={{width:p.UsefulPct+"%"}}/></div><strong>{p.UsefulPct?.toFixed(1)}%</strong></div>)}
        </div><div className="small-axis"><span>0%</span><span>100%</span></div><p className="chart-footnote">A useful innings: 30+ runs, or 15+ at a strike rate of at least 150. This is a chosen threshold, not cricket’s only definition of consistency.</p></div>
      </section>
      <section className="article-section" id="role">
        <h2>AB: why batting role matters</h2>
        <p>De Villiers did not always get as many opportunities to bat. In the shared sample he batted in {ab.Inns} innings, while Gayle and Kohli both batted in 76. AB still scored at {ab.SR?.toFixed(2)} runs per 100 balls — the fastest of the three.</p>
        <div className="research-chart compact-chart"><h3>Scoring under pressure</h3>
          <div className="research-table-wrap" tabIndex={0} role="region" aria-label="Pressure performance"><table className="research-table"><thead><tr><th>Player</th><th>Runs</th><th>Balls</th><th>Avg</th><th>SR</th></tr></thead><tbody>{[ab,gayle,kohli].map(p=><tr key={p.player}><th scope="row">{short(p.player)}</th><td>{p.PressRuns}</td><td>{p.PressBF}</td><td>{p.PressAve?.toFixed(2)}</td><td>{p.PressSR?.toFixed(2)}</td></tr>)}</tbody></table></div>
          <p className="chart-footnote">Standard shared matches only. Pressure = early wicket loss or a required chase rate of at least 10. See definitions below for details.</p>
        </div>
        <p>That is why we compared each player’s output with other IPL batters given similar batting positions, entry stages, seasons and innings situations. On the same 70 standard games, AB’s overall score moves from {snapshot.models[2].players[2].Score?.toFixed(2)} to <strong>{role.players[2].Score?.toFixed(2)}</strong>, just behind Gayle’s {role.players[0].Score?.toFixed(2)}. The adjustment applies to four of the seven categories.</p>
        <div className="research-callout"><strong>What changes?</strong><p>The gap between Gayle and AB shrinks from {((snapshot.models[2].players[0].Score??0)-(snapshot.models[2].players[2].Score??0)).toFixed(2)} to {((role.players[0].Score??0)-(role.players[2].Score??0)).toFixed(2)} points. Batting opportunity matters when interpreting the raw ranking.</p></div>
      </section>
      <section className="article-section" id="seasons">
        <h2>The balance of power changed over time</h2>
        <p>Gayle led four of the seven shared-XI season rankings. AB led in 2014 and Kohli in 2016 and 2017. Each year is independently scored against the other two, so compare positions within a row rather than scores across years.</p>
        <div className="research-chart compact-chart"><h3>Season-by-season importance</h3><div className="research-table-wrap" tabIndex={0} role="region" aria-label="Season scores"><table className="research-table season-table"><thead><tr><th>Season</th><th>Games</th><th>Gayle</th><th>Kohli</th><th>AB</th></tr></thead><tbody>
          {snapshot.seasons.map(s=><tr key={s.year}><th scope="row">{s.year}{s.skipped?"*":""}</th><td>{s.games}</td>{snapshot.players.map(p=>{const v=s.scores[p as keyof typeof s.scores];const winner=v===Math.max(...Object.values(s.scores));return <td key={p} className={winner?"season-winner":""}><span>{v.toFixed(1)}</span>{winner&&<small> 1st</small>}</td>})}</tr>)}
        </tbody></table></div><p className="chart-footnote">* Some metrics were unavailable in 2016 and 2017; 2017 has only five shared matches. A category with no usable metric receives a neutral score of 50.</p></div>
      </section>
      <section className="article-section" id="robustness">
        <h2>How robust is Gayle’s lead?</h2>
        <p>Even after independently increasing or decreasing each category weight by up to 50% and renormalising the weights, Gayle stays first in all four main variants with their category scores held fixed. The role-adjusted lead can shrink to just {role.minWeightMargin.toFixed(2)} points.</p>
        <p>Removing any one season from the shared-XI sample also leaves Gayle first. But there is an important exception in the broader sample: <strong>if 2012 is removed from the full era, Kohli takes first</strong> ({snapshot.fullExclusions[1].scores["V Kohli"].toFixed(2)} vs {snapshot.fullExclusions[1].scores["CH Gayle"].toFixed(2)}). So the verdict depends on which seasons and matches we include, not just the weights.</p>
        <details className="research-details"><summary>Explore the season exclusion results</summary><div className="research-table-wrap" tabIndex={0} role="region" aria-label="Season exclusion scores"><table className="research-table"><thead><tr><th>Excluded year</th><th>Shared leader</th><th>Full-era leader</th></tr></thead><tbody>{snapshot.exclusions.map((s,i)=><tr key={s.year}><th scope="row">{s.year}</th>{[s,snapshot.fullExclusions[i]].map((v,j)=>{const [p,score]=Object.entries(v.scores).sort((a,b)=>b[1]-a[1])[0];return <td key={j}>{short(p)} · {score.toFixed(2)}</td>})}</tr>)}</tbody></table></div><p className="chart-footnote">Each exclusion recomputes the model scores on the remaining matches.</p></details>
      </section>
      <section className="article-verdict"><span className="kicker">THE VERDICT</span><h2>Gayle, with an important qualification.</h2><p>Gayle was the leading batter under our four main definitions of importance during this era. Kohli’s consistency and availability mattered, and AB’s role-adjusted impact made him a much closer rival. This is a conclusion about the 2011–17 study, not an all-time ranking or a causal estimate of how many games each player won.</p></section>
      <section className="article-section methodology" id="methodology">
        <h2>Behind the numbers</h2>
        <p>Our first study is a frozen analysis of the owner’s Cricsheet IPL dataset. It is intentionally separate from the live Explorer, so the published results remain reproducible.</p>
        <details className="research-details"><summary>Sample and statistical definitions</summary><div className="method-content"><p>RCB matches in 2011–17 with a recorded batting innings and a result other than “no result”. Super overs do not count in the batting figures. A tie with a recorded eliminator winner counts as a win for that team in this research. The standard sample excludes revised match methods and targets with fewer/more than 20 overs. Balls faced exclude wides and include no-balls. Average is runs per dismissal; strike rate is runs per 100 balls faced. Did-not-bat and absent matches are distinguished, and consistency denominators use batting appearances only.</p><p>Of 104 eligible matches, 76 list all three in the XI and 70 of those meet the standard-match rule. Phase and pressure figures use only standard games even in the broader variants.</p></div></details>
        <details className="research-details"><summary>The seven categories and their weights</summary><div className="method-content"><dl className="method-list">{categories.map(([key,label])=><div key={key}><dt>{label} · {snapshot.weights[key]}%</dt><dd>{method[key]}</dd></div>)}</dl><p>For each metric, divide the player’s value by the maximum among these three and multiply by 100. Average the available metric scores within each category, then multiply by the chosen category weights and sum. If any player has no valid value, or the maximum is zero, omit that metric; if none remain, use 50. The weights are judgement calls, not learned coefficients.</p></div></details>
        <details className="research-details"><summary>How the role adjustment and sensitivity check work</summary><div className="method-content"><p>Expected values are estimated from standard IPL batting innings of other teams. The baseline progressively conditions on batting position (positions 1–2 and 7+ pooled), first innings versus chase, entry stage (blocks of 24 legal balls), and year. Each narrower group borrows the equivalent of 20 observations from its broader baseline. For win-specific expectations the training sample uses wins. No batting appearance means zero expected contribution.</p><p>Volume, consistency, wins and dependency use ratios of actual to expected performance. Efficiency, pressure and tactical impact retain their original definitions. This is a partial opportunity adjustment, not a fully causal model. The weight check evaluates all 128 corners of the seven-dimensional weight box: each weight is multiplied by 0.5 or 1.5, then renormalised. For fixed category scores, every interior combination is bounded by those corner margins; it does not test alternative metric definitions or samples.</p></div></details>
        <details className="research-details"><summary>Limitations and data provenance</summary><div className="method-content"><p>Volume, wins and dependence overlap: a big innings can help all three categories. The scoring system is relative to these three players and does not measure an actual replacement player’s output. Wins depend on the whole team, opposition and conditions. Sample selection, abbreviated games, role baselines and small seasonal samples can change the conclusion. The shared XI sample may not represent all their RCB appearances. Pressure exposure differs by batting position. We use the supplied research CSVs, cross-check their main totals against the match-level export, and recompute the weighted scores; we have not independently rerun the original league-wide role-baseline calculation on the complete ZIP in this build.</p><p>Source: <a href="https://cricsheet.org/">Cricsheet</a>, <a href="https://opendatacommons.org/licenses/by/1-0/">Open Data Commons Attribution licence</a>. Research outputs generated December 29, 2026.</p><a className="button secondary" href="/research/rcb-batting-importance/rcb_results.zip" download>Download the original research tables (ZIP) ↓</a></div></details>
      </section>
      <section className="article-section related-explorer">
        <h2>Run your own queries</h2><p>Explore all recorded RCB batting innings in this era. These live queries use the Explorer definitions; they are broader than the article’s shared-XI and standard-match samples, and do not reproduce its importance scores.</p>
        <div className="related-queries">{[["rcb-era","RCB batting leaders"],["rcb-era-first","Batting first"],["rcb-era-chases","Chasing"]].map(([id,label])=><Link key={id} className="preset-card" href={"/explore?preset="+id}><strong>{label}</strong><span>2011–2017 · IPL</span><span className="preset-arrow" aria-hidden="true">→</span></Link>)}</div>
      </section>
    </div>
  </article>;
}
