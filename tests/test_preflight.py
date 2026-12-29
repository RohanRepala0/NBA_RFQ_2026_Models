"""lab/preflight.py: a format change on either venue fails loudly before the night's reads, instead
of emptying them in silence."""
from datetime import datetime

import pandas as pd

from cold_start_usage import kalshi as kalshi_mod
from lab import preflight

NOW = datetime(2026, 12, 29, 20, 0)          # 3 pm ET


def km(ticker, title, floor):
    return {"ticker": ticker, "event_ticker": ticker.rsplit("-", 2)[0], "title": title, "floor_strike": floor,
            "strike_type": "greater", "status": "active", "yes_bid_dollars": "0.4000", "yes_ask_dollars": "0.4200",
            "no_bid_dollars": "0.5800", "no_ask_dollars": "0.6000", "yes_ask_size_fp": "50.00", "yes_bid_size_fp": "50.00",
            "volume_fp": "10.00", "occurrence_datetime": "2026-12-30T03:00:00Z"}


PTS = [km("KXNBAPTS-26DEC29CHIATL-ATLTYOUNG11-25", "Trae Young: 25+ points", 24.5)]


class Reader:
    def __init__(self, by_series=None, fail=()):
        self.by_series, self.fail = by_series or {}, set(fail)

    def open_markets(self, series):
        if series in self.fail:
            raise RuntimeError(f"Kalshi /markets {series}: HTTP 404")
        return self.by_series.get(series, [])


def pm_for(kalshi_raw, parse_error=None):
    k = kalshi_mod.parse_markets(kalshi_raw)
    return pd.DataFrame({"ticker": ["p-1"], "key": [k.key.iloc[0]], "player": [k.player.iloc[0]], "stat": [k.stat.iloc[0]],
                         "threshold": [25.0 if parse_error is None else None], "parse_error": [parse_error]})


def run(tmp_path, monkeypatch, reader, pm=None, ev=True):
    monkeypatch.setattr(preflight.polymarket_us, "find_game", lambda *a: ({"markets": []} if ev else None))
    monkeypatch.setattr(preflight.polymarket_us, "prop_markets", lambda e: pm if pm is not None else pd.DataFrame(
        columns=["ticker", "key", "player", "stat", "threshold", "parse_error"]))
    said = []
    code = preflight.main([], now=NOW, root=tmp_path, reader=reader, session=object(), out=said.append)
    return code, said, preflight.load(NOW.date(), tmp_path)


def test_a_slate_both_venues_read_is_clean_and_saved(tmp_path, monkeypatch):
    code, said, doc = run(tmp_path, monkeypatch, Reader({"KXNBAPTS": PTS}), pm=pm_for(PTS))
    assert code == 0 and doc["problems"] == [] and doc["et_date"] == "2026-12-29"
    assert doc["games"] == [{"game": "CHI @ ATL", "tip_utc": "2026-12-30 00:00:00", "kalshi_markets": 1,
                             "polymarket_markets": 1, "polymarket_parse_errors": 0, "on_both": 1}]
    assert said[0] == "Preflight 2026-12-29: 1 game on Kalshi, 1 with Polymarket US props, 1 with players on both venues"


def test_a_series_that_errors_fails_the_run(tmp_path, monkeypatch):
    code, said, doc = run(tmp_path, monkeypatch, Reader({"KXNBAPTS": PTS}, fail={"KXNBAREB"}), pm=pm_for(PTS))
    assert code == 1 and doc["problems"] == ["Kalshi KXNBAREB can't be read: Kalshi /markets KXNBAREB: HTTP 404"]
    assert "PROBLEM: Kalshi KXNBAREB can't be read: Kalshi /markets KXNBAREB: HTTP 404" in said


def test_markets_listed_that_none_of_parse_fail_the_run(tmp_path, monkeypatch):
    changed = [{**PTS[0], "title": "Trae Young - Over 24.5 Points", "floor_strike": None}]
    code, said, doc = run(tmp_path, monkeypatch, Reader({"KXNBAPTS": changed}))
    assert code == 1 and doc["problems"][0].startswith("Kalshi: none of its 1 open markets parse")


def test_polymarket_props_that_none_of_parse_fail_the_run(tmp_path, monkeypatch):
    code, said, doc = run(tmp_path, monkeypatch, Reader({"KXNBAPTS": PTS}), pm=pm_for(PTS, parse_error="unparsed question 'x'"))
    assert code == 1 and doc["problems"] == ["Polymarket US: none of the 1 props for CHI @ ATL parse, e.g. unparsed question 'x'"]


def test_props_not_posted_yet_are_a_warning_not_a_failure(tmp_path, monkeypatch):
    code, said, doc = run(tmp_path, monkeypatch, Reader({"KXNBAPTS": PTS}), ev=False)
    assert code == 0 and doc["warnings"] == ["Polymarket US doesn't list CHI @ ATL"]
    code, said, doc = run(tmp_path, monkeypatch, Reader({}))
    assert code == 0 and doc["warnings"] == ["Kalshi lists no player props for 2026-12-29 yet"]


def test_once_a_day_skips_a_slate_already_checked_and_the_small_hours(tmp_path, monkeypatch):
    run(tmp_path, monkeypatch, Reader({"KXNBAPTS": PTS}), pm=pm_for(PTS))

    class Boom(Reader):
        def open_markets(self, series):
            raise AssertionError("should not read")

    assert preflight.main(["--once-a-day"], now=NOW, root=tmp_path, reader=Boom(), session=object()) == 0
    assert preflight.main(["--once-a-day"], now=datetime(2026, 12, 30, 9, 0), root=tmp_path, reader=Boom(), session=object()) == 0
