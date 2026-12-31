"""Szaro (Year 1 Summer drop, Dec 16): stats and every move against the Hero Roster, with Dan's Dec 16 calls:
Fang Bullets pierces a 1 m line; Pinpoint has a 0.25 s cast and can be dodged; the AI casts Scout's Edge as a fight
reset and as an escape over walls. Locked until patch 1.3."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, ev, trooper

WALL_A, WALL_B = (153.0, 336.0), (163.0, 336.0)       # 10 m apart, open ground, a wall between (100+ m around)


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_szaro_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range, u.speed) == (580, 58, 0.67, 12.0, 7.0)   # 1.0.14: 580; 1.0.15: 0.67
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1930)       # 1.0.14: +90 per level


def test_szaro_is_locked_until_released():
    from o2.draft import built_heroes
    assert "Szaro" not in built_heroes()


def test_fang_bullets_pierce_the_line_and_barb(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (100.0, 206.0), dummy=True)
    behind = hero(w, "B", "Diplomat", (100.3, 210.0), dummy=True)          # in the 1 m line, inside his 12 m
    off = hero(w, "B", "Peace", (101.5, 210.0), dummy=True)                # 1.5 m off the line
    cast(w, u, 0)
    w.order_attack(u.uid, v.uid)
    run(w, 1.0)                                                            # one attack (0.68/s)
    run(w, 2.5)                                                            # barbs run out
    assert lost(off) == 0
    one = u.damage
    n = 2 * (lost(v) - lost(behind)) / one                                 # barbs are the same on both
    assert n >= 1 and abs(n - round(n)) < 0.01                             # behind took exactly half of each attack
    assert lost(behind) > n * 0.5 * one                                    # ...plus its barb


def test_pinpoint_roots_the_first_hero_through_troopers(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(None, 0, None, None))
    t = trooper(w, "B", (100.0, 203.0))                                    # doesn't block
    v = hero(w, "B", "Captain", (100.0, 207.0), dummy=True)               # 1.0.14: 8 m reach at base
    cast(w, u, 1, point=(100.0, 215.0))
    run(w, 0.4)
    assert math.isclose(lost(v), 70 + 0.65 * u.damage, rel_tol=1e-6)
    assert w._has(v, "root") and t.hp == t.max_hp


def test_shed_skin_frees_him_while_stunned_but_not_from_ultimates(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(None, None, 2, None))
    e = hero(w, "B", "Captain", (100.0, 205.0), dummy=True)
    w.cc(u, "stun", 1, 2.0, e)
    w.cc(u, "root", 1, 2.0, e, {"ult": True})                             # from an ultimate: stays
    run(w, 0.1)
    assert w.stunned(u)
    cast(w, u, 2)
    run(w, 0.1)
    assert not w.stunned(u) and w._has(u, "root") and w._has(u, "move_pct")
    assert math.isclose(sum(b[0] for b in u.barriers), 95 + 0.20 * u.damage)     # T2 barrier (1.0.14)


def test_shed_skin_cannot_beat_a_knockup(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(None, None, 0, None))
    e = hero(w, "B", "Captain", (100.0, 205.0), dummy=True)
    w.cc(u, "knockup", 1, 1.0, e)
    run(w, 0.1)
    assert not w.order_cast(u.uid, 2)


def test_scouts_edge_walks_over_walls_and_resets(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", WALL_A, tiers=(0, 0, 0, 0))
    cast(w, u, 0)
    run(w, 0.1)
    assert w.t < u.ab[0]["cd_until"]
    cast(w, u, 3)
    run(w, 0.1)
    assert u.ab[0]["cd_until"] <= w.t + 1e-9                               # reset
    assert math.isclose(w.eff_range(u), 14.0)                              # 1.0.15: +2 m
    w.order_move(u.uid, WALL_B)
    run(w, 2.0)                                                            # 10 m at 7 m/s, straight over the wall
    assert math.dist(u.pos, WALL_B) < 0.5


def test_scouts_edge_ends_on_open_ground(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", WALL_A, tiers=(None, None, None, 0))
    cast(w, u, 3)
    run(w, 0.1)
    mid = ((WALL_A[0] + WALL_B[0]) / 2, WALL_A[1])
    u.pos = next(((WALL_A[0] + k * 0.25, WALL_A[1]) for k in range(41)
                  if not gm.clear_of_walls((WALL_A[0] + k * 0.25, WALL_A[1]), 0.5)), mid)
    run(w, 8.0)
    assert not w._has(u, "edge") and gm.clear_of_walls(u.pos, 0.5)


def test_ai_shed_skin_breaks_a_stun(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(None, None, 0, None))
    e = hero(w, "B", "Captain", (100.0, 206.0), dummy=True)
    b = Brain(w, {u.uid: "mid", e.uid: "mid"})
    run(w, 0.1)
    w.cc(u, "stun", 1, 2.0, e)
    run(w, 0.1)
    b._szaro_upkeep(u)
    run(w, 0.1)
    assert ev(w, "shed_skin") and not w.stunned(u)


def test_ai_scouts_edge_as_a_fight_reset(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(0, 0, 0, 0))
    e = hero(w, "B", "Captain", (100.0, 210.0), dummy=True)
    b = Brain(w, {u.uid: "mid", e.uid: "mid"})
    run(w, 0.1)
    b._szaro_upkeep(u)
    assert not ev(w, "scouts_edge")                                         # nothing on cooldown yet
    u.ab[0]["cd_until"] = u.ab[1]["cd_until"] = w.t + 5.0
    b._szaro_upkeep(u)
    run(w, 0.1)
    assert ev(w, "scouts_edge") and u.ab[0]["cd_until"] <= w.t + 1e-9


def test_scouts_edge_13_numbers(gm, nav):                                   # 1.3 (Dan, Dec 31)
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (100.0, 200.0), tiers=(None, None, None, 2))
    sp, rate = w.eff_speed(u), w.eff_attack_speed(u)
    cast(w, u, 3)
    run(w, 0.1)
    assert math.isclose(w.eff_range(u), 16.0)                                # +2 m, +2 m more from T2
    assert math.isclose(w.eff_attack_speed(u) - rate, 0.10 * u.attack_speed, rel_tol=1e-6)     # level 1: +10%
    w2 = arena(gm, nav)
    u2 = hero(w2, "A", "Szaro", (100.0, 200.0), tiers=(None, None, None, 0))
    level(w2, u2, 16)
    rate2 = w2.eff_attack_speed(u2)
    cast(w2, u2, 3)
    run(w2, 0.1)
    assert math.isclose(w2.eff_attack_speed(u2) - rate2, 0.40 * u2.attack_speed, rel_tol=1e-6)  # +2% per level


def _chased(gm, nav, spot, foe, hp):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", spot, tiers=(0, 0, 0, 0))
    e = hero(w, "B", "Captain", foe, dummy=True)
    b = Brain(w, {u.uid: "mid", e.uid: "mid"})
    run(w, 0.1)
    b.state[u.uid]["fight"] = {"call": "retreat"}
    u.hp = hp * u.max_hp
    b._szaro_upkeep(u)
    return w, u, e, b


def test_ai_scouts_edge_runs_over_a_wall_when_chased(gm, nav):              # 1.3 (Dan, Dec 31)
    foe = (WALL_A[0] - 4.0, WALL_A[1])
    w, u, e, b = _chased(gm, nav, WALL_A, foe, 0.45)
    p = getattr(u, "edge_run", None)
    assert p is not None and not nav.walkable_line(WALL_A, p)
    for _ in range(25):
        b._edge_run(u)
        w.step()
    assert math.dist(u.pos, p) <= 1.5 and u.edge_run is None                # across


def test_ai_scouts_edge_is_kept_while_healthy(gm, nav):
    w, u, e, b = _chased(gm, nav, WALL_A, (WALL_A[0] - 4.0, WALL_A[1]), 0.90)
    u.ab[0]["cd_until"] = u.ab[1]["cd_until"] = w.t + 5.0
    b._szaro_upkeep(u)
    assert not getattr(u, "cast", None) and not ev(w, "scouts_edge")        # retreating but healthy: not spent on a reset


def test_on_a_wall_he_sees_both_sides_and_is_seen(gm, nav):                 # 1.3 (Dan, Dec 31)
    w = arena(gm, nav)
    u = hero(w, "A", "Szaro", (WALL_A[0] - 4.0, WALL_A[1]), tiers=(None, None, None, 0))
    e = hero(w, "B", "Captain", (WALL_B[0] + 3.0, WALL_B[1]), dummy=True)
    w.update_vision(force=True)
    assert not w.sees("A", e) and not w.sees("B", u)                        # a wall between them
    cast(w, u, 3)
    run(w, 0.1)
    w.update_vision(force=True)
    assert not w.on_wall(u) and not w.sees("A", e)                          # the ultimate alone doesn't see through
    u.pos = (_wall_x(gm), WALL_A[1])
    w.update_vision(force=True)
    assert w.on_wall(u) and w.sees("A", e) and w.sees("B", u)


def _wall_x(gm):
    return next(a[0] for a, b in gm.walls if a[0] == b[0] and WALL_A[0] < a[0] < WALL_B[0]
                and min(a[1], b[1]) <= WALL_A[1] <= max(a[1], b[1]))


def _hunt(gm, nav, skillv, vpos):
    from o2.brain import Brain
    w = arena(gm, nav)
    x = _wall_x(gm)
    u = hero(w, "A", "Szaro", (x - 6.0, WALL_A[1]), tiers=(0, 0, 0, 2))
    u.skills = dict(u.skills or {}, positioning=skillv)
    v = hero(w, "B", "Captain", vpos, dummy=True)
    b = Brain(w, {u.uid: "mid", v.uid: "mid"})
    cast(w, u, 3)
    run(w, 0.1)
    b.state[u.uid]["fight"] = {"call": "fight", "target": v.uid, "start": v.pos, "ratio": 2.0}
    return w, u, v, b


def test_ai_fights_from_the_wall(gm, nav):
    x = _wall_x(gm)
    w, u, v, b = _hunt(gm, nav, 98, (x - 4.0, WALL_A[1] - 6.0))
    u.wall_plan = 99.0
    w.order_attack(u.uid, v.uid)
    for _ in range(40):
        b._wall_walk(u)
        w.step()
    assert w.on_wall(u) and lost(v) > 0                                     # up on it and still attacking


def test_only_good_players_use_the_walls(gm, nav):
    w, u, v, b = _hunt(gm, nav, 75, (100.0, 200.0))
    def share(s):
        u.skills["positioning"] = s
        n = 0
        for k in range(400):
            u.edge_at = float(k)
            n += b.uses_walls(u)
        return n / 400
    assert share(98) > 0.88 and 0.52 < share(75) < 0.72 and share(45) < 0.30
