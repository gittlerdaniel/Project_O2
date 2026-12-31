"""Perra (Year 1 Summer drop, Dec 16): stats and every move against the Hero Roster, with Dan's Dec 16 calls:
each game rolls an AD or an SD build (50/50); Chi Guardian's blasts are instant; Wingbeat is 1.1 m wide with a
0.25 s cast and its damage splits by source; Sky Dive has a 0.25 s takeoff (unstoppable from T1) and its slam hits
the closest enemy Hero within 4 m; the AI uses Wingbeat to close on a low, fleeing target and Sky Dive to rejoin a
fight from a side lane. Locked until patch 1.3."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, ev, trooper


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_perra_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range, u.speed) == (740, 59, 0.685, 2.6, 7.1)   # 1.0.14: 740
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1985)   # 1.0.14: +83 per level


def test_perra_is_locked_until_released():
    from o2.draft import built_heroes
    assert "Perra" not in built_heroes()


def test_perra_is_jungle_only(monkeypatch):                              # Dan, Dec 31
    from o2.draft import pools
    monkeypatch.setenv("O2_UNLOCK", "Perra")
    p = pools()
    assert "Perra" in p["Jungle"] and "Perra" not in p["Tank"]


def test_each_game_rolls_ad_or_sd():
    from o2.draft import roll_style
    rolls = [roll_style("Perra", "Jungle", s, "A") for s in range(200)]
    assert rolls[7] == roll_style("Perra", "Jungle", 7, "A")                 # fixed by the seed
    styles = [r[0] for r in rolls]
    assert 80 <= styles.count("AD") <= 120                                   # about 50/50
    ad = next(r for r in rolls if r[0] == "AD")
    sd = next(r for r in rolls if r[0] == "SD")
    assert ad[2][0] == "Talon Strike" and sd[2][0] == "Chi Guardian"         # Roster skill orders
    assert "Bloodthirst" in ad[1] and "Soul Drinker" in sd[1]
    assert roll_style("Perra", "Jungle", 3, "B")[1][2] == "Beastbane Harness"
    assert roll_style("Vyx", "SDC", 3, "A") is None                          # only hybrids roll


def test_talon_strike_passive_only_while_alone(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(0, None, None, None))
    run(w, 0.1)
    assert math.isclose(u.damage, 59 + 10) and math.isclose(w.eff_attack_speed(u), 0.685 * 1.10)   # 1.0.15
    trooper(w, "A", (102.0, 200.0))                                          # troopers don't count
    run(w, 0.1)
    assert math.isclose(u.damage, 69)
    mate = hero(w, "A", "Captain", (110.0, 200.0), dummy=True)               # an allied Hero 10 m away
    run(w, 0.1)
    assert math.isclose(u.damage, 59) and math.isclose(w.eff_attack_speed(u), 0.685)
    mate.pos = (113.0, 200.0)                                                # 13 m: alone again
    level(w, u, 16)
    run(w, 0.1)
    assert math.isclose(u.damage, 59 + 4.8 * 15 + 17.5)
    assert math.isclose(w.eff_attack_speed(u), 0.685 * (1 + 0.04 * 15) * (1 + 0.175))


def test_talon_strike_active_cleaves_and_lifesteals(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (100.0, 202.0), dummy=True)
    x = hero(w, "B", "Diplomat", (101.5, 203.5), dummy=True)                 # 2.1 m from v: cleaved
    far = hero(w, "B", "Peace", (100.0, 205.5), dummy=True)                  # 3.5 m from v: not cleaved
    u.hp = 400.0
    cast(w, u, 0)
    w.order_attack(u.uid, v.uid)
    run(w, 4.0)
    assert lost(v) > 0 and math.isclose(lost(x), 0.40 * lost(v), rel_tol=1e-6)
    assert lost(far) == 0
    healed = u.hp - 400.0 - 1.5 * 4.0
    assert math.isclose(healed, 0.60 * (lost(v) + lost(x)), rel_tol=0.02)   # 1.0.14: 60%


def test_chi_guardian_blasts_nearest_hero(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, 0, None, None))
    t = trooper(w, "B", (100.0, 202.0))                                      # nearer, but a Hero comes first
    v = hero(w, "B", "Captain", (100.0, 207.0), dummy=True)
    out = hero(w, "B", "Diplomat", (100.0, 191.5), dummy=True)               # 8.5 m: out of reach at base
    cast(w, u, 1)
    run(w, 6.3)
    assert len(ev(w, "chi_blast")) == 9
    assert math.isclose(lost(v), 9 * (20 + 0.15 * w.spirit(u)), rel_tol=1e-6)
    assert t.hp == t.max_hp and lost(out) == 0


def test_chi_guardian_hits_troopers_when_no_hero_is_near(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, 3, None, None))
    t = trooper(w, "B", (100.0, 209.5))                                      # 9.5 m: in reach at T3 (10 m)
    cast(w, u, 1)
    run(w, 8.3)
    hits = [e for e in ev(w, "chi_blast") if e["target"]]
    assert len(ev(w, "chi_blast")) == 12 and hits and t.hp < t.max_hp


def test_wingbeat_splits_damage_slows_and_recoils(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (100.0, 206.0), dummy=True)
    behind = hero(w, "B", "Diplomat", (100.0, 206.8), dummy=True)            # only the first is hit
    cast(w, u, 2, point=(100.0, 210.0))
    run(w, 0.3)
    assert math.isclose(lost(v), 40 + 0.25 * u.damage + 0.25 * w.spirit(u), rel_tol=1e-6)
    assert lost(behind) == 0 and w._has(v, "slow")
    run(w, 0.3)
    assert math.isclose(u.pos[1], 196.0, abs_tol=1e-6)                      # 4 m the other way


def test_wingbeat_recoils_even_on_a_miss(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, 0, None))
    cast(w, u, 2, point=(100.0, 190.0))                                      # aimed away: thrown forward
    run(w, 0.6)
    assert math.isclose(u.pos[1], 204.0, abs_tol=1e-6)


def test_sky_dive_slams_closest_and_burns_everyone_near(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, 0))
    near = hero(w, "B", "Captain", (100.0, 219.0), dummy=True)               # 1 m from the spot
    side = hero(w, "B", "Diplomat", (103.0, 220.0), dummy=True)              # 3 m
    out = hero(w, "B", "Peace", (100.0, 229.0), dummy=True)                  # 9 m: outside
    cast(w, u, 3, point=(100.0, 220.0))
    run(w, 0.5)
    assert w.untouchable(u)                                                  # in the air
    w.smash_dive(u)
    run(w, 0.9)                                                              # lands 0.75 s later (hit on the next tick)
    burst = 80 + 0.95 * w.spirit(u)
    assert math.isclose(lost(near), 85 + 1.25 * u.damage + burst, rel_tol=1e-6)
    assert math.isclose(lost(side), burst, rel_tol=1e-6) and lost(out) == 0
    assert w._has(near, "knockup") and not w._has(side, "knockup")
    assert math.dist(u.pos, (100.0, 220.0)) < 1e-6 and not w.untouchable(u)


def test_sky_dive_takeoff_is_interrupted_until_t1(gm, nav):
    for tier, flies in ((0, False), (1, True)):
        w = arena(gm, nav)
        u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, tier))
        e = hero(w, "B", "Captain", (100.0, 203.0), dummy=True)
        cast(w, u, 3, point=(100.0, 220.0))
        run(w, 0.1)
        w.cc(u, "stun", 1, 0.5, e)
        run(w, 2.0)
        assert bool(ev(w, "sky_dive_up")) is flies


def test_ai_wingbeat_escapes_away_from_the_foe(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, 0, None))
    f = hero(w, "B", "Captain", (100.0, 204.0), dummy=True)
    b = Brain(w, {u.uid: "mid", f.uid: "mid"})
    assert b.escape_ability(u, f, (100.0, 180.0)) == "Wingbeat"
    run(w, 0.6)
    assert u.pos[1] < 200.0 and lost(f) > 0


def test_ai_wingbeat_closes_on_a_low_fleeing_target(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (100.0, 205.0), dummy=True)
    b = Brain(w, {u.uid: "mid", v.uid: "mid"})
    b.state[u.uid]["fight"] = {"call": "fight", "target": v.uid}
    v.facing = (0.0, 1.0)                                                    # walking away from her
    b._perra_upkeep(u)
    assert getattr(u, "cast", None) is None                                   # healthy: Wingbeat is kept
    v.hp = 0.35 * v.max_hp
    b._perra_upkeep(u)
    assert u.cast and u.cast["name"] == "Wingbeat"
    run(w, 0.6)
    assert math.isclose(u.pos[1], 204.0, abs_tol=1e-6)                      # thrown 4 m toward it


def test_ai_sky_dive_rejoins_a_fight_from_afar(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, 0))
    mate = hero(w, "A", "Diplomat", (100.0, 225.0), dummy=True)
    a1 = hero(w, "B", "Captain", (100.0, 220.0), dummy=True)
    a2 = hero(w, "B", "Peace", (102.0, 221.0), dummy=True)
    b = Brain(w, {x.uid: "mid" for x in (u, mate, a1, a2)})
    run(w, 0.1)                                                              # vision updates on a tick
    b._perra_upkeep(u)
    assert getattr(u, "cast", None) is None                                   # nobody is fighting yet
    mate.hit_hero_at = w.t
    b._perra_upkeep(u)
    assert u.cast and u.cast["name"] == "Sky Dive"


def _dive_setup(gm, nav, mate_pos=(100.0, 226.0)):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, 0))
    mate = hero(w, "A", "Diplomat", mate_pos, dummy=True)
    v = hero(w, "B", "Captain", (100.0, 218.0), dummy=True)
    b = Brain(w, {x.uid: "mid" for x in (u, mate, v)})
    run(w, 0.1)
    return w, u, mate, v, b


def test_ai_sky_dive_never_alone_unless_it_kills(gm, nav):              # 1.3 (Dan, Dec 31)
    w, u, mate, v, b = _dive_setup(gm, nav, mate_pos=(100.0, 180.0))
    assert not b._dive(u, 3, fight={"call": "fight"})
    v.hp = 100.0
    assert b._dive(u, 3, fight={"call": "fight"})
    w, u, mate, v, b = _dive_setup(gm, nav)
    assert b._dive(u, 3, fight={"call": "fight"})                         # a teammate can follow up, he stands still


def test_ai_sky_dive_leads_to_the_landing(gm, nav):                      # 1.3 (Dan, Dec 31): takeoff + smash
    w, u, mate, v, b = _dive_setup(gm, nav)
    w._start[v.uid] = (v.pos[0] - 0.3, v.pos[1])                          # walking 3 m/s
    pt = b._lead_aim(u, u.kit[3], 0, v)
    from o2.jobs import lead_frac
    assert math.isclose(pt[0] - v.pos[0], 3.0 * lead_frac(u), abs_tol=1e-6)


def test_ai_sky_dive_holds_when_hurt_or_retreating(gm, nav):
    w, u, mate, v, b = _dive_setup(gm, nav)
    assert not b._dive(u, 3, fight={"call": "retreat"})
    u.hp = 0.3 * u.max_hp
    assert not b._dive(u, 3, fight={"call": "fight"})


def test_sky_dive_steers_until_the_smash(gm, nav):                       # 1.3 (Dan, Dec 31)
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (112.0, 220.0), dummy=True)
    cast(w, u, 3, point=(100.0, 220.0))
    run(w, 1.0)
    assert w.untouchable(u) and w.steer_dive(u, (112.0, 220.0))              # still up, still steering
    assert w.smash_dive(u) and not w.steer_dive(u, (100.0, 220.0))           # down now: the spot is locked
    run(w, 0.6)
    assert w.untouchable(u) and lost(v) == 0
    run(w, 0.3)                                                              # 0.75 s after the smash
    assert math.dist(u.pos, (112.0, 220.0)) < 1e-6 and w._has(v, "knockup") and not w.untouchable(u)


def test_sky_dive_stays_up_three_seconds_at_most(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, 0))
    cast(w, u, 3, point=(100.0, 220.0))
    run(w, 3.1)
    assert not ev(w, "sky_dive_smash") and w.untouchable(u)
    w.steer_dive(u, (100.0, 290.0))
    assert math.dist((100.0, 200.0), u.motion["to"]) <= 25.0 + 1e-6          # 25 m from the takeoff
    run(w, 1.1)
    assert ev(w, "sky_dive_smash") and ev(w, "sky_dive") and not w.untouchable(u)


def test_ai_steers_sky_dive_onto_a_walking_hero(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (100.0, 215.0), dummy=True)
    b = Brain(w, {u.uid: "mid", v.uid: "mid"})
    cast(w, u, 3, point=(100.0, 215.0))
    for _ in range(45):
        if u.motion:
            b._steer_dive(u)
        v.pos = (v.pos[0] + (0.2 if not u.motion or not u.motion["locked"] else 0.0), v.pos[1])
        w.step()
    assert ev(w, "sky_dive")[0]["slam"] == "Captain" or w.dodging
    assert math.dist(u.pos, v.pos) < 8.0
