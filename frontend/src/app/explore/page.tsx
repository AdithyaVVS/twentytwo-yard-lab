import type { Metadata } from "next";
import Explorer from "@/components/Explorer";
export const metadata: Metadata = { title: "Stats Explorer" };
export default async function ExplorePage({ searchParams }: { searchParams: Promise<{ preset?: string }> }) {
  const params = await searchParams;
  return <Explorer initialPreset={typeof params.preset === "string" ? params.preset : undefined}/>;
}
