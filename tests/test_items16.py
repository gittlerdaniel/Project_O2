"""Items 16-25 of each tier (Dragnarok: Items doc, drafted Dec 9, built Dec 13) and the new rules they need."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.items import ITEMS
from tests.test_phase5 import arena, hero, trooper, run, lost


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def quiet(u):
    u.data = dict(u.data, health_regen=0.0)
    return u


# ---------------- healing and barrier power ----------------

def test_healing_power_raises_heals_and_barriers_granted(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Healer's Charm", "Saint's Reliquary"))
    v = quiet(hero(w, "A", "Warden", (180.0, 220.0)))
    v.hp = 300.0
    w.heal(v, 100.0, s)
    w.step()
    assert math.isclose(v.hp, 300.0 + 100.0 * 1.27)               # +12% and +15% add up
    w.grant_barrier(v, 100.0, w.t + 5.0, s)
    assert math.isclose(v.barriers[-1][0], 127.0)
    w.heal(v, 100.0, s, power=False)                               # lifesteal and passive item heals: no power
    w.step()
    assert math.isclose(v.hp, 300.0 + 127.0 + 100.0)


def test_lifesteal_gets_no_healing_power(gm, nav):
    w = arena(gm, nav)
    z = quiet(hero(w, "A", "Diplomat", (176.0, 220.0), items=("Leech Fang", "Healer's Charm")))
    z.hp = 300.0
    t = trooper(w, "B", (186.0, 220.0))
    w.order_attack(z.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(z.hp, 300.0 + 0.12 * z.damage)


# ---------------- penetration ----------------

def test_penetration_ignores_a_share_of_resist_and_caps(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Stiletto",))
    v = hero(w, "B", "Warden", (180.0, 220.0), items=("Chainmail",))
    assert math.isclose(w.resist(v, "ad", src=a), 0.18 * 0.90)
    assert math.isclose(w.resist(v, "sd", src=a), 0.0)            # AD penetration only
    k = hero(w, "A", "Captain", (176.0, 224.0), items=("Witchbane Needle", "Shadow Cloak"))
    assert math.isclose(w.penetration(k, "sd"), 0.25)
    ITEMS["_test pen"] = {"tier": 1, "cost": 0, "pen_sd": 0.10}
    try:
        k.items.append("_test pen")
        assert math.isclose(w.penetration(k, "sd"), 0.25)         # capped at 25%
    finally:
        k.items.remove("_test pen")
        del ITEMS["_test pen"]


def test_penetration_in_a_real_hit(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Stiletto",))
    v = quiet(hero(w, "B", "Warden", (176.0, 228.0), items=("Chainmail",), dummy=True))
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)
    regen = 2.0 * 0.1                                              # Chainmail's +2 health per second, one 0.1 s tick
    assert math.isclose(lost(v) + regen, a.damage * (1 - 0.18 * 0.90))


# ---------------- Tier 1 ----------------

def test_field_rations_heals_the_nearest_ally(gm, nav):
    w = arena(gm, nav)
    hero(w, "A", "Sunshine", (176.0, 220.0), items=("Field Rations",))
    near = quiet(hero(w, "A", "Warden", (180.0, 220.0)))
    far = quiet(hero(w, "A", "Diplomat", (186.0, 220.0)))
    near.hp, far.hp = 300.0, 300.0
    run(w, 1.0)
    assert math.isclose(near.hp, 304.0) and math.isclose(far.hp, 300.0)


def test_beggars_purse_gives_souls_not_xp(gm, nav):
    w = arena(gm, nav)
    w.t = 1200.0                                                   # full power from 20:00 (Dan, Dec 14)
    u = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Beggar's Purse",), souls=10000)
    s0, e0, x0 = u.souls, u.souls_earned, u.xp_earned
    run(w, 10.0)
    assert math.isclose(u.souls, s0 + 30.0) and u.souls_earned == e0 and u.xp_earned == x0


def test_finishers_edge_on_heroes_below_half(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Finisher's Edge",))
    v = quiet(hero(w, "B", "Warden", (176.0, 228.0), dummy=True))
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)
    assert math.isclose(lost(v), a.damage)                         # full health: no bonus
    v.hp = 0.4 * v.max_hp
    h0 = v.hp
    a.cd = 0.0
    run(w, 0.1)
    assert math.isclose(h0 - v.hp, a.damage * 1.08)


def test_hobbling_bolt_slows_heroes(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Hobbling Bolt",))
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    s0 = w.eff_speed(v)
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)
    assert math.isclose(w.eff_speed(v), s0 * 0.85)
    w.order_hold(a.uid)
    run(w, 1.1)
    assert math.isclose(w.eff_speed(v), s0)


def test_barbed_gauntlet_thorns(gm, nav):
    w = arena(gm, nav)
    a = quiet(hero(w, "A", "Diplomat", (176.0, 220.0)))
    v = hero(w, "B", "Warden", (176.0, 228.0), items=("Barbed Gauntlet",), dummy=True)
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)                                                    # the attack lands; thorns land next tick
    run(w, 0.1)
    assert math.isclose(lost(a), (20.0 + 0.02 * v.max_hp) * (1 - w.resist(a, "sd")))


def test_iron_will_shortens_crowd_control(gm, nav):
    w = arena(gm, nav)
    src = hero(w, "A", "Diplomat", (176.0, 220.0))
    v = hero(w, "B", "Warden", (180.0, 220.0), items=("Iron Will",))
    w.cc(v, "stun", 1, 1.0, src)
    w.cc(v, "shred", 0.1, 1.0, src, {"type": "ad"})
    w.cc(v, "slow", 0.3, 1.0, src)
    w.cc(v, "knockup", 1, 1.0, src)
    w._apply_cc()
    assert math.isclose(v.st["stun"][0][1] - w.t, 0.8)
    for k in ("shred", "slow", "knockup"):                         # Items doc ruling: stuns, roots, disarms, silences only
        assert math.isclose(v.st[k][0][1] - w.t, 1.0)


def test_kobold_cleaver_on_troopers(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Kobold Cleaver",))
    t = trooper(w, "B", (186.0, 220.0))
    w.order_attack(a.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(lost(t), a.damage * 1.3)


# ---------------- Tier 2 actives ----------------

def test_saints_reliquary_heals_allies_near(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Saint's Reliquary",))
    m = quiet(hero(w, "A", "Warden", (182.0, 220.0)))
    far = quiet(hero(w, "A", "Diplomat", (190.0, 220.0)))
    m.hp, far.hp = 300.0, 300.0
    assert w.order_item(s.uid, "Saint's Reliquary")
    w.step()
    assert math.isclose(m.hp, 300.0 + 0.10 * m.max_hp * 1.15) and math.isclose(far.hp, 300.0)
    assert not w.order_item(s.uid, "Saint's Reliquary")            # 60 s cooldown


def test_shepherds_crook_dispels_one_ally(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Shepherd's Crook",))
    m = hero(w, "A", "Warden", (182.0, 220.0))
    e = hero(w, "B", "Diplomat", (190.0, 220.0))
    w.cc(m, "stun", 1, 2.0, e)
    w._apply_cc()
    assert w.stunned(m)
    s0 = m.speed
    assert w.order_item(s.uid, "Shepherd's Crook", target=m.uid)
    assert not w.stunned(m) and math.isclose(w.eff_speed(m), s0 * 1.2)
    w2 = arena(gm, nav)
    s2 = hero(w2, "A", "Sunshine", (176.0, 220.0), items=("Shepherd's Crook",))
    far = hero(w2, "A", "Warden", (200.0, 220.0))
    assert not w2.order_item(s2.uid, "Shepherd's Crook", target=far.uid)
    assert w2.t + 1e-9 >= s2.item_cd.get("Shepherd's Crook", 0.0)   # a failed use costs no cooldown


def test_warhorn_speeds_allies_near(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Warhorn of Marching",))
    m = hero(w, "A", "Warden", (184.0, 220.0))
    far = hero(w, "A", "Diplomat", (200.0, 220.0))
    b = (w.eff_speed(s), w.eff_speed(m), w.eff_speed(far))
    assert w.order_item(s.uid, "Warhorn of Marching")
    assert math.isclose(w.eff_speed(s), b[0] * 1.25) and math.isclose(w.eff_speed(m), b[1] * 1.25)
    assert math.isclose(w.eff_speed(far), b[2])


def test_shadow_cloak_invisible_until_attacking(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Shadow Cloak",))
    assert w.order_item(k.uid, "Shadow Cloak") and w.invisible(k)
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    w.order_attack(k.uid, v.uid)
    run(w, 0.1)
    assert not w.invisible(k)
    w2 = arena(gm, nav)
    k2 = hero(w2, "A", "Diplomat", (176.0, 220.0), items=("Shadow Cloak",))
    w2.order_item(k2.uid, "Shadow Cloak")
    run(w2, 2.1)
    assert not w2.invisible(k2)                                    # 2 s


# ---------------- Tier 2 passives ----------------

def test_backstabbers_blade_first_hit_after_quiet(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Backstabber's Blade",))
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    w.order_attack(a.uid, v.uid)
    hits = []
    for _ in range(40):
        before = v.hp
        w.step()
        if v.hp < before:
            hits.append(before - v.hp)
    keep = 1 - w.resist(v, "ad", src=a)
    assert math.isclose(hits[0], a.damage * 1.8 * keep) and math.isclose(hits[1], a.damage * keep)


def test_reapers_scythe_heals_on_takedown_and_hits_low_heroes(gm, nav):
    w = arena(gm, nav)
    a = quiet(hero(w, "A", "Diplomat", (176.0, 220.0), items=("Reaper's Scythe",)))
    v = quiet(hero(w, "B", "Warden", (176.0, 228.0), dummy=True))
    a.hp = 300.0
    v.hp = 0.4 * v.max_hp
    h0 = v.hp
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)
    assert math.isclose(h0 - v.hp, a.damage * 1.12)
    v.hp = 1.0
    a.cd = 0.0
    run(w, 0.2)
    assert not v.alive and math.isclose(a.hp, 300.0 + 0.10 * a.max_hp)


def test_longbow_far_shots(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Longbow of the Marches",))
    near = trooper(w, "B", (180.0, 220.0))
    w.order_attack(a.uid, near.uid)
    run(w, 0.1)
    assert math.isclose(lost(near), a.damage)
    far_d = 0.8 * w.eff_range(a)
    far = trooper(w, "B", (176.0 + far_d, 220.0))
    w.order_attack(a.uid, far.uid)
    a.cd = 0.0
    run(w, 0.1)
    assert math.isclose(lost(far), a.damage * 1.15)


def test_trollhunters_edge_max_health_hits(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Trollhunter's Edge",))
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)
    assert math.isclose(lost(v), a.damage + 0.03 * v.max_hp)
    w2 = arena(gm, nav)
    a2 = hero(w2, "A", "Diplomat", (176.0, 220.0), items=("Trollhunter's Edge",))
    t = trooper(w2, "B", (186.0, 220.0))
    t.hp = t.max_hp = 5000.0
    w2.order_attack(a2.uid, t.uid)
    run(w2, 0.1)
    assert math.isclose(lost(t), a2.damage + 40.0)                 # capped at 40 on troopers and monsters


def test_pit_fighters_belt_stacks_to_five(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Pit Fighter's Belt",))
    a.attack_speed = 5.0                                           # test only: many hits quickly
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    w.order_attack(a.uid, v.uid)
    run(w, 0.25)
    n = sum(1 for s in a.st.get("resist", []) if s[3].get("from") == "belt" and s[1] > w.t)
    assert 1 <= n < 5
    run(w, 2.0)
    assert sum(1 for s in a.st.get("resist", []) if s[3].get("from") == "belt" and s[1] > w.t) == 5
    assert math.isclose(w.resist(a, "ad"), 1 - 0.97 ** 5)


def test_beastbane_harness_on_monsters(gm, nav):
    w = arena(gm, nav)
    a = quiet(hero(w, "A", "Diplomat", (176.0, 220.0), items=("Beastbane Harness",)))
    m1 = w._spawn_monster("small", "small", (186.0, 220.0), 5000, 0.0, "g", "g", "m1")
    w._spawn_monster("small", "small", (196.0, 230.0), 5000, 0.0, "g", "g", "m2")   # keeps the camp alive
    w.order_attack(a.uid, m1.uid)
    run(w, 0.1)
    assert math.isclose(lost(m1), a.damage * 1.35)
    a.hp = 300.0
    m1.hp = 1.0
    a.cd = 0.0
    run(w, 0.1)
    assert not m1.alive and math.isclose(a.hp, 300.0 + 0.08 * a.max_hp)


# ---------------- the AI pressing item actives (O2_ITEM_ACTIVES test switch) ----------------

def _brain(w, monkeypatch):
    import o2.jobs as J
    monkeypatch.setattr(J, "ITEM_ACTIVES", True)

    class B(J.JobsMixin):
        pass
    b = B()
    b.w = w
    return b


def test_ai_uses_sash_under_stun_and_crook_on_a_held_ally(gm, nav, monkeypatch):
    w = arena(gm, nav)
    b = _brain(w, monkeypatch)
    g = hero(w, "A", "Warden", (176.0, 220.0), items=("Duelist's Sash",))
    s = hero(w, "A", "Sunshine", (182.0, 220.0), items=("Shepherd's Crook",))
    m = hero(w, "A", "Diplomat", (186.0, 220.0))
    e = hero(w, "B", "Captain", (190.0, 220.0))
    w.cc(g, "stun", 1, 1.5, e)
    w.cc(m, "root", 1, 1.5, e)
    w._apply_cc()
    b.item_actives(g)
    b.item_actives(s)
    assert not w.stunned(g) and w.unstoppable(g)
    assert not w._has(m, "root")


def test_ai_uses_reliquary_when_allies_are_hurt(gm, nav, monkeypatch):
    w = arena(gm, nav)
    b = _brain(w, monkeypatch)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Saint's Reliquary",))
    m = hero(w, "A", "Warden", (180.0, 220.0))
    b.item_actives(s)
    assert "Saint's Reliquary" not in s.item_cd                    # nobody hurt: held
    m.hp = 0.35 * m.max_hp
    b.item_actives(s)
    assert "Saint's Reliquary" in s.item_cd
