"""lab.leads: Reddit leads are checked, de-duplicated, stamped and only ever appended."""
import json
from datetime import datetime

import pytest

from lab import leads

NOW = datetime(2026, 12, 28, 17, 0, 0)


def lead(**kw):
    x = {"team": "DEN", "player": "A Player", "claim": "Fans note he sat the fourth quarter of the last two games.",
         "reddit_url": "https://www.reddit.com/r/denvernuggets/comments/abc123/postgame/",
         "subreddit": "r/denvernuggets", "access": "read", "published_at": "2026-12-28", "precision": "date",
         "phase": "postgame", "status": "fan observation", "relevance": "minutes a model built on box scores may miss",
         "next_check": "the team's injury report and the next game's minutes"}
    x.update(kw)
    return x


def test_a_lead_is_stamped_numbered_and_read_back(tmp_path):
    f = tmp_path / "leads.jsonl"
    r = leads.add_lead(lead(), NOW, f)
    assert (r["id"], r["type"], r["observed_utc"], r["revision"]) == ("L0001", "lead", "2026-12-28 17:00:00", 1)
    assert leads.rows(f) == [r] and leads.add_lead(lead(claim="Another thing."), NOW, f)["id"] == "L0002"


@pytest.mark.parametrize("change, says", [
    ({"status": "confirmed"}, "status must be"), ({"access": "login"}, "access must be"),
    ({"phase": "later"}, "phase must be"), ({"precision": "rough"}, "precision must be"),
    ({"claim": ""}, "needs claim"), ({"next_check": None}, "needs next_check"),
    ({"reddit_url": "https://www.reddit.com/user/someone/"}, "public reddit.com/r/"),
    ({"reddit_url": "https://example.com/r/nba/x"}, "public reddit.com/r/"),
    ({"reddit_url": "https://www.reddit.com/r/nba.json"}, "public reddit.com/r/"),
    ({"claim": "x" * 281}, "paraphrase"),
    ({"claim": "u/somebody says he's out"}, "usernames"), ({"next_check": "ask /u/somebody"}, "usernames"),
    ({"published_at": None}, "precision must be unknown"),
    ({"published_at": "2026-12-28", "precision": "exact"}, "UTC time"),
    ({"status": "independently verified"}, "names the claim, the URL"),
])
def test_a_bad_lead_is_refused(tmp_path, change, says):
    with pytest.raises(SystemExit, match=says):
        leads.add_lead(lead(**change), NOW, tmp_path / "leads.jsonl")
    assert not (tmp_path / "leads.jsonl").exists()


def test_the_same_claim_from_the_same_thread_is_logged_once(tmp_path):
    f = tmp_path / "leads.jsonl"
    leads.add_lead(lead(), NOW, f)
    with pytest.raises(SystemExit, match="already logged as L0001"):
        leads.add_lead(lead(claim="  fans NOTE he sat the fourth quarter of the last two games. "), NOW, f)


def test_a_correction_is_a_new_revision_and_closes_the_lead_when_verified(tmp_path):
    f = tmp_path / "leads.jsonl"
    leads.add_lead(lead(), NOW, f)
    assert [r["id"] for r in leads.open_leads(f)] == ["L0001"]
    with pytest.raises(SystemExit, match="original lead"):
        leads.add_lead(lead(corrects="L0009"), NOW, f)
    v = {"claim": "He sat the fourth quarter of both games", "url": "https://www.nba.com/game/x",
         "checked_utc": "2026-12-28 18:00:00"}
    r = leads.add_lead(lead(corrects="L0001", status="independently verified", verification=v), NOW, f)
    assert (r["id"], r["revision"]) == ("L0002", 2)
    assert leads.open_leads(f) == []
    with pytest.raises(SystemExit, match="original lead"):
        leads.add_lead(lead(corrects="L0002"), NOW, f)       # corrections name the original


def test_only_a_finished_run_moves_the_watermark(tmp_path):
    f = tmp_path / "leads.jsonl"
    run = {"window_start_utc": "2026-12-27 17:00:00", "window_end_utc": "2026-12-28 17:00:00",
           "communities": ["r/nba"], "threads_attempted": 4, "gaps": ["one thread blocked"], "finished": False}
    leads.add_run(run, NOW, f)
    assert leads.watermark(f) is None
    leads.add_lead(lead(), NOW, f)
    r = leads.add_run(run | {"finished": True}, NOW, f)
    assert (r["id"], r["leads_total"]) == ("R0002", 1) and leads.watermark(f) == "2026-12-28 17:00:00"
    for bad, says in (({"finished": "yes"}, "true or false"), ({"window_end_utc": "2026-12-27 16:00:00"}, "start before"),
                      ({"window_start_utc": "yesterday"}, "UTC time")):
        with pytest.raises(SystemExit, match=says):
            leads.add_run(run | bad, NOW, f)
    with pytest.raises(SystemExit, match="needs gaps"):
        leads.add_run({k: v for k, v in run.items() if k != "gaps"}, NOW, f)


def test_the_log_only_grows(tmp_path):
    f = tmp_path / "leads.jsonl"
    leads.add_lead(lead(), NOW, f)
    before = f.read_text()
    leads.add_lead(lead(claim="Something else."), NOW, f)
    assert f.read_text().startswith(before) and all(json.loads(x) for x in f.read_text().splitlines())
