"""Hildy (Year 1 Spring drop, Dec 16): stats and every move against the Hero Roster, with Dan's Dec 16 calls: the
resist bonus reads the target's resist before Hildy's own shreds and penetration; Mason's Mark is used to engage
and to escape. Locked until patch 1.2."""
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


def test_hildy_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (630, 58, 0.64, 3.2)    # 1.0.15: 630 (+84 per level: still 1890 at 16)
    assert (u.data["ad_resist"], u.data["sd_resist"]) == (0.122, 0.126)
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1890)


def test_hildy_is_locked_until_released():
    from o2.draft import built_heroes
    from o2.public_rates import _meta
    assert "Hildy" not in built_heroes() and "Hildy" not in _meta()


def test_resist_bonus_reads_resist_before_her_shreds(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Uma", (103.0, 220.0), tiers=(None,) * 4, dummy=True)   # no Thick Hide stacks
    r = w.resist(v, "sd")                                  # Uma's 12.1% SD Resist
    assert math.isclose(w.resist_bonus_mult(u, v, "sd"), 1 + 0.8 * r)
    cast(w, u, 0, target=v.uid)                            # Shatter: 10% shred of both
    run(w, 0.15)
    assert w.resist(v, "sd") < r - 0.09
    assert math.isclose(w.resist_bonus_mult(u, v, "sd"), 1 + 0.8 * r)   # her shred doesn't shrink the bonus
    other = hero(w, "A", "Mara", (100.0, 230.0), tiers=(None,) * 4)
    assert w.resist_bonus_mult(other, v, "sd") == 1.0      # only Hildy has it
    assert w.resist_bonus_mult(u, hero(w, "B", "Captain", (90.0, 220.0), dummy=True), "ad") == 1.0   # 0% resist


def test_shatter_damage_and_double_shred(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    cast(w, u, 0, target=v.uid)
    run(w, 0.15)
    assert math.isclose(lost(v), 60 + 0.50 * w.spirit(u), rel_tol=1e-6)   # 1.0.13: 60
    sh = [s for s in v.st["shred"] if s[3].get("from") == "Shatter"]
    assert sh and sh[0][0] == 0.10 and sh[0][3]["type"] == "both"
    run(w, 4.0)
    assert not [s for s in v.st.get("shred", []) if s[1] > w.t]   # 4 s at base


def test_runic_ritual_pulses_twice_with_a_monster_bonus(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    cast(w, u, 1, point=v.pos)
    per = 55 + 0.35 * w.spirit(u)
    run(w, 0.6)
    assert math.isclose(lost(v), per, rel_tol=1e-6)
    run(w, 1.0)
    assert math.isclose(lost(v), 2 * per, rel_tol=1e-6)
    run(w, 1.5)
    assert math.isclose(lost(v), 2 * per, rel_tol=1e-6)    # two pulses at base


def test_runic_ritual_t3_three_pulses_that_silence(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None, 3, None, None))
    v = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    cast(w, u, 1, point=v.pos)
    run(w, 0.6)
    assert w.silenced(v)
    run(w, 2.5)
    assert len(ev(w, "ritual_pulse")) == 3


def test_mason_mark_throw_teleport_and_cooldown(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)
    cast(w, u, 2, point=v.pos)
    run(w, 0.15)
    hit = 40 + 0.30 * w.spirit(u)
    assert math.isclose(lost(v), hit, rel_tol=1e-6)        # the staff lands
    assert u.ab[2]["cd_until"] == float("inf")             # cooldown waits for the teleport
    assert w.order_cast(u.uid, 2, recast=True)
    run(w, 0.3)
    assert math.dist(u.pos, (108.0, 220.0)) < 0.01         # teleported to the staff
    assert math.isclose(lost(v), 2 * hit, rel_tol=1e-6)    # and hit again on arrival
    assert math.isclose(u.ab[2]["cd_until"] - w.t, 14.0, abs_tol=0.3)


def test_mason_mark_staff_returns_and_starts_the_cooldown(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None, None, 0, None))
    cast(w, u, 2, point=(105.0, 220.0))
    run(w, 4.1)
    assert u.staff is None and u.pos == (100.0, 220.0)
    assert not w.order_cast(u.uid, 2, recast=True)
    assert math.isclose(u.ab[2]["cd_until"] - w.t, 14.0, abs_tol=0.3)


def test_spirit_break_ramps_then_shatters_with_heavy_shred_and_splash(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    near = hero(w, "B", "Diplomat", (106.0, 220.0), dummy=True)
    cast(w, u, 3, target=v.uid)
    run(w, 0.2)
    s1 = max(s[0] for s in v.st["slow"])
    run(w, 1.5)
    s2 = max(s[0] for s in v.st["slow"])
    assert 0.10 <= s1 < s2 <= 0.50                          # ramping
    w.dmg_q.append({"src": near, "tgt": u, "amt": 1e6, "type": "pure", "basic": False, "ability": "test",
                    "heal_frac": 0.0})
    w._resolve({})
    assert not u.alive                                      # it still shatters if Hildy dies
    run(w, 0.9)
    dmg = 120 + 0.60 * w.spirit(u)
    assert math.isclose(lost(v), dmg, rel_tol=1e-6) and math.isclose(lost(near), dmg, rel_tol=1e-6)
    main = [s for s in v.st["shred"] if s[3].get("from") == "Spirit Break"]
    side = [s for s in near.st["shred"] if s[3].get("from") == "Spirit Break splash"]
    assert main[0][0] == 0.20 and side[0][0] == 0.08 and main[0][3]["ult"]


def test_resist_bonus_is_part_of_shatter(gm, nav):
    """Dan, Dec 18: the resist bonus is no longer a passive; it is part of Shatter, so none until Shatter is learned."""
    from o2.kits_o2 import KITS_O2, PASSIVES_O2, T
    assert "Hildy" not in PASSIVES_O2
    assert next(a for a in KITS_O2["Hildy"] if a["name"] == "Shatter")["resist_bonus"] == T(0.8)
    w = arena(gm, nav)
    u = hero(w, "A", "Hildy", (100.0, 220.0), tiers=(None, 0, 0, 0))
    v = hero(w, "B", "Uma", (103.0, 220.0), tiers=(None,) * 4, dummy=True)
    assert w.resist_bonus_mult(u, v, "sd") == 1.0
