"""Maelyn (phase 1, Dec 13): stats and every move against the Hero Roster."""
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


def test_maelyn_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(None,) * 4)
    assert (m.max_hp, m.damage, m.attack_speed, m.range) == (675, 56, 0.658, 3.5)
    level(w, m, 16)
    assert math.isclose(m.max_hp, 675 + 15 * 92)  # Dec 16 2nd round (Dan)


def test_breach_pushes_away_or_pulls_toward_her(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, m, 0, point=(110.0, 220.0), direction="away")
    run(w, 0.6 + 1.1)
    assert math.isclose(v.pos[0], 114.0, abs_tol=0.05)              # 4 m away from her
    assert math.isclose(lost(v), (55 + 0.6 * w.spirit(m)) * (1 - w.resist(v, "sd")))  # Dec 16 2nd round (Dan)
    w2 = arena(gm, nav)
    m2 = hero(w2, "A", "Maelyn", (100.0, 220.0), tiers=(0, None, None, None))
    v2 = hero(w2, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w2, m2, 0, point=(110.0, 220.0), direction="toward")
    run(w2, 0.6 + 1.1)
    assert math.isclose(v2.pos[0], 106.0, abs_tol=0.05)             # 4 m toward her


def test_breach_direction_choice(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(0, None, None, None))
    carry = hero(w, "A", "Mara", (90.0, 220.0))
    near_carry = hero(w, "B", "Lilith", (93.0, 220.0))
    far = hero(w, "B", "Diplomat", (114.0, 220.0))
    b = Brain.__new__(Brain)
    b.w = w
    assert b.breach_direction(m, near_carry) == "away"             # peel: diving her carry
    assert b.breach_direction(m, far) == "toward"                  # engage: pull it in


def test_rushing_current_damages_then_speeds_allies(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(None, 0, None, None))
    mate = hero(w, "A", "Warden", (104.0, 221.0))
    v = hero(w, "B", "Captain", (108.0, 220.5), dummy=True)
    off = hero(w, "B", "Diplomat", (108.0, 226.0), dummy=True)        # off the 3 m wide line
    cast(w, m, 1, point=(120.0, 220.0))
    run(w, 0.6)
    assert math.isclose(lost(v), (45 + 0.35 * w.spirit(m)) * (1 - w.resist(v, "sd"))) and lost(off) == 0   # 1.0.E: 45 + 35% SD
    assert math.isclose(w.eff_speed(mate), mate.speed * 1.15) and math.isclose(w.eff_speed(m), m.speed * 1.15)   # 1.0.8: +15%
    mate.pos = (104.0, 230.0)                                       # leaves the water
    run(w, 1.2)
    assert math.isclose(w.eff_speed(mate), mate.speed)             # the bonus lingers 1 s
    run(w, 3.0)
    m.pos = (102.0, 220.0)
    run(w, 1.3)
    assert math.isclose(w.eff_speed(m), m.speed)                    # the current is gone after 4 s (+1 s linger)


def test_deluge_slows_and_burns_and_toughens_her_inside(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    r0 = w.resist(m, "ad")
    cast(w, m, 2, point=(103.0, 220.0))
    run(w, 0.6)
    assert math.isclose(w.eff_speed(v), v.speed * 0.70)
    assert math.isclose(1 - w.resist(m, "ad"), (1 - r0) * 0.85)
    h0 = v.hp
    run(w, 1.0)
    assert math.isclose(h0 - v.hp, (30 + 0.2 * w.spirit(m)) * (1 - w.resist(v, "sd")), rel_tol=0.02)
    m.pos = (115.0, 220.0)                                          # she leaves the rain
    run(w, 0.3)
    assert math.isclose(w.resist(m, "ad"), r0)


def test_maelstrom_shell_wraps_then_bursts(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(None, None, None, 0))
    mate = hero(w, "A", "Warden", (108.0, 220.0))
    v = hero(w, "B", "Captain", (113.0, 220.0), dummy=True)
    far = hero(w, "B", "Diplomat", (120.0, 220.0), dummy=True)
    mate.hp = 400.0
    cast(w, m, 3, target=mate.uid)
    run(w, 0.6)
    assert mate.barriers == [] and math.isclose(mate.overhealth[0][0], 200.0)      # 1.3: real health (Dan, Dec 30)
    assert mate.hp >= 600.0 and w.hittable(mate) is not None
    assert math.isclose(w.eff_speed(mate), mate.speed * 1.15)
    run(w, 3.5)
    assert math.isclose(lost(v), (100 + 0.45 * w.spirit(m)) * (1 - w.resist(v, "sd"))) and lost(far) == 0   # 1.0.8: 45% SD
    assert w.stunned(v) and w._st(v, "stun")[0][3].get("ult")
    assert mate.hp > 400.0 + 250 - 5                               # healed (plus regen)
    assert mate.overhealth == []


def test_overhealth_goes_when_it_ends_or_he_dies(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(None, None, None, 0))
    top = u.max_hp
    w.grant_overhealth(u, 200.0, w.t + 1.0)
    assert math.isclose(u.max_hp, top + 200.0) and math.isclose(u.hp, top + 200.0)
    w._refresh_stats(u)                                            # a level or a buy in the middle keeps it
    assert math.isclose(u.max_hp, top + 200.0)
    run(w, 1.2)
    assert math.isclose(u.max_hp, top) and u.hp <= top


def test_maelstrom_shell_ai_picks_the_ally_among_enemies(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    m = hero(w, "A", "Maelyn", (100.0, 220.0), tiers=(None, None, None, 0))
    diver = hero(w, "A", "Warden", (110.0, 220.0))
    hero(w, "B", "Captain", (113.0, 220.0))
    hero(w, "B", "Diplomat", (112.0, 223.0))
    b = Brain.__new__(Brain)
    b.w = w
    import collections
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(m)
    assert m.cast is not None and m.cast["target"] == diver.uid
