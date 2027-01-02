import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { articles, getArticle } from "@/lib/research";
import RcbArticle from "@/components/research/RcbArticle";

type Props = { params: Promise<{ slug: string }> };
export function generateStaticParams() {
  return articles.map(article => ({ slug: article.slug }));
}
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const article = getArticle(slug);
  if (!article) return { title: "Article not found" };
  return { title: article.title, description: article.description, openGraph: { title: article.title, description: article.description, type: "article" } };
}
export default async function ResearchArticlePage({ params }: Props) {
  const { slug } = await params;
  const article = getArticle(slug);
  if (!article || slug !== "rcb-batting-importance") notFound();
  return <RcbArticle article={article}/>;
}
