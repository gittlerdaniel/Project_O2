"""Miyabi (phase 2, Dec 13): stats and every move against the Hero Roster."""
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


def test_miyabi_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None,) * 4)
    assert (m.max_hp, m.damage, m.attack_speed, m.range) == (685, 62, 0.625, 3.5)  # Dec 16 2nd round (Dan)
    level(w, m, 16)
    assert math.isclose(m.max_hp, 1960)   # 2nd round Dec 16: 685 + 15 x 85


def test_echo_strike_adds_a_second_strike_for_70_percent(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (103.0, 220.0), dummy=True)
    cast(w, m, 0)
    run(w, 0.1)
    w.order_attack(m.uid, v.uid)
    run(w, 0.15)
    assert math.isclose(lost(v), 1.7 * m.damage * (1 - w.resist(v, "ad")))   # 1.0.E (Dan, Dec 17): 70%


def test_stillness_roots_reduces_damage_heals_and_refunds_on_full_channel(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None, 0, None, None))
    m.data = dict(m.data, health_regen=0.0)
    m.hp = 300.0
    cast(w, m, 1)
    run(w, 0.1)
    assert not w.can_move(m) and not w.order_cast(m.uid, 1)
    run(w, 3.1)
    assert math.isclose(m.hp - 300.0, 0.05 * m.max_hp * 3, rel_tol=0.05)   # 1.0.E: 5% per second
    assert math.isclose(m.ab[1]["cd_until"], 20 - 10, abs_tol=0.11) and w.can_move(m)   # 20 s (1.0.8), half refunded


def test_stillness_cancel_forfeits_refund(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None, 0, None, None))
    cast(w, m, 1)
    run(w, 1.0)
    assert w.order_cast(m.uid, 1, recast=True)
    run(w, 3.0)
    assert math.isclose(m.ab[1]["cd_until"], 20, abs_tol=0.11) and w.can_move(m)   # 1.0.8 (Dan, Dec 18): 20 s


def test_flash_draw_charges_to_reach_then_cuts_through(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    v2 = hero(w, "B", "Mara", (108.0, 220.0), dummy=True)
    cast(w, m, 2, point=(108.0, 220.0))
    run(w, 0.1)
    assert math.isclose(w.eff_speed(m), m.speed * 0.4)
    run(w, 1.6)
    dmg = 100 + 0.65 * m.damage   # 1.0.7 (Dan, Dec 17): 100
    assert math.isclose(lost(v), dmg * (1 - w.resist(v, "ad"))) and math.isclose(lost(v2), dmg * (1 - w.resist(v2, "ad")))
    assert m.pos[0] > 107.0


def test_flash_draw_stun_cancels_and_resets_cooldown(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None, None, 0, None))
    foe = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, m, 2, point=(110.0, 220.0))
    run(w, 0.3)
    w.add_status(m, "stun", 1, 0.3, foe)
    run(w, 0.2)
    assert w.draws == [] and m.ab[2]["cd_until"] <= w.t


def test_kitsunebi_overhealth_speed_and_stacking_burn(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (103.0, 220.0), dummy=True)
    cast(w, m, 3)
    run(w, 0.1)
    base = m.max_hp / 1.15                                  # 1.3 (Dan, Dec 30): overhealth is real health, not a barrier
    assert m.barriers == [] and math.isclose(m.overhealth[0][0], 0.15 * base) and math.isclose(m.hp, m.max_hp)
    assert math.isclose(w.eff_speed(m), m.speed * 1.2)
    for _ in range(3):
        w.o2_basic_hit(m, v, {"amt": m.damage})
    burn = [d for d in v.dots if d["name"] == "Kitsunebi"][0]
    assert burn["stacks"] == 3 and math.isclose(burn["dps"], 15)
