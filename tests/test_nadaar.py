"""Nadaar (phase 2, Dec 13): stats and every move against the Hero Roster."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_nadaar_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    n = hero(w, "A", "Nadaar", (100.0, 220.0), tiers=(None,) * 4)
    assert (n.max_hp, n.damage, n.attack_speed, n.range) == (707, 63, 0.638, 3.0) # 1.0.E (Dan, Dec 17): 707
    level(w, n, 16)
    assert math.isclose(n.max_hp, 2027)                                  # 707 + 15 x 88


def test_iron_scales_barrier_and_thorns_outlast_the_barrier(gm, nav):
    w = arena(gm, nav)
    n = hero(w, "A", "Nadaar", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (102.0, 220.0), dummy=True)
    cast(w, n, 0)
    run(w, 0.4)
    assert math.isclose(sum(b[0] for b in n.barriers), 85 + 0.5 * w.spirit(n)) # Dec 16 (Dan)
    n.barriers = []                                                   # broken: thorns still run
    w.dmg_q.append({"src": v, "tgt": n, "amt": 30.0, "type": "ad", "basic": True, "ability": None, "heal_frac": 0.0})
    w._resolve({})
    run(w, 0.2)
    assert math.isclose(lost(v), (20 + 0.25 * n.damage) * (1 - w.resist(v, "ad")))


def test_warding_bond_takes_a_share_and_bursts_with_what_he_stored(gm, nav):
    w = arena(gm, nav)
    n = hero(w, "A", "Nadaar", (100.0, 220.0), tiers=(None, 0, None, None))
    mate = hero(w, "A", "Mara", (104.0, 220.0))
    foe = hero(w, "B", "Captain", (103.0, 222.0), dummy=True)
    cast(w, n, 1)
    run(w, 0.4)
    hp_m, hp_n = mate.hp, n.hp
    w.dmg_q.append({"src": foe, "tgt": mate, "amt": 100.0, "type": "pure", "basic": False, "ability": "x",
                    "heal_frac": 0.0})
    w._resolve({})
    assert math.isclose(hp_m - mate.hp, 70.0) and math.isclose(hp_n - n.hp, 30.0)
    foe_hp = foe.hp
    run(w, 4.0)
    burst = (70 + 0.4 * w.spirit(n) + 0.30 * 30.0) # Dec 16 (Dan) * (1 - w.resist(foe, "sd"))
    assert math.isclose(foe_hp - foe.hp, burst)


def test_quelling_roar_weakens_and_slows_enemy_heroes(gm, nav):
    w = arena(gm, nav)
    n = hero(w, "A", "Nadaar", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    cast(w, n, 2)
    run(w, 0.5)
    assert math.isclose(w.eff_speed(v), v.speed * 0.8) and math.isclose(w._st(v, "weaken")[0][0], 0.12)
    assert math.isclose(lost(v), (35 + 0.15 * w.spirit(n)) * (1 - w.resist(v, "sd")))   # Dec 16 (Dan): now deals damage


def test_draconic_dominion_leashes_and_steals(gm, nav):
    w = arena(gm, nav)
    n = hero(w, "A", "Nadaar", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Mara", (106.0, 220.0), dummy=True)
    ad_v, ad_n, r_v = v.damage, n.damage, w.resist(v, "ad")
    cast(w, n, 3, target=v.uid)
    run(w, 0.7)
    assert math.isclose(v.damage, ad_v * 0.85) and math.isclose(n.damage, ad_n + 0.15 * ad_v)
    assert math.isclose(w.resist(v, "ad"), max(0.0, r_v - 0.15))
    v.pos = (120.0, 220.0)                                             # tries to walk off
    run(w, 0.1)
    assert dist2(v.pos, n.pos) <= 7.0 + 1e-6
    run(w, 5.0)
    assert math.isclose(v.damage, ad_v) and math.isclose(n.damage, ad_n)


def dist2(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])
