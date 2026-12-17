"""Torvar (phase 2, Dec 13): Rage and every move against the Hero Roster."""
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


def test_torvar_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None,) * 4)
    assert (t.max_hp, t.damage, t.attack_speed, t.range) == (745, 60, 0.625, 3.5)  # 1.0.6 (Dan, Dec 17): 3.5 m
    level(w, t, 16)
    assert math.isclose(t.max_hp, 745 + 15 * 85)   # Dec 16 2nd round (Dan)


def test_rage_follows_lost_health_attack_speed_and_healing(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None,) * 4)
    t.data = dict(t.data, health_regen=0.0)
    base = w.eff_attack_speed(t)
    t.hp = 0.6 * t.max_hp                                            # 40% lost: 40 Rage
    assert math.isclose(w.rage(t), 40.0) and math.isclose(w.eff_attack_speed(t), base * (1 + 0.12))
    tr = trooper(w, "B", (102.0, 220.0))
    tr.hp = tr.max_hp = 10 ** 5
    w.order_attack(t.uid, tr.uid)
    h0 = t.hp
    run(w, 0.1)
    assert math.isclose(t.hp - h0, 0.0012 * 40 * lost(tr), rel_tol=0.02)   # 0.12% of damage per Rage


def test_headlong_leaps_lands_and_frenzies(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (106.0, 221.0), dummy=True)
    cast(w, t, 0, point=(106.0, 220.0))
    run(w, 0.8)
    assert math.isclose(t.pos[0], 106.0, abs_tol=0.05)
    assert math.isclose(lost(v), (75 + 0.6 * t.damage) * keep(w, v))
    assert math.isclose(w.rage(t), 20.0)                             # +20 Rage for hitting a Hero
    run(w, 4.1)
    assert math.isclose(w.rage(t), 0.0)


def test_whirling_axe_hits_around_him_and_heals_per_enemy(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None, 0, None, None))
    t.data = dict(t.data, health_regen=0.0)
    a = hero(w, "B", "Captain", (103.0, 220.0), dummy=True)
    tr = trooper(w, "B", (98.0, 222.0))
    t.hp = 0.5 * t.max_hp
    h0 = t.hp
    cast(w, t, 1)
    run(w, 0.3)
    dmg = 65 + 0.5 * t.damage   # Dec 16 2nd round (Dan)
    assert math.isclose(lost(a), dmg * keep(w, a)) and math.isclose(lost(tr), dmg * 1.5)
    assert t.hp - h0 > 2 * (15 + 0.3 * 50) - 1                       # 2 hit, Rage about 50


def test_longhaul_chain_recast_launch_and_cooldown_rules(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, t, 2, point=(110.0, 220.0))
    run(w, 0.8)
    assert math.isclose(lost(v), (50 + 0.45 * t.damage) * keep(w, v)) and w.chains
    assert t.ab[2]["cd_until"] == float("inf")                       # no cooldown while the chain holds
    h0 = v.hp
    assert w.order_cast(t.uid, 2, recast=True)
    run(w, 0.5)
    assert dist2(t.pos, v.pos) <= 1.6 and math.isclose(h0 - v.hp, (55 + 0.75 * t.damage) * keep(w, v))
    assert math.isclose(w.rage(t), 15.0, abs_tol=0.5) and not w.chains
    assert math.isclose(t.ab[2]["cd_until"] - w.t, 18 - 0.5, abs_tol=0.11)


def test_longhaul_miss_costs_half_and_distance_breaks_it(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None, None, 0, None))
    cast(w, t, 2, point=(112.0, 220.0))
    run(w, 1.0)
    assert math.isclose(t.ab[2]["cd_until"] - w.t, 9.0, abs_tol=0.6)
    w2 = arena(gm, nav)
    t2 = hero(w2, "A", "Torvar", (100.0, 220.0), tiers=(None, None, 0, None))
    v2 = hero(w2, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w2, t2, 2, point=(110.0, 220.0))
    run(w2, 0.8)
    v2.pos = (124.0, 220.0)                                          # past 13 m (at least 3 m past where it landed)
    run(w2, 0.2)
    assert not w2.chains and t2.ab[2]["cd_until"] < float("inf")


def test_warpath_floor_cleave_and_slow_immunity(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Warden", (102.0, 220.0), dummy=True)
    side = hero(w, "B", "Captain", (103.0, 222.0), dummy=True)        # within 3 m of the target
    v.hp = v.max_hp = side.hp = side.max_hp = 10 ** 5
    cast(w, t, 3)
    run(w, 0.1)
    assert math.isclose(w.rage(t), 50.0)
    w.cc(t, "slow", 0.5, 3.0, v)
    w._apply_cc()
    assert math.isclose(w.eff_speed(t), t.speed)                     # ignores slows
    w.order_attack(t.uid, v.uid)
    run(w, 0.2)
    assert math.isclose(lost(side), 0.4 * t.damage * keep(w, side))


def test_torvar_ai_launches_onto_a_chained_hero(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    t = hero(w, "A", "Torvar", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, t, 2, point=(110.0, 220.0))
    run(w, 0.8)
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(t)
    assert not w.chains and t.motion is not None


def dist2(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])
