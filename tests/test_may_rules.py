"""Dan, Dec 29, after year1h's May: 8 of 17 orgless teams split, three were renamed over two players, and Hanil Rampage
cut a 17-year-old for a 21-year-old no better than him."""
import copy

import pytest

from o2 import rosters as ro
from o2.season import POSITIONS, REGIONS
from tests.test_orgless_breakup import lg, play, year  # noqa: F401


def test_the_month_decides(lg):
    a, b, c = lg.orgless["China"][:3]
    play(lg, a, [True, True, True, False, False, False], month=5)            # Team Sign Us: 3-3
    play(lg, b, [False] * 3, month=5)
    play(lg, c, [False] * 3, month=4)
    play(lg, c, [False] * 3, month=5)
    rec = ro.orgless_record(lg, 5, [], {})
    assert [rec[t["name"]] for t in (a, b, c)] == ["even", "winless", "winless twice"]
    ev = {"placements": {}, "series": [{"winner": "Nobody", "loser": a["name"], "score": "2-0"}, {"winner": b["name"], "loser": a["name"], "score": "2-1"}]}
    rec = ro.orgless_record(lg, 5, [ev], {})
    assert rec[a["name"]] == "mixed"                                         # 4-7 with the event


@pytest.mark.parametrize("keep,new", ((4, False), (3, True), (2, True)))
def test_a_new_name_takes_three_lost_players(lg, monkeypatch, keep, new):
    monkeypatch.setattr(ro, "ORGLESS_APART", {k: 0.0 for k in ro.ORGLESS_APART})
    monkeypatch.setattr(ro, "ORGLESS_CORE", {k: 1.0 for k in ro.ORGLESS_CORE})
    monkeypatch.setattr(ro, "CORE_RENAME", 1.0)

    class R:
        def __init__(self, r): self.r = r
        def choice(self, x): return keep if x == (2, 3, 4) else self.r.choice(x)
        def __getattr__(self, k): return getattr(self.r, k)
    real = ro.rng
    monkeypatch.setattr(ro, "rng", lambda *k: R(real(*k)))
    t = lg.orgless["China"][0]
    old = t["name"]
    play(lg, t, [True, False, False])
    ro.orgless_monthly(lg, 2)
    assert (t["name"] != old) is new


def test_a_losing_team_keeps_its_prospect(lg):
    team, org = lg.teams["Korea"][0], lg.orgless["Korea"][0]
    kid, star = lg.players[team["starters"]["Jungle"]], lg.players[org["starters"]["Jungle"]]
    star["overall"] = kid["overall"]
    form = {(kid["handle"], team["name"]): 63.7, (star["handle"], org["name"]): 65.1}
    for age, pot, stays in ((17, "Medium", True), (21, "Elite", True), (21, "Medium", False), (24, "Elite", False)):
        g = copy.deepcopy(lg)
        g.players[kid["handle"]].update(age=age, potential=pot)
        ro.sign_standout(g, g.teams["Korea"][0], "Korea", "Sunrise Invitational", form, 5)
        assert (g.teams["Korea"][0]["starters"]["Jungle"] == kid["handle"]) is stays


def test_may_is_put_right_once(lg):
    lg.year = 1
    ko, cn, am = lg.orgless["Korea"][0], lg.orgless["China"][0], lg.orgless["Americas"][0]
    # Hanil sign Plum from Cowboys, who pick a new jungler
    hanil = next(t for t in lg.teams["Korea"] if t["name"] == "Hanil Rampage")
    ko["name"] = "Cowboys"
    was = ro.orgless_of(lg, "Plum")                                          # Plum starts for Cowboys, wherever he was
    if was:
        was["starters"]["Jungle"] = None
    ko["starters"]["Jungle"] = "Plum"
    if was and was is not ko:
        lg.fill_orgless(was, "Korea", ro.rng(1, "was"), exclude=("Jeongwoo",))
    hanil["starters"]["Jungle"] = "Jeongwoo"
    hanil["sub"] = next(p["handle"] for p in lg.free("Korea") if p["pos"] == "ADC")
    ro.swap_out(lg, hanil, "Jeongwoo", 5, "Outplayed by an orgless standout at Sunrise Invitational (63.7 to 65.1)")
    ro.place(lg, hanil, "Plum", "Jungle", 5, "Orgless standout")
    assert hanil["starters"]["Jungle"] == "Plum" and ko["starters"]["Jungle"] not in (None, "Plum")
    # a team renamed over two players
    am["name"], r = "God Dog", ro.rng(1, "t")
    lg.remember_names("Americas")
    for pos in ("Tank", "Support"):
        am["starters"][pos] = None
    am["name"] = "Bandits"
    lg.note(5, "Americas", "orgless-rename", "God Dog", "Bandits", "New name after losing players")
    lg.fill_orgless(am, "Americas", r, month=5)
    lg.remember_names("Americas")
    # Team Sign Us split and a new team took two of them
    cn["name"] = "Team Sign Us"
    six = lg.roster(cn)
    ro.drop_orgless(lg, cn, 5, "Broke up after a poor month")
    new = lg.form_orgless("China", 5, r)
    for pos in ("ADC", "Tank"):
        new["starters"][pos] = next(h for h in six if lg.players[h]["pos"] == pos)

    said = ro.fix_may(lg)
    assert len(said) == 3, said
    assert hanil["starters"]["Jungle"] == "Jeongwoo" and ko["starters"]["Jungle"] == "Plum"
    assert am["name"] == "God Dog" and "Bandits" not in lg.orgless_names_used["Americas"]
    back = next(t for t in lg.orgless["China"] if t["name"] == "Team Sign Us")
    assert sorted(lg.roster(back)) == sorted(six) and len(lg.roster(new)) == 6 and not set(lg.roster(new)) & set(six)
    for region in REGIONS:                                                   # nobody is on two teams
        hs = [h for t in lg.teams[region] + lg.orgless[region] for h in lg.roster(t)]
        assert len(hs) == len(set(hs))
        assert all(all(t["starters"].get(p) for p in POSITIONS) for t in lg.orgless[region])
    assert not [e for e in lg.log if e["month"] == 5 and e["who"] in ("Jeongwoo", "Plum", "Bandits", "Team Sign Us")]
    assert ro.fix_may(lg) == []
