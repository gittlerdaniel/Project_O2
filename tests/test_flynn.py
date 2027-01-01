"""Flynn (Year 1 Spring drop, Dec 16): the mount and every move, with Dan's Dec 16 calls: no overflow when Marcy
breaks; heals fill Marcy first, then Flynn; he respawns mounted and stays on foot until Here Marcy! (level 6);
each form keeps its own cooldowns; Marcy comes from 10 m toward his base in 0.6 s; the AI calls her at once.
Locked until patch 1.2."""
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


def hit(w, src, tgt, amt, basic=False):
    w.dmg_q.append({"src": src, "tgt": tgt, "amt": amt, "type": "pure", "basic": basic, "ability": None if basic else "x",
                    "heal_frac": 0.0})
    w._resolve({})


def test_flynn_health_splits_70_30(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(None,) * 4)
    assert math.isclose(u.max_hp, 595) and math.isclose(u.hp, 595)
    assert math.isclose(u.mount["flynn_max"], 265) and math.isclose(u.mount["flynn_hp"], 265)   # 1.3: +10
    assert (u.damage, u.attack_speed, u.range, u.speed) == (50, 0.681, 11.5, 7.3)   # 1.0.15: 7.3 mounted
    level(w, u, 16)
    assert math.isclose(u.max_hp, 0.7 * 1705) and math.isclose(u.mount["flynn_max"], 0.3 * 1705 + 10)
    assert math.isclose(u.mount["flynn_hp"], 0.3 * 1705 + 10)       # growth lands on the stored pool too


def test_flynn_is_locked_until_released():
    from o2.draft import built_heroes
    from o2.public_rates import _meta
    assert "Flynn" not in built_heroes() and "Flynn" not in _meta()


def test_marcy_breaking_dismounts_with_no_overflow(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(0, 0, 0, None))
    f = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    hit(w, f, u, 900.0)                                       # far more than Marcy's 595
    assert u.alive and not u.mount["on"]
    assert math.isclose(u.hp, 265) and math.isclose(u.max_hp, 265)
    assert [a["name"] for a in u.kit] == ["Short Rope", "Sharpslinger", "Scramble", "Here Marcy!"]
    assert u.speed == 6.7 and ev(w, "dismount")             # 1.0.15: 6.7 on foot
    hit(w, f, u, 300.0)
    assert not u.alive                                         # on foot, his own pool is his life


def test_heals_fill_marcy_first_then_flynn(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(None,) * 4)
    u.mount["flynn_hp"] = 200.0
    u.hp = 585.0
    w.heal(u, 30.0)
    run(w, 0.1)
    assert math.isclose(u.hp, 595)
    assert u.mount["flynn_hp"] > 200.0 + 19.0                  # the 20 left over (plus a tick of regen)


def test_each_form_has_its_own_cooldowns(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(0, 0, 0, None))
    f = hero(w, "B", "Captain", (100.0, 226.0), dummy=True)
    cast(w, u, 0, point=f.pos)                                 # Lasso
    run(w, 0.4)
    assert u.ab[0]["cd_until"] > w.t
    hit(w, f, u, 900.0)                                        # dismount
    assert u.ab[0]["cd_until"] <= w.t                          # Short Rope is ready
    assert u.ab[0]["tier"] == 0 and u.ab[0]["unlocked"]        # tiers carried over


def test_lasso_stuns_then_jerks_the_first_enemy(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 200.0), tiers=(0, None, None, None))
    f = hero(w, "B", "Captain", (100.0, 208.0), dummy=True)
    behind = hero(w, "B", "Diplomat", (100.0, 209.5), dummy=True)
    cast(w, u, 0, point=f.pos)
    run(w, 0.4)
    assert math.isclose(lost(f), 80 + 0.55 * u.damage, rel_tol=1e-6) and lost(behind) == 0.0
    assert w.stunned(f)
    run(w, 1.3)                                               # 1.3: a 1 s stun
    assert f.pos[1] < 206.0                                    # jerked about 3 m toward him


def test_trap_net_slows_then_roots_whoever_stays(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 200.0), tiers=(None, 0, None, None))
    f = hero(w, "B", "Captain", (100.0, 207.0), dummy=True)
    cast(w, u, 1, point=f.pos)
    run(w, 0.5)
    assert math.isclose(lost(f), 50 + 0.40 * u.damage, rel_tol=1e-6) and w._has(f, "slow")
    run(w, 1.5)
    assert w._has(f, "root")


def test_corral_herd_fears_along_the_charge(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 200.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Uma", (100.0, 206.0), tiers=(None, 1, None, None), dummy=True)   # Hoofquake to try to cast
    cast(w, u, 3, point=(100.0, 212.0))
    run(w, 0.5)
    assert math.isclose(lost(f), (170 + 0.65 * u.damage) * (1 - w.resist(f, "ad")), rel_tol=1e-3)
    assert w.feared(f)
    assert not w.order_cast(f.uid, 1)                          # feared: can't cast
    y0 = f.pos[1]
    run(w, 0.6)
    assert f.pos[1] > y0 + 1.0                                 # walking along the charge (+y)
    assert math.dist(u.pos, (100.0, 212.0)) < 0.5


def test_landed_hits_on_foot_shorten_here_marcy(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(0, 0, 0, 0))
    f = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    hit(w, f, u, 900.0)                                        # on foot
    u.ab[3]["cd_until"] = w.t + 100.0
    hit(w, u, f, 5.0, basic=True)
    assert math.isclose(u.ab[3]["cd_until"] - w.t, 99.0, abs_tol=1e-6)    # 1 s per basic attack
    hit(w, u, f, 5.0)
    assert math.isclose(u.ab[3]["cd_until"] - w.t, 96.5, abs_tol=1e-6)    # 2.5 s per ability


def test_here_marcy_brings_her_back_at_half(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(0, 0, 0, 0))
    f = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    hit(w, f, u, 900.0)
    cast(w, u, 3)
    run(w, 0.65)
    assert ev(w, "marcy_arrives") and not u.mount["on"]
    run(w, 0.55)
    assert u.mount["on"] and math.isclose(u.hp, 0.5 * 595, abs_tol=1.0) and u.speed == 7.3   # + a tick of regen
    assert [a["name"] for a in u.kit] == ["Lasso", "Trap Net", "Outrun", "Corral Herd"]


def test_respawns_mounted_with_full_pools(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 220.0), tiers=(0, 0, 0, None))
    f = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    hit(w, f, u, 900.0)
    hit(w, f, u, 900.0)
    assert not u.alive
    run(w, u.respawn_at - w.t + 0.2)
    assert u.alive and u.mount["on"] and math.isclose(u.hp, 595) and math.isclose(u.mount["flynn_hp"], 265)


def test_lasso_is_not_thrown_at_a_hero_walking_out_of_range(gm, nav):
    """1.3 (Dan, Jan 1): at the edge of his reach he throws at a Hero standing still, not one walking away."""
    from types import SimpleNamespace as NS
    from o2.jobs import JobsMixin
    v = NS(uid=2, pos=(9.8, 0.0), motion=None)
    w = NS(_start={2: (9.8, 0.0)}, can_move=lambda x: True, eff_speed=lambda x: 7.0)
    me, u = NS(w=w), NS(pos=(0.0, 0.0))
    assert JobsMixin._gap_soon(me, u, v, 0.35) < 10.0
    w._start[2] = (9.1, 0.0)                                # 7 m/s straight away from him
    assert JobsMixin._gap_soon(me, u, v, 0.35) > 12.0


def trooper(w, team, pos, role="close"):
    from o2.world import TROOPER
    st = TROOPER[role]
    t = w._new("trooper", team, "%s-test-%d" % (team, len(w.units)), pos, 0.0, lane="mid", role=role,
               sym=("tt", len(w.units)))
    t.hp = t.max_hp = float(st["hp"])
    t.damage, t.attack_speed, t.range = st["damage"], st["attack_speed"], st["range"]
    return t


def test_lasso_passes_through_minions(gm, nav):
    """1.3 (Dan, Jan 1): only Heroes stop it."""
    w = arena(gm, nav)
    u = hero(w, "A", "Flynn", (100.0, 200.0), tiers=(0, None, None, None))
    t = trooper(w, "B", (100.0, 204.0))
    f = hero(w, "B", "Captain", (100.0, 208.0), dummy=True)
    hp = t.hp
    cast(w, u, 0, point=f.pos)
    run(w, 0.3)
    assert w.stunned(f) and t.hp == hp
