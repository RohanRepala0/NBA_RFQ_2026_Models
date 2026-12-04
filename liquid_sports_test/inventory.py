"""Market inventory from Hyperliquid's public `outcomeMeta`.

Each HIP-4 outcome carries a `description` of `key:value` pairs joined by `|`.
Sports contests include the settlement rule (countedPlay), the official
source, scheduledStart (tip, UTC) and resolutionDeadline. Co-Invest's
`ends_at` is the resolutionDeadline (tip + 90 days), not tip time.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone

NBA_CHAMPION_QUESTION_NAME = "template:sportsTournamentWinner"


def parse_description(desc: str) -> dict:
    out = {}
    for part in (desc or "").split("|"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def parse_hl_time(s: str | None) -> datetime | None:
    """'20261205-0230' -> 2026-12-05 02:30 UTC."""
    if not s:
        return None
    return datetime.strptime(s, "%Y%m%d-%H%M").replace(tzinfo=timezone.utc)


@dataclass
class MarketSide:
    market_id: str
    outcome_id: str
    name: str            # side label, e.g. 'ATL' or 'Yes'
    title: str           # e.g. 'NBA: Atlanta Hawks vs Philadelphia 76ers'
    kind: str            # nba_game | nba_champion | other_sport
    sport: str
    competition: str
    tip_utc: datetime | None
    ends_at: datetime | None      # resolutionDeadline (what Co-Invest calls ends_at)
    counted_play: str | None
    official_source: str | None

    def row(self) -> dict:
        d = asdict(self)
        for k in ("tip_utc", "ends_at"):
            d[k] = d[k].isoformat() if d[k] else None
        return d


def _contest_sides(o: dict, kind: str) -> list[MarketSide]:
    ds = parse_description(o["description"])
    a, b = ds.get("participantA", "?"), ds.get("participantB", "?")
    comp = ds.get("competition", "")
    title = f"{comp}: {a} vs {b}"
    common = dict(title=title, kind=kind, sport=ds.get("sport", ""), competition=comp,
                  tip_utc=parse_hl_time(ds.get("scheduledStart")),
                  ends_at=parse_hl_time(ds.get("resolutionDeadline")),
                  counted_play=ds.get("countedPlay"), official_source=ds.get("officialSource"))
    return [MarketSide(str(o["outcome"]), "0", ds.get("shortNameA", a), **common),
            MarketSide(str(o["outcome"]), "1", ds.get("shortNameB", b), **common)]


def nba_games(meta: dict) -> list[MarketSide]:
    out = []
    for o in meta.get("outcomes", []):
        if o.get("name") == "template:sportsContestWinner" and \
                parse_description(o.get("description", "")).get("competition") == "NBA":
            out += _contest_sides(o, "nba_game")
    return out


def other_contests(meta: dict, competition: str) -> list[MarketSide]:
    out = []
    for o in meta.get("outcomes", []):
        if o.get("name") == "template:sportsContestWinner" and \
                parse_description(o.get("description", "")).get("competition") == competition:
            out += _contest_sides(o, "other_sport")
    return out


def nba_champion(meta: dict) -> list[MarketSide]:
    """Named outcomes of the NBA tournament-winner question (each a Yes/No market)."""
    by_id = {o["outcome"]: o for o in meta.get("outcomes", [])}
    out = []
    for q in meta.get("questions", []):
        ds = parse_description(q.get("description", ""))
        if q.get("name") != NBA_CHAMPION_QUESTION_NAME or ds.get("competition", "").strip() != "NBA":
            continue
        for oid in q.get("namedOutcomes", []):
            o = by_id.get(oid)
            if not o:
                continue
            team = parse_description(o.get("description", "")).get("participant", str(oid))
            out.append(MarketSide(str(oid), "0", team, f"NBA champion {ds.get('season', '')}: {team}",
                                  "nba_champion", "Basketball", "NBA", None,
                                  parse_hl_time(ds.get("resolutionDeadline")), None,
                                  ds.get("officialSource")))
    return out


def games_in_window(sides: list[MarketSide], now: datetime, hours: float) -> list[MarketSide]:
    end = now + timedelta(hours=hours)
    return [s for s in sides if s.tip_utc and now < s.tip_utc <= end]
