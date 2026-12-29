"""Roster moves follow results, player by player (Dan, Dec 28). Games are played by tests/fake_engine.py."""
import copy

import pytest

from o2 import rosters as ro
from o2.league import setup_year0
from o2.season import REGIONS
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory

REG = "Korea"


@pytest.fixture(scope="module")
def played():
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_month(1)
    y.run_month(2)
    return y


@pytest.fixture
def lg(played, monkeypatch):
    for k in ("MOON_PLAYER", "MOON_TEAM", "MOON_PRO"):
        monkeypatch.setattr(ro, k, 0.0)
    lg = copy.deepcopy(played.league)
    lg.scores.bvt, lg.log = [], []
    return lg


def bvt(lg, team, score, wins=(True,), weeks=(5, 6, 7), who=None):
    for wk in weeks:
        for w in wins:
            for h in lg.roster(team):
                lg.scores.bvt.append({"handle": h, "team": team["name"], "month": 2, "week": wk, "k": 1, "d": 1, "a": 1,
                                      "win": w, "score": score if who in (None, h) else 50.0})


def leaves(lg):
    return [(e["who"], e["team"], e["reason"]) for e in lg.log if e["kind"] == "orgless-leave"]


def test_every_bvt_game_keeps_its_score(played):
    assert played.league.scores.bvt and all(0 <= g["score"] <= 100 for g in played.league.scores.bvt)


def test_nobody_leaves_a_team_without_a_reason(lg):
    for r in REGIONS:
        for t in lg.orgless[r]:
            bvt(lg, t, 50.0, wins=(False,))
    for wk in range(100):
        ro.orgless_weekly(lg, 2, wk)
    assert not leaves(lg)


def test_a_struggling_player_is_dropped_even_after_a_final(lg, monkeypatch):
    monkeypatch.setattr(ro, "ORGLESS_DROP", 1.0)
    t = lg.orgless[REG][0]
    bad = lg.roster(t)[2]
    bvt(lg, t, 27.4, wins=(True, True, False), who=bad)
    ro.orgless_weekly(lg, 2, 7)
    assert leaves(lg) == [(bad, t["name"], "Dropped after averaging 27.4 over the last 4 games")]
    assert len(lg.roster(t)) == 6 and bad not in lg.roster(t)
    assert ro.break_up_chance("mixed", 0) == 0.148


def test_a_star_leaves_only_a_losing_team(lg, monkeypatch):
    monkeypatch.setattr(ro, "ORGLESS_BETTER", 1.0)
    a, b = lg.orgless[REG][:2]
    star, other = lg.roster(a)[0], lg.roster(b)[0]
    bvt(lg, a, 66.0, wins=(False,), who=star)
    bvt(lg, b, 66.0, wins=(True, False), who=other)
    ro.orgless_weekly(lg, 2, 7)
    assert [x[:2] for x in leaves(lg)] == [(star, a["name"])]


def test_blue_moon_is_rare_and_has_a_reason(lg, monkeypatch):
    assert max(ro.MOON_PLAYER, ro.MOON_TEAM, ro.MOON_PRO) <= 0.0001
    monkeypatch.setattr(ro, "MOON_PLAYER", 1.0)
    ro.orgless_weekly(lg, 2, 7)
    assert leaves(lg) and all("personal reasons" in x[2] for x in leaves(lg))


def event(lg, scores, month=2):
    """One event's games with the scores given: {handle: score}; everyone else 50."""
    lg.scores.games = [g for g in lg.scores.games if g["month"] != month]
    for t in lg.teams[REG] + lg.orgless[REG]:
        for h in lg.roster(t):
            lg.scores.games.append({"handle": h, "team": t["name"], "event": "Cup", "region": REG, "month": month,
                                    "score": scores.get(h, 50.0), "weight": 1.0})


def moves(lg, s, places=None):
    ro.struggling_moves(lg, s, lg.scores, 2, {REG: "Cup"}, (), {REG: places or {}})


def test_pro_swap_needs_a_struggling_player_and_form_beats_rating(played, lg, monkeypatch):
    monkeypatch.setattr(ro, "SWAP_ONCE", 1.0)
    monkeypatch.setattr(ro, "STANDOUT", 0.0)
    event(lg, {})
    before = {t["name"]: dict(t["starters"]) for t in lg.teams[REG]}
    moves(lg, played.season)
    assert {t["name"]: t["starters"] for t in lg.teams[REG]} == before            # nobody struggled: no moves
    t = lg.teams[REG][0]
    pos, bad = next((p, h) for p, h in t["starters"].items() if h)
    best = max(p["overall"] for p in ro.candidates(lg, REG, pos))
    lg.players[bad]["overall"] = best + 4.0                                       # rated better than anyone free
    event(lg, {bad: 28.0})
    top = copy.deepcopy(lg)
    moves(top, played.season, {t["name"]: "4th"})
    assert top.teams[REG][0]["starters"][pos] == bad                              # a top 4 team changes nothing
    moves(lg, played.season)
    new = t["starters"][pos]
    assert new != bad and lg.players[new]["overall"] > best + 4.0 - 5.0
    if t["sub"] == bad:
        ro.lineup_rule(lg, t, 2)
        assert t["starters"][pos] == new                                          # his rating doesn't put him straight back
    assert any("Struggling: averaged 28.0 at Cup" in e["reason"] for e in lg.log)


def test_two_bad_events_in_a_row_double_it(played, lg, monkeypatch):
    monkeypatch.setattr(ro, "SWAP_ONCE", 0.0)
    monkeypatch.setattr(ro, "SWAP_TWICE", 1.0)
    monkeypatch.setattr(ro, "STANDOUT", 0.0)
    t = lg.teams[REG][0]
    bad = next(h for h in t["starters"].values() if h and any(
        p["overall"] > lg.players[h]["overall"] - 5 for p in ro.candidates(lg, REG, lg.players[h]["pos"])))
    event(lg, {bad: 28.0})
    lg.scores.games += [dict(g, month=1, event=next(e["event"] for e in lg.history if e.get("region") == REG and e["month"] == 1),
                             score=30.0) for g in lg.scores.games if g["month"] == 2 and g["handle"] == bad]
    for g in lg.scores.games:
        if g["month"] == 1 and g["handle"] == bad:
            g["score"] = 30.0
    moves(lg, played.season)
    assert bad not in t["starters"].values()


def test_a_standout_must_outscore_the_starter(played, lg, monkeypatch):
    monkeypatch.setattr(ro, "STANDOUT", 1.0)
    event(lg, {})                                                                 # everyone level: nobody is signed
    moves(lg, played.season)
    assert not [e for e in lg.log if e["kind"] == "sign"]


def test_two_players_go_back_once(lg):
    t = lg.orgless[REG][0]
    h = lg.roster(t)[1]
    pos = lg.players[h]["pos"]
    ro.leave_orgless(lg, t, h, 4, "Walked away from the team")
    new = t["starters"][pos]
    assert new != h
    assert ro.undo_walks(lg, (h,)) == [(h, t["name"], new)]
    assert t["starters"][pos] == h and not lg.log and ro.undo_walks(lg, (h,)) == []


def test_a_running_season_gets_its_bvt_scores(played, capsys):
    from tools.o2_season import refresh_walks
    y = copy.copy(played)
    y.league = copy.deepcopy(played.league)
    for b in y.league.scores.bvt:
        del b["score"]
    refresh_walks(y)
    assert all(0 <= b["score"] <= 100 for b in y.league.scores.bvt)
    assert "0 missing" in capsys.readouterr().out


def test_a_dropped_player_waits_until_next_month(lg):
    a, b = lg.orgless[REG][:2]
    h = next(h for h in lg.roster(a) if sum(p["pos"] == lg.players[h]["pos"] for p in lg.free(REG)) >= 1)
    pos = lg.players[h]["pos"]
    lg.players[h]["overall"] = 99.0                                               # the best free player by far
    ro.leave_orgless(lg, a, h, 2, "Dropped after averaging 19.3 over the last 4 games")
    r = ro.rng(1, "test")
    for _ in range(40):
        b["starters"][pos] = None
        lg.fill_orgless(b, REG, r, month=2)
        assert b["starters"][pos] not in (None, h)
    seen = set()
    for _ in range(40):                                                           # next month he can be signed again
        b["starters"][pos] = None
        lg.fill_orgless(b, REG, r, month=3)
        seen.add(b["starters"][pos])
    assert h in seen
    b["starters"][pos] = None                                                     # nobody else free: he can be signed
    others = [p["handle"] for p in lg.free(REG) if p["pos"] == pos and p["handle"] != h]
    lg.fill_orgless(b, REG, r, month=2, exclude=others)
    assert b["starters"][pos] == h


def test_a_seat_lost_after_the_event_waits_for_the_teams_future(lg, monkeypatch):
    """Dan, Dec 28 (Spring Masters): Nowhere joined Team Sign Us and was cut the same day; SuNiu joined Nerf Jungle as it
    broke up. After an event the seat stays open until the team's month is decided; then a team that stays fills it."""
    t = next(t for r in lg.orgless for t in lg.orgless[r])
    h = next(iter(t["starters"].values()))
    pos = lg.players[h]["pos"]
    lg.hold_seats = True
    ro.leave_orgless(lg, t, h, 4, "Signed by a pro team")
    assert t["starters"][pos] is None and not [e for e in lg.log if e["kind"] == "orgless-join"]
    lg.hold_seats = False
    monkeypatch.setattr(ro, "break_up_chance", lambda rec, lost: 0.0)
    monkeypatch.setattr(ro, "ORGLESS_CORE", {k: 0.0 for k in ro.ORGLESS_CORE})
    ro.orgless_monthly(lg, 4)
    assert t["starters"][pos] and t["starters"][pos] != h
    ro.leave_orgless(lg, t, t["starters"][pos], 4, "Stand-in for a pro team")      # between events: filled at once
    assert t["starters"][pos]
