"""Vyx (Year 1 Summer drop, Dec 16): stats and every move against the Hero Roster, with Dan's Dec 16 calls:
Overcast is a small storm of light bolts (1.3); Electrocution channels to full but the AI releases early when the target
is leaving or an enemy gets close; Tailwind's dash is used to clear waves and to trade. Overcast and Perfect Storm
can hit structures. Locked until patch 1.3."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import World
from tests.test_phase4 import arena, hero, lost, run, level, ev


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_vyx_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range, u.speed) == (730, 55, 0.658, 11.0, 7.1)   # 1.0.15: 730
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1855)   # 1.0.15: +75 per level


def test_vyx_is_locked_until_released():
    from o2.draft import built_heroes
    assert "Vyx" not in built_heroes()


def test_overcast_rains_small_bolts_over_a_small_cloud(gm, nav):
    """1.3 rework (Dan, Dec 31): 16 light bolts in a second (24 in 1.5 s at T2) fill a 6 m wide cloud."""
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(0, None, None, None))
    a = u.kit[0]
    pts = w.overcast_points(u, (100.0, 210.0), 0, a)
    assert len(pts) == 16 and len(w.overcast_points(u, (100.0, 210.0), 2, a)) == 24
    assert all(math.dist(p, (100.0, 210.0)) <= 2.2 for p in pts)
    mid = hero(w, "B", "Captain", (100.0, 210.0), dummy=True)
    out = hero(w, "B", "Diplomat", (100.0, 214.0), dummy=True)
    cast(w, u, 0, point=(100.0, 210.0))
    run(w, 1.6)
    n = lost(mid) / (15 + 0.15 * w.spirit(u))
    assert math.isclose(n, round(n), abs_tol=1e-6) and 3 <= round(n) <= 5       # held in it: about 4 bolts
    assert lost(out) == 0.0 and len(ev(w, "overcast_bolt")) == 16


def test_overcast_cannot_be_walked_out_of_from_the_middle(gm, nav):
    for deg in range(0, 360, 30):
        w = arena(gm, nav)
        w.dodging = True                                       # and there's no dodge roll on it
        u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(0, None, None, None))
        f = hero(w, "B", "Captain", (100.0, 210.0))
        cast(w, u, 0, point=(100.0, 210.0))
        run(w, 0.3)                                            # a third of a second to react
        w.order_move(f.uid, (100.0 + 9 * math.cos(math.radians(deg)), 210.0 + 9 * math.sin(math.radians(deg))))
        run(w, 1.3)
        assert lost(f) > 0, deg


def _brain(w):
    import collections
    from o2.brain import Brain
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.state = collections.defaultdict(dict)
    return b


def test_vyx_ai_dash_and_siege(gm, nav, monkeypatch):
    """1.3 (Dan, Dec 31): no dashing into a healthy Hero unless clearly winning; Overcast on the tower they hit."""
    from o2 import jobs
    monkeypatch.setattr(jobs, "right_chance", lambda u: 1.0)
    for ratio, want in ((0.9, False), (1.5, True)):
        w = arena(gm, nav)
        u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(None, None, 0, None))
        hero(w, "B", "Captain", (100.0, 205.0), dummy=True)
        w.update_vision(force=True)
        b = _brain(w)
        b.state[u.uid] = {"fight": {"call": "fight", "ratio": ratio}}
        b._vyx_upkeep(u)
        run(w, 0.1)
        assert (u.motion is not None) is want
    w = World(gm, nav, waves=False, structures=True, jungle=False)
    tower = next(s for s in w.units.values() if s.name == "B-pillar-left")
    u = hero(w, "A", "Vyx", (tower.pos[0], tower.pos[1] - 12.0), tiers=(0, None, None, None))
    w.order_attack(u.uid, tower.uid)
    _brain(w)._vyx_upkeep(u)
    run(w, 1.6)
    assert tower.hp < tower.max_hp and ev(w, "overcast")


def test_overcast_and_perfect_storm_hit_structures(gm, nav):
    w = World(gm, nav, waves=False, structures=True, jungle=False)
    w.dodging = False
    tower = next(s for s in w.units.values() if s.name == "B-pillar-left")
    u = hero(w, "A", "Vyx", (tower.pos[0], tower.pos[1] - 12.0), tiers=(0, None, None, 0))
    cast(w, u, 0, point=tower.pos)
    run(w, 1.4)
    first = tower.max_hp - tower.hp
    assert first > 0
    cast(w, u, 3, point=tower.pos)
    run(w, 1.0)
    assert tower.max_hp - tower.hp > first                     # the stream hits it too


def test_electrocution_grows_with_the_channel(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(None, 0, None, None))
    f = hero(w, "B", "Captain", (100.0, 210.0), dummy=True)
    cast(w, u, 1, point=f.pos)
    run(w, 0.1)
    assert w._has(u, "slow")                                   # slowed 40% while channelling
    run(w, 0.65)
    assert w.order_cast(u.uid, 1, recast=True, point=f.pos)   # released at half channel
    run(w, 0.1)
    charge = [e for e in w.log if e["e"] == "electro"][-1]["charge"]      # about half (the channel starts a tick in)
    assert 0.4 <= charge <= 0.55
    assert math.isclose(lost(f), 80 + 20 * charge + 0.65 * w.spirit(u), abs_tol=0.2)   # 1.0.13: 65% SD
    assert w.stunned(f) and not w._has(u, "slow")


def test_electrocution_fires_by_itself_at_full_channel(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(None, 0, None, None))
    f = hero(w, "B", "Captain", (100.0, 210.0), dummy=True)
    cast(w, u, 1, point=f.pos)
    run(w, 1.8)
    assert math.isclose(lost(f), 100 + 0.65 * w.spirit(u), rel_tol=1e-6)   # 1.0.13: 65% SD
    run(w, 1.0)
    assert w.stunned(f)                                        # 1.25 s at full channel


def test_tailwind_passive_speed_and_momentum(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(None, None, 0, None))
    u.fought_at = w.t                                          # just fought: no momentum yet
    run(w, 0.2)
    assert math.isclose(w.eff_speed(u), 7.1 * 1.03, rel_tol=1e-3)
    run(w, 7.0)                                                # 3 s out of combat, then 4 s to build
    assert w.eff_speed(u) >= 7.1 * (1 + 0.03 + 0.079)
    f = hero(w, "B", "Captain", (103.0, 200.0), dummy=True)
    w.dmg_q.append({"src": f, "tgt": u, "amt": 5.0, "type": "pure", "basic": True, "ability": None, "heal_frac": 0.0})
    w._resolve({})
    run(w, 0.2)
    assert w.eff_speed(u) < 7.1 * 1.04                         # lost on taking damage


def test_tailwind_dash_then_lightning_cone(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(None, None, 0, None))
    f = hero(w, "B", "Captain", (100.0, 205.5), dummy=True)
    cast(w, u, 2, point=(100.0, 210.0))
    run(w, 0.5)                                                # the cone fires the tick after the dash ends
    assert abs(u.pos[1] - 202.5) < 0.1                         # 2.5 m dash
    assert math.isclose(lost(f), 50 + 0.40 * w.spirit(u), rel_tol=1e-6)


def test_perfect_storm_stream_stops_at_the_first_enemy(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vyx", (100.0, 200.0), tiers=(None, None, None, 0))
    front = hero(w, "B", "Captain", (100.0, 205.0), dummy=True)
    back = hero(w, "B", "Diplomat", (100.0, 209.0), dummy=True)
    cast(w, u, 3, point=front.pos)
    run(w, 4.2)
    per = 12 + 0.08 * w.spirit(u)
    assert math.isclose(lost(front), 20 * per, rel_tol=1e-6)  # all 20 bolts on the first in line
    assert lost(back) == 0.0
    assert not w.can_attack(u) or u.storm is None
