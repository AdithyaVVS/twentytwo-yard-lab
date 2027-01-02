import type { Metadata } from "next";
import Link from "next/link";
import { articles, displayArticleDate, researchHref } from "@/lib/research";
import { RcbCover } from "@/components/research/RcbCover";

export const metadata: Metadata = {
  title: "Research & Analysis",
  description: "Original cricket research, data-backed stories, and transparent methods.",
};
export default function ResearchPage() {
  return <div className="site-shell research-page editorial-index">
    <div className="page-heading editorial-heading">
      <p className="kicker">THE 22 YARD LAB</p>
      <h1>Research &amp; Analysis<span className="accent">.</span></h1>
      <p>Cricket’s biggest questions, explored through ball-by-ball evidence.</p>
    </div>
    <section aria-label="Research articles" className="research-list">
      {articles.map(article => <article key={article.slug} className="editorial-feature">
        <Link href={researchHref(article.slug)} className="editorial-cover-link" aria-label={`Read: ${article.title}`}><RcbCover/></Link>
        <div className="editorial-feature-copy">
          <div className="article-meta"><span>{article.subject}</span><span>{article.scope}</span></div>
          <h2><Link href={researchHref(article.slug)}>{article.title}</Link></h2>
          <p>{article.description}</p>
          <div className="editorial-feature-bottom"><span>{displayArticleDate(article.date)}</span>
            <Link className="button primary" href={researchHref(article.slug)}>Read the analysis <span aria-hidden="true">→</span></Link>
          </div>
        </div>
      </article>)}
    </section>
    <section className="editorial-method-note">
      <h2>Evidence before opinion.</h2>
      <p>Every study includes its sample, statistical definitions, assumptions and limitations. The conclusions belong to the stated model and data, not to a universal player rating.</p>
      <Link href="/explore">Explore the underlying IPL records →</Link>
    </section>
  </div>;
}
