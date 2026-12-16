"""Zhari (phase 3, Dec 15): stats and every move against the Hero Roster, with
Dan's Dec 15 calls: Boarding Swing goes the way she casts (Akshan's rule) at 14.7 m/s and its hook catches walls or
structures (option B); each Ricochet bounce does 25% less than the hit before it."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import World
from tests.test_phase4 import arena, hero, lost, run, level, ev
from tests.test_elowen import trooper, cast


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def test_zhari_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (706, 66, 0.656, 11.5)  # Dec 16 2nd round (Dan)
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1846)   # 706 + 15 x 76 # Dec 16 2nd round (Dan)


def test_zhari_drafts_as_adc():
    from o2.draft import pools
    from o2.kits_o2 import SKILL_ORDER_O2
    assert "Zhari" in pools()["ADC"]
    assert SKILL_ORDER_O2["Zhari"] == [2, 1, 0]


def test_hogtie_flies_past_minions_to_the_first_hero_and_roots(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 200.0), tiers=(None, 0, None, None))
    m = trooper(w, "B", (100.0, 204.0))
    f = hero(w, "B", "Captain", (100.0, 208.0), dummy=True)
    g = hero(w, "B", "Diplomat", (100.0, 210.0), dummy=True)
    cast(w, u, 1, point=(100.0, 212.0))
    run(w, 0.8)
    assert lost(m) == 0 and lost(g) == 0
    assert math.isclose(lost(f), (30 + 0.5 * u.damage) * (1 - w.resist(f, "ad")), rel_tol=1e-6)
    assert w._has(f, "root")
    run(w, 1.5)
    assert not w._has(f, "root")                                      # 1.5 s at base


def test_ricochet_bounces_with_falloff_and_returns_to_a_lone_enemy(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 200.0), tiers=(None, None, 0, None))
    m1 = trooper(w, "B", (100.0, 206.0))
    m2 = trooper(w, "B", (102.0, 206.0))
    m1.hp = m1.max_hp = m2.hp = m2.max_hp = 5000.0
    cast(w, u, 2, point=(100.0, 210.0))
    run(w, 1.5)
    base = 70 + 0.6 * u.damage   # Dec 16 2nd round (Dan)
    k = 1 - w.resist(m1, "ad")
    # 4 hits: m1, m2, m1, m2 at 100%, 80%, 64%, 51.2% (20% falloff, 2nd round Dec 16)
    assert math.isclose(lost(m1), base * (1 + 0.8 ** 2) * k, rel_tol=1e-6)   # 20% falloff per bounce
    assert math.isclose(lost(m2), base * (0.8 + 0.8 ** 3) * k, rel_tol=1e-6)

    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 200.0), tiers=(None, None, 0, None))
    m = trooper(w, "B", (100.0, 206.0))
    m.hp = m.max_hp = 5000.0
    cast(w, u, 2, point=(100.0, 210.0))
    run(w, 1.5)
    assert math.isclose(lost(m), base * (1 + 0.8 + 0.8 ** 2 + 0.8 ** 3) * (1 - w.resist(m, "ad")), rel_tol=1e-6)   # 20% falloff (2nd round Dec 16)


def test_ricochet_t3_can_bounce_off_zhari(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 200.0), tiers=(None, None, 3, None))
    m = trooper(w, "B", (100.0, 203.0))
    m.hp = m.max_hp = 5000.0
    hp0 = u.hp
    cast(w, u, 2, point=(100.0, 210.0))
    run(w, 2.0)
    hits = ev(w, "ricochet")[0]["hits"]
    assert hits[1] == "Zhari" and len(hits) == 6 and u.hp == hp0      # 5 bounces at T2+, the first back to her


def test_cannonade_sweeps_the_lane_and_silences_heroes(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 200.0), tiers=(None, None, None, 0))
    near = hero(w, "B", "Captain", (100.0, 211.0), dummy=True)       # 1 m into the lane
    far = hero(w, "B", "Diplomat", (101.0, 228.0), dummy=True)       # 18 m in, 1 m off the middle
    out = hero(w, "B", "Warden", (105.0, 215.0), dummy=True)         # 5 m to the side (the lane is 6 m wide)
    cast(w, u, 3, point=(100.0, 210.0), direction=(0.0, 1.0))
    run(w, 0.65)                                                      # 0.5 s wind-up (Dan, Dec 15)
    dmg = 190 + 0.75 * u.damage
    assert math.isclose(lost(near), dmg * (1 - w.resist(near, "ad")), rel_tol=1e-6) and w._has(near, "silence")
    assert lost(far) == 0                                             # the far end lands later
    run(w, 1.0)
    assert lost(far) > 0 and w._has(far, "silence") and lost(out) == 0
    assert lost(near) == pytest.approx(dmg * (1 - w.resist(near, "ad")))   # once each


def _wall_setup(gm, nav, tiers=(0, None, None, None)):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (77.0, 100.0), tiers=tiers)            # 11 m east of the wall at x = 66
    f = hero(w, "B", "Captain", (82.0, 110.0), dummy=True)
    return w, u, f


def test_boarding_swing_hooks_a_wall_swings_shoots_and_dismounts(gm, nav):
    w, u, f = _wall_setup(gm, nav, tiers=(3, None, None, None))
    cast(w, u, 0, point=(60.0, 100.0))
    run(w, 0.15)
    assert u.swing["stage"] == "prep" and ev(w, "swing_hook")[0]["on"] == "wall"
    assert w.order_cast(u.uid, 0, recast=True, point=(77.0, 106.0))   # toward +y: counter-clockwise here
    p0 = u.pos
    run(w, 0.6)
    assert u.swing["stage"] == "swing" and ev(w, "swing")[0]["sense"] == "ccw"
    r = math.hypot(u.pos[0] - u.swing["pivot"][0], u.pos[1] - u.swing["pivot"][1])
    assert math.isclose(r, u.swing["r"], rel_tol=1e-6) and u.pos[1] > p0[1]
    assert w.order_cast(u.uid, 0, recast=True, point=(82.0, 110.0))   # 0.5 s in: dismount
    run(w, 0.5)
    e = ev(w, "swing_end")[0]
    assert e["why"] == "dismount" and e["shots"] >= 3
    per = 30 + 0.10 * u.damage   # Dec 16 2nd round (Dan)
    assert math.isclose(lost(f), e["shots"] * per * (1 - w.resist(f, "ad")), rel_tol=1e-6)
    assert sum(b[0] for b in u.barriers) > 0                                           # T3 landing shield
    assert u.ab[0]["cd_until"] == pytest.approx(e["t"] + 14, abs=0.11)    # the cooldown starts when it ends (T2+: 14 s)


def test_boarding_swing_runs_out_after_1_5_s_or_stops_on_a_stun(gm, nav):
    w, u, f = _wall_setup(gm, nav)
    cast(w, u, 0, point=(60.0, 100.0))
    run(w, 0.15)
    w.order_cast(u.uid, 0, recast=True, point=(77.0, 106.0))
    run(w, 1.7)
    assert ev(w, "swing_end")[0]["why"] in ("time", "wall", "hero") and u.swing is None
    assert not u.barriers                                          # no shield below T3

    w, u, f = _wall_setup(gm, nav)
    cast(w, u, 0, point=(60.0, 100.0))
    run(w, 0.15)
    w.order_cast(u.uid, 0, recast=True, point=(77.0, 106.0))
    run(w, 0.3)
    w.cc(u, "stun", 1, 1.0, f)
    run(w, 0.2)
    assert ev(w, "swing_end")[0]["why"] == "knocked down"


def test_boarding_swing_miss_costs_half_and_structures_catch(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Zhari", (100.0, 220.0), tiers=(0, None, None, None))
    cast(w, u, 0, point=(100.0, 240.0))                               # nothing within 12 m
    run(w, 0.15)
    assert ev(w, "swing_miss") and u.ab[0]["cd_until"] == pytest.approx(9.0, abs=0.11)

    w = World(gm, nav, waves=False, structures=True, jungle=False)
    w.dodging = False
    s = next(x for x in w.units.values() if x.kind == "structure" and x.team == "A")
    u = hero(w, "A", "Zhari", (s.pos[0] + 9.0, s.pos[1]), tiers=(0, None, None, None))
    cast(w, u, 0, point=s.pos)
    run(w, 0.15)
    assert ev(w, "swing_hook")[0]["on"] == "structure" and u.swing["pivot"] == s.pos


def test_zhari_ai_uses_the_swing_near_a_wall(gm, nav):
    import collections
    from o2.brain import Brain
    w, u, f = _wall_setup(gm, nav, tiers=(0, None, None, None))
    br = Brain.__new__(Brain)
    br.w = w
    br.stats = collections.defaultdict(dict)
    run(w, 0.1)                                                       # vision updates on a tick
    br.o2_upkeep(u)
    run(w, 0.15)
    assert u.swing is not None and u.swing["stage"] == "prep"
    br.o2_upkeep(u)
    run(w, 0.15)
    assert u.swing["stage"] == "swing"
    for _ in range(20):
        br.o2_upkeep(u)
        run(w, 0.1)
    assert ev(w, "swing_end") and lost(f) > 0
