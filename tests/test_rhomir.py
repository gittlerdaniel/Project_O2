"""Rhomir (phase 2, Dec 13): stats and every move against the Hero Roster."""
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
    return 1 - w.resist(v, "sd")


def test_rhomir_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rhomir", (100.0, 220.0), tiers=(None,) * 4)
    assert (r.max_hp, r.damage, r.attack_speed, r.range) == (684, 54, 0.668, 11.5)   # 1.0.10: 54 AD   # 1.0.8 (Dan, Dec 18): 684;  # Dec 16 3rd round (Dan)
    level(w, r, 16)
    assert math.isclose(r.max_hp, 684 + 15 * 75)   # Dec 16 3rd round (Dan)


def test_grand_salvo_five_missiles_one_after_another(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rhomir", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, r, 0, point=(110.0, 220.0))
    run(w, 0.6)
    one = (60 + 0.25 * w.spirit(r)) * keep(w, v)              # 1.0.6 (Dan, Dec 17): 60 + 25% SD
    assert 0 < lost(v) < 5 * one                                       # they land one at a time (1.0.E: 5)
    run(w, 0.6)
    assert math.isclose(lost(v), 5 * one)


def test_forcecage_slows_whoever_crosses_the_edge_not_allies(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rhomir", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    mate = hero(w, "A", "Warden", (110.0, 222.0))
    cast(w, r, 1, point=(110.0, 220.0))
    run(w, 0.9)                                                         # risen around them
    assert not w._has(v, "slow")
    v.pos, mate.pos = (117.0, 220.0), (117.0, 222.0)                    # both walk out through the ring
    run(w, 0.2)
    assert math.isclose(w.eff_speed(v), v.speed * 0.4) and not w._has(mate, "slow")


def test_shove_off_damage_knockback_and_attack_speed_slow(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rhomir", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Diplomat", (103.0, 220.0), dummy=True)
    as0 = w.eff_attack_speed(v)
    cast(w, r, 2)
    run(w, 1.0)
    assert math.isclose(lost(v), (70 + 0.3 * w.spirit(r)) * keep(w, v))   # Dec 15: 70
    assert math.isclose(v.pos[0], 107.0, abs_tol=0.05)
    assert math.isclose(w.eff_attack_speed(v), as0 * 0.70)


def test_change_of_scenery_swaps_locks_both_and_heals_from_damage_taken(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rhomir", (100.0, 220.0), tiers=(None, None, None, 0))
    r.data = dict(r.data, health_regen=0.0)
    v = hero(w, "B", "Captain", (112.0, 220.0), dummy=True)
    w.deal(v, r, 300.0, "pure")                                       # more than the 265 heal (1.0.9), so max health does not cap it
    w._resolve({})
    hp0 = r.hp
    cast(w, r, 3, target=v.uid)
    run(w, 0.3)
    assert r.pos == (112.0, 220.0) and v.pos == (100.0, 220.0)
    assert w.stunned(r) and w.stunned(v)
    assert math.isclose(r.hp - hp0, 175 + 0.30 * 300, rel_tol=1e-6)   # 1.0.9: 175 flat
    assert math.isclose(lost(v), (110 + 0.30 * w.spirit(r)) * keep(w, v))  # Dec 16 2nd round (Dan)
    run(w, 1.0)
    assert not w.stunned(r) and not w.stunned(v)


def test_change_of_scenery_ai_drops_an_enemy_carry_into_his_team(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    r = hero(w, "A", "Rhomir", (100.0, 220.0), tiers=(None, None, None, 0))
    hero(w, "A", "Warden", (102.0, 220.0))
    hero(w, "A", "Yago", (98.0, 222.0))
    carry = hero(w, "B", "Mara", (112.0, 220.0))
    w.update_vision(force=True)
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(r)
    assert r.cast is not None and r.cast["target"] == carry.uid
