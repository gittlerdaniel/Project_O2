"""Elowen (phase 3, Dec 15): stats and every move against the Hero Roster export (data/dragnarok_heroes.json), with
Dan's Dec 15 calls on Magical Friends: nymph spirits are close troopers at 2x (Big ones 4x), worth half a close
trooper's souls and XP (Big ones a full one), and walk straight to the nearest lane to push."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import TROOPER
from tests.test_phase4 import arena, hero, lost, run, level, ev


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def trooper(w, team, pos, role="close"):
    st = TROOPER[role]
    t = w._new("trooper", team, "%s-test-%d" % (team, len(w.units)), pos, 0.0, lane="mid", role=role,
               sym=("tt", len(w.units)))
    t.hp = t.max_hp = float(st["hp"])
    t.damage, t.attack_speed, t.range = st["damage"], st["attack_speed"], st["range"]
    return t


def test_elowen_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Elowen", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (635, 55, 0.675, 10.5)   # Dec 15
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1760)


def test_elowen_drafts_as_support_or_sdc_with_the_roster_orders():
    from o2.draft import pools, POSITION_SKILL_ORDER, POSITION_BUILDS
    p = pools()
    assert "Elowen" in p["Support"] and "Elowen" in p["SDC"]
    assert POSITION_SKILL_ORDER[("Elowen", "SDC")][0] == "Skipping Stone"
    assert "Archmage's Orb" in POSITION_BUILDS[("Elowen", "SDC")]


def test_skipping_stone_pierces_hits_minions_harder_and_disarms_at_t3(gm, nav):
    w = arena(gm, nav)
    w.dodge_off = True
    u = hero(w, "A", "Elowen", (100.0, 200.0), tiers=(3, None, None, None))
    m = trooper(w, "B", (100.0, 204.0))
    f = hero(w, "B", "Captain", (100.0, 207.0), dummy=True)
    g = hero(w, "B", "Diplomat", (100.0, 210.0), dummy=True)
    w.dodge_chance = lambda *x: 0.0
    cast(w, u, 0, point=(100.0, 230.0))
    run(w, 0.4)
    dmg = 110 + 0.7 * w.spirit(u)                                   # Dec 15: 70 (+40) at 70% SD
    assert math.isclose(lost(m), dmg * 1.4 * (1 - w.resist(m, "sd")), rel_tol=1e-6)
    assert math.isclose(lost(f), dmg * (1 - w.resist(f, "sd")), rel_tol=1e-6) and lost(g) > 0
    assert w._has(f, "disarm") and not w._has(g, "disarm")           # only the first Hero


def test_traveling_tune_is_faster_out_of_combat(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Elowen", (100.0, 200.0), tiers=(None, 0, None, None))
    s0 = w.eff_speed(u)
    run(w, 3.1)
    cast(w, u, 1)
    run(w, 0.3)
    assert math.isclose(w.eff_speed(u), s0 * 1.40, rel_tol=1e-6)    # out of combat: +40%
    u.hit_hero_at = w.t
    assert math.isclose(w.eff_speed(u), s0 * 1.20, rel_tol=1e-6)    # just hit a Hero: +20%
    run(w, 4.3)
    assert math.isclose(w.eff_speed(u), s0, rel_tol=1e-6)            # over 4 s after it starts (after the cast)


def test_backing_choir_empowers_a_minion_or_an_ally_and_uses_charges(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Elowen", (100.0, 200.0), tiers=(None, None, 0, None))
    m = trooper(w, "A", (100.0, 210.0))
    ally = hero(w, "A", "Warden", (104.0, 200.0), dummy=True)
    foe = hero(w, "B", "Captain", (104.0, 204.0), dummy=True)
    r0, s0 = w.resist(ally, "ad"), w.eff_speed(ally)
    cast(w, u, 2, target=m.uid)
    run(w, 0.4)
    assert any(s_[0] == 0.30 for s_ in m.st.get("dmg_out", []))
    assert math.isclose(1 - w.resist(m, "sd"), 0.80, rel_tol=1e-6)
    cast(w, u, 2, target=ally.uid)
    run(w, 0.4)
    assert w.resist(ally, "ad") > r0 and math.isclose(w.eff_speed(ally), s0 * 1.10, rel_tol=1e-6)
    assert not m.barriers                                                       # minions get no shield
    shield = sum(b_[0] for b_ in ally.barriers)                                 # Dec 15 (Dan): 45 (+15% SD) for 3 s
    assert math.isclose(shield, (45 + 0.15 * w.spirit(u)) * (1 + w.heal_power(u)), rel_tol=1e-6)
    assert all(math.isclose(b_[1], w.t - 0.4 + 0.25 + 3, abs_tol=0.11) for b_ in ally.barriers)
    assert u.ab[2]["charges"] == 0 and not w.order_cast(u.uid, 2, target=ally.uid)    # 2 charges at base
    assert not w.order_cast(u.uid, 2, target=foe.uid)


def test_magical_friends_summons_a_pack_that_pushes_and_is_worth_half(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Elowen", (176.0, 150.0), tiers=(None, None, None, 0))
    cast(w, u, 3, point=(176.0, 152.0))
    run(w, 1.2)
    ns = [v for v in w.units.values() if getattr(v, "nymph", None)]
    assert len(ns) == 5 and all(v.team == "A" and v.role == "close" for v in ns)
    assert all(v.max_hp == 2 * TROOPER["close"]["hp"] and v.damage == 2 * TROOPER["close"]["damage"] for v in ns)
    e = ev(w, "nymphs")[0]
    start = [tuple(v.pos) for v in ns]
    run(w, 3.0)
    assert all(math.hypot(v.pos[0] - p[0], v.pos[1] - p[1]) > 5.0 for v, p in zip(ns, start))   # on the move
    killer = hero(w, "B", "Captain", (176.0, 160.0))
    souls0 = killer.souls
    w._die(ns[0], killer)
    worth = TROOPER["close"]["souls"] * (1 + 0.03) ** int(w.t // 120)
    assert math.isclose(killer.souls - souls0, 0.5 * worth, rel_tol=1e-6)
    assert e["lane"] in ("left", "mid", "right")


def test_magical_friends_t3_adds_two_big_ones(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Elowen", (176.0, 150.0), tiers=(None, None, None, 3))
    cast(w, u, 3, point=(176.0, 152.0))
    run(w, 1.2)
    ns = [v for v in w.units.values() if getattr(v, "nymph", None)]
    big = [v for v in ns if v.nymph == "Big Nymph Spirit"]
    assert len(ns) == 9 and len(big) == 2 and all(v.max_hp == 4 * TROOPER["close"]["hp"] for v in big)
