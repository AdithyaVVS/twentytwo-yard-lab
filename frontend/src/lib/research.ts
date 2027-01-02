export type ArticleMeta = {
  slug: string;
  title: string;
  description: string;
  subject: string;
  scope: string;
  date: string;
  author: string;
};
export const articles: ArticleMeta[] = [
  {
    slug: "rcb-batting-importance",
    title: "Gayle, Kohli or de Villiers: who mattered most to RCB?",
    description: "Three batting legends, seven seasons and four versions of an importance model. A closer look at who contributed most — and how their roles shaped the answer.",
    subject: "IPL · Team analysis",
    scope: "RCB · 2011–2017",
    date: "2027-01-02",
    author: "The 22 Yard Lab",
  },
];
export function getArticle(slug: string) {
  return articles.find(article => article.slug === slug);
}
export function researchHref(slug: string) {
  return `/research/${slug}`;
}
export function displayArticleDate(date: string) {
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(date + "T00:00:00Z"));
}
