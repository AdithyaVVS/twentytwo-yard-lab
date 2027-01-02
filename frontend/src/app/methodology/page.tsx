import type { Metadata } from "next";
import Link from "next/link";
import DataGuide from "@/components/DataGuide";

export const metadata: Metadata = {
  title: "Data & methodology",
  description: "IPL coverage, cricket metric definitions and statistical conventions used by The 22 Yard Lab.",
};

export default function MethodologyPage() {
  return <div className="site-shell data-guide">
    <header className="page-heading"><h1>Data &amp; methodology<span className="accent">.</span></h1><p>Understand what our numbers mean, where they come from, and when to be cautious.</p></header>
    <DataGuide/>
    <section className="guide-rules">
      <h2>How we count</h2>
      <div className="guide-card-grid">
        <article><h3>Match coverage</h3><p>Men&apos;s IPL only. Recorded matches may include ties, shortened games and abandoned matches with recorded innings. The latest recorded date is not a guarantee that every scheduled match is available.</p></article>
        <article><h3>Players, teams and grounds</h3><p>We identify players by Cricsheet registry IDs, not names. Franchise and ground renames are consolidated. Distinct franchises such as Deccan Chargers and Sunrisers Hyderabad are not merged.</p></article>
        <article><h3>Innings and dismissals</h3><p>Career statistics exclude super overs. Batting position reflects first appearance at the crease. Retired hurt and retired not out do not count as dismissals.</p></article>
        <article><h3>Situations and minimums</h3><p>Qualification minimums apply after all selected filters. Won and lost exclude ties, even if a super-over winner is recorded. Batting-first and chasing refer to first and second team innings.</p></article>
        <article><h3>Rates and missing values</h3><p>Rates use aggregate numerators and denominators, not averages of individual innings rates. A dash means the rate is undefined or unavailable, not zero. Highest score is a numeric total without a not-out asterisk.</p></article>
        <article><h3>Research versus Explorer</h3><p>Published research may use different samples, match outcomes and chosen metrics. Article-specific methodology explains those differences. The live Explorer does not reproduce custom research indices.</p><Link href="/research">Browse research →</Link></article>
      </div>
    </section>
    <section className="guide-source"><h2>Source &amp; attribution</h2><p>Ball-by-ball records: <a href="https://cricsheet.org/">Cricsheet</a> under the <a href="https://opendatacommons.org/licenses/by/1-0/">Open Data Commons Attribution licence</a>. This is an independent analytics project, not an official IPL statistics service.</p></section>
  </div>;
}
