"""Kairon (phase 1, Dec 13): stats and every move against the Hero Roster."""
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


def test_kairon_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None,) * 4)
    assert (k.max_hp, k.damage, k.attack_speed, k.range) == (605, 49, 0.625, 11.5)
    level(w, k, 16)
    assert math.isclose(k.max_hp, 605 + 15 * 79)


def test_broad_stroke_wide_band_and_two_charges_at_t3(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(0, None, None, None))
    a = hero(w, "B", "Captain", (110.0, 222.5), dummy=True)            # 2.5 m off the line: inside the 6 m band
    b = hero(w, "B", "Diplomat", (110.0, 224.0), dummy=True)            # 4 m off: outside
    cast(w, k, 0, point=(120.0, 220.0))
    run(w, 0.3)
    assert math.isclose(lost(a), (25 + 0.2 * w.spirit(k)) * keep(w, a)) and lost(b) == 0
    w2 = arena(gm, nav)
    k2 = hero(w2, "A", "Kairon", (100.0, 220.0), tiers=(3, None, None, None))
    cast(w2, k2, 0, point=(120.0, 220.0))
    run(w2, 0.3)
    cast(w2, k2, 0, point=(120.0, 220.0))                            # a second charge right away
    run(w2, 0.3)
    assert not w2.order_cast(k2.uid, 0, point=(120.0, 220.0))


def test_inkblot_full_on_the_first_enemy_half_around_and_disarms(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Mara", (106.0, 220.0), dummy=True)
    near = hero(w, "B", "Diplomat", (107.5, 221.5), dummy=True)          # within 3 m of the impact
    cast(w, k, 1, point=(110.0, 220.0))
    run(w, 0.8)
    full = 70 + 0.5 * w.spirit(k)                                      # 1.0.E (Dan, Dec 17)
    assert math.isclose(lost(v), full * keep(w, v)) and math.isclose(lost(near), full * 0.5 * keep(w, near))
    assert w._has(v, "disarm") and w._has(near, "disarm") and not w.can_attack(v)


def test_wet_paint_hurts_and_shreds_whoever_crosses_once(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    cast(w, k, 2, point=(108.0, 220.0))                               # a wall across his aim, 8 m at x = 108
    run(w, 0.3)
    assert lost(v) == 0
    k0 = keep(w, v)
    w.order_move(v.uid, (114.0, 220.0))                               # walks through it
    run(w, 1.5)
    assert math.isclose(lost(v), (40 + 0.25 * w.spirit(k)) * k0, rel_tol=1e-6)
    assert w._has(v, "shred")
    h0 = v.hp
    w.order_move(v.uid, (104.0, 220.0))                               # back through: once per enemy per cast
    run(w, 1.5)
    assert math.isclose(v.hp, h0, abs_tol=0.5)


def test_portrait_paint_heals_an_ally_or_hurts_an_enemy(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Warden", (108.0, 220.0))
    m.data = dict(m.data, health_regen=0.0)
    m.hp = 300.0
    cast(w, k, 3, target=m.uid)
    run(w, 1.0)
    assert math.isclose(m.hp - 300.0, (40 + 0.15 * w.spirit(k)) * 1.0, rel_tol=0.05)
    assert math.isclose(w.eff_speed(m), m.speed * 1.25)
    w2 = arena(gm, nav)
    k2 = hero(w2, "A", "Kairon", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w2, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w2, k2, 3, target=v.uid)
    run(w2, 1.0)
    assert math.isclose(lost(v), (40 + 0.15 * w2.spirit(k2)) * keep(w2, v), rel_tol=0.05)
    assert math.isclose(w2.eff_speed(v), v.speed * 0.75) and w2._st(v, "slow")[0][3].get("ult")


def test_portrait_paint_breaks_on_silence_or_distance(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, k, 3, target=v.uid)
    run(w, 0.3)
    w.cc(k, "silence", 1, 1.0, v)
    w._apply_cc()
    run(w, 0.2)
    h0 = v.hp
    run(w, 1.0)
    assert math.isclose(v.hp, h0)                                     # the painting stopped
    w2 = arena(gm, nav)
    k2 = hero(w2, "A", "Kairon", (100.0, 220.0), tiers=(None, None, None, 0))
    v2 = hero(w2, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w2, k2, 3, target=v2.uid)
    run(w2, 0.3)
    v2.pos = (125.0, 220.0)                                           # past 20 m
    run(w2, 0.2)
    h1 = v2.hp
    run(w2, 1.0)
    assert math.isclose(v2.hp, h1)


def test_portrait_paint_ai_saves_a_low_ally_first(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Warden", (108.0, 220.0))
    f = hero(w, "B", "Captain", (112.0, 220.0))
    m.hp = 0.30 * m.max_hp
    f.hp = 0.30 * f.max_hp
    w.update_vision(force=True)
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(k)
    assert k.cast is not None and k.cast["target"] == m.uid
    w.step()
    assert w.portraits and w.portraits[0]["on"] == m.uid


def test_portrait_paint_ai_pick_off_on_an_isolated_enemy(gm, nav):
    """Dan, Dec 13: in a pick-off, paint the lowest-health enemy even above 50%."""
    from o2.brain import Brain
    w = arena(gm, nav)
    k = hero(w, "A", "Kairon", (100.0, 220.0), tiers=(None, None, None, 0))
    hero(w, "A", "Warden", (106.0, 220.0))
    lone = hero(w, "B", "Captain", (112.0, 220.0))                       # alone, 90% health, an ally of Kairon near it
    lone.hp = 0.90 * lone.max_hp
    w.update_vision(force=True)
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(k)
    assert k.cast is not None and k.cast["target"] == lone.uid
