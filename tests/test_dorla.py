"""Dorla (phase 2, Dec 13): stats and every move against the Hero Roster export (data/dragnarok_heroes.json)."""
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


def test_dorla_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    d = hero(w, "A", "Dorla", (100.0, 220.0), tiers=(None,) * 4)
    assert (d.max_hp, d.damage, d.attack_speed, d.range) == (645, 53, 0.681, 11.5)
    level(w, d, 16)
    assert math.isclose(d.max_hp, 1800)


def test_rot_bloom_poisons_cuts_healing_and_infests(gm, nav):
    w = arena(gm, nav)
    d = hero(w, "A", "Dorla", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    cast(w, d, 0, target=v.uid)
    run(w, 6.5)
    assert math.isclose(lost(v), 6 * (15 + 0.10 * w.spirit(d)) * (1 - w.resist(v, "sd")), rel_tol=0.03)
    assert w.infested_by(v, d)


def test_rot_bloom_cuts_healing(gm, nav):
    w = arena(gm, nav)
    d = hero(w, "A", "Dorla", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    cast(w, d, 0, target=v.uid)
    run(w, 0.4)
    assert math.isclose(w.heal_mult(v), 0.70)


def test_sporecoat_shield_regen_and_infests_the_ally(gm, nav):
    w = arena(gm, nav)
    d = hero(w, "A", "Dorla", (100.0, 220.0), tiers=(None, 0, None, None))
    m = hero(w, "A", "Mara", (105.0, 220.0))
    cast(w, d, 1, target=m.uid)
    run(w, 0.4)
    assert math.isclose(sum(b[0] for b in m.barriers), 60 + 0.45 * w.spirit(d))
    assert math.isclose(w._st(m, "regen")[0][0], 4 + 0.05 * w.spirit(d)) and w.infested_by(m, d)


def test_puffball_arms_bursts_slows_reveals_and_has_charges(gm, nav):
    w = arena(gm, nav)
    d = hero(w, "A", "Dorla", (100.0, 220.0), tiers=(None, None, 0, None))
    cast(w, d, 2, point=(106.0, 220.0))
    assert not w.order_cast(d.uid, 2, point=(106.0, 224.0))           # 1 s between placements
    run(w, 1.0)
    cast(w, d, 2, point=(106.0, 224.0))
    assert d.ab[2]["charges"] == 0
    run(w, 1.5)
    v = hero(w, "B", "Captain", (106.5, 220.0), dummy=True)
    run(w, 0.3)
    assert math.isclose(w.eff_speed(v), v.speed * 0.7) and w.infested_by(v, d) and w._has(v, "revealed")
    run(w, 4.2)
    assert math.isclose(lost(v), 4 * (10 + 0.05 * w.spirit(d)) * (1 - w.resist(v, "sd")), rel_tol=0.06)


def test_infestation_bursts_enemies_heals_allies_and_splashes(gm, nav):
    w = arena(gm, nav)
    d = hero(w, "A", "Dorla", (100.0, 220.0), tiers=(0, 0, None, 0))
    m = hero(w, "A", "Mara", (104.0, 220.0))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    v2 = hero(w, "B", "Diplomat", (109.5, 220.0), dummy=True)          # not Infested, 1.5 m from v
    cast(w, d, 0, target=v.uid)
    run(w, 0.4)
    cast(w, d, 1, target=m.uid)
    run(w, 0.4)
    m.hp = 300.0
    v.dots = []
    hp_v, hp_v2 = v.hp, v2.hp
    k_v, k_v2 = 1 - w.resist(v, "sd"), 1 - w.resist(v2, "sd")
    cast(w, d, 3)
    run(w, 0.65)
    dmg = 120 + 0.7 * w.spirit(d)
    assert math.isclose(hp_v - v.hp, dmg * k_v, rel_tol=0.02)
    assert math.isclose(hp_v2 - v2.hp, 0.5 * dmg * k_v2, rel_tol=0.02)
    assert m.hp >= 300.0 + 100 + 0.6 * w.spirit(d) - 1e-6 and not w.infested_by(v, d)
    run(w, 0.2)
    assert any(s[3].get("from") == "Infestation" for s in w._st(v, "shred"))
