"""Phase 6a engine pieces: fog of war, recall, shop locations, ratings."""
import math

import pytest

from o2.geometry import dist
from o2.vision import SHOPS, RECALL_TIME
from o2.world import DT
from o2.world import World
from tests.test_phase4 import gm, nav, hero, trooper  # noqa: F401  (fixtures + helpers)


@pytest.fixture
def arena(gm, nav):
    return World(gm, nav, waves=False, structures=False, jungle=False)


def run(w, secs):
    for _ in range(int(round(secs / DT))):
        w.step()


def across_wall(w, gap):
    """Two points `gap` m apart on either side of the middle of a Sector wall."""
    (ax, ay), (bx, by) = max(w.map.walls, key=lambda s: dist(*s))
    mx, my = (ax + bx) / 2, (ay + by) / 2
    L = dist((ax, ay), (bx, by))
    nx, ny = -(by - ay) / L, (bx - ax) / L
    return (mx + nx * gap / 2, my + ny * gap / 2), (mx - nx * gap / 2, my - ny * gap / 2)


def test_walls_all_inside_sector_boxes(arena):
    # vision skips the wall check for sight lines that can't reach a Sector; that is only safe if every wall is in one
    for a, b in arena.map.walls:
        for p in (a, b):
            assert any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for x0, y0, x1, y1 in arena._wall_boxes), p


def test_sight_ranges(arena):
    w = arena
    me = hero(w, "A", "Diplomat", (176.0, 60.0))
    near = hero(w, "B", "Captain", (176.0, 87.0))       # 27 m: seen
    far = hero(w, "B", "Sunshine", (204.5, 60.0))        # 28.5 m: not seen
    w.update_vision(force=True)
    assert w.sees("A", near) and not w.sees("A", far)
    t = trooper(w, "A", (204.5, 75.0))                 # far is ~15 m from this trooper: troopers see 20 m
    w.update_vision(force=True)
    assert w.sees("A", far)
    t.pos = (204.5, 82.0)                              # 22 m: out of trooper sight
    w.update_vision(force=True)
    assert not w.sees("A", far)


def test_walls_block_sight_and_targeting(arena):
    w = arena
    p, q = across_wall(w, 8.0)
    me = hero(w, "A", "Diplomat", p)                      # ranged, 11.5 m reach
    foe = hero(w, "B", "Captain", q, dummy=True)
    w.update_vision(force=True)
    assert dist(p, q) < 11.5 and not w.sees("A", foe)
    w.order_attack_move(me.uid, p)
    hp = foe.hp
    run(w, 1.0)
    assert foe.hp == hp, "attacked an enemy it can't see"
    # control: the same enemy on this side of the wall is attacked
    foe.pos = (2 * p[0] - q[0], 2 * p[1] - q[1])
    run(w, 1.0)
    assert foe.hp < hp
    foe.pos = q
    # last-seen memory: move the enemy into sight, then out again
    foe.pos = (p[0] + 3.0, p[1])
    w.update_vision(force=True)
    assert w.sees("A", foe) and w.last_seen["A"][foe.uid][0] == foe.pos
    seen_at = foe.pos
    foe.pos = q
    w.update_vision(force=True)
    assert not w.sees("A", foe) and w.last_seen["A"][foe.uid][0] == seen_at


def test_structures_always_known(gm, nav):
    from o2.world import World
    w = World(gm, nav, waves=False, structures=True, jungle=False)
    me = hero(w, "A", "Diplomat", (20.0, 20.0))
    w.update_vision(force=True)
    assert all(w.sees("A", s) for s in w.units.values() if s.kind == "structure")


def test_vision_is_mirror_even(gm, nav):
    from o2.world import World
    w = World(gm, nav, waves=True, structures=True, jungle=False)
    run(w, 60.0)
    a = sorted((round(w.units[i].pos[0], 2), round(w.units[i].pos[1], 2)) for i in w.vis["A"])
    b = sorted((round(352 - w.units[i].pos[0], 2), round(440 - w.units[i].pos[1], 2)) for i in w.vis["B"])
    assert a == b and len(a) > 0


def test_recall_lands_at_mainframe(arena):
    w = arena
    me = hero(w, "A", "Warden", (176.0, 150.0))
    assert w.order_recall(me.uid)
    run(w, RECALL_TIME - 0.5)
    assert me.pos == (176.0, 150.0)
    run(w, 0.6)
    assert me.pos == me.base and me.recall is None and me.mode == "idle"


def test_recall_cancelled_by_damage_order_and_cc(arena):
    w = arena
    me = hero(w, "A", "Warden", (176.0, 150.0))
    foe = hero(w, "B", "Diplomat", (176.0, 158.0))
    w.order_recall(me.uid)
    run(w, 2.0)
    w.order_attack(foe.uid, me.uid)
    run(w, 2.0)
    assert me.recall is None and me.pos != me.base
    assert any(e["e"] == "recall_cancel" and e["why"] == "took damage" for e in w.log)
    del w.units[foe.uid]
    w.order_recall(me.uid)
    run(w, 1.0)
    w.order_move(me.uid, (176.0, 140.0))
    run(w, 0.2)
    assert me.recall is None
    w.order_recall(me.uid)
    run(w, 1.0)
    w.add_status(me, "stun", 1, 1.0)
    run(w, 0.2)
    assert me.recall is None
    assert sum(e["e"] == "recall_cancel" for e in w.log) == 3


def test_shops(arena):
    w = arena
    me = hero(w, "A", "Warden", (176.0, 150.0))
    me.souls = 10000
    assert not w.buy(me.uid, "Hearty Charm")                      # in the field
    for s in SHOPS:
        me.pos = (s[0] + 7.5, s[1])
        assert w.at_shop(me) == "shop"
    me.pos = (SHOPS[0][0], SHOPS[0][1] + 8.5)
    assert w.at_shop(me) is None
    me.pos = SHOPS[0]
    assert w.buy(me.uid, "Hearty Charm")
    me.pos = (me.base[0], me.base[1] + 14.0)
    assert w.at_shop(me) == "base" and w.buy(me.uid, "Chainmail")
    me.pos = (176.0, 150.0)
    assert not w.sell(me.uid, "Chainmail") and w.sell(me.uid, "Chainmail", anywhere=True)


def test_rating_default_and_set(arena):
    w = arena
    assert hero(w, "A", "Warden", (176.0, 150.0)).rating == 75
    assert w.add_hero("B", "Captain", pos=(176.0, 160.0), slot=99, rating=80).rating == 80


def test_structures_heat_up_on_heroes(gm, nav):
    """Dan, Dec 9 (League's rule): +40% of base per consecutive shot on a Hero, up to +120%; reset 3 s after the
    last shot on a Hero."""
    from o2.world import World as W, STRUCT_DAMAGE
    w = W(gm, nav, waves=False, structures=True, jungle=False)
    pil = next(s for s in w.units.values() if s.kind == "structure" and s.team == "B" and s.skind == "pillar"
               and s.lane == "mid")
    me = hero(w, "A", "Warden", (pil.pos[0], pil.pos[1] - 10.0), dummy=True)
    me.max_hp = me.hp = 1e6
    hits = []
    for _ in range(int(6.0 / 0.1)):
        before = me.hp
        w.step()
        if me.hp < before - 1:
            hits.append(round(before - me.hp + 0.0, 1))
    base = STRUCT_DAMAGE["pillar"]
    got = [round(h / base, 2) for h in hits[:5]]
    assert got[:5] == [1.0, 1.4, 1.8, 2.2, 2.2], got
    me.pos = (pil.pos[0], pil.pos[1] - 40.0)               # step out for over 3 s, then back in
    for _ in range(35):
        w.step()
    me.pos = (pil.pos[0], pil.pos[1] - 10.0)
    hp = me.hp
    for _ in range(12):
        w.step()
    assert round((hp - me.hp) / base, 2) in (1.0, 2.4)      # first shot back is at base again (1 or 2 shots)


def test_dodging_depends_on_seeing_the_engage_coming(gm, nav):
    """Dan, Dec 9 (6c-2): x1.25 if the caster was in sight for 2 s before it struck, x0.75 if it came from fog."""
    from o2.world import World as W
    w = W(gm, nav, waves=False, structures=False, jungle=False)
    src = w.add_hero("A", "Captain", pos=(176.0, 150.0))
    v = w.add_hero("B", "Diplomat", pos=(176.0, 165.0))
    w.dodging = True
    for _ in range(40):                                    # 4 s with each other in sight
        w.step()
    seen = w.dodge_chance(src, v, 0.3, 1.5)
    w.seen_since["B"].pop(src.uid, None)
    w.last_seen["B"].pop(src.uid, None)                  # as if it came out of fog
    fog = w.dodge_chance(src, v, 0.3, 1.5)
    assert abs(seen / fog - 1.25 / 0.75) < 1e-6
