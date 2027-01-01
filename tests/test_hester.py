"""Hester (phase 1, Dec 13): stats and every move against the Hero Roster."""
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


def quiet(u):
    u.data = dict(u.data, health_regen=0.0)
    return u


def test_hester_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Hester", (100.0, 220.0), tiers=(None,) * 4)
    assert (h.max_hp, h.damage, h.attack_speed, h.range) == (605, 49, 0.63, 11.5)   # 1.0.11 (Dan, Dec 19): 0.63; 1.0.E (Dan, Dec 17): 605, +72
    level(w, h, 16)
    assert math.isclose(h.max_hp, 605 + 15 * 72)


def test_bright_tonic_heals_over_time_on_an_ally_or_himself(gm, nav):
    w = arena(gm, nav)
    h = quiet(hero(w, "A", "Hester", (100.0, 220.0), tiers=(0, None, None, None)))
    m = quiet(hero(w, "A", "Warden", (108.0, 220.0)))
    m.hp = 300.0
    cast(w, h, 0, target=m.uid)
    run(w, 0.25 + 4.0)
    assert math.isclose(m.hp - 300.0, (20 + 0.10 * w.spirit(h)) * 4.0, rel_tol=0.03)   # 1.0.10: 20
    w2 = arena(gm, nav)
    h2 = quiet(hero(w2, "A", "Hester", (100.0, 220.0), tiers=(0, None, None, None)))
    h2.hp = 300.0
    cast(w2, h2, 0, target=h2.uid)                                  # himself
    run(w2, 1.0)
    assert h2.hp > 300.0


def test_whetstone_dust_attack_speed_and_ad(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Hester", (100.0, 220.0), tiers=(None, 0, None, None))
    m = hero(w, "A", "Diplomat", (106.0, 220.0))
    as0, ad0 = w.eff_attack_speed(m), m.damage
    cast(w, h, 1, target=m.uid)
    run(w, 0.3)
    assert math.isclose(w.eff_attack_speed(m), as0 * (1.30 / 1.0)) and math.isclose(m.damage, ad0 * 1.10)
    run(w, 4.0)
    assert math.isclose(w.eff_attack_speed(m), as0) and math.isclose(m.damage, ad0)


def test_hardening_powder_shields_allies_and_hurts_enemies(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Hester", (100.0, 220.0), tiers=(None, None, 0, None))
    m = hero(w, "A", "Warden", (107.0, 220.0))
    v = hero(w, "B", "Captain", (109.0, 220.0), dummy=True)
    far = hero(w, "B", "Diplomat", (113.0, 220.0), dummy=True)
    cast(w, h, 2, point=(108.0, 220.0))
    run(w, 0.3)
    assert m.barriers and math.isclose(m.barriers[-1][0], 70 + 0.30 * w.spirit(h))
    assert math.isclose(lost(v), (50 + 0.35 * w.spirit(h)) * (1 - w.resist(v, "sd"))) and lost(far) == 0   # 1.0.10: 50   # 1.0.7 (Dan, Dec 17): 35% SD


def test_quarry_haze_nearsights_everyone_inside_and_burns_enemies(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Hester", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Warden", (104.0, 220.0))
    v = quiet(hero(w, "B", "Captain", (108.0, 220.0), dummy=True))
    out = hero(w, "B", "Diplomat", (125.0, 220.0), dummy=True)        # outside the 12 m cloud
    cast(w, h, 3, point=(106.0, 220.0))
    run(w, 0.6)
    assert w.nearsighted(h) and w.nearsighted(m) and w.nearsighted(v) and not w.nearsighted(out)
    h0 = v.hp
    run(w, 1.0)
    assert math.isclose(h0 - v.hp, (40 + 0.25 * w.spirit(h)) * (1 - w.resist(v, "sd")), rel_tol=0.02)
    assert lost(m) == 0
    run(w, 5.0)
    assert not w.nearsighted(v)                                     # 5 s


def test_hardening_powder_goes_on_a_teammate_under_attack(gm, nav):
    """1.3 (Dan, Dec 30): it had no rule of its own and was only thrown at enemies."""
    from o2.brain import Brain
    w = arena(gm, nav)
    h = hero(w, "A", "Hester", (100.0, 220.0), tiers=(None, None, 0, None))
    mate = hero(w, "A", "Uma", (106.0, 220.0))
    foe = hero(w, "B", "Uma", (109.0, 220.0), dummy=True)
    b = Brain(w, {u.uid: "mid" for u in (h, mate, foe)})
    w.update_vision(force=True)
    b._powder_upkeep(h)
    assert h.cast is None                                          # nobody is being hit
    mate.hp, mate.hero_hits[foe.uid] = 0.8 * mate.max_hp, w.t
    b._powder_upkeep(h)
    run(w, 0.4)
    assert mate.barriers
