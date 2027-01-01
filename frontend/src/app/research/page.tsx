import type { Metadata } from "next";
import Link from "next/link";
export const metadata: Metadata = { title: "Research & Analysis" };
export default function ResearchPage() {
  return <div className="site-shell research-page"><div className="page-heading"><p className="kicker">ORIGINAL CRICKET RESEARCH</p><h1>Research &amp; Analysis</h1><p>Cricket questions, evidence and transparent statistical methods.</p></div>
    <article className="research-feature"><div><p className="kicker">FIRST STUDY · IN PREPARATION</p><h2>Gayle, Kohli or de Villiers: who mattered most to RCB?</h2><p>Our first article will examine batting importance during the trio’s 2011–2017 era, from run contribution to match impact and role-adjusted performance.</p><p className="muted">The full article and its methodology will be published after editorial and statistical review.</p><Link className="button primary" href="/explore">Explore IPL statistics →</Link></div><div className="research-years"><span>2011</span><div/><span>2017</span></div></article>
    </div>;
}
