"""Crucible (Year 1 Spring drop, Dec 16): stats and every move against the Hero Roster, with Dan's Dec 16 calls:
Stoking Blaze stacks fall off 8 s after the last hit with an enemy Hero (5 s of combat + 3 s), Forge Drop's T2
eruption deals damage only, Searing Lava is a 60 degree cone with a 0.3 s windup cast at big moments, and Molten
Pour's ground is the impact cone and its effects end when a Hero steps out. Locked until patch 1.2."""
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


def hit(w, src, tgt, amt=10.0):
    w.dmg_q.append({"src": src, "tgt": tgt, "amt": amt, "type": "pure", "basic": True, "ability": None,
                    "heal_frac": 0.0})
    w._resolve({})


def test_crucible_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (750, 61, 0.65, 3.5)    # 1.2.1: 750
    assert (u.data["ad_resist"], u.data["sd_resist"]) == (0.13, 0.143)
    level(w, u, 16)
    assert math.isclose(u.max_hp, 2100)   # 1.0.14: +90 per level


def test_crucible_is_locked_until_released():
    from o2.draft import built_heroes, pools
    from o2.drafter import legal_heroes
    from o2.public_rates import _meta
    assert "Crucible" not in built_heroes() and "Crucible" not in pools().get("Tank", [])
    assert "Crucible" not in legal_heroes({"event": "BvT-TV", "year": 1, "month": 1}, built_heroes())
    assert "Crucible" not in _meta()


def test_stoking_blaze_builds_in_combat_caps_and_falls_off(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 220.0), tiers=(0, None, None, None))
    f = hero(w, "B", "Captain", (102.0, 220.0), dummy=True)
    base_ad, base_res = u.damage, w.resist(u, "ad")
    hit(w, f, u)
    run(w, 3.05)
    assert w.stoke_stacks(u) == 6                         # 2 a second in combat (1.3)
    assert math.isclose(1 - w.resist(u, "ad"), (1 - base_res) * (1 - 0.06))
    run(w, 0.1)
    assert math.isclose(u.damage, base_ad + 6 * 2)
    for _ in range(3):                                    # keep the fight going past the cap
        hit(w, f, u)
        run(w, 4.0)
    assert w.stoke_stacks(u) == 10                        # cap 10 at base (1.0.15)
    t_last = w.t
    hit(w, f, u)
    run(w, 7.5)
    assert w.stoke_stacks(u) == 10                        # combat ends at 5 s, falloff waits 3 s more
    run(w, 1.6)
    assert w.stoke_stacks(u) < 8 and w.t - t_last > 8.0
    run(w, 4.0)
    assert w.stoke_stacks(u) == 0                         # 2 a second


def test_forge_drop_line_damage_and_stun(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 200.0), tiers=(None, 0, None, None))
    f = hero(w, "B", "Captain", (100.0, 207.0), dummy=True)       # 7 m down the line
    side = hero(w, "B", "Diplomat", (102.0, 204.0), dummy=True)    # 2 m off the line: outside its 1.5 m width
    cast(w, u, 1, point=(100.0, 210.0))
    run(w, 0.45)
    assert math.isclose(lost(f), (125 + 0.70 * u.damage) * (1 - w.resist(f, "ad")), rel_tol=1e-6)   # 1.2.1: 125
    assert w.stunned(f) and lost(side) == 0.0
    run(w, 1.0)
    assert w.stunned(f)                                    # 1.2.1: 1.25 s at base
    run(w, 0.3)
    assert not w.stunned(f)


def test_forge_drop_t2_erupts_again_for_65_percent_no_stun(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 200.0), tiers=(None, 2, None, None))
    f = hero(w, "B", "Captain", (100.0, 206.0), dummy=True)
    cast(w, u, 1, point=(100.0, 210.0))
    run(w, 0.45)
    first = lost(f)
    run(w, 1.05)                                           # 1.2.1: the 1.25 s stun outlasts the eruption at 1 s
    assert math.isclose(lost(f) - first, 0.65 * first, rel_tol=1e-6)
    run(w, 0.3)
    assert not w.stunned(f)                                # the eruption adds no stun
    assert ev(w, "forge_drop_2")


def test_searing_lava_keeps_its_stacks_for_damage_and_a_bigger_healing_cut(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 200.0), tiers=(0, None, 0, None))
    f = hero(w, "B", "Captain", (100.0, 203.0), dummy=True)
    hit(w, f, u)
    run(w, 2.52)
    assert w.stoke_stacks(u) == 5
    before, ad = lost(f), u.damage                         # AD with the 5 stacks' +10 still in it
    cast(w, u, 2, point=f.pos)
    run(w, 0.35)
    want = (90 + 0.50 * ad + 5 * 8)   # 1.0.15: 90 * (1 - w.resist(f, "ad"))
    assert math.isclose(lost(f) - before, want, rel_tol=1e-3)
    assert w.stoke_stacks(u) >= 5                          # 1.3: kept, not spent
    assert math.isclose(max(s[0] for s in f.st["heal_cut"]), 0.25 + 5 * 0.025)


def test_searing_lava_cone_is_4_m_at_base(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 200.0), tiers=(None, None, 0, None))
    near = hero(w, "B", "Captain", (100.0, 203.5), dummy=True)
    far = hero(w, "B", "Diplomat", (100.0, 205.0), dummy=True)
    cast(w, u, 2, point=near.pos)
    run(w, 0.35)
    assert lost(near) > 0 and lost(far) == 0.0


def test_molten_pour_impact_then_ground_that_grounds_slows_and_burns(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Crucible", (100.0, 200.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Captain", (100.0, 205.0), dummy=True)
    cast(w, u, 3, point=f.pos)
    run(w, 0.65)
    impact = (170 + 0.75 * u.damage)   # 1.0.14: 170 * (1 - w.resist(f, "ad"))
    assert lost(f) >= impact * 0.999
    assert w.grounded(f) and w._has(f, "slow")
    before = lost(f)
    run(w, 1.0)
    burn = (35 + 0.20 * u.damage) * (1 - w.resist(f, "ad"))
    assert math.isclose(lost(f) - before, burn, rel_tol=0.05)
    run(w, 7.5)                                            # 1.2.1: 8 s of ground at base
    assert not w.pours


def test_forge_drop_is_a_peel_move_so_it_is_used_on_the_way_out():
    from o2.kits_o2 import JOBS_O2
    prim, secs = JOBS_O2["Crucible"]["Forge Drop"]
    assert prim == "Lock-down" and "Peel" in secs          # 1.3: ready in 231 of 296 deaths before this
