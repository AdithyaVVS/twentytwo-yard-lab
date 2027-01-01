"use client";

import { useEffect, useId, useState, type KeyboardEvent } from "react";
import { useRouter } from "next/navigation";
import { profileHref, seasonRange, type PlayerMatch } from "@/lib/players";

type SearchState = { term: string; players: PlayerMatch[]; error: string };

export default function PlayerSearch() {
  const [input, setInput] = useState("");
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState<SearchState>({ term: "", players: [], error: "" });
  const [active, setActive] = useState(-1);
  const [attempt, setAttempt] = useState(0);
  const listId = useId();
  const router = useRouter();
  const term = input.trim();
  const current = search.term === term;
  const results = current ? search.players : [];
  const expanded = open && term.length >= 2;
  const busy = expanded && (!current);
  useEffect(() => {
    if (term.length < 2) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch(`/api/players/search?q=${encodeURIComponent(term)}&limit=8`, {
          signal: controller.signal, cache: "no-store",
        });
        if (!response.ok) throw new Error("Search is unavailable. Check the API and try again.");
        const data: { players: PlayerMatch[] } = await response.json();
        if (!controller.signal.aborted) setSearch({ term, players: data.players, error: "" });
      } catch {
        if (!controller.signal.aborted) setSearch({ term, players: [], error: "Search is unavailable. Edit the search or press Enter to retry." });
      }
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [term, attempt]);

  function choose(player: PlayerMatch) {
    setInput(""); setOpen(false); setActive(-1);
    router.push(profileHref(player.player_id));
  }
  function onKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") { setOpen(false); setActive(-1); return; }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      if (term.length < 2) return;
      event.preventDefault(); setOpen(true);
      if (results.length) setActive(index => event.key === "ArrowDown" ? (index + 1) % results.length : index <= 0 ? results.length - 1 : index - 1);
    }
    if (event.key === "Enter") {
      event.preventDefault();
      if (!expanded) { setOpen(true); return; }
      if (active >= 0 && results[active]) choose(results[active]);
      else if (results.length === 1) choose(results[0]);
      else if (current && search.error) { setSearch({ term: "", players: [], error: "" }); setAttempt(a => a + 1); }
    }
  }

  return <div className="player-search">
    <div className="player-search-field">
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4" strokeLinecap="round"/></svg>
      <input aria-label="Search IPL players" placeholder="Search a player…" type="search" maxLength={80}
        role="combobox" autoComplete="off" aria-autocomplete="list" aria-controls={expanded ? listId : undefined}
        aria-expanded={expanded} aria-activedescendant={expanded && active >= 0 && results[active] ? `${listId}-${active}` : undefined}
        value={input} onChange={e => { setInput(e.target.value); setOpen(true); setActive(-1); }}
        onFocus={() => setOpen(true)} onBlur={() => { setOpen(false); setActive(-1); }} onKeyDown={onKey}/>
    </div>
    {expanded && <div className="player-search-popup">
      <div className="player-search-status" role="status">{busy ? "Searching IPL players…" : search.error ? search.error : results.length ? `${results.length} matching player${results.length === 1 ? "" : "s"}` : "No players found. Try their surname."}</div>
      <ul id={listId} role="listbox" aria-label="Matching IPL players" hidden={!results.length}>
        {results.map((player, index) => <li key={player.player_id} id={`${listId}-${index}`} role="option"
          aria-selected={active === index} onMouseEnter={() => setActive(index)}
          onMouseDown={event => event.preventDefault()} onClick={() => choose(player)}>
          <strong>{player.name}</strong><span>{seasonRange(player.first_season, player.last_season)}{player.teams.length ? " · " + player.teams.join(", ") : ""}{results.filter(item => item.name === player.name).length > 1 ? " · ID " + player.player_id : ""}</span>
        </li>)}
      </ul>
    </div>}
  </div>;
}
