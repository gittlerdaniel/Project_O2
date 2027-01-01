"""Jiao (phase 2, Dec 13): stats and every move against the Hero Roster."""
import collections
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, trooper, lost, run, level


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def keep(w, v):
    return 1 - w.resist(v, "ad")


def test_jiao_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(None,) * 4)
    assert (j.max_hp, j.damage, j.attack_speed, j.range) == (705, 67, 0.66, 2.6)   # 1.0.8 (Dan, Dec 18): 705
    level(w, j, 16)
    assert math.isclose(j.max_hp, 705 + 15 * 79)


def test_still_point_reach_missing_health_and_root(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (104.2, 220.0), dummy=True)             # 4.2 m: only in reach with Still Point
    v.hp = 0.5 * v.max_hp
    h0 = v.hp
    cast(w, j, 0)
    run(w, 0.1)
    assert math.isclose(w.eff_range(j), 4.5)
    w.order_attack(j.uid, v.uid)
    run(w, 0.1)
    expect = j.damage + 60 + 0.4 * j.damage + 0.08 * (v.max_hp - h0)   # 1.2 (Dan, Dec 28): 35
    assert math.isclose(h0 - v.hp, expect * keep(w, v)) and w._has(v, "root")
    assert math.isclose(w.eff_range(j), 2.6)                          # spent


def test_crane_vault_slows_and_opens_a_dash_only_onto_a_hero(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (107.0, 221.0), dummy=True)
    cast(w, j, 1, point=(106.0, 220.0))
    run(w, 0.7)
    assert lost(v) == 0 and math.isclose(w.eff_speed(v), v.speed * 0.45)     # no landing damage, 55% slow (1.0.7)
    assert w.order_cast(j.uid, 1, recast=True)
    run(w, 0.4)
    assert math.isclose(lost(v), (110 + 0.65 * j.damage) * keep(w, v))   # 1.0.7 (Dan, Dec 17): 110
    w2 = arena(gm, nav)
    j2 = hero(w2, "A", "Jiao", (100.0, 220.0), tiers=(None, 0, None, None))
    trooper(w2, "B", (106.0, 220.0))                                    # only a minion caught: no recast
    cast(w2, j2, 1, point=(106.0, 220.0))
    run(w2, 0.7)
    assert not w2.order_cast(j2.uid, 1, recast=True)


def test_deflection_blocks_hero_and_minion_attacks_then_attack_speed(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(None, None, 0, None))
    j.data = dict(j.data, health_regen=0.0)
    z = hero(w, "B", "Diplomat", (108.0, 220.0))
    w.order_attack(z.uid, j.uid)
    base = w.eff_attack_speed(j)
    cast(w, j, 2)
    run(w, 1.4)
    assert j.hp == j.max_hp                                           # her basic attacks are deflected
    run(w, 0.3)
    assert math.isclose(w.eff_attack_speed(j), base * 1.25)            # after the parry


def test_typhoon_spins_knocks_up_once_burns_and_guards(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(0, None, None, 0))
    v = hero(w, "B", "Captain", (102.0, 220.0), dummy=True)
    r0 = w.resist(j, "ad")
    cast(w, j, 3)
    run(w, 0.1)
    assert w._has(v, "knockup") and w._st(v, "knockup")[0][3].get("ult")
    assert not w.can_attack(j) and not w.order_cast(j.uid, 0)
    assert math.isclose(1 - w.resist(j, "ad"), (1 - r0) * 0.75)
    run(w, 1.0)
    assert math.isclose(lost(v), (65 + 0.25 * j.damage) * 1.1 * keep(w, v), rel_tol=0.05)   # 1.0.7: 65
    run(w, 1.0)
    assert not w._has(v, "knockup")                                    # only the first touch knocks up
    run(w, 1.2)
    assert w.can_attack(j)


def test_jiao_ai_dashes_in_when_the_vault_catches_a_hero(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (107.0, 221.0), dummy=True)
    cast(w, j, 1, point=(106.0, 220.0))
    run(w, 0.7)
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(j)
    assert j.motion is not None and j.vault is None


def test_crane_vault_landing_hurts_only_minions_and_monsters(gm, nav):     # 1.3 (Dan, Dec 31)
    from tests.test_phase4 import trooper
    w = arena(gm, nav)
    j = hero(w, "A", "Jiao", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (107.0, 221.0), dummy=True)
    a, b = trooper(w, "B", (105.0, 221.0)), trooper(w, "B", (106.0, 226.0))   # the second is 6 m away
    a.hp = a.max_hp = 5000.0
    cast(w, j, 1, point=(106.0, 220.0))
    run(w, 0.7)
    assert lost(v) == 0 and lost(b) == 0
    assert lost(a) >= (110 + 0.65 * j.damage) * (1 - w.resist(a, "ad")) - 1e-6
