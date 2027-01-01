import type { Metadata } from "next";
import PlayerProfile from "@/components/PlayerProfile";

export const metadata: Metadata = { title: "IPL Player Profile" };

export default async function PlayerPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <PlayerProfile key={id} playerId={id}/>;
}
