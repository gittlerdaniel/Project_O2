"""Yago (phase 1, Dec 13): stats and every move against the Hero Roster."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, trooper, lost, run, level, ev


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def keep(w, v, dtype):
    return 1 - w.resist(v, dtype)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_yago_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None,) * 4)
    assert (y.max_hp, y.damage, y.attack_speed, y.range) == (765, 65, 0.675, 3.5)  # 1.0.6 (Dan, Dec 17): 3.5 m
    assert math.isclose(w.resist(y, "ad"), 0.138) and math.isclose(w.resist(y, "sd"), 0.121)
    level(w, y, 16)
    assert math.isclose(y.max_hp, 765 + 15 * 76) and math.isclose(y.base_damage, 65 + 15 * 4.3)   # 1.0.8 (Dan, Dec 18): +4.3


def test_liquid_courage_damage_reduction_and_empowered_attacks_for_5s(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(0, 0, 0, None))
    v = hero(w, "B", "Warden", (102.0, 220.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    r0 = w.resist(y, "ad")
    cast(w, y, 0)
    run(w, 0.6)                                                     # 0.5 s cast
    assert math.isclose(1 - w.resist(y, "ad"), (1 - r0) * 0.85)     # 15% damage reduction
    w.order_attack(y.uid, v.uid)
    t_end = ev(w, "chug")[0]["t"] + 6.0                             # 1.0.12 (Dan, Dec 19): every auto for 6 s
    hits = []
    for _ in range(80):
        before = v.hp
        w.step()
        if v.hp < before:
            hits.append((w.t, before - v.hp))
    k = keep(w, v, "ad")
    empowered = (y.damage + 50 + 0.25 * y.damage) * k              # 1.2: 50; 1.0.E (Dan, Dec 17): 25% AD
    inside = [h for t, h in hits if t <= t_end - 0.15]
    after = [h for t, h in hits if t > t_end + 0.15]
    assert len(inside) >= 4 and all(math.isclose(h, empowered) for h in inside)   # more than the old 3
    assert after and all(math.isclose(h, y.damage * k) for h in after)
    run(w, 3.0)
    assert math.isclose(w.resist(y, "ad"), r0)                      # 3 s


def test_cask_bomb_bursts_on_the_first_enemy_and_silences(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, 0, None, None))
    t = trooper(w, "B", (103.0, 220.0))                             # in front: the cask bursts on it
    v = hero(w, "B", "Captain", (104.0, 221.0), dummy=True)           # within the 2 m burst
    far = hero(w, "B", "Diplomat", (106.0, 220.0), dummy=True)         # outside it
    cast(w, y, 1, point=(106.0, 220.0))
    run(w, 0.6)
    dmg = 80 + 0.5 * y.damage   # 1.0.12 (Dan, Dec 19): 50% AD
    assert lost(t) > 0 and math.isclose(lost(v), dmg * keep(w, v, "ad")) and lost(far) == 0
    assert w.silenced(v) and not w.silenced(far)
    assert not w.order_cast(v.uid, 0, point=(100.0, 220.0))


def test_stumble_sway_fixed_dash(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, 0, None))
    cast(w, y, 2, point=(120.0, 220.0))
    run(w, 0.6)
    assert math.isclose(y.pos[0], 106.0, abs_tol=1e-6) and math.isclose(y.pos[1], 220.0, abs_tol=1e-6)


def test_shared_round_stuns_both_and_burns_the_enemy(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Warden", (103.0, 220.0), dummy=True)
    cast(w, y, 3)
    run(w, 0.6)
    assert w.stunned(v) and w.stunned(y)
    assert w._st(v, "stun")[0][3].get("ult")                      # an ultimate's stun: a full dispel leaves it
    for dt in ("ad", "sd"):                                       # 3rd round Dec 16 (Dan): 10% AD and SD Resist on cast, 3 s
        assert math.isclose(1 - w.resist(y, dt), (1 - y.data[dt + "_resist"]) * (1 - 0.10), rel_tol=1e-6)
    h0 = v.hp
    run(w, 1.0)
    assert math.isclose(h0 - v.hp, (40 + 0.30 * y.damage) * keep(w, v, "ad"), rel_tol=1e-6)   # 20 + 15% AD per 0.5 s
    run(w, 2.1)
    assert not w.stunned(v) and not w.stunned(y)                   # 3 s


def test_shared_round_lifesteal_heals_yago_for_the_brew(gm, nav):
    """1.0.E (Dan, Dec 17): 100% lifesteal on the brew's damage (after the target's resists), nothing else."""
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 0))
    y.data = dict(y.data, health_regen=0.0)
    v = hero(w, "B", "Warden", (103.0, 220.0), dummy=True)
    y.hp = 400.0
    cast(w, y, 3)
    run(w, 0.6)
    h_y, h_v = y.hp, v.hp
    run(w, 1.0)
    assert h_v - v.hp > 0 and math.isclose(y.hp - h_y, h_v - v.hp, rel_tol=1e-6)


def test_shared_round_t2_regen_afterwards(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 2))
    y.data = dict(y.data, health_regen=0.0)
    hero(w, "B", "Warden", (103.0, 220.0), dummy=True)
    y.hp = 500.0
    cast(w, y, 3)
    run(w, 0.6 + 3.0)                                              # through the 3 s stun
    y.hp = 500.0                                                   # 1.0.E: the brew's lifesteal topped him up; reset
    h0 = y.hp
    run(w, 2.0)
    assert math.isclose(y.hp - h0, 20.0, rel_tol=1e-6)            # +10 health per second


def test_shared_round_needs_an_enemy_hero_in_7_m(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Warden", (108.0, 220.0), dummy=True)            # 1.0.6 (Dan, Dec 17): 7 m reach; 8 m is out
    cast(w, y, 3)
    run(w, 0.6)
    assert not w.stunned(v) and not w.stunned(y)


def test_shared_round_recast_ends_both_stuns_and_the_burn(gm, nav):
    """Dan, Dec 13: Yago can recast Shared Round to end it early."""
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Warden", (103.0, 220.0), dummy=True)
    cast(w, y, 3)
    run(w, 0.6)
    assert w.stunned(y) and w.stunned(v)
    assert w.order_cast(y.uid, 3, recast=True)                       # works while he is stunned
    assert not w.stunned(y) and not w.stunned(v) and not v.dots


def _brain(w):
    import collections
    from o2.brain import Brain
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    return b


def test_shared_round_ai_ends_it_only_when_low_or_alone(gm, nav):
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Warden", (103.0, 220.0), dummy=True)
    mate = hero(w, "A", "Mara", (108.0, 220.0))                       # within 12 m of the target: hold it
    cast(w, y, 3)
    run(w, 0.6)
    b = _brain(w)
    b.o2_upkeep(y)
    assert w.stunned(v)
    y.hp = 0.25 * y.max_hp                                            # under 30%: end it
    b.o2_upkeep(y)
    assert not w.stunned(v) and not w.stunned(y)
    w2 = arena(gm, nav)
    y2 = hero(w2, "A", "Yago", (100.0, 220.0), tiers=(None, None, None, 0))
    v2 = hero(w2, "B", "Warden", (103.0, 220.0), dummy=True)
    hero(w2, "A", "Mara", (130.0, 220.0))                             # no ally within 12 m to follow up
    cast(w2, y2, 3)
    run(w2, 0.6)
    _brain(w2).o2_upkeep(y2)
    assert not w2.stunned(v2) and not w2.stunned(y2)


def test_stumble_sway_reaches_a_hero_he_cannot_hit_yet(gm, nav):
    """1.3 (Dan, Dec 31): it is an Engage first; Mara's Slip Roll stays an escape."""
    w = arena(gm, nav)
    y = hero(w, "A", "Yago", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Warden", (108.0, 220.0), dummy=True)
    b = _brain(w)
    assert b._reach(y, y.kit[2], 0, v)[0]
    v.pos = (103.0, 220.0)
    assert not b._reach(y, y.kit[2], 0, v)[0]                         # already in his reach
    v.pos = (115.0, 220.0)
    assert not b._reach(y, y.kit[2], 0, v)[0]                         # the dash would leave him short
    m = hero(w, "A", "Mara", (100.0, 224.0), tiers=(None, None, 0, None))
    v.pos = (108.0, 224.0)
    assert not b._reach(m, m.kit[2], 0, v)[0]
