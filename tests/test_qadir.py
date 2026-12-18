"""Qadir (phase 2, Dec 13): stats and every move against the Hero Roster."""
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


def test_qadir_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(None,) * 4)
    assert (q.max_hp, q.damage, q.attack_speed, q.range) == (670, 58, 0.658, 10.5)   # 1.0.7 (Dan, Dec 17): 670   # Dec 15: range 10.5
    level(w, q, 16)
    assert math.isclose(q.max_hp, 1840)   # 1.0.7 (Dan, Dec 17): 670 + 15 x 78


def test_shooting_stars_arrow_hit_then_stars_scatter_in_the_open(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    cast(w, q, 0, point=(108.0, 220.0))
    run(w, 1.5)
    one = (20 + 0.25 * w.spirit(q)) * (1 - w.resist(v, "sd"))
    assert math.isclose(lost(v), 3 * one)                             # Dec 15: the arrow plus at most 2 of its stars
    assert [e for e in w.log if e["e"] == "stars"]


def test_shooting_stars_stars_hit_a_second_enemy_near_the_burst(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    v2 = hero(w, "B", "Mara", (110.5, 217.5), dummy=True)               # on the diagonal of a star the target didn't take
    cast(w, q, 0, point=(108.0, 220.0))
    run(w, 1.5)
    assert lost(v2) > 0


def test_starlit_chalice_heal_dispel_and_passive(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(None, 0, None, None))
    q.data = dict(q.data, health_regen=0.0)
    foe = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    q.hp = 200.0
    run(w, 1.0)
    assert math.isclose(q.hp - 200.0, 0.004 * q.max_hp * 1.0, rel_tol=0.15)   # passive under 50%
    w.cc(q, "slow", 0.5, 3.0, foe)
    run(w, 0.2)
    hp0 = q.hp
    cast(w, q, 1)
    run(w, 0.1)
    assert not w._has(q, "slow") and q.hp - hp0 >= 80 + 0.3 * w.spirit(q) - 1e-6


def test_starfire_breath_burns_in_the_cone_and_lingers(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (105.0, 220.0), dummy=True)
    cast(w, q, 2, point=v.pos)
    run(w, 1.05)
    per_s = (35 + 0.30 * w.spirit(q)) * (1 - w.resist(v, "sd"))
    assert math.isclose(lost(v), per_s, rel_tol=0.15)
    assert math.isclose(w.eff_speed(q), q.speed * 0.6)
    assert w.order_cast(q.uid, 2, recast=True) and q.channel is None


def test_celestial_blessing_empowers_chalice_with_immunity_and_refunds_if_lapsed(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(None, 0, None, 0))
    foe = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    cast(w, q, 3)
    run(w, 0.1)
    cast(w, q, 1)
    run(w, 0.2)
    hp = q.hp
    w.deal(foe, q, 300.0, "pure")
    w._resolve({})
    assert q.hp == hp
    w2 = arena(gm, nav)
    q2 = hero(w2, "A", "Qadir", (100.0, 220.0), tiers=(None, None, None, 0))
    cast(w2, q2, 3)
    run(w2, 10.5)
    assert math.isclose(q2.ab[3]["cd_until"], 0.1 + 90 - 45, abs_tol=0.11)   # Dec 16: 90 s, half refunded


def test_empowered_stars_fire_three_arrows(gm, nav):
    w = arena(gm, nav)
    q = hero(w, "A", "Qadir", (100.0, 220.0), tiers=(0, None, None, 0))
    cast(w, q, 3)
    run(w, 0.1)
    cast(w, q, 0, point=(110.0, 220.0))
    run(w, 0.4)
    assert [e for e in w.log if e["e"] == "stars"][-1]["arrows"] == 3
