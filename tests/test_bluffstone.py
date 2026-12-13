"""Bluffstone (phase 1, Dec 13): stats and every move against the Hero Roster export (data/dragnarok_heroes.json)."""
import collections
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


def keep(w, v):
    return 1 - w.resist(v, "sd")


def test_bluffstone_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None,) * 4)
    assert (b.max_hp, b.damage, b.attack_speed, b.range) == (660, 58, 0.66, 11.0)
    level(w, b, 16)
    assert math.isclose(b.max_hp, 660 + 15 * 80)


def test_faultline_hits_twice_a_second_apart(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Krixx", (110.0, 221.5), dummy=True)            # inside the 5 m wide line
    off = hero(w, "B", "Zofia", (110.0, 224.0), dummy=True)
    cast(w, b, 0, point=(120.0, 220.0))
    run(w, 0.5)
    first = (55 + 0.7 * w.spirit(b)) * keep(w, v)
    assert math.isclose(lost(v), first) and lost(off) == 0
    run(w, 1.0)
    assert math.isclose(lost(v), first + (80 + 0.8 * w.spirit(b)) * keep(w, v))


def test_quicksand_pit_slows_then_roots_once_after_lingering(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Krixx", (110.0, 220.0), dummy=True)
    cast(w, b, 1, point=(110.0, 220.0))
    run(w, 0.4)
    assert math.isclose(w.eff_speed(v), v.speed * 0.65) and not w._has(v, "root")
    run(w, 1.5)
    assert w._has(v, "root")                                          # after 1.5 s inside
    run(w, 1.1)
    assert not w._has(v, "root")
    run(w, 0.8)
    assert not w._has(v, "root")                                      # once per enemy per pit


def test_quicksand_timer_resets_on_leaving(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Krixx", (110.0, 220.0), dummy=True)
    cast(w, b, 1, point=(110.0, 220.0))
    run(w, 1.2)                                                       # about 1 s inside
    v.pos = (130.0, 220.0)
    run(w, 0.3)
    v.pos = (110.0, 220.0)
    run(w, 1.0)
    assert not w._has(v, "root")                                      # the clock started again


def test_inner_vessel_untargetable_then_bursts_where_he_went_in(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Krixx", (106.0, 220.0), dummy=True)
    cast(w, b, 2)
    run(w, 0.3)
    assert w.untouchable(b)
    w.deal(v, b, 500.0, "pure")
    w._resolve({})
    assert b.hp == b.max_hp                                           # can't be hit
    run(w, 2.0)
    assert not w.untouchable(b) and b.pos == (100.0, 220.0)
    assert math.isclose(lost(v), (70 + 0.8 * w.spirit(b)) * keep(w, v))


def test_deep_wish_allies_inside_cannot_die(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Manzo", (104.0, 220.0))
    out = hero(w, "A", "Zofia", (120.0, 220.0))
    cast(w, b, 3, point=(104.0, 220.0))
    run(w, 0.6)
    for x in (m, out):
        w.deal(None, x, 10 ** 5, "pure")
    w._resolve({})
    assert m.alive and m.hp == 1.0 and not out.alive
    run(w, 4.3)                                                       # 4 s, plus the last 0.25 s refresh
    w.deal(None, m, 10 ** 5, "pure")
    w._resolve({})
    assert not m.alive                                                # 4 s


def test_deep_wish_t1_heals_inside(gm, nav):
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None, None, None, 1))
    m = hero(w, "A", "Manzo", (104.0, 220.0))
    m.data = dict(m.data, health_regen=0.0)
    m.hp = 300.0
    cast(w, b, 3, point=(104.0, 220.0))
    run(w, 0.5)
    h0 = m.hp
    run(w, 1.0)
    assert math.isclose(m.hp - h0, 0.05 * m.max_hp, rel_tol=0.02)


def test_deep_wish_ai_shelters_a_dying_ally(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    b = hero(w, "A", "Bluffstone", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Manzo", (106.0, 220.0))
    hero(w, "B", "Krixx", (110.0, 220.0))
    m.hp = 0.25 * m.max_hp
    br = Brain.__new__(Brain)
    br.w = w
    br.stats = collections.defaultdict(dict)
    br.o2_upkeep(b)
    assert b.cast is not None and b.cast["point"] == m.pos
