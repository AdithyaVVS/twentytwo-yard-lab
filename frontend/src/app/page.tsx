import Link from "next/link";
import { presets } from "@/lib/stats";
import { articles, researchHref } from "@/lib/research";

export default function Home() {
  return (
    <div className="site-shell home">
      <section className="home-hero">
        <div><p className="kicker">CRICKET, THROUGH DATA</p><h1>Beyond the<br/>scorecard<span className="accent">.</span></h1><p className="hero-copy">Explore IPL records, uncover patterns, and discover the stories hidden in ball-by-ball data.</p></div>
        <div className="pitch-panel" aria-hidden="true">
          <div className="pitch-ring ring-a"/><div className="pitch-ring ring-b"/><div className="pitch-strip"><i/><i/><i/></div>
        </div>
      </section>
      <section className="pillar-grid" aria-label="Explore the site">
        <article className="pillar"><div className="pillar-symbol" aria-hidden="true"><i/><i/><i/><i/></div><h2>Stats Explorer</h2><p>Find the leading batters and bowlers. Filter by situation, season, team, ground and more — then look beyond the familiar numbers.</p><Link className="button primary" href="/explore">Explore the data <span aria-hidden="true">→</span></Link></article>
        <article className="pillar"><div className="research-symbol" aria-hidden="true">“</div><h2>Research &amp; Analysis</h2><p>Original investigations into cricket debates, with transparent methods and the numbers behind every conclusion.</p><Link className="button secondary" href="/research">Explore the research <span aria-hidden="true">→</span></Link><div className="home-latest-article"><span className="muted">Latest research</span><Link href={researchHref(articles[0].slug)}>{articles[0].title}</Link></div></article>
      </section>
      <section className="home-discover"><div className="section-heading"><h2>Start with a question</h2><Link href="/explore">All statistics →</Link></div><div className="preset-grid">{presets.map(p => <Link className="preset-card" key={p.id} href={`/explore?preset=${p.id}`}><strong>{p.title}</strong><span>{p.detail}</span><span className="preset-arrow" aria-hidden="true">→</span></Link>)}</div></section>
    </div>
  );
}
