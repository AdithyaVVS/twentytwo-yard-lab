"""Narrow deterministic checks for explicitly named franchise roles.

Not a general natural-language parser. Recognizes only clear 'for X' /
'against X' phrases against a trusted franchise catalog and known aliases.
Never silently rewrites a proposed query. Other semantics remain evaluated
by the planner and visible in the applied query.
"""
from dataclasses import dataclass
import json
import re

from assistant.contracts import Catalog, InvalidPlan, RankingPlan, PlayerStatsPlan, parse_plan

ALIASES = {
    "Chennai Super Kings": ("CSK",),
    "Deccan Chargers": ("DC Chargers",),
    "Delhi Capitals": ("Delhi Daredevils", "DD"),
    "Gujarat Lions": ("GL",),
    "Gujarat Titans": ("GT",),
    "Kochi Tuskers Kerala": ("KTK",),
    "Kolkata Knight Riders": ("KKR",),
    "Lucknow Super Giants": ("LSG",),
    "Mumbai Indians": ("MI",),
    "Pune Warriors": ("PWI",),
    "Punjab Kings": ("PBKS", "Kings XI Punjab", "KXIP"),
    "Rajasthan Royals": ("RR",),
    "Rising Pune Supergiant": ("RPS", "Rising Pune Supergiants"),
    "Royal Challengers Bengaluru": ("RCB", "Royal Challengers Bangalore"),
    "Sunrisers Hyderabad": ("SRH",),
}


@dataclass(frozen=True)
class TeamRoles:
    filters: dict
    ambiguous: bool = False


def _norm(text):
    return " ".join(text.casefold().split())


def explicit_team_roles(question: str, catalog: Catalog) -> TeamRoles:
    names = {}
    for canonical in catalog.teams:
        for alias in (canonical, *ALIASES.get(canonical, ())):
            names.setdefault(_norm(alias), set()).add(canonical)
    # Don't resolve aliases that map to more than one franchise.
    lookup = {alias: next(iter(values)) for alias, values in names.items() if len(values) == 1}
    if not lookup:
        return TeamRoles({})
    alternatives = "|".join(re.escape(alias).replace(r"\ ", r"\s+")
                            for alias in sorted(lookup, key=len, reverse=True))
    name_pattern = rf"(?P<name>{alternatives})(?!\w)"
    pattern = re.compile(rf"\b(?P<role>against|for|representing)\s+(?:the\s+)?{name_pattern}", re.I)
    compound = re.compile(rf"^\s*(?:,\s*(?:and|or)?\s*|and\s+|or\s+)(?:the\s+)?{name_pattern}", re.I)
    hits = {}
    ambiguous = False
    for match in pattern.finditer(question):
        start, end = match.span()
        preceding = question[:start]
        # These simple negated/alternative forms are not a positive scalar filter.
        if re.search(r"\b(?:not|except|excluding|without|rather\s+than|for\s+or|for\s+and|against\s+or|against\s+and)\s+(?:matches\s+)?$", preceding, re.I):
            ambiguous = True
            continue
        if compound.match(question[end:]):
            ambiguous = True
        role = "opposition" if match.group("role").casefold() == "against" else "team"
        canonical = lookup[_norm(match.group("name"))]
        if role in hits and hits[role] != canonical:
            ambiguous = True
        hits[role] = canonical
    if len(hits) == 2 and hits["team"] == hits["opposition"]:
        ambiguous = True
    return TeamRoles({} if ambiguous else hits, ambiguous)


def check_team_intent(question: str, raw: str, catalog: Catalog) -> dict | None:
    """Refuse a semantically conflicting data plan before any statistics SQL."""
    hints = explicit_team_roles(question, catalog)
    if not hints.filters and not hints.ambiguous:
        return None
    try:
        plan = parse_plan(raw)
    except InvalidPlan:
        # Existing strict validator will reject it.
        return None
    if not isinstance(plan, (RankingPlan, PlayerStatsPlan)):
        return None
    if hints.ambiguous:
        return {"status": "clarify", "reason": "team_role_ambiguous",
                "message": "Please specify one team the player represented and/or one opponent. I won't guess between multiple or negated team choices."}
    if any(getattr(plan.query.filters, key) != value for key, value in hints.filters.items()):
        return {"status": "clarify", "reason": "team_role_mismatch",
                "message": "The proposed query did not match the explicitly named team or opponent. No statistical query was executed. Please retry or use the Stats Explorer filters.",
                "expected_filters": hints.filters}
    return None


def _resolve_registry_name(text: str, catalog: Catalog) -> str | None:
    """Match an explicit name, not an arbitrary substring or fuzzy search.

    Full-name fallback mirrors the existing player search's first-initial /
    surname convention, but requires an exact surname and one distinct name.
    Duplicate registry IDs are STILL resolved by service.execute_raw_plan.
    """
    term = _norm(text)
    names = {_norm(name): name for name in catalog.player_names}
    if term in names:
        return names[term]
    words = term.split()
    if not 2 <= len(words) <= 5 or len(words[-1]) < 2:
        return None
    # A full personal name / initials only, not a sentence or metric phrase.
    if not all(re.fullmatch(r"[^\W\d_]+(?:[-'][^\W\d_]+)*", word) for word in words):
        return None
    # Require a two-word first/last name for the heuristic. Multiword names
    # must match a recorded name exactly rather than guessing from a surname.
    if len(words) != 2:
        return None
    candidates = [name for key, name in names.items()
                  if len(key.split()) >= 2 and key[0] == term[0]
                  and key.split()[-1] == words[-1]]
    return candidates[0] if len(candidates) == 1 else None


def _player_prefix(text: str, catalog: Catalog):
    """Recognize the longest registry name at the start of a name phrase."""
    text = text.strip().replace("’", "'")
    # Truncate the name at the possessive suffix (including trailing apostrophe).
    text = re.split(r"'s\b|(?<=s)'(?=\s|$)", text, maxsplit=1, flags=re.I)[0]
    words = text.split()
    for count in range(min(len(words), 6), 1, -1):
        phrase = " ".join(words[:count]).rstrip(".,?!:;")
        name = _resolve_registry_name(phrase, catalog)
        if name:
            return name
    return None


def explicit_player_subject(question: str, catalog: Catalog) -> str | None:
    """Narrow subject binding for direct player-stat requests.

    Do not treat every player mention as the subject: a player can be a
    reference point, opposing batter, or part of a comparison.
    """
    text = question.strip().replace("’", "'")
    # Recognize direct requests with possessive names or a player after the
    # request verb. Don't guess for comparative, negated or composite requests.
    if re.search(r"\b(?:compare|versus|vs\.?|better than|worse than|other than|excluding|except|against)\b", text, re.I):
        # "against" is ordinarily a valid franchise filter; allow it only
        # when the trusted team-role checker recognized the opponent.
        other = re.search(r"\b(?:compare|versus|vs\.?|better than|worse than|other than|excluding|except)\b", text, re.I)
        if other or "opposition" not in explicit_team_roles(text, catalog).filters:
            return None
    match = re.match(r"^(?:please\s+)?(?:show(?:\s+me)?|give\s+me|list|display|what\s+(?:are|were|is|was)|how\s+did)\s+(.+)", text, re.I)
    if not match:
        return None
    phrase = match.group(1)
    if len(re.findall(r"'s\b", phrase, re.I)) > 1:
        return None
    if any(_player_prefix(part, catalog) for part in re.split(r"\s+(?:and|or)\s+", phrase, flags=re.I)[1:]):
        return None
    # Only bind when a possessive or a clear immediate statistics context is
    # present, so "Show V Kohli and ..." won't become a single-player query.
    possessive = re.match(r"^(.+?)'s\b", phrase, re.I)
    if possessive:
        if re.match(r"\s*(?:team(?:mates?)?|opponents?|partners?|replacement)\b", phrase[possessive.end():], re.I):
            return None
        return _resolve_registry_name(possessive.group(1), catalog)
    words = phrase.split()
    for count in range(min(len(words)-1, 6), 1, -1):
        suffix = " ".join(words[count:])
        if re.match(r"^(?:IPL\b|career\b|batting\b|bowling\b|bat\b|bowl\b|score\b|perform\b|statistics\b|stats\b|runs\b|wickets\b|seasons?\b)", suffix, re.I):
            name = _resolve_registry_name(" ".join(words[:count]), catalog)
            if name:
                return name
    return None


def explicit_comparison(question: str, catalog: Catalog) -> bool:
    """Recognize 'compare X and/with/vs Y' with two distinct known names."""
    if not re.search(r"\bIPL\b", question, re.I):
        return False
    match = re.match(r"^\s*(?:please\s+)?compare\s+(.+?)\s+(?:and|with|versus|vs\.?)\s+(.+)", question, re.I)
    if not match:
        return False
    left, right = (_player_prefix(s, catalog) for s in match.groups())
    return bool(left and right and _norm(left) != _norm(right))


_YEAR = r"(?:19|20|21)\d{2}"


def explicit_seasons(question: str) -> set[int]:
    """Identify clear IPL season references, not four-digit run/ball minimums."""
    if not re.search(r"\bIPL\b", question, re.I):
        return set()
    # Restrict to clear season/date wording; exclusions and negative clauses
    # are deliberately not auto-interpreted.
    if re.search(r"\b(?:except|excluding|not|other than)\b", question, re.I):
        return set()
    seasons = set()
    units = r"(?:\s*(?:to|through|and|[-–—])\s*\d+)?\s+(?:runs?|balls?|wickets?|innings|deliveries|points|matches)\b"
    patterns = [
        rf"\b(?:IPL|seasons?|in|during|between|from|through)\s+(?:the\s+)?(?P<year>{_YEAR})\b(?:\s*(?:to|through|and|[-–—])\s*(?P<end>{_YEAR})\b)?",
        rf"\b(?P<year>{_YEAR})\s+seasons?\b",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, question, re.I):
            if re.match(units, question[match.end():], re.I):
                continue
            seasons.add(int(match.group("year")))
            if match.groupdict().get("end"):
                seasons.add(int(match.group("end")))
    return seasons


def preflight_intent(question: str, catalog: Catalog) -> dict | None:
    """Resolve only known unsupported scope/operation cases without an LLM."""
    years = explicit_seasons(question)
    coverage = catalog.coverage
    if any(not coverage.first_season <= year <= coverage.last_season for year in years):
        return {"status": "unsupported", "reason": "outside_coverage",
                "message": "The requested seasons extend outside recorded IPL coverage.",
                "coverage": coverage.model_dump(mode="json")}
    if explicit_comparison(question, catalog):
        return {"status": "unsupported", "reason": "unsupported_operation",
                "operation": "player_comparison",
                "message": "Side-by-side player comparison is not available yet. Ask about each player separately."}
    return None


def simple_player_plan(question: str, catalog: Catalog) -> str | None:
    """Exact, fully specified player/profile requests need no model.

    Deliberately small grammar: match the WHOLE question, require a
    recognized name, explicit batting/bowling, and an explicit season or
    career. Additional qualifiers (team, phase, minimum, comparison, ranked
    seasons, etc.) are not ignored; those remain with the flexible planner.
    """
    text = " ".join(question.strip().replace("’", "'").split()).rstrip(".?!")
    prefix = r"(?:please\s+)?(?:show(?:\s+me)?|give\s+me|display|list)\s+(?P<name>.+?)'s\s+"
    stat = r"(?P<discipline>batting|bowling)\s+(?:statistics|stats|figures)"
    patterns = [
        prefix + stat + rf"\s+(?:in|for)\s+(?:the\s+)?IPL\s+(?:season\s+)?(?P<season>{_YEAR})(?:\s+season)?",
        prefix + rf"IPL\s+(?:season\s+)?(?P<season>{_YEAR})\s+" + stat,
        prefix + r"IPL\s+career\s+" + stat,
        prefix + stat + r"\s+(?:across|over|for)\s+(?:the\s+)?(?:entire\s+)?IPL\s+career",
        rf"(?:please\s+)?how\s+did\s+(?P<name>.+?)\s+(?P<verb>bat|bowl)\s+in\s+IPL\s+(?P<season>{_YEAR})",
    ]
    for pattern in patterns:
        match = re.fullmatch(pattern, text, flags=re.I)
        if not match:
            continue
        fields = match.groupdict()
        name = _resolve_registry_name(fields["name"], catalog)
        if not name:
            return None
        discipline = fields.get("discipline")
        if not discipline:
            discipline = "batting" if fields["verb"].casefold() == "bat" else "bowling"
        discipline = discipline.casefold()
        filters = {}
        if fields.get("season"):
            year = int(fields["season"])
            if not catalog.coverage.first_season <= year <= catalog.coverage.last_season:
                return None  # preflight reports explicit out-of-range seasons
            filters = {"season_from": year, "season_to": year}
        return json.dumps({"action": "player_stats", "player_name": name,
                           "query": {"discipline": discipline, "group_by": "player",
                                     "sort_by": "runs" if discipline == "batting" else "wickets",
                                     "filters": filters, "limit": 20, "offset": 0}})
    return None


def check_intent(question: str, raw: str, catalog: Catalog) -> dict | None:
    """Existing team guard plus single-player subject binding."""
    team_result = check_team_intent(question, raw, catalog)
    if team_result is not None:
        return team_result
    expected = explicit_player_subject(question, catalog)
    if not expected:
        return None
    try:
        plan = parse_plan(raw)
    except InvalidPlan:
        return None
    if isinstance(plan, (RankingPlan, PlayerStatsPlan)):
        actual = _norm(plan.player_name) if isinstance(plan, PlayerStatsPlan) else None
        # A league ranking is NOT an answer about the named player's seasons.
        # The scoped tool accepts the exact canonical name, not a second
        # fuzzy resolution of a model-supplied variation.
        if actual != _norm(expected):
            return {"status": "clarify", "reason": "player_intent_mismatch",
                    "message": "The proposed query did not target the player you named. No statistical query was executed.",
                    "expected_player": expected}
        # Never infer a franchise from the identity of a player. Check whether
        # a proposed franchise actually appeared in the question.
        team = plan.query.filters.team
        if team and not any(re.search(r"(?<!\w)" + re.escape(_norm(n)) + r"(?!\w)",
                                      _norm(question))
                            for n in (team, *ALIASES.get(team, ()))):
            return {"status": "clarify", "reason": "player_intent_mismatch",
                    "message": "The proposed query adds a team restriction you did not request. No statistical query was executed.",
                    "expected_player": expected}
    return None
