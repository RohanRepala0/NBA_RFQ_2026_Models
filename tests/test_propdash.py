from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd
import pytest

from cold_start_usage import propdash as pdh
from tests.fixtures.synthetic import EVENT_ID, FETCHED, OFF_LIST_BOOK, synthetic_event

PID = "PLAYER_A_1_NBA"


def quotes(rows):
    """rows: (book, line, side, price[, age_min])"""
    out = []
    for r in rows:
        book, line, side, price = r[:4]
        out.append({"event_id": "E1", "player_id": PID, "stat": "points", "side": side, "book": book,
                    "line": float(line), "odds_american": float(price),
                    "age_min": float(r[4]) if len(r) > 4 else 1.0})
    return pd.DataFrame(out)


def test_hit_rates_count_the_newest_games_played():
    vals = [10, 3, 9, 8, 1, 7, 7, 7, 7, 7, 30]          # newest first
    hr = pdh.hit_rates(vals, 6.5, "over")
    assert hr["l5"] == {"pct": 60.0, "hits": 3, "games": 5}
    assert hr["l10"] == {"pct": 80.0, "hits": 8, "games": 10}
    assert hr["l20"]["games"] == 11
    under = pdh.hit_rates(vals, 6.5, "under")
    assert under["l5"]["hits"] == 2
    assert pdh.hit_rates([], 6.5, "over")["l5"] is None


def test_main_line_is_the_most_posted_line():
    assert pdh.main_line(pd.Series([6.5, 6.5, 7.5, 5.5])) == 6.5
    assert pdh.main_line(pd.Series([6.5, 7.5, 7.5, 8.5])) == 7.5
    assert pdh.main_line(pd.Series([], dtype=float)) is None


def test_positive_ev_never_prices_a_book_against_itself():
    base = [(b, 20.5, s, -110) for b in ("draftkings", "betmgm", "caesars") for s in ("over", "under")]
    q = quotes(base + [("espnbet", 20.5, "over", +130), ("espnbet", 20.5, "under", -170)])
    rows = pdh.positive_ev(q)
    assert [(r["book"], r["side"]) for r in rows] == [("espnbet", "over")]
    r = rows[0]
    assert r["fair_books"] == 3 and r["fair_price"] == 100        # the three -110/-110 books only
    assert r["ev_pct"] == pytest.approx(15.0, abs=0.1)              # 0.5 x 2.30 - 1


def test_positive_ev_needs_enough_other_books_and_fresh_quotes():
    two = [(b, 20.5, s, -110) for b in ("draftkings", "betmgm") for s in ("over", "under")]
    assert pdh.positive_ev(quotes(two + [("espnbet", 20.5, "over", +130)])) == []
    three = [(b, 20.5, s, -110) for b in ("draftkings", "betmgm", "caesars") for s in ("over", "under")]
    assert pdh.positive_ev(quotes(three + [("espnbet", 20.5, "over", +130, 90)])) == []


def test_venue_prices_take_their_fair_price_from_the_books_only():
    books = [(b, 20.5, s, -110) for b in ("draftkings", "betmgm", "caesars") for s in ("over", "under")]
    q = quotes(books + [("kalshi", 20.5, "over", +120), ("kalshi", 20.5, "under", +120)])
    rows = pdh.positive_ev(q)
    assert {r["book"] for r in rows} == {"kalshi"} and all(r["fair_books"] == 3 for r in rows)


def test_arbitrage_needs_two_books_at_one_line_under_one_hundred_percent():
    q = quotes([("draftkings", 20.5, "over", +110), ("betmgm", 20.5, "under", +105),
                ("caesars", 20.5, "over", +200), ("caesars", 20.5, "under", +200),   # same book: never paired
                ("bovada", 21.5, "under", +150)])                                    # other line
    rows = pdh.arbitrage(q)
    assert len(rows) == 1
    legs = {(l["book"], l["side"], l["line"]) for l in rows[0]["legs"]}
    assert legs in ({("Caesars", "over", 20.5), ("BetMGM", "under", 20.5)},
                    {("DraftKings", "over", 20.5), ("Caesars", "under", 20.5)})
    assert rows[0]["profit_pct"] > 0


def test_arbitrage_ignores_far_off_prices_and_stale_legs():
    assert pdh.arbitrage(quotes([("kalshi", 11.5, "under", -1251), ("polymarket_us", 11.5, "over", +4445)])) == []
    assert pdh.arbitrage(quotes([("draftkings", 20.5, "over", +110, 120), ("betmgm", 20.5, "under", +105)])) == []


def test_middles_pair_a_lower_over_with_a_higher_under_at_another_book():
    q = quotes([("draftkings", 20.5, "over", -110), ("betmgm", 22.5, "under", -110),
                ("betmgm", 20.5, "over", -150), ("caesars", 20.5, "under", -110)])
    rows = pdh.middles(q)
    assert len(rows) == 1
    r = rows[0]
    assert r["gap"] == 2.0 and [l["line"] for l in r["legs"]] == [20.5, 22.5]
    assert r["one_side_pct"] == pytest.approx(-4.5, abs=0.1) and r["both_pct"] > 80


def test_sgo_quotes_keep_priced_sportsbooks_only():
    q = pdh.sgo_quotes([synthetic_event()], FETCHED)
    assert set(q.book) <= set(pdh.BOOK_NAMES) - set(pdh.VENUES)
    assert OFF_LIST_BOOK not in set(q.book) and "prizepicks" not in set(q.book) and "kalshi" not in set(q.book)


def logs_for(pid, values, stat="points", start=date(2026, 11, 1)):
    rows = [{"player_id": pid, "starts_at": pd.Timestamp(start + timedelta(days=i)), "date": (start + timedelta(days=i)).isoformat(),
             "opponent": "BOS", stat: float(v)} for i, v in enumerate(values)]
    return pd.DataFrame(rows)


def test_build_fills_every_view_and_labels_a_missing_focus_player():
    ev = synthetic_event()
    logs = pd.concat([logs_for("GIANNIS_ANTETOKOUNMPO_1_NBA", [35, 31, 28, 33, 30, 34, 29, 36, 32, 31, 33]),
                      logs_for("BAM_ADEBAYO_1_NBA", [12, 15, 14, 20, 13, 16, 11, 17, 15, 14, 12])])
    empty_venues = pd.DataFrame(columns=["event_id", "player_id", "stat", "side", "book", "line", "odds_american", "quote_ts"])
    snap = pdh.build(date(2026, 10, 21), [ev], FETCHED, empty_venues, logs,
                     snapshots=[{"ts": FETCHED, "events": [ev], "venue_quotes": []}])
    assert [g["id"] for g in snap["games"]] == [EVENT_ID]
    rows = {(r["player"], r["side"]): r for r in snap["props"]["rows"]}
    giannis = rows[("Giannis Antetokounmpo", "over")]
    assert giannis["line"] == 29.5 and giannis["opponent"] == "MIN" and giannis["home"] is True
    assert giannis["hr"]["l10"]["games"] == 10
    d = snap["details"][giannis["id"]]
    assert d["card"]["status"] == "ok" and len(d["card"]["games"]) == 11
    assert d["history"]["status"] == "ok" and d["history"]["points"][0]["line"] == 29.5
    assert all(b["game_id"] == EVENT_ID for b in d["books"]["rows"])
    assert snap["focus"]["id"] is None and "Austin Reaves" in snap["focus"]["note"]
    text = json.dumps(snap).lower()
    assert OFF_LIST_BOOK not in text and "prizepicks" not in text
    shown = {r["book"] for r in snap["props"]["rows"]} | {b["book"] for x in snap["details"].values() for b in x["books"]["rows"]}
    assert shown <= {pdh.BOOK_NAMES[b] for b in pdh.config.REFERENCE_BOOKS | set(pdh.VENUES)}


def test_render_replaces_only_the_data_block(tmp_path):
    tpl = tmp_path / "t.html"
    tpl.write_text('<p>keep</p><script id="snapshot" type="application/json">\n{"old":1}\n</script><script>x</script>')
    out = pdh.render({"note": "a </script> b"}, template=tpl, out=tmp_path / "o.html")
    html = out.read_text()
    assert html.startswith("<p>keep</p>") and html.endswith("<script>x</script>")
    assert '"old"' not in html and "<\\/script>" in html and html.count("</script>") == 2


def test_snapshots_are_appended_never_rewritten(tmp_path):
    ev = synthetic_event()
    vq = pd.DataFrame([{"event_id": EVENT_ID, "player_id": "BAM_ADEBAYO_1_NBA", "stat": "points", "side": "over",
                        "book": "kalshi", "line": 18.5, "odds_american": -105, "quote_ts": FETCHED}])
    d = date(2026, 10, 21)
    a = pdh.save_snapshot(d, FETCHED, [ev], vq, snap_dir=tmp_path)
    b = pdh.save_snapshot(d, FETCHED + timedelta(minutes=5), [ev], vq.iloc[0:0], snap_dir=tmp_path)
    assert a != b and a.exists() and b.exists()
    snaps = pdh.load_snapshots(d, snap_dir=tmp_path)
    assert [s["ts"] for s in snaps] == [FETCHED, FETCHED + timedelta(minutes=5)]
    h = pdh.line_history(snaps, EVENT_ID, "BAM_ADEBAYO_1_NBA", "points", "kalshi", "over")
    assert h["status"] == "ok" and len(h["points"]) == 1


def test_line_history_follows_the_shown_rung_on_a_venue_ladder(tmp_path):
    ev = synthetic_event()
    rung = lambda line, price: {"event_id": EVENT_ID, "player_id": "BAM_ADEBAYO_1_NBA", "stat": "points",  # noqa: E731
                                "side": "over", "book": "kalshi", "line": line, "odds_american": price, "quote_ts": FETCHED}
    d = date(2026, 10, 21)
    pdh.save_snapshot(d, FETCHED, [ev], pd.DataFrame([rung(18.5, -105), rung(24.5, 310)]), snap_dir=tmp_path)
    pdh.save_snapshot(d, FETCHED + timedelta(minutes=5), [ev], pd.DataFrame([rung(18.5, -120), rung(24.5, 290)]),
                      snap_dir=tmp_path)
    snaps = pdh.load_snapshots(d, snap_dir=tmp_path)
    h = pdh.line_history(snaps, EVENT_ID, "BAM_ADEBAYO_1_NBA", "points", "kalshi", "over", 18.5)
    assert [(p["line"], p["price"]) for p in h["points"]] == [(18.5, -105), (18.5, -120)]


def test_injury_notices_name_shown_players_and_teammates_who_missed_games():
    logs = pd.DataFrame([{"team": "LAL", "event_id": f"g{i}", "starts_at": pd.Timestamp("2026-12-01") + pd.Timedelta(days=i),
                          "player_name": n, "played": True}
                         for i in range(12) for n in (["Austin Reaves"] + (["Luka Doncic"] if i < 9 else []))])
    inj = {"report_time": "11:00 AM ET", "players": [
        {"name": "Luka Doncic", "team": "LAL", "status": "Out", "mpg": 35.9},
        {"name": "Adou Thiero", "team": "LAL", "status": "Out", "mpg": 9.4},          # under the minutes bar
        {"name": "Joel Embiid", "team": "PHI", "status": "Out", "mpg": 31.8},         # no shown player on PHI
        {"name": "Austin Reaves", "team": "LAL", "status": "Questionable", "mpg": 34.0}]}
    out = pdh.injury_notices(inj, [{"player": "Austin Reaves", "team": "LAL"}], logs)
    assert "Austin Reaves (LAL) is Questionable" in out[0]
    assert len(out) == 2 and "Luka Doncic (LAL, Out, 35.9 min, missed 3 of 10)" in out[1]
    assert "Thiero" not in out[1] and "Embiid" not in out[1]
    assert "none of the players shown" in pdh.injury_notices({"players": []}, [{"player": "X", "team": "LAL"}], logs)[0]


def test_without_split_counts_only_games_since_the_teammate_joined():
    rows = []
    for i in range(10):                                   # the teammate joins in game 6 and plays games 6, 7 and 9
        t = pd.Timestamp("2026-12-01") + pd.Timedelta(days=i)
        rows.append({"team": "DEN", "event_id": f"g{i}", "starts_at": t, "player_id": "MURRAY", "player_name": "Jamal Murray",
                     "assists": 8.0 if i % 2 else 4.0})
        if i in (6, 7, 9):
            rows.append({"team": "DEN", "event_id": f"g{i}", "starts_at": t, "player_id": "RUI", "player_name": "Rui Hachimura",
                         "assists": 1.0})
    w = pdh.without_split(pd.DataFrame(rows), "MURRAY", "DEN", "assists", 6.5, "over", "Rui Hachimura")
    assert w == {"without": [0, 1], "with": [2, 3]}       # game 8 only; games 0-5 came before he joined
    assert pdh.without_split(pd.DataFrame(rows), "MURRAY", "DEN", "assists", 6.5, "over", "Nobody") is None


def test_courtai_reads_attach_by_name_and_say_what_they_are():
    ca = {"minutes_made": "4:58 PM ET", "scores": {"Nikola Jokić|assists": {"season": 7.0, "low": False, "l15": None}},
          "minutes": {"Nikola Jokić": {"role": "starter", "min": 37.0, "lo": 30.0, "hi": 41.0, "last5": 33.9, "why": None}},
          "if_sits": {"Jamal Murray": {"Nikola Jokić": 38}}, "team_notes": {"DEN": "Read made before a late scratch."}}
    row = pdh.courtai_row(ca, "Nikola Jokic", "assists")          # accents do not matter
    assert row == {"ca_score": 7.0, "ca_low": False, "ca_min": {"min": 37.0, "lo": 30.0, "hi": 41.0, "role": "starter"}}
    items = pdh.courtai_items(ca, "Nikola Jokic", "DEN", "assists", 34.2)
    assert items[0]["value"] == "+7% vs league" and "Last 15 agrees" in items[0]["note"]
    assert items[1]["value"] == "37 (30-41)" and "made 4:58 PM ET" in items[1]["label"]
    assert "38 if Jamal Murray sits" in items[1]["note"] and "late scratch" in items[1]["note"]
    assert pdh.courtai_row({}, "Nikola Jokic", "assists") == {"ca_score": None, "ca_low": False, "ca_min": None}


def test_footer_names_only_the_sources_that_loaded():
    from cold_start_usage.propdash import source_detail
    src = [{"name": "SportsGameOdds odds", "status": "ok"}, {"name": "Kalshi", "status": "ok"},
           {"name": "Polymarket US", "status": "error"}, {"name": "Box scores", "status": "ok"},
           {"name": "Court AI matchup", "status": "not_loaded"}, {"name": "Injury report", "status": "ok"}]
    assert source_detail(src, {"minutes": {"A": {}}, "scores": {}}) == (
        "SportsGameOdds per-book quotes, Kalshi public prices, box scores, Court AI's minutes read and "
        "the official injury report via Court AI")
    assert source_detail([], None) == "no sources"
