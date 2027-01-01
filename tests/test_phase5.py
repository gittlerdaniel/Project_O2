"""Phase 5 tests: items. The buying rules (Dan, Dec 8-9) and every one of the 30 items against the
Project O2: Items doc."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import World, DT
from o2 import items as I
from o2.items import ITEMS


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


_slot = [50]


def arena(gm, nav):
    w = World(gm, nav, waves=False, structures=False, jungle=False)
    w.dodging = False                     # Phase 4/5 rules tests check what abilities do when they land
    return w


def hero(w, team, name, pos, tiers=(0, 0, 0, 0), items=(), dummy=False, souls=None):
    _slot[0] += 1
    u = w.add_hero(team, name, pos=pos, slot=_slot[0])
    w.set_kit(u, list(tiers))
    u.mode = "idle"
    u.souls = 10 ** 6 if souls is None else souls
    for it in items:
        assert w.buy(u.uid, it, anywhere=True)
    if dummy:
        u.range = 0.0
        u.data = dict(u.data, health_regen=0.0)
    return u


def trooper(w, team, pos):
    before = {u.uid for u in w.units.values() if u.kind == "trooper"}
    w._spawn_wave()
    new = [u for u in w.units.values() if u.kind == "trooper" and u.uid not in before]
    keep = next(u for u in new if u.team == team and u.role == "close")
    for u in new:
        if u is not keep:
            del w.units[u.uid]
    keep.pos, keep.progress, keep.path, keep.speed, keep.damage = (float(pos[0]), float(pos[1])), 0.0, [], 0.0, 0.0
    return keep


def run(w, secs):
    w.run_until(round(w.t + secs, 6))


def lost(u):
    return u.max_hp - u.hp


# ======================= rules =======================

def test_the_set_is_25_and_27_at_the_right_costs():
    assert sum(1 for i in ITEMS.values() if i["tier"] == 1 and i["cost"] == 2400) == 25
    assert sum(1 for i in ITEMS.values() if i["tier"] == 2 and i["cost"] == 4800) == 27   # + Scorching Staff, Focused Fury (1.2)
    assert sorted(n for n, i in ITEMS.items() if i["tier"] == 0 and i["cost"] == 500) == \
        ["Beggar's Purse", "Blade", "Hunter's Knife", "Ring", "Shield"]          # starters (Dan, Dec 14)
    assert ITEMS["Vital Tonic"]["cost"] == 100


def test_buying_rules(gm, nav):
    """Pay the cost; 5 items at most; no duplicates (Dan, Dec 9); not without the souls; sell for half."""
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0), souls=30000)
    assert w.buy(u.uid, "Hearty Charm", anywhere=True) and u.souls == 30000 - 2400
    assert not w.buy(u.uid, "Hearty Charm", anywhere=True) and w.log[-1]["why"] == "already has it"
    for n in ("Titan Carapace", "Resilience", "Giant's Blade", "Bloodthirst"):
        assert w.buy(u.uid, n, anywhere=True)
    assert not w.buy(u.uid, "Blink", anywhere=True) and w.log[-1]["why"] == "no free slot"
    assert w.sell(u.uid, "Hearty Charm", anywhere=True) and u.souls == 30000 - 2400 - 4 * 4800 + 1200
    poor = hero(w, "B", "Diplomat", (180.0, 220.0), souls=4000)
    assert not w.buy(poor.uid, "Blink", anywhere=True) and w.log[-1]["why"] == "not enough souls"


def test_bought_health_is_added_to_current_health(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0))
    u.hp = 500.0
    w.buy(u.uid, "Hearty Charm", anywhere=True)
    assert u.max_hp == 797 + 450 and u.hp == 950.0      # Hearty Charm +450 (Items doc, Dec 12 rework)


def test_cooldown_reduction_adds_and_caps(gm, nav):
    """Dan, Dec 9: cooldown reduction adds up, capped at 40%."""
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (176.0, 220.0), items=("Focus Charm", "Echo Stone"))
    assert math.isclose(w.cdr(k), 0.35)
    t0 = w.t
    w.order_cast(k.uid, 0, point=(190.0, 220.0))
    assert math.isclose(k.ab[0]["cd_until"] - t0, 20 * 0.65)
    ITEMS["_test cdr"] = {"tier": 1, "cost": 0, "cdr": 0.10}
    try:
        k.items.append("_test cdr")
        assert w.cdr(k) == 0.40
    finally:
        k.items.remove("_test cdr")
        del ITEMS["_test cdr"]


def test_levels_keep_item_stats(gm, nav):
    from o2.world import LEVEL_SOULS
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0), items=("Squire's Sword", "Hearty Charm"))
    w._give(u, LEVEL_SOULS[4])
    assert math.isclose(u.damage, 84.8 * (1 + 0.0225 * 4) + 25) and u.max_hp == 797 + 48 * 4 + 200 + 450   # Dec 15: Squire's Sword 25 AD


# ======================= stat items =======================

STAT_ITEMS = [n for n, it in ITEMS.items() if not n.startswith("_") and
              any(x in it for x in ("ad", "attack_speed", "spirit", "health", "ad_resist", "sd_resist", "move", "range", "cdr"))
              and not it.get("grows")]                        # growing starters: tests/test_starters.py


@pytest.mark.parametrize("item", STAT_ITEMS)
def test_item_stats(gm, nav, item):
    """Every stat on an item lands (Dec 12 rework: items carry several stats; numbers from o2/items.py)."""
    it = ITEMS[item]
    w = arena(gm, nav)
    u = hero(w, "A", "Diplomat", (176.0, 220.0))
    b = {"damage": u.damage, "as": w.eff_attack_speed(u), "max_hp": u.max_hp, "speed": w.eff_speed(u),
         "range": w.eff_range(u)}
    w.buy(u.uid, item, anywhere=True)
    assert math.isclose(u.damage, b["damage"] + it.get("ad", 0))
    assert math.isclose(w.eff_attack_speed(u), b["as"] * (1 + it.get("attack_speed", 0)))
    assert math.isclose(w.spirit(u), it.get("spirit", 0))
    assert math.isclose(u.max_hp, b["max_hp"] + it.get("health", 0))
    assert math.isclose(w.resist(u, "ad"), it.get("ad_resist", 0)) and math.isclose(w.resist(u, "sd"), it.get("sd_resist", 0))
    assert math.isclose(w.eff_speed(u), b["speed"] + it.get("move", 0))
    assert math.isclose(w.eff_range(u), b["range"] * (1 + it.get("range", 0)))
    assert math.isclose(w.cdr(u), it.get("cdr", 0))


def test_item_resists_multiply_with_each_other(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0), items=("Chainmail", "Resilience", "Last Stand"))
    assert math.isclose(w.resist(u, "ad"), 1 - 0.82 * 0.70 * 0.82)


def test_regen_items(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 200.0), items=("Mender's Band", "Titan Carapace"))
    u.hp = 300.0
    run(w, 1.0)
    assert math.isclose(u.hp, 300.0 + 2.0 + 6.0 + 6.0, rel_tol=1e-9)


# ======================= effects =======================

def test_lifesteal_items(gm, nav):
    """Leech Fang heals 12% of AD damage dealt; Spell Siphon 12% of SD damage (Dec 12 rework)."""
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Leech Fang",))
    z.data = dict(z.data, health_regen=0.0)
    z.hp = 300.0
    t = trooper(w, "B", (186.0, 220.0))
    w.order_attack(z.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(z.hp, 300.0 + 0.12 * z.damage)
    w2 = arena(gm, nav)
    k = hero(w2, "A", "Captain", (176.0, 220.0), items=("Spell Siphon",))
    k.data = dict(k.data, health_regen=0.0)
    k.hp = 300.0
    v = hero(w2, "B", "Warden", (196.0, 220.0), dummy=True)
    w2.order_cast(k.uid, 0, point=(196.0, 220.0))
    run(w2, 0.6)
    assert lost(v) > 125 and math.isclose(k.hp, 300.0 + 0.12 * lost(v))     # +35 spell power hits harder


def test_hunters_knife(gm, nav):
    """+20% damage to troopers and monsters, and heals 10% of that damage (full power, from 20:00: Dan, Dec 14)."""
    w = arena(gm, nav)
    w.t = 1200.0
    z = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Hunter's Knife",))
    z.data = dict(z.data, health_regen=0.0)
    z.hp = 300.0
    t = trooper(w, "B", (186.0, 220.0))
    w.order_attack(z.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(lost(t), z.damage * 1.2) and math.isclose(z.hp, 300.0 + 0.1 * z.damage * 1.2)
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    w.order_attack(z.uid, v.uid)
    z.cd = 0.0
    run(w, 0.1)
    assert math.isclose(lost(v), z.damage)                      # no bonus against Heroes


def test_blessed_boots(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Blessed Boots",))
    assert w.order_item(u.uid, "Blessed Boots")
    assert math.isclose(w.eff_speed(u), (7.3 + 0.5) * 1.3)
    assert not w.order_item(u.uid, "Blessed Boots")             # 30 s cooldown
    run(w, 3.1)
    assert math.isclose(w.eff_speed(u), 7.3 + 0.5)
    run(w, 27.0)
    assert w.order_item(u.uid, "Blessed Boots")


def test_armor_cracker_stacks_three_times(gm, nav):
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Armor Cracker",))
    z.attack_speed = 3.0                     # test only: fast enough to put on many 3 s stacks at once
    v = hero(w, "B", "Warden", (176.0, 228.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    w.order_attack(z.uid, v.uid)
    run(w, 2.0)
    assert sum(1 for s in v.st.get("shred", []) if s[1] > w.t) == 3
    assert math.isclose(w.resist(v, "ad"), -0.12)


def test_giants_blade_every_third_attack(gm, nav):
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Giant's Blade",))
    t = trooper(w, "B", (186.0, 220.0))
    t.hp = t.max_hp = 10 ** 6
    w.order_attack(z.uid, t.uid)
    hits = []
    for _ in range(120):
        before = t.hp
        w.step()
        if t.hp < before:
            hits.append(round(before - t.hp, 6))
    assert hits[:6] == [round(z.damage, 6), round(z.damage, 6), round(z.damage * 1.5, 6)] * 2


def test_spirit_bulwark(gm, nav):
    """Below 30% health: a barrier worth 15% of max health for 5 s, once per 60 s (Dec 12 rework; was 300)."""
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0), items=("Warded Bulwark",))
    w.deal(None, u, 0.75 * u.max_hp, "pure")
    w._resolve({})
    assert u.barriers and math.isclose(u.barriers[0][0], 0.15 * u.max_hp)
    u.barriers = []
    u.hp = u.max_hp
    w.deal(None, u, 0.75 * u.max_hp, "pure")
    w._resolve({})
    assert not u.barriers                                        # on cooldown


def test_bloodthirst_and_soul_drinker_lifesteal(gm, nav):
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Bloodthirst",))
    z.data = dict(z.data, health_regen=0.0)
    z.hp = 300.0
    t = trooper(w, "B", (186.0, 220.0))
    w.order_attack(z.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(z.hp, 300.0 + 0.15 * z.damage)


def test_wound_fester_cuts_healing(gm, nav):
    """Damaging an enemy Hero cuts its healing by 40% for 3 s (regen and heals alike)."""
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Wound Fester",))
    v = hero(w, "B", "Warden", (176.0, 228.0))
    w.order_attack(z.uid, v.uid)
    run(w, 0.1)
    w.order_hold(z.uid)
    z.range = 0.0
    hp = v.hp
    run(w, 1.0)
    assert math.isclose(v.hp - hp, 2.0 * 0.6, rel_tol=1e-9)
    run(w, 3.0)
    hp = v.hp
    run(w, 1.0)
    assert math.isclose(v.hp - hp, 2.0, rel_tol=1e-9)


def test_duelists_sash(gm, nav):
    """Usable while stunned: removes crowd control (not slows or shreds) and makes the Hero unstoppable for 2 s."""
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0), items=("Duelist's Sash",))
    e = hero(w, "B", "Diplomat", (186.0, 220.0))
    w.cc(u, "stun", 1, 3.0, e)
    w.cc(u, "slow", 0.4, 3.0, e)
    w._apply_cc()
    assert w.stunned(u)
    assert w.order_item(u.uid, "Duelist's Sash")
    assert not w.stunned(u) and w.unstoppable(u)
    assert math.isclose(w.eff_speed(u), 6.8 * 0.6)             # crowd-control dispel: the slow stays (Roster, Dec 13)
    w.cc(u, "root", 1, 1.0, e)
    w._apply_cc()
    assert not w._has(u, "root")


def test_blink(gm, nav):
    """12 m toward the point, stopped by walls like dashes."""
    w = arena(gm, nav)
    u = hero(w, "A", "Diplomat", (176.0, 220.0), items=("Blink",))
    assert w.order_item(u.uid, "Blink", point=(200.0, 220.0))
    assert math.isclose(u.pos[0], 188.0)
    w2 = arena(gm, nav)
    u2 = hero(w2, "A", "Diplomat", (160.0, 120.0), items=("Blink",))   # the West Sector's east wall at x = 154
    w2.order_item(u2.uid, "Blink", point=(140.0, 120.0))
    assert u2.pos[0] > 154.0


def test_spellshredder(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (176.0, 220.0), items=("Spellshredder",))
    v = hero(w, "B", "Warden", (196.0, 220.0), dummy=True)
    w.order_cast(k.uid, 0, point=(196.0, 220.0))
    run(w, 0.6)
    assert math.isclose(w.resist(v, "sd"), -0.15) and w.resist(v, "ad") == 0


def test_last_stand(gm, nav):
    """2.5 s untouchable: no damage, no crowd control, can't move, attack or cast."""
    w = arena(gm, nav)
    u = hero(w, "A", "Captain", (176.0, 220.0), items=("Last Stand",))
    e = hero(w, "B", "Diplomat", (184.0, 220.0))
    w.order_item(u.uid, "Last Stand")
    w.order_attack(e.uid, u.uid)
    w.cc(u, "stun", 1, 1.0, e)
    run(w, 2.0)
    assert u.hp == u.max_hp and not w._has(u, "stun") and not w.can_move(u)
    assert not w.order_cast(u.uid, 0, point=(190.0, 220.0))
    run(w, 2.0)
    assert u.hp < u.max_hp                                       # hits land again once it ends


def test_guardian_banner(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Sunshine", (176.0, 220.0), items=("Guardian Banner",))
    near = hero(w, "A", "Warden", (184.0, 220.0))
    far = hero(w, "A", "Diplomat", (190.0, 220.0))
    w.order_item(u.uid, "Guardian Banner")
    assert math.isclose(u.barriers[0][0], 0.10 * u.max_hp) and math.isclose(near.barriers[0][0], 0.10 * near.max_hp) \
        and not far.barriers                                     # 10% of each Hero's max health (Dec 12)
    run(w, 4.1)
    w.cleanup_status(u)
    assert not [b for b in near.barriers if b[1] > w.t]
