"""Orgless teams break up for a reason (Dan, Dec 28): results and lost players, never a flat roll."""
import copy

import pytest

from o2 import rosters as ro
from o2.league import setup_year0
from o2.season import POSITIONS, REGIONS, BvT
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory

REG = "China"


@pytest.fixture(scope="module")
def year():
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_month(1)
    return y


@pytest.fixture
def lg(year):
    lg = copy.deepcopy(year.league)
    lg.scores.bvt = []
    return lg


def play(lg, team, wins, month=2):
    for w in wins:
        for i, h in enumerate(lg.roster(team)):
            lg.scores.bvt.append({"handle": h, "team": team["name"], "month": month, "week": 1, "k": i, "d": 1, "a": 0, "win": w, "score": 40.0 + i})


def test_chances():
    c = ro.break_up_chance
    assert (c("winning", 0), c("winning", 2), c("winning", 3)) == (0.0, 0.0, 0.384)
    assert (c("mixed", 0), c("winless", 0), c("winless twice", 0), c(None, 5)) == (0.148, 0.148, 0.526, 0.0)      # Dan, Dec 29
    assert (c("even", 0), c("even", 2), c("even", 3)) == (0.0, 0.0, 0.384)
    assert round(c("mixed", 2), 3) == 0.432 and c("winless twice", 6) == 1.0


def test_record(lg):
    t = lg.orgless[REG]
    pro = lg.teams[REG][0]["name"]
    play(lg, t[0], [True, False, False])
    play(lg, t[1], [False, False])
    play(lg, t[2], [False])
    ev = {"placements": {t[2]["name"]: "5th-6th"}, "series": [{"winner": t[2]["name"], "loser": pro}]}
    rec = ro.orgless_record(lg, 2, [ev], {})
    assert [rec[x["name"]] for x in t[:3]] == ["mixed", "winless", "winning"]
    b = BvT(REG)
    b.weeks = [{"month": 2, "champion": t[1]["name"]}, {"month": 1, "champion": t[0]["name"]}]
    rec = ro.orgless_record(lg, 2, [], {REG: b})
    assert [rec[x["name"]] for x in t[:3]] == ["mixed", "winning", "winless"]


def test_a_winning_team_stays_whole(lg):
    before = {t["name"]: dict(t["starters"]) for r in REGIONS for t in lg.orgless[r]}
    evs = [{"placements": {t["name"]: "4th" for t in lg.orgless[r]}, "series": []} for r in REGIONS]
    ro.orgless_monthly(lg, 2, evs, {})
    now = {t["name"]: t["starters"] for r in REGIONS for t in lg.orgless[r]}
    assert all(now[n] == six for n, six in before.items())


def test_the_worst_players_go_in_a_rebuild(lg, monkeypatch):
    monkeypatch.setattr(ro, "ORGLESS_APART", {k: 0.0 for k in ro.ORGLESS_APART})
    monkeypatch.setattr(ro, "ORGLESS_LOST", 0.0)
    monkeypatch.setattr(ro, "ORGLESS_CORE", {k: 1.0 for k in ro.ORGLESS_CORE})
    monkeypatch.setattr(ro, "CORE_RENAME", 0.0)
    t = lg.orgless[REG][0]
    six = lg.roster(t)
    play(lg, t, [True, False, False])                         # scores go up along the roster: the first is the worst
    ro.orgless_monthly(lg, 2)
    now = lg.roster(t)
    kept = [h for h in six if h in now]
    assert 2 <= len(kept) <= 4 and kept == six[-len(kept):]


def test_only_a_standing_team_defends(lg):
    gone = {"name": "Gone", "kind": "orgless", "region": REG, "starters": {}, "sub": None}
    b = BvT(REG)
    b.champion, b.streak = gone, 1
    assert gone not in b.field(lg.teams[REG], lg.orgless[REG], 3)
    ro.open_titles(lg, {REG: b})
    assert b.champion is None and b.streak == 0
    b.champion = lg.teams[REG][0]
    ro.open_titles(lg, {REG: b})
    assert b.champion is lg.teams[REG][0] and b.champion in b.field(lg.teams[REG], lg.orgless[REG], 3)


def test_no_team_breaks_up_mid_month(lg, monkeypatch):
    monkeypatch.setattr(ro, "MOON_TEAM", 0.0)                 # bar the once-in-a-blue-moon falling-out
    before = {r: [t["name"] for t in lg.orgless[r]] for r in REGIONS}
    for wk in range(200):
        ro.orgless_weekly(lg, 2, wk)
    assert {r: [t["name"] for t in lg.orgless[r]] for r in REGIONS} == before


def test_nerf_jungle_come_back_once(lg):
    lg.orgless_names_used = {}
    t = lg.orgless[REG][0]
    t["name"] = "Nerf Jungle Esports"
    six = lg.roster(t)
    ro.drop_orgless(lg, t, 3, "Fell apart after the event")
    other = copy.deepcopy(lg)
    assert sorted(ro.bring_back(lg)) == sorted(six)
    back = lg.orgless[REG][-1]
    assert back["name"] == "Nerf Jungle Esports" and back["starters"] == t["starters"] and set(back["starters"]) == set(POSITIONS)
    assert ro.bring_back(lg) is None and len([x for x in lg.orgless[REG] if x["name"] == back["name"]]) == 1
    other.teams[REG][0]["sub"] = six[0]                       # someone signed one of them: leave it alone
    assert ro.bring_back(other) is None


def test_a_rebuild_never_cuts_someone_who_hasnt_played():
    """Dan, Dec 30: Lasko joined Dragon Academy in week 27 and was cut in week 28 without a game."""
    from o2.rosters import ordinal, rebuild_core
    hs, form = ["a", "b", "c", "d", "e", "new"], {"a": 60.0, "b": 50.0, "c": 40.0, "d": 30.0, "e": 20.0}
    assert rebuild_core(hs, form, 2) == {"new", "a"} and rebuild_core(hs, form, 4) == {"new", "a", "b", "c"}
    assert rebuild_core(hs[:5], form, 2) == {"a", "b"}
    assert [ordinal(n) for n in (1, 2, 3, 8, 11)] == ["1st", "2nd", "3rd", "8th", "11th"]
