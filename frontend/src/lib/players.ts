import type { Discipline, StatsRow } from "@/lib/stats";

export type PlayerMatch = {
  player_id: string;
  name: string;
  first_season: number | null;
  last_season: number | null;
  teams: string[];
};
export type DisciplineProfile = {
  career: StatsRow | null;
  seasons: StatsRow[];
  teams: StatsRow[];
  opposition: StatsRow[];
  grounds: StatsRow[];
  innings: StatsRow[];
};
export type PlayerProfileData = {
  player: PlayerMatch & { listed_matches: number };
  batting: DisciplineProfile;
  bowling: DisciplineProfile;
  metrics: Record<Discipline, Record<string, string>>;
};
export const profileHref = (id: string) => `/players/${encodeURIComponent(id)}`;
export function seasonRange(first: number | null, last: number | null) {
  return first == null || last == null ? "No recorded seasons" : first === last ? String(first) : `${first}–${last}`;
}
