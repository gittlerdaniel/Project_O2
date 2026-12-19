"""Starter items, the Regen Flask, Safeguard and Prowler (Dan, Dec 14; Items doc "Starter items" and Tier 1 24-25)."""
import math

import pytest

from o2.brain import Brain
from o2.gamemap import GameMap
from o2.items import ITEMS, grow_frac
from o2.nav import Nav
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


def test_growth_runs_from_20_percent_to_full_at_20_minutes():
    assert math.isclose(grow_frac(0.0), 0.20) and math.isclose(grow_frac(600.0), 0.60)
    assert math.isclose(grow_frac(1200.0), 1.0) and math.isclose(grow_frac(3000.0), 1.0)


def test_hunters_knife_starts_at_20_percent(gm, nav):
    w = arena(gm, nav)
    z = quiet(hero(w, "A", "Diplomat", (176.0, 220.0), items=("Hunter's Knife",)))
    assert math.isclose(w.item_total(z, "ad"), 2.4) and math.isclose(w.item_total(z, "health"), 30.0)
    z.hp = 300.0
    t = trooper(w, "B", (186.0, 220.0))
    w.order_attack(z.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(lost(t), z.damage * 1.04, rel_tol=1e-4)


def test_growing_health_is_added_to_current_health(gm, nav):
    w = arena(gm, nav)
    u = quiet(hero(w, "A", "Sunshine", (176.0, 220.0), items=("Beggar's Purse",)))
    m0, h0 = u.max_hp, u.hp
    w.t = 600.0
    w.step()
    assert math.isclose(u.max_hp - m0, 200 * (grow_frac(w.t) - 0.20), rel_tol=1e-6)
    assert math.isclose(u.hp - h0, u.max_hp - m0, rel_tol=1e-6)


def _flask_fight(gm, nav, drink):
    w = arena(gm, nav)
    u = quiet(hero(w, "A", "Sunshine", (176.0, 220.0), items=("Regen Flask",)))
    e = quiet(hero(w, "B", "Warden", (176.0, 228.0)))
    u.hp = 500.0
    if drink:
        assert w.order_item(u.uid, "Regen Flask")
    w.order_attack(e.uid, u.uid)
    run(w, 6.0)
    return w, u


def test_flask_keeps_healing_through_damage_and_refills_in_base(gm, nav):
    _, plain = _flask_fight(gm, nav, False)
    w, u = _flask_fight(gm, nav, True)
    assert math.isclose(u.hp - plain.hp, 75.0, abs_tol=1e-6)      # the full 75 went in while being hit
    assert u.flask_charges == 1
    assert w.order_item(u.uid, "Regen Flask") and u.flask_charges == 0
    run(w, 5.1)
    assert not w.order_item(u.uid, "Regen Flask")                  # empty
    u.pos = u.base
    w.step()
    assert u.flask_charges == 2                                    # refilled in base


def test_flask_heal_total_is_75(gm, nav):
    w = arena(gm, nav)
    u = quiet(hero(w, "A", "Sunshine", (176.0, 220.0), items=("Regen Flask",)))
    u.hp = 300.0
    w.order_item(u.uid, "Regen Flask")
    run(w, 6.0)
    assert math.isclose(u.hp, 375.0, abs_tol=1e-6)


def test_safeguard_shields_the_nearest_ally_once_per_30_s(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Safeguard",))
    v = quiet(hero(w, "A", "Warden", (180.0, 220.0)))
    far = quiet(hero(w, "A", "Diplomat", (186.0, 220.0)))
    e = quiet(hero(w, "B", "Firefighter", (180.0, 226.0)))
    v.hp = 0.31 * v.max_hp
    w.order_attack(e.uid, v.uid)
    for _ in range(30):
        w.step()
        if v.barriers:
            break
    assert v.barriers
    assert s.item_cd["Safeguard"] > w.t + 29.0
    far.hp = 0.2 * far.max_hp
    w._item_low_health(far)
    assert not far.barriers                                        # on cooldown, and not the nearest ally


def test_safeguard_barrier_size(gm, nav):
    w = arena(gm, nav)
    s = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Safeguard",))
    v = quiet(hero(w, "A", "Warden", (180.0, 220.0)))
    v.hp = 0.25 * v.max_hp
    w._item_low_health(v)
    assert math.isclose(v.barriers[-1][0], 120.0 + 0.05 * s.max_hp)
    assert math.isclose(v.barriers[-1][1], w.t + 3.0)


def test_prowler_slows_on_the_first_hit_after_5_s_quiet(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Prowler",))
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    s0 = w.eff_speed(v)
    w.order_attack(a.uid, v.uid)
    run(w, 0.1)
    assert math.isclose(w.eff_speed(v), s0 * 0.75)
    run(w, 1.6)                                                    # slow over; still hitting, so no new slow
    assert math.isclose(w.eff_speed(v), s0)


def test_starter_choice_follows_position_and_spike(gm, nav):
    w = arena(gm, nav)
    cases = [("Mara", "ADC", "Blade"), ("Wickward", "ADC", "Shield"), ("Rhomir", "SDC", "Ring"),
             ("Vaelos", "SDC", "Shield"), ("Yago", "Tank", "Shield"), ("Nadaar", "Tank", "Shield"),
             ("Puck", "Support", "Beggar's Purse"), ("Ghasha", "Jungle", "Hunter's Knife"),
             ("Ivar", "ADC", "Shield"), ("Ivar", "Jungle", "Hunter's Knife"), ("Maelyn", "Support", "Beggar's Purse")]
    for name, pos, want in cases:
        u = hero(w, "A", name, (176.0, 220.0))
        u.position = pos
        b = Brain(w, {u.uid: "mid"})
        assert b.starter_of(u) == want, (name, pos)


def test_shop_buys_starter_and_flask_then_sells_them_for_items(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Mara", None, souls=600)
    u.position = "ADC"
    b = Brain(w, {u.uid: "left"})
    b.shop(u)
    assert u.items == ["Blade", "Regen Flask"] and math.isclose(u.souls, 0.0)
    u.items = u.items + ["Hip Dagger", "Hobbling Bolt", "Storm Gauntlet"]
    u.souls = 4800
    b.shop(u)                                                      # full: the flask goes first, then the Blade
    assert "Regen Flask" not in u.items and "Longbow of the Marches" in u.items


def test_junglers_and_supports_keep_their_starter(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Torvar", None, souls=0)
    b = Brain(w, {u.uid: "jungle"})
    b.state[u.uid]["started"] = True
    u.items = ["Hunter's Knife", "Prowler", "Beastbane Harness", "Bloodthirst", "Duelist's Sash"]
    u.souls = 10 ** 5
    b.shop(u)
    assert "Hunter's Knife" in u.items


def test_builds_hold_no_starters_and_junglers_buy_no_prowler(gm, nav):
    """Dec 15 (Roster builds): starters are bought apart from the build lists, and Junglers and Supports keep theirs
    with one Tier 2 fewer, so no build lists a starter, Prowler or Safeguard."""
    from o2.kits_o2 import BUILDS_O2
    from o2.draft import POSITION_BUILDS
    starters = {"Blade", "Ring", "Shield", "Hunter's Knife", "Beggar's Purse", "Prowler", "Safeguard"}
    for b_ in list(BUILDS_O2.values()) + list(POSITION_BUILDS.values()):
        assert not starters & set(b_)
    w = arena(gm, nav)
    u = hero(w, "A", "Torvar", None)
    b = Brain(w, {u.uid: "jungle"})
    assert b.build_of(u) == ["Beastbane Harness", "Bloodthirst", "Resilience", "Reaper's Scythe"]   # 1.0.9 (Dan, Dec 18)
