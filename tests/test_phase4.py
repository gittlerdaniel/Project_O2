"""Phase 4 tests: abilities. Every one of the six test Heroes' 24 abilities is checked against its Roster
numbers (converted by Dan's Dec 9 rules), plus the shared rules: ability points, resists, cooldowns, charges
and crowd control. Positions are on the river (y = 220), which has no walls, unless a test needs a wall."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import World, DT
from o2.kits import KITS


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def arena(gm, nav):
    w = World(gm, nav, waves=False, structures=False, jungle=False)
    w.dodging = False                     # Phase 4/5 rules tests check what abilities do when they land
    return w


_slot = [10]


def hero(w, team, name, pos, tiers=(0, 0, 0, 0), dummy=False):
    """A Hero standing still. tiers: the tier of each ability (None = locked). A dummy doesn't attack or regen."""
    _slot[0] += 1
    u = w.add_hero(team, name, pos=pos, slot=_slot[0])
    w.set_kit(u, list(tiers))
    u.mode = "idle"                       # stands still and never attacks unless a test orders it
    if dummy:
        u.range = 0.0
        u.data = dict(u.data, health_regen=0.0)
    return u


def trooper(w, team, pos, role="close"):
    """A frozen trooper that doesn't fight back."""
    before = {u.uid for u in w.units.values() if u.kind == "trooper"}
    w._spawn_wave()
    new = [u for u in w.units.values() if u.kind == "trooper" and u.uid not in before]
    keep = next(u for u in new if u.team == team and u.role == role)
    for u in new:
        if u is not keep:
            del w.units[u.uid]
    keep.pos, keep.progress, keep.path, keep.speed, keep.damage = (float(pos[0]), float(pos[1])), 0.0, [], 0.0, 0.0
    return keep


def lost(u):
    return u.max_hp - u.hp


def ev(w, kind):
    return [e for e in w.log if e["e"] == kind]


def run(w, secs):
    w.run_until(round(w.t + secs, 6))


def level(w, u, lv):
    from o2.world import LEVEL_SOULS
    w._give(u, LEVEL_SOULS[lv - 1] - u.souls_earned)
    assert u.level == lv


# ======================= shared rules =======================

def test_ability_points_skill_order(gm, nav):
    """Dan, Dec 9 (replaces lowest-tier-first): levels 1-3 unlock the basics in skill order; a basic's T2 needs
    level 4 and T3 level 7; the ultimate unlocks at 6 and takes T1/T2/T3 at 9/12/15; other points follow the
    skill order; everything is T3 at 16."""
    import o2.abilities as ab_mod
    w = arena(gm, nav)
    saved = ab_mod.SKILL_ORDER.pop("Captain", None)          # the default order (slot 0, 1, 2) first
    u = w.add_hero("A", "Captain", pos=(176.0, 220.0))
    seen = []
    for lv in range(1, 17):
        if lv > 1:
            level(w, u, lv)
        seen.append(tuple((ab["tier"] if ab["unlocked"] else None) for ab in u.ab))
    assert seen[0] == (0, None, None, None)
    assert seen[2] == (0, 0, 0, None)
    assert seen[4] == (2, 0, 0, None)                    # main ability T2 at 5
    assert seen[5] == (2, 0, 0, 0)                       # the ultimate at 6
    assert seen[6] == (3, 0, 0, 0)                       # main ability maxed at 7
    assert [s[3] for s in seen[8:15]] == [1, 1, 1, 2, 2, 2, 3]   # ultimate T1/T2/T3 at 9/12/15
    assert seen[10] == (3, 3, 0, 1)                      # second ability maxed at 11
    assert seen[15] == (3, 3, 3, 3)                      # 4 unlocks + 12 tiers = 16 points
    # a different skill order: Broadside Blast first, then Anchor Bolt
    ab_mod.SKILL_ORDER["Captain"] = [2, 0, 1]
    try:
        v = w.add_hero("B", "Captain", pos=(176.0, 230.0), slot=1)
        for lv in range(2, 8):
            level(w, v, lv)
        assert tuple(ab["tier"] for ab in v.ab) == (0, 0, 3, 0)
    finally:
        ab_mod.SKILL_ORDER.pop("Captain", None)
        if saved is not None:
            ab_mod.SKILL_ORDER["Captain"] = saved


def test_resists_multiply_and_shreds_subtract(gm, nav):
    """Dan, Dec 9: percentage resists; sources multiply (two 20% sources = 36%); shreds subtract after and can
    go below 0 (more damage taken); AD resist doesn't touch SD damage; pure damage ignores resists."""
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (176.0, 220.0))
    w.add_status(u, "resist", 0.20, 10, None, {"type": "ad"})
    w.add_status(u, "resist", 0.20, 10, None, {"type": "ad"})
    assert math.isclose(w.resist(u, "ad"), 0.36) and w.resist(u, "sd") == 0.0
    w.add_status(u, "shred", 0.35, 10, None, {"type": "ad"})
    assert math.isclose(w.resist(u, "ad"), 0.01)
    w.add_status(u, "shred", 0.35, 10, None, {"type": "ad"})
    assert math.isclose(w.resist(u, "ad"), -0.34)       # takes 34% more AD damage
    assert w.resist(u, "pure") == 0.0


def test_cooldowns_and_charges(gm, nav):
    """Cooldowns start on cast. Skarn Inkjet has 2 charges, coming back one per 16 s."""
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (100.0, 220.0), tiers=(0, 0, 0, 0))
    assert w.order_cast(k.uid, 0, point=(120.0, 220.0))
    run(w, 0.5)
    assert not w.order_cast(k.uid, 0, point=(120.0, 220.0))
    assert ev(w, "cast_fail")[-1]["why"] == "on cooldown"
    run(w, 20.0)
    assert w.order_cast(k.uid, 0, point=(120.0, 220.0))
    run(w, 0.1)                                                  # one cast at a time
    assert w.order_cast(k.uid, 1, point=(120.0, 220.0))
    run(w, 0.5)
    assert w.order_cast(k.uid, 1, point=(120.0, 220.0))
    run(w, 0.5)
    assert not w.order_cast(k.uid, 1, point=(120.0, 220.0))     # both charges used
    run(w, 15.3)
    assert w.order_cast(k.uid, 1, point=(120.0, 220.0))         # one back after 16 s
    run(w, 0.2)
    assert not w.order_cast(k.uid, 1, point=(120.0, 220.0))


def test_unstoppable_blocks_crowd_control(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Warden", (176.0, 220.0), tiers=(0, 0, 0, 3))
    e = hero(w, "B", "Sunshine", (186.0, 220.0), dummy=True)
    w.order_cast(m.uid, 3)                                       # T3 Tether Shackles: unstoppable until the pull
    run(w, 0.2)
    w.cc(m, "stun", 1, 2.0, e)
    w._apply_cc()
    assert not w._has(m, "stun") and ev(w, "cc_blocked")


def test_root_disarm_and_slows(gm, nav):
    """Root: no walking or movement abilities, attacks still allowed. Disarm: no basic attacks.
    Two slows don't add up: only the strongest counts (League)."""
    w = arena(gm, nav)
    n = hero(w, "A", "Peace", (176.0, 220.0), tiers=(0, 0, 0, None))
    w.add_status(n, "root", 1, 5.0)
    assert not w.can_move(n) and w.can_attack(n)
    assert not w.order_cast(n.uid, 1, point=(176.0, 240.0)) and ev(w, "cast_fail")[-1]["why"] == "rooted"
    w.add_status(n, "disarm", 1, 5.0)
    assert not w.can_attack(n)
    w2 = arena(gm, nav)
    z = hero(w2, "A", "Diplomat", (176.0, 220.0))
    w2.add_status(z, "slow", 0.30, 5.0)
    w2.add_status(z, "slow", 0.20, 5.0)
    assert math.isclose(w2.eff_speed(z), 7.3 * 0.70)


def test_abilities_never_hit_structures(gm, nav):
    w = World(gm, nav, waves=False, jungle=False)
    w.dodging = False
    k = hero(w, "A", "Captain", (176.0, 262.0), tiers=(0, 0, 0, 0))
    w.order_cast(k.uid, 3, point=(176.0, 275.0))                 # Dread Tide on the B mid Pillar
    run(w, 1.5)
    pil = next(s for s in w.structs if s.name == "B-pillar-mid")
    assert pil.hp == pil.max_hp


# ======================= Warden =======================

def test_warden_discipline(gm, nav):
    """Barrier 200 (+0.8 SD), 5 s, +15% move speed; T3: barrier 320 and +20% attack speed."""
    w = arena(gm, nav)
    m = hero(w, "A", "Warden", (176.0, 220.0), tiers=(0, 0, 0, None))
    level(w, m, 6)                                               # spirit power 10
    w.order_cast(m.uid, 0)
    run(w, 0.1)
    assert math.isclose(m.barriers[0][0], 200 + 0.8 * 10)
    assert math.isclose(w.eff_speed(m), 6.8 * 1.15)
    e = hero(w, "B", "Diplomat", (186.0, 220.0))
    w.order_attack(e.uid, m.uid)
    hp0 = m.hp
    run(w, 1.0)
    assert m.hp >= hp0 - 1e-9 and m.barriers[0][0] < 208       # hits went into the barrier
    run(w, 5.0)
    assert not m.barriers
    w2 = arena(gm, nav)
    m2 = hero(w2, "A", "Warden", (176.0, 220.0), tiers=(3, 0, 0, None))
    w2.order_cast(m2.uid, 0)
    run(w2, 0.1)
    assert m2.barriers[0][0] == 320 and math.isclose(w2.eff_attack_speed(m2), m2.attack_speed * 1.2)
    assert math.isclose(m2.barriers[0][1] - w2.t, 8.0)          # it fired this tick and lasts 8 s


def test_warden_aura_farm(gm, nav):
    """Radius 7.5 m for 8 s; damage per second ramps from 18 to 108 over 5 s; 20% slow; recast ends it."""
    w = arena(gm, nav)
    m = hero(w, "A", "Warden", (176.0, 220.0), tiers=(0, 0, 0, None))
    near = hero(w, "B", "Firefighter", (183.0, 220.0), dummy=True)
    far = hero(w, "B", "Sunshine", (184.0, 220.0), dummy=True)
    w.order_cast(m.uid, 1)
    run(w, 0.1)
    assert math.isclose(w.eff_speed(near), 6.6 * 0.8)
    run(w, 9.0)
    want = sum((18 + 90 * min(1.0, k * DT / 5.0)) * DT for k in range(81))
    assert math.isclose(lost(near), want, rel_tol=1e-6) and lost(far) == 0
    w2 = arena(gm, nav)
    m2 = hero(w2, "A", "Warden", (176.0, 220.0), tiers=(0, 0, 0, None))
    v2 = hero(w2, "B", "Firefighter", (180.0, 220.0), dummy=True)
    w2.order_cast(m2.uid, 1)
    run(w2, 1.0)
    w2.order_cast(m2.uid, 1, recast=True)
    run(w2, 0.1)
    hp = v2.hp
    run(w2, 2.0)
    assert v2.hp == hp


def test_warden_freight_drop(gm, nav):
    """Leaps 18 m; lands dealing 140 + 150% AD to enemies within 6 m and stunning them 1.5 s."""
    w = arena(gm, nav)
    m = hero(w, "A", "Warden", (100.0, 220.0), tiers=(0, 0, 0, None))
    hit = trooper(w, "B", (121.0, 220.0))
    miss = hero(w, "B", "Sunshine", (125.0, 220.0), dummy=True)
    w.order_cast(m.uid, 2, point=(130.0, 220.0))
    run(w, 1.0)
    assert math.isclose(m.pos[0], 118.0) and math.isclose(m.pos[1], 220.0)
    assert math.isclose(lost(hit), 140 + 1.5 * m.damage) and lost(miss) == 0
    assert w._has(hit, "stun")
    stun = next(e for e in ev(w, "stun") if e["name"] == hit.name)
    assert stun["time"] == 1.5


def test_warden_tether_shackles(gm, nav):
    """Tethers enemy Heroes within 12 m for 2.5 s (30% slow, no movement abilities), then pulls them to 3 m
    and deals 120 (+0.8 SD)."""
    w = arena(gm, nav)
    m = hero(w, "A", "Warden", (176.0, 220.0), tiers=(0, 0, 0, 0))
    a = hero(w, "B", "Peace", (186.0, 220.0), tiers=(0, 0, 0, None), dummy=True)
    b = hero(w, "B", "Sunshine", (190.0, 220.0), dummy=True)
    w.order_cast(m.uid, 3)
    run(w, 0.2)
    assert w._has(a, "tethered") and not w._has(b, "tethered")
    assert math.isclose(w.eff_speed(a), 7.1 * 0.7)
    assert not w.order_cast(a.uid, 1, point=(186.0, 240.0))         # Rising Palm blocked while tethered
    run(w, 3.0)
    assert math.isclose(math.dist(a.pos, m.pos), 3.0, abs_tol=0.01)
    assert math.isclose(lost(a), 120) and lost(b) == 0


# ======================= Firefighter =======================

def test_firefighter_splinter_spin(gm, nav):
    """0.2 s cast; 95 (+0.6 SD) to enemies within 5 m; enemy Heroes disarmed 1.25 s. A stun during the cast
    stops it."""
    w = arena(gm, nav)
    o = hero(w, "A", "Firefighter", (176.0, 220.0), tiers=(0, 0, 0, None))
    h = hero(w, "B", "Diplomat", (180.0, 220.0), dummy=True)
    t = trooper(w, "B", (172.0, 220.0))
    w.order_cast(o.uid, 0)
    run(w, 0.1)
    assert lost(h) == 0                                             # still casting
    run(w, 0.1)
    assert lost(h) == 95 and lost(t) == 95
    assert w._has(h, "disarm") and not w._has(t, "disarm")
    w2 = arena(gm, nav)
    o2 = hero(w2, "A", "Firefighter", (176.0, 220.0), tiers=(0, 0, 0, None))
    h2 = hero(w2, "B", "Diplomat", (180.0, 220.0), dummy=True)
    w2.order_cast(o2.uid, 0)
    w2.add_status(o2, "stun", 1, 1.0)
    w2.cc(o2, "stun", 1, 1.0)
    w2._apply_cc()
    run(w2, 0.5)
    assert lost(h2) == 0 and ev(w2, "cast_interrupted")


def test_firefighter_frost_foam(gm, nav):
    """Cone 18.5 m long, 6 m wide at the end; Chilled 3 s: 20% slow and +10% damage taken from Firefighter's
    abilities."""
    w = arena(gm, nav)
    o = hero(w, "A", "Firefighter", (176.0, 220.0), tiers=(0, 0, 0, None))
    inside = hero(w, "B", "Diplomat", (191.0, 220.0), dummy=True)
    outside = hero(w, "B", "Sunshine", (191.0, 223.0), dummy=True)     # 3 m off the line at 15 m: cone is 2.43 m
    w.order_cast(o.uid, 1, point=(200.0, 220.0))
    run(w, 0.3)
    assert w._has(inside, "amp") and not w._has(outside, "amp")
    assert math.isclose(w.eff_speed(inside), 7.3 * 0.8)
    inside.pos = (180.0, 220.0)
    w.order_cast(o.uid, 0)
    run(w, 0.3)
    assert math.isclose(lost(inside), 95 * 1.10)


def test_firefighter_smoke_eater(gm, nav):
    """Cone 9 m, 4 s, 29 damage per second in 0.25 s ticks; heals her 60% of damage to Heroes."""
    w = arena(gm, nav)
    o = hero(w, "A", "Firefighter", (176.0, 220.0), tiers=(0, 0, 0, None))
    o.data = dict(o.data, health_regen=0.0)
    o.hp = 500.0
    h = hero(w, "B", "Diplomat", (183.0, 220.0), dummy=True)
    w.order_cast(o.uid, 2, target=h.uid)
    run(w, 5.0)
    assert math.isclose(lost(h), 29 * 4, rel_tol=1e-9)              # 16 ticks of 7.25
    assert math.isclose(o.hp, 500 + 0.6 * 29 * 4, rel_tol=1e-9)


def test_firefighter_flashover(gm, nav):
    """After 3 s (can't be interrupted), 175 (+0.9 SD) and a 1.25 s stun to enemy Heroes within 13 m."""
    w = arena(gm, nav)
    o = hero(w, "A", "Firefighter", (176.0, 220.0), tiers=(0, 0, 0, 0))
    h = hero(w, "B", "Diplomat", (186.0, 220.0), dummy=True)
    w.order_cast(o.uid, 3)
    run(w, 1.0)
    w.cc(o, "stun", 1, 1.0)
    w._apply_cc()
    assert not w._has(o, "stun")
    run(w, 2.0)
    assert lost(h) == 0
    run(w, 0.2)
    assert lost(h) == 175 and w._has(h, "stun")


# ======================= Diplomat =======================

def test_diplomat_forward_march(gm, nav):
    """6 s: +20% attack range, +25% attack speed, +1.5 m/s; T1 adds 11.4 + 10% AD to each hit."""
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), tiers=(1, 0, 0, None))
    w.order_cast(z.uid, 0)
    run(w, 0.1)
    assert math.isclose(w.eff_range(z), 11.5 * 1.2) and math.isclose(w.eff_attack_speed(z), z.attack_speed * 1.25)
    assert math.isclose(w.eff_speed(z), 7.3 + 1.5)
    t = trooper(w, "B", (189.0, 220.0))                             # 13 m: only in range with the buff
    w.order_attack(z.uid, t.uid)
    run(w, 0.1)
    assert math.isclose(lost(t), z.damage + 11.4 + 0.1 * z.damage)


def test_diplomat_diplomatic_immunity(gm, nav):
    """Barrier of 30% max health for 6 s; a basic attack hitting it is sent back at full damage 15% of the
    time (forced to always happen here)."""
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), tiers=(0, 0, 0, None))
    e = hero(w, "B", "Warden", (178.0, 220.0))
    e.data = dict(e.data, health_regen=0.0)
    w.order_cast(z.uid, 1)
    run(w, 0.1)
    assert math.isclose(z.barriers[0][0], 0.3 * z.max_hp)

    class Always:
        def random(self):
            return 0.0
    w.rng = Always()
    w.order_attack(e.uid, z.uid)
    run(w, 0.3)
    assert ev(w, "reflect") and math.isclose(lost(e), e.damage, rel_tol=1e-9) and z.hp == z.max_hp


def test_diplomat_detain(gm, nav):
    """Net 24 m at 45 m/s, hits the first enemy: 40 + 35% AD, 30% slow for 2 s; recoil knocks her back 6 m."""
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), tiers=(0, 0, 0, None))
    first = trooper(w, "B", (186.0, 220.0))
    behind = hero(w, "B", "Sunshine", (190.0, 220.0), dummy=True)
    w.order_cast(z.uid, 2, point=(200.0, 220.0))
    run(w, 1.0)
    assert math.isclose(lost(first), 40 + 0.35 * z.damage) and lost(behind) == 0
    assert math.isclose(z.pos[0], 170.0)
    assert w._has(first, "slow")


def test_diplomat_fig_leaf_trap(gm, nav):
    """Hidden at her feet; shows when an enemy Hero is within 1.5 m of its edge; springs when one steps on it:
    80 + 20% AD to enemies within 15 m, bleed 1.5% max health every 0.5 s for 3 s, disarm 2 s."""
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (176.0, 220.0), tiers=(0, 0, 0, 0))
    w.order_cast(z.uid, 3)
    run(w, 0.2)
    trap = next(u for u in w.units.values() if u.kind == "trap")
    z.pos = (150.0, 220.0)
    v = hero(w, "B", "Warden", (176.0, 224.0), dummy=True)
    other = hero(w, "B", "Sunshine", (186.0, 220.0), dummy=True)
    run(w, 0.2)
    assert not trap.revealed
    v.pos = (176.0, 222.4)
    run(w, 0.2)
    assert trap.revealed and trap.alive
    ad = z.damage
    v.pos = (176.0, 220.8)
    run(w, 0.2)
    assert not trap.alive and ev(w, "trap_sprung")
    run(w, 4.0)
    assert math.isclose(lost(other), 80 + 0.2 * ad + 6 * 0.015 * other.max_hp, rel_tol=1e-9)
    assert any(e["name"] == other.name for e in ev(w, "disarm"))


# ======================= Peace =======================

def test_peace_reprimand(gm, nav):
    """Cone 21 m, 60 degrees, blocked by walls: 145 + 155% AD, plus 40 (+1.4 SD) within 8 m."""
    w = arena(gm, nav)
    n = hero(w, "A", "Peace", (176.0, 220.0), tiers=(0, 0, 0, None))
    close = hero(w, "B", "Diplomat", (182.0, 220.0), dummy=True)
    far = hero(w, "B", "Sunshine", (191.0, 220.0), dummy=True)
    w.order_cast(n.uid, 0, point=(200.0, 220.0))
    run(w, 0.1)
    base = 145 + 1.55 * n.damage
    assert math.isclose(lost(close), base + 40) and math.isclose(lost(far), base)
    w2 = arena(gm, nav)
    n2 = hero(w2, "A", "Peace", (160.0, 120.0), tiers=(0, 0, 0, None))   # the West Sector's east wall at x = 154
    hidden = hero(w2, "B", "Diplomat", (150.0, 120.0), dummy=True)
    w2.order_cast(n2.uid, 0, point=(140.0, 120.0))
    run(w2, 0.1)
    assert lost(hidden) == 0


def test_peace_rising_palm(gm, nav):
    """Launches her 22 m in 0.6 s, and she can attack while airborne; T3 blasts 105 + 145% AD within 3.5 m
    of where she leaves."""
    w = arena(gm, nav)
    n = hero(w, "A", "Peace", (120.0, 220.0), tiers=(0, 3, 0, None))
    t = trooper(w, "B", (122.0, 220.0))
    w.order_cast(n.uid, 1, point=(160.0, 220.0))
    run(w, 0.3)
    assert w.can_attack(n)
    run(w, 1.5)
    assert math.isclose(n.pos[0], 120.0 + 52.0)                    # T2 adds 30 m
    assert math.isclose(lost(t), 105 + 1.45 * n.damage)


def test_peace_staggering_blow(gm, nav):
    """4 s stance: attack range doubles (2.6 -> 5.2 m), +50% move speed; the next basic attack on a Hero stuns
    1 s and deals 5% of its max health; then the stance ends."""
    w = arena(gm, nav)
    n = hero(w, "A", "Peace", (176.0, 220.0), tiers=(0, 0, 0, None))
    v = hero(w, "B", "Warden", (181.0, 220.0), dummy=True)
    w.order_cast(n.uid, 2)
    run(w, 0.1)
    assert math.isclose(w.eff_range(n), 5.2) and math.isclose(w.eff_speed(n), 7.1 * 1.5)
    w.order_attack(n.uid, v.uid)
    run(w, 0.1)
    assert math.isclose(lost(v), n.damage + 0.05 * v.max_hp) and w._has(v, "stun")
    assert math.isclose(w.eff_range(n), 2.6)


def test_peace_harsh_discipline(gm, nav):
    """Closes on a Hero within 12 m (0.5 s), 310 + 255% AD, knocks it 12 m back; enemies in that line are
    knocked up and take 80%; a target driven into a wall stops and is stunned 2 s."""
    w = arena(gm, nav)
    n = hero(w, "A", "Peace", (176.0, 220.0), tiers=(0, 0, 0, 0))
    v = hero(w, "B", "Warden", (186.0, 220.0), dummy=True)
    behind = hero(w, "B", "Sunshine", (192.0, 220.0), dummy=True)
    assert w.order_cast(n.uid, 3, target=v.uid)
    run(w, 0.6)
    dmg = 310 + 2.55 * n.damage
    assert math.isclose(lost(v), dmg) and math.isclose(lost(behind), 0.8 * dmg)
    assert any(e["name"] == behind.name for e in ev(w, "knockup"))
    run(w, 1.0)
    assert math.isclose(v.pos[0], 186.0 + 12.0, abs_tol=0.01)
    w2 = arena(gm, nav)
    n2 = hero(w2, "A", "Peace", (175.0, 120.0), tiers=(0, 0, 0, 0))
    v2 = hero(w2, "B", "Warden", (165.0, 120.0), dummy=True)
    w2.order_cast(n2.uid, 3, target=v2.uid)
    run(w2, 1.6)
    assert v2.pos[0] > 154.0 and ev(w2, "wall_slam")
    assert next(e for e in ev(w2, "stun") if e["name"] == "Warden")["time"] == 2


# ======================= Captain =======================

def test_captain_anchor_bolt(gm, nav):
    """Flies to the aimed point (60 m/s) and erupts: 125 (+0.85 SD) within 5 m; enemy Heroes rooted 1.5 s."""
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (176.0, 220.0), tiers=(0, 0, 0, None))
    h = hero(w, "B", "Diplomat", (198.0, 220.0), dummy=True)
    t = trooper(w, "B", (196.0, 223.0))
    w.order_cast(k.uid, 0, point=(196.0, 220.0))
    run(w, 0.3)
    assert lost(h) == 0                                            # 20 m at 60 m/s: still flying
    run(w, 0.2)
    assert lost(h) == 125 and lost(t) == 125 and w._has(h, "root") and not w._has(t, "root")


def test_captain_skarn_inkjet(gm, nav):
    """Cone 7.5 m, 120 degrees: 55 (+0.4 SD), 40% slow 2 s; jets him 6 m back; +5 health per second 3.5 s."""
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (176.0, 220.0), tiers=(0, 0, 0, None))
    h = hero(w, "B", "Diplomat", (181.0, 224.0), dummy=True)          # 39 degrees off the aim: inside 60
    w.order_cast(k.uid, 1, point=(190.0, 220.0))
    run(w, 0.1)
    assert lost(h) == 55 and math.isclose(w.eff_speed(h), 7.3 * 0.6)
    run(w, 0.3)
    assert math.isclose(k.pos[0], 170.0)
    k.hp = 100.0
    run(w, 1.0)
    assert math.isclose(k.hp, 100.0 + (5.0 + 2.0) * 1.0, rel_tol=1e-6)


def test_captain_broadside_blast(gm, nav):
    """Passes through troopers, explodes on the first enemy Hero (4.5 m: 205 + 1.4 SD); recast detonates it."""
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (150.0, 220.0), tiers=(0, 0, 0, None))
    t = trooper(w, "B", (160.0, 220.0))
    h = hero(w, "B", "Diplomat", (175.0, 220.0), dummy=True)
    near = trooper(w, "B", (178.0, 220.0))
    w.order_cast(k.uid, 2, point=(200.0, 220.0))
    run(w, 1.0)
    assert lost(t) == 0 and lost(h) == 205 and lost(near) == 205
    w2 = arena(gm, nav)
    k2 = hero(w2, "A", "Captain", (150.0, 220.0), tiers=(0, 0, 0, None))
    t2 = trooper(w2, "B", (166.0, 220.0))
    w2.order_cast(k2.uid, 2, point=(200.0, 220.0))
    run(w2, 0.2)
    w2.order_cast(k2.uid, 2, recast=True)
    run(w2, 0.2)
    assert lost(t2) == 205                                          # orb at 16 m when detonated


def test_captain_dread_tide(gm, nav):
    """Anywhere on the map, 1 s later: 290 (+1.2 SD) within 24 m, enemy Heroes disarmed 2.25 s."""
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (176.0, 30.0), tiers=(0, 0, 0, 0))
    h = hero(w, "B", "Diplomat", (176.0, 400.0), dummy=True)
    w.order_cast(k.uid, 3, point=(180.0, 410.0))
    run(w, 0.9)
    assert lost(h) == 0
    run(w, 0.3)
    assert lost(h) == 290 and w._has(h, "disarm")


# ======================= Sunshine =======================

def test_sunshine_pressure_relief(gm, nav):
    """4.5 s spray, 55 per second in 0.25 s ticks; then a backblast of 95 within 8 m that shoves him back."""
    w = arena(gm, nav)
    c = hero(w, "A", "Sunshine", (176.0, 220.0), tiers=(0, 0, 0, None))
    h = hero(w, "B", "Warden", (186.0, 220.0), dummy=True)
    near = hero(w, "B", "Diplomat", (180.0, 220.0), dummy=True)
    w.order_cast(c.uid, 0, point=(200.0, 220.0))
    run(w, 5.0)
    assert math.isclose(lost(h), 55 * 4.5, rel_tol=1e-9)
    assert math.isclose(lost(near), 55 * 4.5 + 95, rel_tol=1e-9)
    assert ev(w, "backblast") and c.pos[0] < 176.0


def test_sunshine_radiation_throb(gm, nav):
    """7 m pulse: 70 (+0.5 SD) to enemies, heals allies 55 (+0.5 SD), himself 60% of that."""
    w = arena(gm, nav)
    c = hero(w, "A", "Sunshine", (176.0, 220.0), tiers=(0, 0, 0, None))
    ally = hero(w, "A", "Warden", (180.0, 220.0), dummy=True)
    foe = hero(w, "B", "Diplomat", (182.0, 220.0), dummy=True)
    ally.hp, c.hp = 300.0, 300.0
    c.data = dict(c.data, health_regen=0.0)
    w.order_cast(c.uid, 1)
    run(w, 0.1)
    assert lost(foe) == 70 and math.isclose(ally.hp, 355.0) and math.isclose(c.hp, 300.0 + 0.6 * 55)


def test_sunshine_revel(gm, nav):
    """Himself and allies within 5.5 m: 130 temporary health (+0.5 SD) and +20% move speed for 6 s."""
    w = arena(gm, nav)
    c = hero(w, "A", "Sunshine", (176.0, 220.0), tiers=(0, 0, 0, None))
    ally = hero(w, "A", "Warden", (180.0, 220.0))
    out = hero(w, "A", "Diplomat", (183.0, 220.0))
    w.order_cast(c.uid, 2)
    run(w, 0.1)
    assert c.barriers[0][0] == 130 and ally.barriers[0][0] == 130 and not out.barriers
    assert math.isclose(w.eff_speed(ally), 6.8 * 1.2)


def test_sunshine_solar_flare(gm, nav):
    """12 m slam: 285 (+1.2 SD), 30% slow for 2 s; each Hero hit takes 8 s off the cooldown."""
    w = arena(gm, nav)
    c = hero(w, "A", "Sunshine", (176.0, 220.0), tiers=(0, 0, 0, 0))
    a = hero(w, "B", "Warden", (186.0, 220.0), dummy=True)
    b = hero(w, "B", "Diplomat", (166.0, 220.0), dummy=True)
    w.order_cast(c.uid, 3)
    t0 = w.t
    run(w, 0.1)
    assert lost(a) == 285 and lost(b) == 285 and math.isclose(w.eff_speed(a), 6.8 * 0.7)
    assert math.isclose(c.ab[3]["cd_until"] - t0, 170 - 16)


def test_every_ability_has_a_test():
    from o2.kits_o2 import KITS_O2               # Dan's six O2 Heroes are tested in test_o2_heroes.py
    names = {a["name"] for n, kit in KITS.items() if n not in KITS_O2 for a in kit}
    assert len(names) == 24
    six = ("Grimstag", "Rev", "Vaelos", "Mara", "Allegro", "Lilith")      # newer Heroes have their own test files
    assert len({a["name"] for n, kit in KITS_O2.items() if n in six for a in kit}) == 24


def test_mirrored_teamfight_stays_mirrored(gm, nav):
    """All six Heroes per team at level 6, mirrored, each casting its whole kit at the nearest enemy Hero, then
    fighting: after 20 s both teams are exactly mirrored (simultaneous ticks; chance rolls fixed by events)."""
    w = World(gm, nav, waves=False, structures=False, jungle=False)
    w.dodging = False
    spots = [(150.0, 212.0), (160.0, 210.0), (170.0, 213.0), (182.0, 211.0), (192.0, 214.0), (202.0, 210.0)]
    names = ["Warden", "Firefighter", "Diplomat", "Peace", "Captain", "Sunshine"]
    hs = {}
    for i, (n, p) in enumerate(zip(names, spots)):
        for team in "AB":
            u = w.add_hero(team, n, pos=p if team == "A" else w.map.rot(p), slot=i)
            level(w, u, 6)
            hs[(team, n)] = u
    for step in range(4):
        for slot in (0, 1, 2, 3):
            for team in "AB":
                for n in names:
                    u = hs[(team, n)]
                    foes = [v for v in w.units.values() if v.kind == "hero" and v.team != team and v.alive]
                    if not u.alive or not foes:
                        continue
                    f = min(foes, key=lambda v: (round(math.dist(u.pos, v.pos), 6), v.sym))
                    w.order_cast(u.uid, slot, point=f.pos, target=f.uid if u.kit[slot]["kind"] in ("kick", "drain_cone") else None)
            run(w, 0.5)
        for team in "AB":
            for n in names:
                u = hs[(team, n)]
                if u.alive and u.mode in ("idle", "hold"):
                    w.order_attack_move(u.uid, (176.0, 220.0))
        run(w, 3.0)
    rot = lambda p: (352.0 - p[0], 440.0 - p[1])                # exact (the map's rot() rounds to 3 places)
    a = sorted((n, round(hs[("A", n)].hp, 6), hs[("A", n)].alive, (round(rot(hs[("A", n)].pos)[0], 5), round(rot(hs[("A", n)].pos)[1], 5))) for n in names)
    b = sorted((n, round(hs[("B", n)].hp, 6), hs[("B", n)].alive, (round(hs[("B", n)].pos[0], 5), round(hs[("B", n)].pos[1], 5))) for n in names)
    assert a == b
    assert sum(1 for e in w.log if e["e"] == "cast") >= 48
