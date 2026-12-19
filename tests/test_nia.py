"""Nia (phase 3, Dec 15): stats and every move against the Hero Roster.
Dan's Dec 15 call: the AI uses Night Flight for ganks and as an escape (option B), not for travel."""
import collections
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, ev
from tests.test_elowen import trooper, cast


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def test_nia_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (708, 58, 0.65, 11.5)     # 1.0.12 (Dan, Dec 19): 0.65; 1.0.E (Dan, Dec 17): 58 AD; health 708, +77
    level(w, u, 16)
    assert math.isclose(u.max_hp, 708 + 77 * 15) and math.isclose(u.damage, 58 + 3.7 * 15)


def test_nia_drafts_as_jungler_only():
    """1.0.11 (Dan, Dec 19): Nia is a Jungler only; her SDC position and build are gone."""
    from o2.draft import pools, POSITION_BUILDS
    from o2.kits_o2 import SKILL_ORDER_O2
    p = pools()
    assert "Nia" in p["Jungle"] and "Nia" not in p["SDC"]
    assert SKILL_ORDER_O2["Nia"] == [0, 1, 2]
    assert ("Nia", "SDC") not in POSITION_BUILDS


def test_grimstag_drafts_as_tank_only():
    """1.0.11 (Dan, Dec 19): Grimstag is a Tank only; his Jungle position and build are gone."""
    from o2.draft import pools, POSITION_BUILDS
    p = pools()
    assert "Grimstag" in p["Tank"] and "Grimstag" not in p["Jungle"]
    assert ("Grimstag", "Jungle") not in POSITION_BUILDS


def test_scatterquill_hits_on_the_way_out_and_leaves_feathers(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (100.0, 200.0), tiers=(3, None, None, None))   # T3: 5 feathers, 10 on the ground, 5 s
    w.spirit = lambda x: 100.0 if x is u else 0.0
    f = hero(w, "B", "Captain", (100.0, 204.0), dummy=True)        # close in: all 3 feather paths cross it
    cast(w, u, 0, point=(100.0, 210.0))
    run(w, 0.4)
    assert math.isclose(lost(f), 5 * (50 + 30.0) * (1 - w.resist(f, "sd")), rel_tol=1e-6)   # 1.0.7: 30 (+15); 1.0.8: 30% SD at T3
    assert len(u.feathers) == 5 and all(math.isclose(math.dist(q["pos"], (100.0, 200.0)), 10.0) for q in u.feathers)
    assert not w.order_cast(u.uid, 0, point=(100.0, 210.0))            # 4 s cooldown at T3 (3rd round Dec 16)
    run(w, 4.8)
    cast(w, u, 0, point=(100.0, 210.0))
    run(w, 0.4)
    assert len(u.feathers) == 10                                        # two throws on the ground (10 at most)
    run(w, 3.5)
    assert len([q for q in u.feathers if q["until"] > w.t]) == 10       # 9 s on the ground (Dan, Dec 15)
    run(w, 0.5)
    assert len([q for q in u.feathers if q["until"] > w.t]) == 5        # the first throw's are gone at 9 s


def test_feathercarve_leaps_back_and_pulls_feathers_through_enemies(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (100.0, 200.0), tiers=(0, 0, None, None))
    w.spirit = lambda x: 0.0
    u.feathers = [{"pos": (100.0 + dx, 215.0), "until": 99.0} for dx in (-0.5, 0.0, 0.5)]
    f = hero(w, "B", "Captain", (100.0, 208.0), dummy=True)
    cast(w, u, 1, point=f.pos)
    run(w, 0.5)
    assert u.pos[1] == pytest.approx(196.0)                            # 4 m straight back, away from the aim
    assert math.isclose(lost(f), 3 * 45 * (1 - w.resist(f, "sd")), rel_tol=1e-6)   # Dec 16 3rd round (Dan)
    assert max(s_[0] for s_ in f.st["slow"]) == pytest.approx(0.45)    # 15% a feather
    assert u.feathers == []


def test_night_flight_crosses_walls_and_is_knocked_down_by_heroes(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (60.0, 100.0), tiers=(None, None, 0, None))    # west of the wall at x = 66
    cast(w, u, 2, point=(80.0, 100.0))
    run(w, 0.6)
    assert not w.can_attack(u) and not w.order_cast(u.uid, 2, point=(0.0, 0.0))
    run(w, 3.0)
    assert u.pos[0] > 66.0 and ev(w, "flight_end")[0]["why"] == "arrived"

    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (100.0, 200.0), tiers=(None, None, 2, None))
    f = hero(w, "B", "Captain", (100.0, 260.0), dummy=True)
    m = trooper(w, "B", (101.0, 203.0))
    cast(w, u, 2, point=(100.0, 250.0))
    run(w, 1.0)
    assert u.flight and lost(u) >= 0                                   # a minion's hits don't knock her down
    assert not ev(w, "flight_end")
    w.flight_hits(u, [{"src": f}])                                     # a hit from an enemy Hero
    run(w, 0.1)
    assert ev(w, "flight_end")[0]["why"] == "knocked down"
    assert not any(s_[3].get("from") == "Night Flight" for s_ in u.st.get("attack_speed", []))   # no T2 bonus then


def test_waning_crescent_strikes_one_at_a_time_with_true_damage(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (100.0, 200.0), tiers=(None, None, None, 0))
    w.spirit = lambda x: 0.0
    f = hero(w, "B", "Captain", (100.0, 206.0), dummy=True)
    g = hero(w, "B", "Diplomat", (101.0, 209.0), dummy=True)
    w.dodge_chance = lambda *x: 0.0
    cast(w, u, 3, point=f.pos)
    run(w, 0.15)
    one = 25 + 60 * (1 - w.resist(f, "sd"))                        # 1.0.E: 85 per strike, 25 of it true
    assert math.isclose(lost(f), one, rel_tol=1e-6) and lost(g) > 0    # through every enemy
    assert u.crescent["left"] == 2 and not w.order_cast(u.uid, 3, recast=True, point=f.pos)   # 1 s apart
    run(w, 1.0)
    assert w.order_cast(u.uid, 3, recast=True, point=f.pos)
    run(w, 1.05)
    assert w.order_cast(u.uid, 3, recast=True, point=f.pos)
    run(w, 0.1)
    assert math.isclose(lost(f), 3 * one, rel_tol=1e-6) and u.crescent is None
    assert u.ab[3]["cd_until"] == pytest.approx(w.t + 110, abs=0.15)


def test_nia_ai_flies_to_a_far_gank_target(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Nia", (100.0, 200.0), tiers=(None, None, 0, None))
    f = hero(w, "B", "Captain", (100.0, 235.0), dummy=True)
    hero(w, "A", "Warden", (104.0, 238.0), dummy=True)                   # the laner who gives vision of the target
    br = Brain.__new__(Brain)
    br.w, br.stats, br.state = w, collections.defaultdict(dict), collections.defaultdict(dict)
    br.lanes = {u.uid: "jungle"}
    br.state[u.uid]["gank"] = {"to": f.uid, "start": 0.0, "until": 8.0, "seen": 0.0}
    run(w, 0.1)
    br.decide_jungle(u)
    run(w, 4.0)
    e = ev(w, "flight_end")
    assert e and e[0]["why"] == "arrived" and math.dist(u.pos, f.pos) == pytest.approx(8.0, abs=1.0)


def test_nia_ai_does_not_hop_by_default(gm, nav):
    from o2.brain import Brain
    from o2.world import World
    w = World(gm, nav, waves=False, structures=False, jungle=True)
    u = hero(w, "A", "Nia", (176.0, 30.0), tiers=(None, None, 0, None))
    br = Brain(w, {u.uid: "jungle"})
    while not (br._pick_camp(u) and w._group(br._pick_camp(u)["id"])):
        run(w, 1.0)
    assert math.dist(br._pick_camp(u)["pos"], u.pos) > 40.0
    br.decide_jungle(u)
    run(w, 0.7)
    assert not getattr(u, "flight", None) and not ev(w, "camp_hop")   # Dan, Dec 15: hops off


def test_nia_ai_hops_to_a_far_camp(gm, nav, monkeypatch):
    from o2 import jobs
    from o2.brain import Brain
    from o2.world import World
    monkeypatch.setattr(jobs, "NIA_HOPS", True)                          # the switch, on
    w = World(gm, nav, waves=False, structures=False, jungle=True)
    w.dodging = False
    u = hero(w, "A", "Nia", (176.0, 30.0), tiers=(None, None, 0, None))
    br = Brain(w, {u.uid: "jungle"})
    run(w, 0.1)
    while not (br._pick_camp(u) and w._group(br._pick_camp(u)["id"])):
        run(w, 1.0)                                                     # the camps spawn
    camp = br._pick_camp(u)
    assert camp["team"] == "A" and math.dist(camp["pos"], u.pos) > 40.0
    br.decide_jungle(u)
    run(w, 0.7)
    assert u.flight and ev(w, "camp_hop")
    u.flight = None                                                     # land away from base, with souls to shop:
    u.pos, u.path, u.mode = (60.0, 120.0), [], "idle"                   # no hop, the shop recall comes first
    assert w.at_shop(u) != "base"
    u.ab[2]["cd_until"] = 0.0
    u.souls = 99999.0
    u.build = ["Shadow Cloak"]
    br.decide_jungle(u)
    run(w, 0.7)
    assert not getattr(u, "flight", None) and u.mode == "recall"        # the shop recall comes first (Dec 15 fix)


def test_nia_ai_does_not_hop_to_a_camp_still_respawning(gm, nav, monkeypatch):
    from o2 import jobs
    from o2.brain import Brain
    monkeypatch.setattr(jobs, "NIA_HOPS", True)
    from o2.world import World
    w = World(gm, nav, waves=False, structures=False, jungle=True)
    u = hero(w, "A", "Nia", (176.0, 30.0), tiers=(None, None, 0, None))
    br = Brain(w, {u.uid: "jungle"})
    run(w, 0.1)
    assert not w._group(br._pick_camp(u)["id"])                        # 0:00: nothing is up yet
    br.decide_jungle(u)
    run(w, 0.7)
    assert not getattr(u, "flight", None) and not ev(w, "camp_hop")
