"""Syrelle (phase 2, Dec 13): stats and every move against the Hero Roster."""
import collections
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, trooper, lost, run, level


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def keep(w, v):
    return 1 - w.resist(v, "sd")


def test_syrelle_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(None,) * 4)
    assert (s.max_hp, s.damage, s.attack_speed, s.range) == (630, 60, 0.65, 3.2)  # Dec 16 2nd round (Dan)
    level(w, s, 16)
    assert math.isclose(s.max_hp, 630 + 15 * 88)   # 1.0.10   # Dec 16 2nd round (Dan)


def test_binding_curse_stops_on_the_first_enemy_and_silences(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    behind = hero(w, "B", "Diplomat", (109.0, 220.0), dummy=True)
    cast(w, s, 0, point=(110.0, 220.0))
    run(w, 0.6)
    assert math.isclose(lost(v), (60 + 0.35 * w.spirit(s)) * keep(w, v)) and lost(behind) == 0
    assert w.silenced(v)


def test_soulrend_three_lunges_same_target_bonus_and_cooldown_after(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Warden", (102.5, 220.0), dummy=True)
    v.hp = v.max_hp = 10 ** 5
    base = (40 + 0.20 * w.spirit(s)) * keep(w, v)   # 1.0.10: 30   # 20% SD per lunge (2nd round Dec 16)
    cast(w, s, 1, point=(110.0, 220.0))
    run(w, 0.5)
    assert math.isclose(lost(v), base)
    assert math.isclose(s.ab[1]["cd_until"] - w.t, 15 - 0.5, abs_tol=0.11)   # 1.2.1: it starts with the first lunge
    assert w.order_cast(s.uid, 1, recast=True, point=v.pos)
    run(w, 0.5)
    assert w.order_cast(s.uid, 1, recast=True, point=v.pos)
    run(w, 0.5)
    assert math.isclose(lost(v), base * (1 + 1.25 + 1.5))             # 100%, 125%, 150%
    assert math.isclose(s.ab[1]["cd_until"] - w.t, 15 - 1.5, abs_tol=0.11)
    assert not w.order_cast(s.uid, 1, recast=True, point=v.pos)       # only three


def test_soulrend_window_runs_out(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(None, 0, None, None))
    cast(w, s, 1, point=(110.0, 220.0))
    run(w, 2.3)
    assert s.ab[1]["cd_until"] < float("inf") and not w.order_cast(s.uid, 1, recast=True, point=(120.0, 220.0))


def test_soul_sentinels_strike_with_her_abilities_not_her_attacks(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(0, None, 0, None))
    v = hero(w, "B", "Warden", (102.5, 220.0), dummy=True)
    v.hp = v.max_hp = 10 ** 5
    cast(w, s, 2)
    run(w, 0.1)
    w.order_attack(s.uid, v.uid)
    run(w, 1.6)
    stats = lambda name: w.dmg_stats.get((s.uid, name, "hero"), 0.0)
    assert stats("basic attack") > 0 and stats("Soul Sentinels") == 0      # basic attacks don't call them
    cast(w, s, 0, point=v.pos)
    run(w, 0.5)
    curse = (60 + 0.35 * w.spirit(s)) * keep(w, v)
    sentinel = (12 + 0.35 * w.spirit(s)) * keep(w, v)
    assert math.isclose(stats("Binding Curse"), curse) and math.isclose(stats("Soul Sentinels"), 2 * sentinel)


def test_soul_sentinels_strike_camps_on_her_attacks_with_the_monster_bonus(gm, nav):
    """1.0.11 (Dan, Dec 19): her basic attacks on a camp monster call the sentinels, at 240% damage to monsters (+140%)."""
    from o2.kits_o2 import KITS_O2, T
    from o2.kits import JOBS
    sn = next(a for a in KITS_O2["Syrelle"] if a["name"] == "Soul Sentinels")
    assert sn["monster_bonus"] == T(1.4) and "Waveclear" in JOBS["Syrelle"]["Soul Sentinels"][1]
    from o2.world import World, DT
    w = World(gm, nav, waves=False)
    w.t = round(600.0 - DT, 6)                                            # every camp is up by 10:00
    w.step()
    v = next(u for u in w.units.values() if u.kind == "neutral" and u.role == "large" and u.group.startswith("A-West"))
    s = hero(w, "A", "Syrelle", (v.home[0], v.home[1] - 2.0), tiers=(None, None, 0, None))
    cast(w, s, 2)
    run(w, 0.1)
    w.order_attack(s.uid, v.uid)
    run(w, 1.6)
    stats = lambda name: w.dmg_stats.get((s.uid, name, "neutral"), 0.0)
    assert stats("basic attack") > 0 and stats("Soul Sentinels") > 0     # her attacks call them on a camp
    pair = 2 * (12 + 0.35 * w.spirit(s)) * 2.4 * keep(w, v)                 # 2 sentinels per attack, 240% to monsters
    n = stats("Soul Sentinels") / pair
    assert round(n) >= 1 and math.isclose(n, round(n), rel_tol=1e-6)      # a whole number of 240% strike pairs


def test_hexfall_charges_while_slowed_grows_and_executes(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (107.0, 220.0), dummy=True)
    cast(w, s, 3, point=(107.0, 220.0))
    run(w, 0.1)
    assert math.isclose(w.eff_speed(s), s.speed * 0.70)              # -30% while charging
    run(w, 1.4)
    f = (w.t - s.hexfall["t0"]) / 3.0
    assert w.order_cast(s.uid, 3, recast=True, point=v.pos)
    run(w, 0.2)
    dmg = (100 + 150 * f) + (0.4 + 0.5 * f) * w.spirit(s)
    assert math.isclose(lost(v), dmg * keep(w, v), rel_tol=1e-6)
    w2 = arena(gm, nav)
    s2 = hero(w2, "A", "Syrelle", (100.0, 220.0), tiers=(None, None, None, 0))
    v2 = hero(w2, "B", "Captain", (107.0, 220.0), dummy=True)
    v2.hp = 0.20 * v2.max_hp                                          # the hit leaves it under 12%: executed
    cast(w2, s2, 3, point=(107.0, 220.0))
    run(w2, 0.2)
    assert w2.order_cast(s2.uid, 3, recast=True, point=v2.pos)
    run(w2, 0.3)
    assert not v2.alive


def test_hexfall_releases_itself_at_full_charge(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Syrelle", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Warden", (112.0, 220.0), dummy=True)            # in full-charge reach (14 m)
    v.hp = v.max_hp = 10 ** 5
    cast(w, s, 3, point=(112.0, 220.0))
    run(w, 3.4)
    assert s.hexfall is None and math.isclose(lost(v), (250 + 0.9 * w.spirit(s)) * keep(w, v), rel_tol=1e-6)


def test_she_learns_soul_sentinels_first():
    """Dan, Jan 1: Soul Sentinels is the move that clears camps, so it comes first."""
    from o2.kits import SKILL_ORDER
    assert SKILL_ORDER["Syrelle"] == [2, 1, 0]
