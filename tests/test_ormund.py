"""Ormund (phase 2, Dec 13): stats and every move against the Hero Roster."""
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


def d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def test_ormund_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    o = hero(w, "A", "Ormund", (100.0, 220.0), tiers=(None,) * 4)
    assert (o.max_hp, o.damage, o.attack_speed, o.range) == (715, 60, 0.625, 11.5)  # Dec 16 2nd round (Dan)
    level(w, o, 16)
    assert math.isclose(o.max_hp, 2095)   # 715 + 15 x 92 # Dec 16 2nd round (Dan)


def test_overcharge_speed_regen_and_bonus_on_basic_attacks(gm, nav):
    w = arena(gm, nav)
    o = hero(w, "A", "Ormund", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    cast(w, o, 0)
    run(w, 0.2)
    assert math.isclose(w.eff_speed(o), o.speed * 1.2)
    o.hp = 300.0
    hp0 = o.hp
    run(w, 1.0)
    assert o.hp - hp0 >= 0.01 * o.max_hp * 0.95
    entry = {"amt": o.damage}
    w.o2_basic_hit(o, v, entry)
    w._resolve({})
    assert math.isclose(lost(v), (10 + 0.2 * w.spirit(o)) * (1 - w.resist(v, "sd")))


def test_thunderclap_damages_all_but_taunts_heroes_only(gm, nav):
    from tests.test_phase4 import trooper
    w = arena(gm, nav)
    o = hero(w, "A", "Ormund", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Mara", (103.0, 220.0))
    cast(w, o, 1)
    run(w, 0.2)
    assert math.isclose(lost(v), (55 + 0.4 * w.spirit(o)) * (1 - w.resist(v, "sd")), rel_tol=0.01)   # Dec 16 3rd round (Dan)
    assert w.taunter(v) is o and not w.order_cast(v.uid, 0, point=o.pos)


def test_ball_lightning_slows_down_on_first_enemy_and_burns_inside(gm, nav):
    w = arena(gm, nav)
    o = hero(w, "A", "Ormund", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    cast(w, o, 2, point=(114.0, 220.0))
    run(w, 0.6)
    b = w.balls[0]
    assert b["slowed"] and d(b["pos"], v.pos) <= 1.5 + 0.5
    assert math.isclose(w.eff_speed(v), v.speed * 0.7)
    x0 = b["pos"][0]
    run(w, 1.0)
    assert math.isclose(w.balls[0]["pos"][0] - x0, 3.0, abs_tol=0.11)        # crawls at 3 m/s
    assert lost(v) > 0


def test_magnet_pull_drags_and_breaks_when_he_is_stunned(gm, nav):
    w = arena(gm, nav)
    o = hero(w, "A", "Ormund", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Mara", (109.0, 220.0), dummy=True)
    cast(w, o, 3, target=v.uid)
    run(w, 1.05)
    assert math.isclose(v.pos[0], 106.0, abs_tol=0.35)
    assert not w.stunned(v) and w.order_cast(v.uid, 0, point=o.pos)          # dragged, but can still cast
    assert math.isclose(lost(v), (45 + 0.2 * w.spirit(o)) * (1 - w.resist(v, "sd")), rel_tol=0.12)
    w.add_status(o, "stun", 1, 0.5, v)
    run(w, 0.2)
    x = v.pos[0]
    run(w, 0.5)
    assert w.magnets == [] and math.isclose(v.pos[0], x, abs_tol=0.05)
