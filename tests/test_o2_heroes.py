"""Dan's six baseline O2 Heroes (Dec 10): stats and every ability against the Project O2: Hero Roster (rev 139).
Positions are on the river (y = 220), which has no walls. Damage checks divide out the target's resist."""
import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import World
from tests.test_phase4 import arena, hero, trooper, lost, ev, run, level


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


# ======================= stats =======================

def test_base_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    want = {"Grimstag": (730, 88, 63, 4.8, 0.625, 0.011, 3.5, 0.124, 0.12),        # 1.0.6 (Dan, Dec 17): +4.8 per level
            "Rev": (690, 90, 50, 2.8, 0.625, 0.02, 3.5, 0.11, 0.123),   # 1.0.8: +2% AS growth; 1.1 (Dan, Dec 27): resists
            "Vaelos": (615, 83, 50, 3.3, 0.625, 0.023, 11.0, 0.105, 0.115),    # 1.0.7 (Dan, Dec 17): 50 AD, 9% SD Resist
            "Mara": (675, 80, 59, 3.4, 0.65, 0.034, 12.0, 0.103, 0.124),   # 1.0.8: 0.65
            "Allegro": (640, 65, 48, 3.6, 0.625, 0.034, 10.5, 0.103, 0.115),
            "Lilith": (690, 75, 61, 3.5, 0.67, 0.031, 2.6, 0.115, 0.11)}   # 1.0.8: 690 (+75), 61 AD   # 1.0.E: 12.4% AD Resist
    for i, (n, (hp, hpl, ad, adl, as_, asl, rng, adr, sdr)) in enumerate(want.items()):
        u = hero(w, "A", n, (100.0 + 5 * i, 220.0), tiers=(None,) * 4)
        assert (u.max_hp, u.damage, u.attack_speed, u.range) == (hp, ad, as_, rng)
        assert abs(w.resist(u, "ad") - adr) < 1e-9 and abs(w.resist(u, "sd") - sdr) < 1e-9
        level(w, u, 16)
        assert abs(u.max_hp - (hp + 15 * hpl)) < 1e-6
        assert abs(u.base_damage - (ad + 15 * adl)) < 1e-6
        assert abs(u.attack_speed - as_ * (1 + 15 * asl)) < 1e-9


# ======================= Grimstag =======================

def test_rough_estimate_damage_shred_and_steal(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Grimstag", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Mara", (108.0, 220.0), dummy=True)
    k = keep(w, v, "ad")
    cast(w, g, 0, target=v.uid)
    run(w, 0.2)
    assert abs(lost(v) - (90 + 0.45 * 63) * k) < 0.5                    # 1.0.6: 45% AD
    assert abs(w.resist(v, "ad") - (0.103 * 0 + (1 - (1 - 0.103)) - 0.10)) < 1e-6     # 10.3% - 10 points
    assert abs(w.resist(g, "ad") - (1 - (1 - 0.124) * (1 - 0.10))) < 1e-6                # he gains it (3rd round Dec 16: 12.4%)
    run(w, 5.1)
    assert abs(w.resist(v, "ad") - 0.103) < 1e-6                                         # 5 s


def test_rough_estimate_full_tier_and_out_of_range(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Grimstag", (100.0, 220.0), tiers=(3, None, None, None))
    far = hero(w, "B", "Mara", (110.0, 220.0), dummy=True)                 # 10 m: out of 9 m range
    assert not w.order_cast(g.uid, 0, target=far.uid)
    far.pos = (108.0, 220.0)
    cast(w, g, 0, target=far.uid)
    run(w, 0.2)
    assert abs(w.resist(far, "ad") - (0.103 - 0.20)) < 1e-6             # 20% at full tier (Dec 15; was 30%)
    assert w._has(far, "slow") and abs(g.ab[0]["cd_until"] - w.t - 12) < 0.3 # 1.0.E (Dan, Dec 17): 15 - 3


def test_hook_drag_pulls_what_is_on_the_line(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Grimstag", (100.0, 220.0), tiers=(None, 0, None, None))
    on = hero(w, "B", "Mara", (108.0, 220.0), dummy=True)
    off = hero(w, "B", "Vaelos", (106.0, 223.0), dummy=True)               # 3 m off the 1.5 m line
    k = keep(w, on, "ad")
    cast(w, g, 1, point=(120.0, 220.0))
    run(w, 0.8)
    assert abs(lost(on) - (75 + 0.5 * 63) * k) < 0.5                  # 1.0.7 (Dan, Dec 17): 75 + 50% AD and lost(off) == 0
    assert abs(on.pos[0] - 101.5) < 0.3                                    # to 1.5 m in front of him


def test_spiked_sweep_cone_and_trooper_bonus(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Grimstag", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Mara", (104.0, 220.0), dummy=True)
    t = trooper(w, "B", (103.0, 222.0))
    behind = hero(w, "B", "Vaelos", (97.0, 220.0), dummy=True)
    cast(w, g, 2, point=(110.0, 220.0))
    run(w, 0.5)
    dmg = 65 + 0.35 * 63                                                   # 1.0.10 (Dan, Dec 19): 35% AD
    assert abs(lost(v) - dmg * keep(w, v, "ad")) < 0.5
    assert abs(lost(t) - dmg * 1.5) < 0.5 and lost(behind) == 0


def test_rally_trail_recast_slam_and_banner(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Grimstag", (100.0, 220.0), tiers=(None, None, None, 3))   # T3: the 10% resist (3rd round Dec 16)
    ally = hero(w, "A", "Mara", (100.0, 222.0), dummy=True)
    foe = hero(w, "B", "Vaelos", (112.0, 220.0), dummy=True)
    s0 = w.eff_speed(g)
    cast(w, g, 3)
    run(w, 1.0)
    assert abs(w.eff_speed(g) - s0 * 1.25) < 1e-6                          # +25% while running
    assert abs(w.eff_speed(ally) - ally.speed * 1.20) < 1e-6               # ally on the trail: +20%
    assert abs(w.resist(ally, "ad") - (1 - (1 - 0.103) * 0.9)) < 1e-6     # T3: 10% damage resist (was T2)
    assert w.order_cast(g.uid, 3, recast=True)
    run(w, 0.2)
    assert abs(lost(foe) - (125 + 0.7 * 64) * keep(w, foe, "ad")) < 1.0    # slam, 20 m radius
    w.cc(ally, "slow", 0.5, 2.0)
    run(w, 0.2)
    assert w.eff_speed(ally) >= ally.speed                                 # can't be slowed inside the banner
    run(w, 8.5)
    assert w.banners                                                       # 10 s banner from T2 (3rd round Dec 16)
    run(w, 2.0)
    assert not w.banners


def test_rally_without_recast_expires_with_no_slam(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Grimstag", (100.0, 220.0), tiers=(None, None, None, 0))
    foe = hero(w, "B", "Vaelos", (105.0, 220.0), dummy=True)
    cast(w, g, 3)
    run(w, 7.5)
    assert lost(foe) == 0 and ev(w, "banner_expired") and not ev(w, "banner_slam")


# ======================= Rev =======================

def test_vow_bind_next_hit_roots_with_spell_damage(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rev", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Mara", (104.2, 220.0), dummy=True)                   # 4.2 m: only reachable while empowered
    cast(w, r, 0)
    w.order_attack(r.uid, v.uid)
    run(w, 1.0)                                                            # one basic attack (0.625/s)
    assert ev(w, "vow_bind") and ev(w, "root")
    expect = 50 * keep(w, v, "ad") + 70 * keep(w, v, "sd")               # basic + 70 (+60% SD, 0 SD at level 1)
    assert abs(lost(v) - expect) < 1.0
    assert abs([e for e in w.log if e["e"] == "root"][0]["time"] - 1.2) < 1e-6


def test_argent_pillar_damage_over_time(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rev", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Mara", (108.0, 220.0), dummy=True)
    cast(w, r, 1, point=(108.0, 220.0))
    run(w, 6.0)
    assert abs(lost(v) - 40 * 5 * keep(w, v, "sd")) < 2.0                  # up to 200


def test_wardens_veil_spell_resist_for_allies_in_range(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rev", (100.0, 220.0), tiers=(None, None, 3, None))
    near = hero(w, "A", "Mara", (106.0, 220.0), dummy=True)
    far = hero(w, "A", "Vaelos", (110.0, 220.0), dummy=True)
    cast(w, r, 2)
    run(w, 0.3)
    assert abs(w.resist(near, "sd") - (1 - (1 - 0.124) * (1 - 0.30))) < 1e-6
    assert abs(w.resist(far, "sd") - 0.115) < 1e-6                      # Vaelos 11.5% (1.2)
    assert abs(w.eff_speed(near) - near.speed * 1.15) < 1e-6               # T3 speed
    run(w, 7.2)                                                            # 1.2: 7 s from T2
    assert abs(w.resist(near, "sd") - 0.124) < 1e-6


def test_ascendant_form_heal_recovery_dispel_and_permanent_bonuses(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rev", (100.0, 220.0), tiers=(0, 0, 0, 3))
    assert abs(w.eff_speed(r) - 6.9 * 1.10) < 1e-6   # Dec 16 2nd round (Dan)                        # T1: +10% speed, always
    assert abs(w.resist(r, "sd") - (1 - (1 - 0.123) * 0.9)) < 1e-6   # 12.3% (1.1)           # T2: +10% SD Resist, always
    level(w, r, 6)
    assert abs(w.spirit(r) - 2.0 * 5 * 1.10) < 1e-6                       # T3: +10% Spell Damage, always
    r.hp = 500
    w.cc(r, "slow", 0.4, 5.0)
    cast(w, r, 1, point=(105.0, 220.0))                                   # Argent Pillar on its 20 s cooldown (1.0.6)
    run(w, 0.4)
    cast(w, r, 3)
    run(w, 0.2)
    assert not w._has(r, "slow")                                           # dispelled on cast
    run(w, 4.9)
    assert r.hp > 500 + 25 * 4.5                                           # 25/s (+20% SD)
    assert abs((r.ab[1]["cd_until"] - w.t) - (20 - 5.5 - 4.9 * 0.5)) < 0.25    # 20 s (1.0.6), recovering 50% faster


def test_ascendant_form_longer_crowd_control_near_her(gm, nav):
    w = arena(gm, nav)
    r = hero(w, "A", "Rev", (100.0, 220.0), tiers=(0, None, None, 0))
    v = hero(w, "B", "Mara", (104.2, 220.0), dummy=True)
    cast(w, r, 3)
    run(w, 0.2)
    cast(w, r, 0)
    w.order_attack(r.uid, v.uid)
    run(w, 1.7)
    assert abs([e for e in w.log if e["e"] == "root"][0]["time"] - 1.2 * 1.3) < 1e-6


# ======================= Vaelos =======================

def test_cinder_burst_lands_late_and_second_burst(gm, nav):
    w = arena(gm, nav)
    vl = hero(w, "A", "Vaelos", (100.0, 220.0), tiers=(3, None, None, None))
    v = hero(w, "B", "Mara", (110.0, 220.0), dummy=True)                  # 1.0.9: 11 m range at full tier
    cast(w, vl, 0, point=(110.0, 220.0))
    run(w, 0.9)
    assert lost(v) == 0                                                    # 0.4 s cast + 0.6 s landing
    run(w, 0.3)
    k = keep(w, v, "sd")
    assert abs(lost(v) - 95 * k) < 0.5                                    # 1.2.1 (Dan, Dec 28): 70 (+25)
    run(w, 1.1)
    assert abs(lost(v) - 95 * 1.75 * k) < 0.5                             # explodes again at 75% (1.2.1)


def test_chain_lightning_bounces_without_repeats(gm, nav):
    w = arena(gm, nav)
    vl = hero(w, "A", "Vaelos", (100.0, 220.0), tiers=(None, 0, None, None))
    foes = [hero(w, "B", n, (108.0 + 4 * i, 220.0), dummy=True) for i, n in enumerate(["Mara", "Rev", "Lilith"])]
    ts = [trooper(w, "B", (120.0 + 4 * i, 220.0)) for i in range(4)]
    cast(w, vl, 1, target=foes[0].uid)
    run(w, 2.0)
    hit = [u for u in foes + ts if lost(u) > 0]
    assert len(hit) == 5                                                   # 1.2.1: 4 jumps, 5 targets
    assert all(abs(lost(u) - (43.75 if u.kind == "trooper" else 25) * keep(w, u, "sd")) < 0.5 for u in hit)  # each hit once


def test_cold_cone_damage_and_slow(gm, nav):
    w = arena(gm, nav)
    vl = hero(w, "A", "Vaelos", (100.0, 220.0), tiers=(None, None, 1, None))
    v = hero(w, "B", "Mara", (106.0, 222.0), dummy=True)
    cast(w, vl, 2, point=(110.0, 220.0))
    run(w, 0.6)
    assert abs(lost(v) - 35 * keep(w, v, "sd")) < 0.5                    # Dec 15: 35
    assert abs(w.eff_speed(v) - v.speed * 0.75) < 1e-6                    # T1: 25%


def test_skyfall_damage_per_second(gm, nav):
    w = arena(gm, nav)
    vl = hero(w, "A", "Vaelos", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Grimstag", (115.0, 220.0), dummy=True)
    cast(w, vl, 3, point=(115.0, 220.0))
    run(w, 6.0)
    assert abs(lost(v) - 55 * 4 * keep(w, v, "sd")) < 3.0                 # 1.0.E (Dan, Dec 17): 55/s, up to 220


# ======================= Mara =======================

def test_quarry_bonus_only_on_her_hits(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Mara", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Grimstag", (110.0, 220.0), dummy=True)
    cast(w, m, 1, target=v.uid)
    w.order_attack(m.uid, v.uid)
    run(w, 1.0)                                                            # one hit lands at t = 0
    assert abs(lost(v) - (59 + 55) * keep(w, v, "ad")) < 0.5   # 1.0.7: 35% AD


def test_slip_roll_and_hailfire(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Mara", (100.0, 220.0), tiers=(None, None, 2, 0))
    cast(w, m, 2, point=(90.0, 220.0))
    run(w, 0.5)
    assert abs(m.pos[0] - 92.0) < 0.1                                      # 8 m (T1)
    assert abs(w.eff_attack_speed(m) - 0.65 * 1.25) < 1e-6                # T2: +25% after the roll
    run(w, 2.0)
    cast(w, m, 3)
    run(w, 0.2)
    assert abs(w.eff_attack_speed(m) - 0.65 * 1.80) < 1e-6 and abs(w.eff_range(m) - 15.0) < 1e-6
    run(w, 7.0)
    assert abs(w.eff_range(m) - 12.0) < 1e-6


def test_hailfire_refund_on_takedown(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Mara", (100.0, 220.0), tiers=(None, None, None, 3))
    v = hero(w, "B", "Lilith", (110.0, 220.0), dummy=True)
    cast(w, m, 3)
    left = m.ab[3]["cd_until"] - w.t
    v.hp = 30
    w.order_attack(m.uid, v.uid)
    run(w, 1.0)
    assert not v.alive and abs((m.ab[3]["cd_until"] - w.t) - (left - 1.0 - 10)) < 0.2


# ======================= Allegro =======================

def test_heckle_weakens(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Allegro", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Grimstag", (108.0, 220.0))                          # 1.0.10: Heckle reaches 10 m
    ally = hero(w, "A", "Mara", (110.0, 220.0), dummy=True)
    cast(w, a, 0, target=v.uid)
    run(w, 0.4)
    assert abs(lost(v) - 55 * keep(w, v, "sd")) < 0.5   # 1.0.7: 55
    w.order_attack(v.uid, ally.uid)
    run(w, 0.3)
    assert abs(lost(ally) - 63 * 0.85 * keep(w, ally, "ad")) < 0.5         # 15% less damage


def test_fanfare_lullaby_and_fan_favorite(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Allegro", (100.0, 220.0), tiers=(None, 0, 3, 0))
    m = hero(w, "A", "Mara", (105.0, 220.0))                                # inside Fan Favorite's 6 m (3rd round Dec 16)
    v = hero(w, "B", "Grimstag", (116.0, 220.0), dummy=True)
    cast(w, a, 1, target=m.uid)
    run(w, 0.4)
    w.order_attack(m.uid, v.uid)
    run(w, 0.3)
    assert abs(lost(v) - (59 * keep(w, v, "ad") + 15 * keep(w, v, "sd"))) < 0.5   # +15 SD per hit
    assert not w.order_cast(a.uid, 2, target=a.uid)                        # never on himself
    m.hp, a.hp = 300, 300
    cast(w, a, 2, target=m.uid)
    run(w, 0.4)
    assert abs(m.hp - (300 + 75)) < 1.0 and abs(a.hp - (300 + 30)) < 1.5  # he heals 40% (T1 since 1.2); 1.2: 75
    m.hp = 300
    cast(w, a, 3)
    run(w, 0.7)
    assert m.hp >= 300 + 110 - 1 and abs(m.damage - m.base_damage * 1.2) < 1e-6
    run(w, 6.5)
    assert abs(m.damage - m.base_damage) < 1e-6


# ======================= Lilith =======================

def test_ambush_isolated_bonus(gm, nav):
    w = arena(gm, nav)
    l1 = hero(w, "A", "Lilith", (100.0, 220.0), tiers=(0, None, None, None))
    alone = hero(w, "B", "Mara", (107.0, 220.0), dummy=True)
    cast(w, l1, 0, target=alone.uid)
    run(w, 0.4)
    assert abs(lost(alone) - (75 + 0.8 * 61) * 1.5 * keep(w, alone, "ad")) < 0.5
    w2 = arena(gm, nav)
    l2 = hero(w2, "A", "Lilith", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w2, "B", "Mara", (107.0, 220.0), dummy=True)
    hero(w2, "B", "Allegro", (110.0, 220.0), dummy=True)                   # a friend within 6 m
    cast(w2, l2, 0, target=v.uid)
    run(w2, 0.4)
    assert abs(lost(v) - (75 + 0.8 * 61) * keep(w2, v, "ad")) < 0.5


def test_infect_refreshes_never_stacks(gm, nav):
    w = arena(gm, nav)
    l1 = hero(w, "A", "Lilith", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Mara", (105.0, 220.0), dummy=True)
    cast(w, l1, 1, target=v.uid)
    run(w, 5.5)
    assert abs(lost(v) - (10 + 0.25 * 61) * 5 * keep(w, v, "ad")) < 1.0   # 1.0.8: 25% AD, 61 AD
    assert len(getattr(v, "dots", [])) == 0


def test_vanish_hides_and_attacking_reveals(gm, nav):
    w = arena(gm, nav)
    l1 = hero(w, "A", "Lilith", (100.0, 220.0), tiers=(None, None, 2, None))
    v = hero(w, "B", "Mara", (106.0, 220.0))
    w.order_attack(v.uid, l1.uid)
    cast(w, l1, 2, point=(100.0, 230.0))
    run(w, 0.5)
    assert w.invisible(l1) and not w.sees("B", l1)
    hp = l1.hp
    run(w, 1.0)
    assert l1.hp == hp                                                      # untargetable while invisible
    w.order_attack(l1.uid, v.uid)
    run(w, 2.0)
    assert not w.invisible(l1) and abs(w.eff_attack_speed(l1) - 0.67 * 1.40) < 1e-6


def test_assassinate_missing_health(gm, nav):
    w = arena(gm, nav)
    l1 = hero(w, "A", "Lilith", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Grimstag", (105.0, 220.0), dummy=True)
    v.hp = h0 = v.max_hp - 300                                              # 300 missing
    cast(w, l1, 3, target=v.uid)
    run(w, 0.6)
    assert abs((h0 - v.hp) - (200 + 1.5 * 61 + 0.25 * 300) * keep(w, v, "ad")) < 0.5


def test_item_dispel_removes_fear(gm, nav):
    """Dec 15 (Design Decisions, Dispels): fear is hard crowd control, so an item dispel removes it."""
    from o2.itemsys import CC_KINDS
    w = arena(gm, nav)
    u = hero(w, "A", "Mara", (100.0, 220.0), dummy=True)
    f = hero(w, "B", "Grimstag", (104.0, 220.0), dummy=True)
    w.cc(u, "fear", 1, 2.0, f)
    run(w, 0.1)
    assert "fear" in CC_KINDS and w._has(u, "fear")
    w._dispel(u)
    assert not w._has(u, "fear")


def test_quarry_full_tier_slows_on_the_mark(gm, nav):
    for tier, slowed in ((2, False), (3, True)):
        w = arena(gm, nav)
        m = hero(w, "A", "Mara", (100.0, 220.0), tiers=(None, tier, None, None))
        v = hero(w, "B", "Grimstag", (110.0, 220.0), dummy=True)
        cast(w, m, 1, target=v.uid)
        run(w, 0.2)
        assert bool(v.st.get("slow")) is slowed
        run(w, 1.2)
        assert not v.st.get("slow")                                        # only 1 s
