"""Thalia (phase 1, Dec 13): stats and every move against the Hero Roster."""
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


def test_thalia_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Thalia", (100.0, 220.0), tiers=(None,) * 4)
    assert (t.max_hp, t.damage, t.attack_speed, t.range) == (660, 60, 0.67, 10.5) # 1.0.E (Dan, Dec 17): 60 AD, 10.5 m
    level(w, t, 16)
    assert math.isclose(t.max_hp, 660 + 15 * 82)


def test_rune_shot_charges_while_walking_and_pierces_the_line(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Thalia", (100.0, 220.0), tiers=(0, None, None, None))
    tr = trooper(w, "B", (105.0, 220.0))
    v = hero(w, "B", "Captain", (110.0, 220.3), dummy=True)
    off = hero(w, "B", "Diplomat", (110.0, 223.0), dummy=True)
    cast(w, t, 0, point=(120.0, 220.0))
    assert w.can_move(t) and math.isclose(w.eff_speed(t), t.speed * 0.6)   # walks at -40% through the charge-up
    run(w, 0.8)
    dmg = 45 + 0.8 * t.damage   # Dec 16 3rd round (Dan)
    assert lost(tr) > 0 and math.isclose(lost(v), dmg * (1 - w.resist(v, "ad"))) and lost(off) == 0


def test_trailblazer_stacks_and_reveals_a_strip(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Thalia", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Warden", (104.0, 220.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    base = w.eff_attack_speed(t)
    w.order_attack(t.uid, v.uid)
    run(w, 12.0)
    assert math.isclose(w.eff_attack_speed(t), base * (1 + 0.10) / 1.0, rel_tol=1e-6)   # 5 stacks x 2%
    w.order_hold(t.uid)
    v.pos = (300.0, 300.0)
    run(w, 3.1)
    assert math.isclose(w.eff_attack_speed(t), base)                         # gone 3 s after her last attack
    spy = hero(w, "B", "Captain", (100.0, 160.0), dummy=True)                  # 60 m away, out of sight
    w.update_vision(force=True)
    assert not w.sees("A", spy)
    cast(w, t, 1, point=(100.0, 150.0))
    run(w, 0.3)
    assert w.sees("A", spy)
    run(w, 4.5)
    w.update_vision(force=True)
    assert not w.sees("A", spy)                                              # 4 s


def test_wild_gallop_speed_ad_and_reset_on_takedown(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Thalia", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Warden", (104.0, 220.0))
    ad0 = t.damage
    cast(w, t, 2)
    run(w, 0.1)
    assert math.isclose(w.eff_speed(t), t.speed * 1.30) and math.isclose(t.damage, ad0 + 10)
    assert t.ab[2]["cd_until"] > w.t
    w.on_takedown(t, v)
    assert t.ab[2]["cd_until"] == round(w.t, 6)                              # any kill or assist resets it
    run(w, 4.0)
    assert math.isclose(t.damage, ad0)


def test_rootbreaker_three_lines_hit_each_enemy_once(gm, nav):
    w = arena(gm, nav)
    t = hero(w, "A", "Thalia", (100.0, 220.0), tiers=(None, None, None, 0))
    close = hero(w, "B", "Warden", (102.0, 220.0), dummy=True)               # all three lines touch it up close
    side = hero(w, "B", "Captain", (100.0 + 10 * math.cos(math.radians(15)), 220.0 + 10 * math.sin(math.radians(15))),
                dummy=True)                                                  # on the outer line
    gap = hero(w, "B", "Diplomat", (100.0 + 10 * math.cos(math.radians(7.5)), 220.0 + 10 * math.sin(math.radians(7.5))),
               dummy=True)                                                   # between two lines at range
    cast(w, t, 3, point=(112.0, 220.0))
    run(w, 0.6)
    dmg = 80 + 0.7 * t.damage  # 1.0.9 (Dan, Dec 18): 80
    assert math.isclose(lost(close), dmg * (1 - w.resist(close, "ad")))
    assert math.isclose(lost(side), dmg * (1 - w.resist(side, "ad"))) and w._has(side, "root")
    assert lost(gap) == 0 and not w._has(gap, "root")
