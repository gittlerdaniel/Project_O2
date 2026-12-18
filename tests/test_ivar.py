"""Ivar (phase 1, Dec 13): stats and every move against the Hero Roster."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, trooper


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


def test_ivar_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(None,) * 4)
    assert (i.max_hp, i.damage, i.attack_speed, i.range) == (675, 63, 0.66, 11.0)   # 1.0.8 (Dan, Dec 18): 0.66, 11 m;   # Dan, Dec 15 (health 675, +79)
    level(w, i, 16)
    assert math.isclose(i.max_hp, 675 + 15 * 79)


def test_gloaming_fades_in_hides_and_comes_out_hitting_harder(gm, nav):
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Warden", (108.0, 220.0), dummy=True)
    cast(w, i, 0)
    run(w, 0.5)
    assert not w.invisible(i)                                        # 1 s fade-in
    run(w, 0.7)
    assert w.invisible(i) and math.isclose(w.eff_speed(i), i.speed * 1.10)
    v.pos = (102.0, 220.0)                                            # within 3 m: seen
    assert not w.invisible(i)
    v.pos = (108.0, 220.0)
    assert w.invisible(i)
    w.order_attack(i.uid, v.uid)
    run(w, 0.3)
    assert not getattr(i, "invis", None)                              # attacking ends the hide
    assert w._has(i, "dmg_out") and math.isclose(w.eff_speed(i), i.speed)
    h0 = v.hp
    i.cd = 0.0
    run(w, 0.1)
    assert math.isclose(h0 - v.hp, i.damage * 1.15 * keep(w, v))


def test_gloaming_resets_when_a_hero_he_hit_dies_within_5_s(gm, nav):
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Warden", (104.0, 220.0))
    cast(w, i, 0)
    run(w, 0.1)
    v.hero_hits[i.uid] = w.t - 3.0
    w.on_takedown(i, v)
    assert i.ab[0]["cd_until"] == round(w.t, 6)


def test_barbed_bolt_slows_and_finishes_the_weak_at_t3(gm, nav):
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, i, 1, point=(110.0, 220.0))
    run(w, 0.8)
    assert math.isclose(lost(v), (65 + 0.9 * i.damage) * keep(w, v))  # Dec 16 2nd round (Dan)
    assert math.isclose(w.eff_speed(v), v.speed * 0.75)
    w2 = arena(gm, nav)
    i2 = hero(w2, "A", "Ivar", (100.0, 220.0), tiers=(None, 3, None, None))
    v2 = hero(w2, "B", "Captain", (110.0, 220.0), dummy=True)
    v2.hp = 0.30 * v2.max_hp
    h0 = v2.hp
    cast(w2, i2, 1, point=(110.0, 220.0))
    run(w2, 0.8)
    assert math.isclose(h0 - v2.hp, (100 + 0.9 * i2.damage) * 1.40 * keep(w2, v2))  # Dec 16 2nd round (Dan)


def test_murk_flask_nearsights_enemies_and_speeds_him(gm, nav):
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (102.0, 222.0), dummy=True)
    mate = hero(w, "A", "Warden", (101.0, 219.0))
    cast(w, i, 2, point=(101.0, 220.0))
    run(w, 0.4)
    assert w.nearsighted(v) and not w.nearsighted(i) and not w.nearsighted(mate)
    assert math.isclose(w.eff_speed(i), i.speed * 1.15)
    hit = (30 + 0.15 * i.damage) * (1 - w.resist(v, "ad"))          # 2nd round Dec 16 (Dan): once, when it lands
    assert math.isclose(lost(v), hit) and mate.hp == mate.max_hp
    run(w, 2.0)
    assert math.isclose(lost(v), hit)                                # not per second


def test_murk_flask_hits_npcs_for_170_percent(gm, nav):
    """1.0.E (Dan, Dec 17): the landing hit does 170% to every NPC, Heroes and structures unchanged."""
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (102.0, 222.0), dummy=True)
    tr = trooper(w, "B", (100.0, 221.0))
    cast(w, i, 2, point=(101.0, 220.0))
    run(w, 0.4)
    base = 30 + 0.15 * i.damage
    assert math.isclose(lost(v), base * (1 - w.resist(v, "ad")))
    assert math.isclose(lost(tr), base * 1.7 * (1 - w.resist(tr, "ad")))


def test_nailstorm_harder_longer_piercing_attacks_without_ending_the_hide(gm, nav):
    w = arena(gm, nav)
    i = hero(w, "A", "Ivar", (100.0, 220.0), tiers=(0, None, None, 0))
    v = hero(w, "B", "Warden", (106.0, 220.0), dummy=True)
    behind = hero(w, "B", "Captain", (109.0, 220.2), dummy=True)        # in the line behind v
    cast(w, i, 0)
    run(w, 1.2)
    assert w.invisible(i)
    cast(w, i, 3)
    run(w, 0.1)
    assert getattr(i, "invis", None)                                   # casting Nailstorm keeps him hidden
    assert math.isclose(w.eff_range(i), 14.5)            # 1.0.E: +3.5 m (1.0.8: 11 m base)
    w.order_attack(i.uid, v.uid)
    run(w, 0.3)
    hit = (i.damage + 25) * 1.15                                       # Gloaming's bonus applies too
    assert math.isclose(lost(v), hit * keep(w, v))
    assert math.isclose(lost(behind), (i.damage + 25) * 0.70 * 1.15 * keep(w, behind))
