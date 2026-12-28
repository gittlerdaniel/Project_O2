"""An org drops its roster for an orgless team (Dan, Dec 27): bottom two after two events in a row, top 4, 28.6%, once a year.
Games are played by tests/fake_engine.py (no engine games)."""
import copy

import pytest

from o2 import inseason
from o2 import rosters as ro
from o2.league import setup_year0
from o2.season import POSITIONS
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory
from tools.o2_season import news, news_line

REG = "China"


@pytest.fixture(scope="module")
def played():
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_month(1)
    y.run_month(2)
    return y


@pytest.fixture
def lg_s(played, monkeypatch):
    lg, s = copy.deepcopy((played.league, played.season))
    monkeypatch.setattr(ro, "BUYOUT", 1.0)
    last = s.standings(REG)[0][-1]
    s.log = [e for e in s.log if e["team"] != last["name"]]              # last after both events
    last = next(t for t in lg.teams[REG] if t["name"] == last["name"])
    return lg, s, last, lg.orgless[REG][0]


def ev(org, place="4th"):
    return {"event": "Test Cup", "region": REG, "placements": {org["name"]: place}}


def test_the_whole_team_moves(lg_s):
    lg, s, last, org = lg_s
    old, six, coach, name = lg.roster(last), dict(org["starters"]), last["coach"], last["name"]
    n = len(lg.log)
    out = ro.orgless_buyout(lg, s, 2, ev(org))
    assert out == [(name, org["name"])]                                   # one orgless team, one org
    assert last["starters"] == six and set(six) == set(POSITIONS) and last["sub"] is None
    assert (last["name"], last["coach"]) == (name, coach) and org not in lg.orgless[REG]
    assert not set(old) & lg.on_pro_roster(REG) and all(lg.players[h]["contract_years"] == 0 for h in old)
    assert all(lg.players[h]["contract_years"] >= 1 for h in six.values())
    line = news_line(news(lg.log[n:])[0])
    assert "dropped their whole roster and signed" in line and all(h in line for h in six.values())
    again = ro.orgless_buyout(lg, s, 2, ev(lg.orgless[REG][0]))
    assert name not in [o for o, _ in again] and last["starters"] == six  # once a year


def test_one_bad_event_is_never_enough(lg_s):
    lg, s, last, org = lg_s
    lg.history = [h for h in lg.history if h["month"] == 2]
    assert ro.orgless_buyout(lg, s, 2, ev(org)) == []                     # the year's first event
    lg.history.append({"year": lg.year, "month": 1, "region": REG, "event": "x"})
    s.log.append({"month": 1, "team": last["name"], "points": 500.0, "event": "x"})
    s.log.append({"month": 2, "team": last["name"], "points": -500.0, "event": "y"})
    assert last not in ro.bottom_two_twice(lg, s, REG, 2)                 # 1st last month, last now


def test_top_four_only_and_the_chance(lg_s, monkeypatch):
    lg, s, last, org = lg_s
    assert ro.orgless_buyout(lg, s, 2, ev(org, "5th-6th")) == []
    monkeypatch.setattr(ro, "BUYOUT", 0.0)
    assert ro.orgless_buyout(lg, s, 2, ev(org)) == []


def test_rate_is_28_6():
    assert ro.BUYOUT == 0.286


def test_a_bought_team_is_not_also_a_new_org(lg_s):
    lg, s, last, org = lg_s
    lg.pending_orgs = [{"region": REG, "from": org["name"], "month": 1, "players": dict(org["starters"])}]
    ro.orgless_buyout(lg, s, 2, ev(org))
    assert lg.pending_orgs == []


def test_after_event_runs_it(played, monkeypatch):
    calls = []
    monkeypatch.setattr(ro, "orgless_buyout", lambda lg, s, m, e: calls.append(e["region"]) or [])
    y = copy.copy(played)
    y.league, y.season = copy.deepcopy((played.league, played.season))
    e = {"event": "Test Cup", "region": REG, "type": "Company", "placements": {}, "series": []}
    monkeypatch.setattr(inseason.awards, "add_event_result", lambda *a: None)
    monkeypatch.setattr(inseason.awards, "note_event_streaks", lambda *a: None)
    inseason.after_event(y, 2, [e], [])
    assert calls == [REG]
