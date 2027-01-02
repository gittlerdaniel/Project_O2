"""Uma (phase 3, Dec 14): stats and every move against the Hero Roster, with
Dan's Dec 14 calls: Thick Hide counts basic attacks and ability hits but not damage-over-time ticks; Stampede turns
47.3 degrees a second and reaches full power at 42.7 m."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, ev


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def hit(w, src, tgt, amt=10.0, basic=True, ability=None):
    w.dmg_q.append({"src": src, "tgt": tgt, "amt": amt, "type": "pure", "basic": basic, "ability": ability,
                    "heal_frac": 0.0})
    w._resolve({})


def test_uma_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (815, 64, 0.64, 3.5)   # 1.0.8 (Dan, Dec 18): 815 (+87), still 2,120 at 16;  # 1.0.6 (Dan, Dec 17): 0.64, 3.5 m
    level(w, u, 16)
    assert math.isclose(u.max_hp, 2120)


def test_uma_is_in_the_draft_as_a_tank():
    from o2.draft import pools, built_heroes
    assert "Uma" in built_heroes() and "Uma" in pools()["Tank"]


def test_thick_hide_stacks_on_hits_not_on_ticks_and_falls_off(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (100.0, 220.0), tiers=(0, None, None, None))
    f = hero(w, "B", "Captain", (102.0, 220.0), dummy=True)
    base = w.resist(u, "ad")
    for _ in range(3):
        hit(w, f, u)                                      # three basic attacks: three stacks
    assert u.hide["n"] == 3
    assert math.isclose(1 - w.resist(u, "ad"), (1 - base) * (1 - 0.03))
    for _ in range(4):
        hit(w, f, u, basic=False, ability="Burn")         # a burn ticking in one tick: one stack, not four
    assert u.hide["n"] == 4
    for _ in range(10):
        hit(w, f, u)
    assert u.hide["n"] == 6                               # most stacks: 6 at base (2nd round Dec 16)
    run(w, 5.1)
    assert w.hide_resist(u) == 0.0                        # all fall off 5 s after the last hit (1.0.8)


def test_hoofquake_shields_damages_and_grounds(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (100.0, 220.0), tiers=(None, 0, None, None))
    f = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    far = hero(w, "B", "Diplomat", (108.0, 220.0), dummy=True)
    cast(w, u, 1)
    run(w, 0.5)
    assert math.isclose(sum(b[0] for b in u.barriers), 100 + 0.15 * u.damage)                         # 1.0.6: 15% AD
    assert math.isclose(lost(f), (70 + 0.45 * u.damage) * (1 - w.resist(f, "ad")), rel_tol=1e-6)   # 1.0.7 (Dan, Dec 17): 70
    assert w._has(f, "ground") and lost(far) == 0.0       # 6 m radius at base


def test_bull_rush_drags_the_first_hero_2_m_past_her(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (100.0, 200.0), tiers=(None, None, 0, None))
    f = hero(w, "B", "Captain", (100.0, 203.0), dummy=True)
    g = hero(w, "B", "Diplomat", (100.0, 205.0), dummy=True)
    cast(w, u, 2, point=(100.0, 230.0))
    run(w, 1.0)
    assert math.isclose(u.pos[1], 208.0, abs_tol=0.05)    # 8 m charge
    assert math.isclose(f.pos[1], 210.0, abs_tol=0.05)    # carried, lands 2 m past her
    assert math.isclose(g.pos[1], 205.0, abs_tol=0.05)    # only the first at base
    assert math.isclose(lost(f), (75 + 0.30 * u.damage) * (1 - w.resist(f, "ad")), rel_tol=1e-6)   # Dan, Dec 17: the hit
    assert lost(g) == 0.0                                  # not caught: no damage


def _wall_lane(w):
    """A spot 6 m from a wall and the direction straight at it, from the map's own walls."""
    for a, b in w.map.walls:
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 6:
            continue
        n = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)
        for s in (1, -1):
            start = (mid[0] + n[0] * s * 6, mid[1] + n[1] * s * 6)
            foe = (mid[0] + n[0] * s * 4, mid[1] + n[1] * s * 4)
            if w.nav.walkable_line(start, foe) and 0 < start[0] < w.map.W and 0 < start[1] < w.map.H:
                return start, foe, mid
    raise AssertionError("no wall found")


def test_bull_rush_into_a_wall_slams_and_stuns(gm, nav):
    w = arena(gm, nav)
    start, foe, mid = _wall_lane(w)
    u = hero(w, "A", "Uma", start, tiers=(None, None, 0, None))
    f = hero(w, "B", "Captain", foe, dummy=True)
    cast(w, u, 2, point=mid)
    run(w, 0.8)
    assert ev(w, "wall_slam") and math.isclose(lost(f), 2 * (75 + 0.30 * u.damage) * (1 - w.resist(f, "ad")), rel_tol=1e-6)   # hit + wall (Dec 17)
    assert w.stunned(f) or any(e["e"] == "stun" and e["name"] == f.name for e in w.log)


def test_stampede_runs_hits_harder_the_farther_she_ran_and_cant_be_stopped(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (176.0, 150.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Captain", (176.0, 175.0), dummy=True)
    cast(w, u, 3, point=f.pos, target=f.uid)
    run(w, 0.3)
    w.cc(u, "stun", 1, 2.0, f)                            # no crowd control stops her once she is running
    run(w, 6.0)
    e = ev(w, "stampede_hit")
    assert e and e[0]["why"] == "hero" and f.name in e[0]["hit"]
    k = min(1.0, e[0]["run"] / 42.7)
    want = (125 + 125 * k) + (0.50 + 0.40 * k) * u.damage
    assert 20.0 < e[0]["run"] < 25.0 and math.isclose(e[0]["mult"], k, abs_tol=3e-3)
    assert math.isclose(lost(f), want * (1 - w.resist(f, "ad")), rel_tol=1e-3)
    assert any(x["e"] == "knockup" and x["name"] == f.name for x in w.log)


def test_stampede_turns_at_most_47_3_degrees_a_second(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (176.0, 150.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Captain", (196.0, 150.0), dummy=True)          # straight to her right
    cast(w, u, 3, point=(176.0, 170.0), target=f.uid)              # but she starts running up the map
    run(w, 0.1)
    d0 = u.stampede["dir"]
    run(w, 1.0)
    d1 = u.stampede["dir"]
    turned = math.degrees(math.acos(max(-1.0, min(1.0, d0[0] * d1[0] + d0[1] * d1[1]))))
    assert 40.0 < turned <= 47.3 * 1.0 + 0.5


def test_stampede_stops_at_the_edge_of_the_map(gm, nav):
    """Dan, Jan 2 (1.4): she ran off the map in 14 of 1,600 test games."""
    w = arena(gm, nav)
    u = hero(w, "A", "Uma", (176.0, 12.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Captain", (176.0, 2.0), dummy=True)
    cast(w, u, 3, point=f.pos, target=f.uid)
    f.pos = (176.0, 200.0)                                 # he is gone: she keeps running down the map at first
    f.alive, f.respawn_at = False, 9999.0
    for _ in range(70):
        run(w, 0.1)
        assert w.map.in_bounds(u.pos)
    assert any(e["why"] == "wall" for e in ev(w, "stampede_hit"))
