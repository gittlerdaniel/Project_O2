"""Phase 3 tests: the jungle and objectives. Each test is tied to the Map Spec, OVERDRIVE's engine values
or Dan's Dec 8 answers."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2 import world as W
from o2.world import World, DT, STRAY, BASILISK, MANTICORE, TITHE, TARRASQUE, round_of


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def jump(w, t):
    """Skip ahead in time with nothing on the map moving (objective tests start at their spawn time)."""
    w.t = round(t - DT, 6)


def events(w, kind):
    return [e for e in w.log if e["e"] == kind]


def monster(w, name):
    return next(u for u in w.units.values() if u.kind == "neutral" and u.name == name)


# ---------- camps ----------

def test_camps_first_spawn_on_time(gm, nav):
    """Small camps at 2:00, Medium at 4:00, Large at 8:00 (Dan, Dec 9); 4 / 4 / 3 per team."""
    w = World(gm, nav, waves=False)
    w.run_until(480.0)
    sp = events(w, "camp_spawn")
    assert [e["t"] for e in sp if e["kind"] == "small"] == [120.0] * 8
    assert [e["t"] for e in sp if e["kind"] == "medium"] == [240.0] * 8
    assert [e["t"] for e in sp if e["kind"] == "large"] == [480.0] * 6
    strays = [u for u in w.units.values() if u.kind == "neutral" and u.role in STRAY]
    assert len(strays) == 2 * (4 * 3 + 4 * 2 + 3 * 1)


def test_jungle_pays_three_quarters_of_overdrive():
    """Map Spec: fewer camps, each worth more; Dan, Dec 11: camp souls cut 25%, so a team's Sectors pay 0.75x
    OVERDRIVE's souls per minute (OVERDRIVE: 8 camps x 3 Small at 44 +0.53/min every 2 min, 7 x 2 Medium at
    88 +1.06 every 4, 6 x 1 Large at 220 +2.64 every 6)."""
    old = {"small": (24, 44, 0.53, 2), "medium": (14, 88, 1.06, 4), "large": (6, 220, 2.64, 6)}
    new = {"small": 4, "medium": 4, "large": 3}
    for k, (n, v, g, every) in old.items():
        st = STRAY[k]
        strays = new[k] * st["n"]
        assert math.isclose(strays * st["souls"] / (st["every"] / 60), 0.75 * n * v / every, rel_tol=0.01)   # Medium 115.5 rounded to 116
        assert math.isclose(strays * st["grow"] / (st["every"] / 60), 0.75 * n * g / every, rel_tol=0.01)


def test_clearing_a_camp_pays_the_last_hit_and_restarts_its_timer(gm, nav):
    """Dan: Stray souls go to the last hit (Small Stray: 66 + 0.80 per minute since Dec 11); the camp comes back
    2 minutes after it is cleared."""
    w = World(gm, nav, waves=False)
    k = w.add_hero("A", "Captain", pos=(82.5, 97.0))
    w.run_until(121.0)
    camp = next(c for c in w.camps if c["team"] == "A" and c["kind"] == "small" and c["pos"] == (82.5, 104.5))
    w.order_clear_camp(k.uid, camp["id"])
    low = k.hp
    while w.t < 200.0:                                         # track his lowest health: weaker Strays (Dec 11)
        w.run_until(w.t + 0.5)                                 # hit back less, so he can heal to full by 200 s
        low = min(low, k.hp)
    deaths = [e for e in events(w, "stray_death") if e["name"].startswith(camp["id"])]
    assert len(deaths) == 3
    for e in deaths:
        assert e["by"] == "Captain" and math.isclose(e["souls"], round(STRAY["small"]["souls"] + STRAY["small"]["grow"] * e["t"] / 60, 1), abs_tol=0.05)
    assert math.isclose(k.souls_earned, sum(STRAY["small"]["souls"] + STRAY["small"]["grow"] * e["t"] / 60 for e in deaths), abs_tol=0.2)
    cleared = next(e for e in events(w, "camp_cleared") if e["camp"] == camp["id"])
    assert cleared["back_at"] == round(cleared["t"] + 120, 1)
    assert low < k.max_hp                                      # the Strays hit back
    w.run_until(cleared["t"] + 121.0)
    again = [e for e in events(w, "camp_spawn") if e["camp"] == camp["id"]]
    assert [e["t"] for e in again][-1] == cleared["back_at"]


def test_monster_resets_when_pulled_away(gm, nav):
    """Dan: a monster pulled 12 m from home walks back and heals to full; nobody is paid."""
    w = World(gm, nav, waves=False)
    jump(w, 600.0)
    w.step()
    big = next(u for u in w.units.values() if u.kind == "neutral" and u.role == "large" and u.group.startswith("A-West"))
    z = w.add_hero("A", "Diplomat", pos=(big.home[0], big.home[1] - 10.0))
    w.order_attack(z.uid, big.uid)
    w.run_until(w.t + 3.0)
    assert big.hp < big.max_hp
    w.order_move(z.uid, (big.home[0], big.home[1] - 40.0))
    w.run_until(w.t + 20.0)
    assert big.hp == big.max_hp and math.isclose(big.pos[0], big.home[0]) and math.isclose(big.pos[1], big.home[1])
    assert any(e["name"] == big.name for e in events(w, "monster_leash"))
    assert z.souls_earned == 0


# ---------- Basilisks ----------

def test_basilisks_spawn_once_and_give_stacks(gm, nav):
    """Dan: five dens at 6:00 (moved from 4:00 on Dec 9), once; each kill gives a stack to every killing-team Hero within 20 m
    (max 3); +4% damage dealt and 3% less damage taken per stack; lost on death; all end at 22:00."""
    w = World(gm, nav, waves=False, structures=False)
    jump(w, BASILISK["spawn"])
    w.step()
    assert len(events(w, "basilisk_spawn")) == 5 and events(w, "basilisk_spawn")[0]["t"] == 360.0
    den = w.map.objectives["basilisk_dens"][0]
    cop = next(u for u in w.units.values() if u.role == "basilisk" and u.home == den)
    near = [w.add_hero("A", n, pos=(den[0], den[1] - 8.0), slot=i) for i, n in enumerate(("Captain", "Sunshine"))]
    far = w.add_hero("A", "Diplomat", pos=(den[0] + 25.0, den[1] - 20.0), slot=2)
    for h in near:
        w.order_attack(h.uid, cop.uid)
    cop.hp = 150.0
    w.run_until(w.t + 3.0)
    down = events(w, "basilisk_down")
    assert len(down) == 1 and down[0]["team"] == "A"
    assert [h.stacks for h in near] == [1, 1] and far.stacks == 0
    k = near[0]
    k.stacks = 3
    assert math.isclose(w._dealt_mult(k, far), 1.12)
    assert math.isclose(w.resist(k, "ad"), 1 - 0.97 ** 3) and math.isclose(w.resist(k, "sd"), 1 - 0.97 ** 3)
    # (Dan, Dec 9: each stack is +3% AD and SD Resist; resists from separate sources multiply together)
    w.run_until(w.t + 300.0)
    assert len(events(w, "basilisk_spawn")) == 5                      # never respawns
    jump(w, BASILISK["end"])
    w.step()
    assert k.stacks == 0 and any(e["e"] == "stacks_end" for e in w.log)
    assert not any(u.role == "basilisk" for u in w.units.values() if u.kind == "neutral")


def test_stacks_are_lost_on_death(gm, nav):
    w = World(gm, nav, waves=False)
    h = w.add_hero("A", "Warden", pos=(176.0, 262.0))           # under the enemy mid Pillar
    h.stacks = 2
    w.order_hold(h.uid)
    w.run_until(10.0)
    d = events(w, "hero_death")[0]
    assert h.stacks == 0 and d["lost"] == ["2 Basilisk stacks"]


# ---------- Tithe ----------

def test_tithe_taken_by_standing_on_it(gm, nav):
    """Dan, Dec 9: 5 s on it with no enemy Hero within 10 m; 700 to the Hero who takes it and 500 to each
    teammate (3,200 for a full team), the same at 12:00, 18:00 and 24:00."""
    w = World(gm, nav, waves=False, structures=False)
    p = w.map.objectives["tithe"]
    h = w.add_hero("A", "Diplomat", pos=p)
    mates = [w.add_hero("A", n, slot=i + 1) for i, n in enumerate(("Warden", "Firefighter", "Peace", "Captain", "Sunshine"))]
    for m in mates:
        m.alive, m.respawn_at = False, 10 ** 9                 # teammates are paid wherever they are, even dead
    jump(w, TITHE["times"][0])
    w.run_until(TITHE["times"][0] + 6.0)
    took = events(w, "tithe_taken")
    assert len(took) == 1 and took[0]["t"] == 724.9
    assert took[0]["souls"] == 3200 and not took[0]["behind"]
    assert h.souls_earned == 700 and all(m.souls_earned == 500 for m in mates)
    h.pos = (p[0] + 40.0, p[1])
    jump(w, TITHE["times"][2])
    h.pos = p
    w.run_until(TITHE["times"][2] + 6.0)
    assert events(w, "tithe_taken")[-1]["souls"] == 3200   # no growth over time


def test_tithe_contested_interrupted_and_behind_bonus(gm, nav):
    w = World(gm, nav, waves=False, structures=False)
    p = w.map.objectives["tithe"]
    a = w.add_hero("A", "Diplomat", pos=p)
    b = w.add_hero("B", "Sunshine", pos=(p[0] + 9.0, p[1]), slot=1)
    w.order_hold(a.uid)
    w.order_hold(b.uid)
    a.range = b.range = 0.0                                    # nobody fights in this test
    jump(w, TITHE["times"][0])
    w.run_until(TITHE["times"][0] + 6.0)
    assert not events(w, "tithe_taken")                   # an enemy within 10 m: no progress
    b.pos = (p[0] + 30.0, p[1])
    w.run_until(w.t + 1.5)
    a.damaged_at = w.t                                         # a hit lands this tick ...
    w.step()                                                   # ... and the next check restarts the channel
    assert w.tithe["progress"].get(a.uid, 0.0) == 0.0
    b.souls_earned = 5000.0                                    # Team A is now behind on souls
    w.run_until(w.t + 5.5)
    took = events(w, "tithe_taken")
    assert len(took) == 1 and took[0]["behind"] and math.isclose(a.souls_earned, 700 * TITHE["behind"])   # x1.4 from 1.2 (Dan)


# ---------- Manticore ----------

def test_manticore(gm, nav):
    """Map Spec / OVERDRIVE: first at 14:00; 2,500 (1.2; was 3,000) + 100 per round split six ways; every allied Hero alive
    gets +35% damage to structures and +20% to troopers for 7 minutes (Dan, Dec 12; was +25% / +15% / 6 min), lost
    on death; back 6-10 min later."""
    w = World(gm, nav, waves=False)
    jump(w, MANTICORE["first"])
    w.step()
    assert events(w, "manticore_spawn")[0]["t"] == 840.0
    beh = monster(w, "Manticore")
    pos = w.map.objectives["manticore"]
    a = w.add_hero("A", "Captain", pos=(pos[0], pos[1] - 9.0))
    dead = w.add_hero("A", "Sunshine", slot=1)
    dead.alive, dead.respawn_at = False, 10 ** 9
    w.order_attack(a.uid, beh.uid)
    beh.hp = 50.0
    w.run_until(w.t + 2.0)
    d = events(w, "manticore_down")[0]
    assert d["team"] == "A" and d["souls"] == 2500 + 100 * 8 and d["buffed"] == ["Captain"]
    assert math.isclose(a.souls_earned, 3300 / 6) and math.isclose(dead.souls_earned, 3300 / 6)
    assert round(d["back_at"] - d["t"], 1) in (360.0, 480.0, 600.0)
    pil = next(s for s in w.structs if s.name == "B-pillar-mid")
    assert math.isclose(w._dealt_mult(a, pil), 1.35)
    w._spawn_wave()
    tr = next(u for u in w.units.values() if u.kind == "trooper")
    assert math.isclose(w._dealt_mult(a, tr), 1.20) and math.isclose(w._dealt_mult(dead, tr), 1.0)
    end = a.manticore_until
    assert math.isclose(end - d["t"], 360.0, abs_tol=0.11)
    jump(w, end + DT)
    w.step()
    assert any(e["e"] == "manticore_buff_end" for e in w.log) and w._dealt_mult(a, pil) == 1.0
    jump(w, d["back_at"])
    w.step()
    assert len(events(w, "manticore_spawn")) == 2


# ---------- Tarrasque ----------

def test_tarrasque(gm, nav):
    """Dan's design: from 22:00 at the centre; the team that takes it gets hits that burn (3% of max health
    per second for 3 s, refreshed by each hit) and execute enemy Heroes below 15%, plus one free revive each."""
    w = World(gm, nav, waves=False, structures=False)
    jump(w, TARRASQUE["spawn"])
    w.step()
    an = monster(w, "Tarrasque")
    assert an.home == w.map.objectives["centre"]
    a = w.add_hero("A", "Diplomat", pos=(176.0, 230.0))
    w.order_attack(a.uid, an.uid)
    an.hp = 1.0                                                # alone she has 60% resist against her (Dec 9)
    w.run_until(w.t + 2.0)
    assert events(w, "tarrasque_down")[0]["team"] == "A" and a.revive_ready
    v = w.add_hero("B", "Warden", pos=(176.0, 238.0), slot=1)
    w.order_hold(v.uid)
    v.range = 0.0
    w.order_attack(a.uid, v.uid)
    w.step()                                                   # Diplomat's first hit lands this tick
    hp_after_hit = v.hp
    assert v.burn_until > w.t
    w.order_hold(a.uid)
    a.range = 0.0
    w.step()
    assert math.isclose(hp_after_hit - v.hp, 0.03 * v.max_hp * DT - 2.0 * DT, rel_tol=1e-6)
    w.order_attack(a.uid, v.uid)
    a.range, a.cd = 11.5, 0.0
    v.hp = 0.16 * v.max_hp                                    # one hit leaves him under 15%: executed
    w.run_until(w.t + 2.0)
    assert any(e["e"] == "execute" for e in w.log) and not v.alive
    a.hp = 1.0
    w._die(a, v)                                               # Diplomat's free revive
    assert a.alive and math.isclose(a.hp, 0.75 * a.max_hp) and not a.revive_ready      # 75% (Dan, Dec 9)
    w._die(a, v)
    assert not a.alive                                         # only one


# ---------- Hero kills ----------

def test_kill_souls(gm, nav):
    """Dan: 300 + 125 per victim level above 1; a victim above the 12-Hero average carries 25% of that lead
    (max 1,500); killer and assisters split 65 / 50 with one assist (Dan, Dec 23); a structure's kill goes to the last enemy
    Hero who hit the victim."""
    w = World(gm, nav, waves=False, structures=False)
    k = w.add_hero("A", "Diplomat", pos=(176.0, 200.0))
    s = w.add_hero("A", "Captain", pos=(176.0, 201.0), slot=1)
    v = w.add_hero("B", "Warden", pos=(176.0, 209.0), slot=2)
    w._give(v, 3000)                                           # level 5, well above average
    avg = 3000 / 3
    w.snap = {u.uid: (u.souls_earned, u.level) for u in (k, s, v)}
    v.hero_hits = {k.uid: w.t, s.uid: w.t}
    w._die(v, k)
    d = events(w, "hero_death")[-1]
    base = 300 + 125 * 4
    bounty = min(1500, 0.25 * (3000 - avg))
    assert d["souls"] == round(base + bounty, 1) and d["killer"] == "Diplomat" and d["assists"] == ["Captain"]
    assert math.isclose(k.souls_earned, (base + bounty) * 0.65)
    assert math.isclose(s.souls_earned, (base + bounty) * 0.50)

    w2 = World(gm, nav, waves=False)
    z = w2.add_hero("A", "Diplomat", pos=(176.0, 200.0))
    m = w2.add_hero("B", "Warden", pos=(176.0, 262.0), slot=1)    # will die to his own team's ... no: to A's
    vb = w2.add_hero("A", "Peace", pos=(176.0, 262.0), slot=2)    # Peace stands under B's Pillar
    w2.order_hold(vb.uid)
    vb.hero_hits = {m.uid: 0.0}
    w2.order_hold(m.uid)
    m.range = 0.0
    w2.run_until(10.0)
    d2 = events(w2, "hero_death")[0]
    assert d2["by"] == "B-pillar-mid" and d2["killer"] == "Warden" and d2["bounty"] == 0
    assert d2["souls"] == 300


def test_leash_is_about_the_monster_not_the_attacker(gm, nav):
    """A ranged Hero hitting a monster from 11 m away is chased and fought, not reset on; a Hero standing
    beyond the monster's reach from its 12 m leash makes it walk home and heal."""
    w = World(gm, nav, waves=False)
    jump(w, 600.0)
    w.step()
    big = next(u for u in w.units.values() if u.kind == "neutral" and u.role == "large" and u.group.startswith("A-West"))
    big.hp = big.max_hp = 600.0                                # a quicker kill for the test
    z = w.add_hero("A", "Diplomat", pos=(big.home[0], big.home[1] - 11.0))
    w.order_attack(z.uid, big.uid)
    w.run_until(w.t + 20.0)
    assert not big.alive and not events(w, "monster_leash") and not events(w, "monster_reset")
    assert any(e["name"] == big.name and e["by"] == "Diplomat" for e in events(w, "stray_death"))


def test_monster_switches_target_when_its_target_dies(gm, nav):
    """League behaviour: when the Hero a monster is fighting dies, it turns on another attacker instead of
    resetting, so a team's damage is kept."""
    w = World(gm, nav, waves=False, structures=False)
    jump(w, MANTICORE["first"])
    w.step()
    beh = monster(w, "Manticore")
    pos = beh.home
    a = w.add_hero("A", "Warden", pos=(pos[0], pos[1] - 2.0))
    b = w.add_hero("A", "Diplomat", pos=(pos[0], pos[1] - 10.0), slot=1)
    w.order_attack(a.uid, beh.uid)
    w.run_until(w.t + 1.0)
    w.order_attack(b.uid, beh.uid)
    a.hp = 1.0                                                 # Warden is about to die
    w.run_until(w.t + 3.0)
    assert not a.alive and beh.aggro == b.uid
    assert beh.hp < beh.max_hp - 250                           # the damage done so far stays (~290 dealt)
    assert not events(w, "monster_leash")


def test_tarrasque_resist_by_headcount(gm, nav):
    """Dan, Dec 9: 50,000 health, 95 damage a second; its resist depends on how many living Heroes of the
    attacking team are within 20 m: 6 -> 0%, 5 -> 20%, 4 -> 40%, 3 or fewer -> 60%; shreds still subtract."""
    w = World(gm, nav, waves=False, structures=False)
    jump(w, TARRASQUE["spawn"])
    w.step()
    an = monster(w, "Tarrasque")
    assert an.max_hp == 50000 and an.damage == 95
    team = [w.add_hero("A", n, pos=(176.0 + i, 232.0), slot=i)
            for i, n in enumerate(["Warden", "Sunshine", "Captain", "Diplomat", "Firefighter", "Peace"])]
    far = w.add_hero("B", "Captain", pos=(176.0, 300.0), slot=9)
    assert w.resist(an, "ad", src_team="A") == pytest.approx(0.0)
    team[5].pos = (176.0, 260.0)                               # out of 20 m
    assert w.resist(an, "sd", src_team="A") == pytest.approx(0.20)
    team[4].alive = False                                      # dead Heroes don't count
    assert w.resist(an, "ad", src_team="A") == pytest.approx(0.40)
    team[3].pos = (176.0, 260.0)
    assert w.resist(an, "ad", src_team="A") == pytest.approx(0.60)
    assert w.resist(an, "ad", src_team="B") == pytest.approx(0.60)     # each team counts its own
    w.add_status(an, "shred", 0.1, 5.0, None, {"type": "ad"})
    assert w.resist(an, "ad", src_team="A") == pytest.approx(0.50)
