"""Phase 2 tests: health, damage and the lane. Each test is tied to a rule in the Map Spec, the
Build Plan or Dan's Dec 8 answers."""
import math
import time

import pytest

from o2.gamemap import GameMap
from o2.geometry import segs_intersect
from o2.nav import Nav
from o2 import world as W
from o2.world import World, DT, TROOPER, LEVEL_SOULS, respawn_time, level_for


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def bare(gm, nav):
    return World(gm, nav, waves=False)


def struct(w, name):
    return next(s for s in w.structs if s.name == name)


def lone_trooper(w, team, role, pos, hp=None, damage=None, speed=None):
    """Spawn one wave and keep a single trooper of the given team and role, placed at pos."""
    w._spawn_wave()
    keep = None
    for u in list(w.units.values()):
        if u.kind == "trooper":
            if keep is None and u.team == team and u.role == role:
                keep = u
            else:
                del w.units[u.uid]
    keep.pos, keep.progress, keep.path = (float(pos[0]), float(pos[1])), 0.0, []
    if hp is not None:
        keep.hp = keep.max_hp = hp
    if damage is not None:
        keep.damage = damage
    if speed is not None:
        keep.speed = speed
    return keep


# ---------- the lane stays even ----------

def mirror_ok(w):
    a = sorted((round(w.map.rot(u.pos)[0], 6), round(w.map.rot(u.pos)[1], 6), round(u.hp, 6))
               for u in w.units.values() if u.team == "A" and u.alive)
    b = sorted((round(u.pos[0], 6), round(u.pos[1], 6), round(u.hp, 6))
               for u in w.units.values() if u.team == "B" and u.alive)
    return a == b


def test_empty_lanes_stay_even_for_10_minutes(gm, nav):
    """Build Plan: an empty, mirrored lane stays even for 10 minutes."""
    w = World(gm, nav)
    w.run_until(600.0)
    assert all(s.alive and s.hp == s.max_hp for s in w.structs)
    assert mirror_ok(w)
    deaths = [e for e in w.log if e["e"] == "trooper_death"]
    assert sum(e["name"].startswith("A") for e in deaths) == sum(e["name"].startswith("B") for e in deaths)
    assert len(deaths) > 300                       # waves really fight and die
    alive = [u for u in w.units.values() if u.kind == "trooper"]
    assert len(alive) < 100                        # and don't pile up


def test_lanes_with_heroes_stay_mirrored(gm, nav):
    """One Hero per lane per team, mirrored orders: after 10 minutes everything is still a mirror image."""
    w = World(gm, nav)
    spots = {"Warden": (44, 212), "Captain": (176, 210), "Diplomat": (308, 210)}
    for i, (n, s) in enumerate(spots.items()):
        for team in "AB":
            u = w.add_hero(team, n, slot=i)
            w.order_attack_move(u.uid, s if team == "A" else w.map.rot(s))
    w.run_until(600.0)
    assert mirror_ok(w)
    ha = sorted((u.name, u.souls_earned, u.last_hits, u.deaths, u.level) for u in w.units.values()
                if u.kind == "hero" and u.team == "A")
    hb = sorted((u.name, u.souls_earned, u.last_hits, u.deaths, u.level) for u in w.units.values()
                if u.kind == "hero" and u.team == "B")
    assert ha == hb
    assert sum(u.last_hits for u in w.units.values() if u.kind == "hero") > 0


# ---------- structures ----------

def test_structure_kills_a_hero_on_schedule(gm, nav):
    """Map Spec: a Pillar shoots 120 per second, heating up on Heroes (Dan, Dec 9: +40% of base per consecutive
    shot, up to +120%): 120, 168, 216, 264, 264... Warden (797 health, 2/s regen) standing 13 m from an enemy
    Pillar takes his first shot at 0.1 s and dies to the 5th, at 4.1 s: 1,032 > 797 + 4 s of regen."""
    w = bare(gm, nav)
    h = w.add_hero("A", "Warden", pos=(176.0, 262.0))
    w.order_hold(h.uid)
    w.run_until(20.0)
    deaths = [e for e in w.log if e["e"] == "hero_death"]
    assert deaths[0]["t"] == 4.1 and deaths[0]["by"] == "B-pillar-mid"
    hp, t, shots = 797.0, 0.0, 0                    # the same rule worked by hand
    while True:
        t = round(t + DT, 6)
        if round(t * 10) % 10 == 1:
            hp -= 120 * (1 + min(1.2, 0.4 * shots))
            shots += 1
            if hp <= 0:
                break
        hp = min(797.0, hp + 2.0 * DT)
    assert (t, shots) == (4.1, 5)


def test_structure_range_is_league_750_units(gm, nav):
    """15.75 m: a Hero at 15.7 m is shot, one at 15.8 m is not."""
    for d, shot in ((15.7, True), (15.8, False)):
        w = bare(gm, nav)
        h = w.add_hero("A", "Warden", pos=(176.0, 275.0 - d))
        w.order_hold(h.uid)
        w.run_until(1.0)
        assert (h.hp < h.max_hp) == shot


def test_structure_gating(gm, nav):
    """Map Spec: a Bastion can't be hit while its lane's Pillar stands; the Mainframe only after both
    Batteries; destroying the Mainframe ends the game."""
    w = bare(gm, nav)
    h = w.add_hero("A", "Peace", pos=(176.0, 333.0))
    w.order_hold(h.uid)
    bas = struct(w, "B-bastion-mid")
    w.run_until(3.0)
    assert bas.hp == bas.max_hp                     # Pillar still up: no damage
    pil = struct(w, "B-pillar-mid")
    pil.alive, pil.hp = False, 0.0
    w.run_until(5.0)
    assert bas.hp < bas.max_hp

    w = bare(gm, nav)
    for s in w.structs:
        if s.team == "B" and s.skind != "mainframe":
            s.alive, s.hp = False, 0.0
    h = w.add_hero("A", "Peace", pos=(176.0, 414.0))
    w.order_hold(h.uid)
    struct(w, "B-mainframe").hp = 100.0
    w.run_until(5.0)
    assert w.winner == "A" and any(e["e"] == "game_over" for e in w.log)


def test_structure_shoots_troopers_first_then_switches(gm, nav):
    """Map Spec: troopers first, but switch to an enemy Hero who damages an allied Hero in range."""
    w = bare(gm, nav)
    tr = lone_trooper(w, "A", "close", (176.0, 262.0), hp=1e6, damage=0.0, speed=0.0)
    za = w.add_hero("A", "Diplomat", pos=(176.0, 265.0))
    kb = w.add_hero("B", "Captain", pos=(176.0, 272.0), slot=1)
    w.order_hold(kb.uid)
    w.units[kb.uid].range = 0.0                     # Captain doesn't fight back in this test
    w.step()
    pil = struct(w, "B-pillar-mid")
    assert pil.target == tr.uid                     # trooper first, though Diplomat is nearer
    w.order_attack(za.uid, kb.uid)
    w.run_until(1.0)
    assert pil.target == za.uid


def test_trooper_call_for_help(gm, nav):
    """League rule (Dan: yes): a trooper switches onto an enemy Hero who attacks an allied Hero nearby."""
    w = bare(gm, nav)
    tb = lone_trooper(w, "B", "ranged", (176.0, 240.0), damage=0.0, speed=0.0)
    w._spawn_wave()
    ta = next(u for u in w.units.values() if u.kind == "trooper" and u.team == "A" and u.role == "close")
    for u in list(w.units.values()):
        if u.kind == "trooper" and u not in (ta, tb):
            del w.units[u.uid]
    ta.pos, ta.progress, ta.path, ta.speed, ta.damage = (176.0, 243.0), 0.0, [], 0.0, 0.0
    za = w.add_hero("A", "Diplomat", pos=(176.0, 250.0))
    kb = w.add_hero("B", "Captain", pos=(176.0, 245.0), slot=1)
    w.order_hold(kb.uid)
    kb.range = 0.0
    w.step()
    assert tb.target == ta.uid                       # nearest first
    w.order_attack(za.uid, kb.uid)
    w.run_until(1.0)
    assert tb.target == za.uid


# ---------- Hero attacks ----------

@pytest.mark.parametrize("name", ["Warden", "Firefighter", "Peace", "Diplomat", "Captain", "Sunshine"])
def test_hero_dps_matches_roster(gm, nav, name):
    """Dan: attack speed from fire rate, damage per hit set so the Hero keeps its Roster DPS."""
    w = bare(gm, nav)
    d = w.heroes_data[name]
    h = w.add_hero("A", name, pos=(176.0, 230.0))
    tr = lone_trooper(w, "B", "close", (176.0, 231.0), hp=1e9, damage=0.0, speed=0.0)
    w.order_hold(h.uid)
    w.run_until(120.0)
    dealt = 1e9 - tr.hp
    assert abs(dealt / 120.0 - d["roster_dps"]) / d["roster_dps"] < 0.02
    assert math.isclose(d["attack_damage"] * d["attack_speed"], d["roster_dps"], rel_tol=0.002)


@pytest.mark.parametrize("name,reach", [("Warden", 2.6), ("Diplomat", 11.5)])
def test_attack_ranges(gm, nav, name, reach):
    """League ratios at 0.021 m per unit: melee 2.6 m (125), ranged 11.5 m (550)."""
    for d, hit in ((reach - 0.05, True), (reach + 0.05, False)):
        w = bare(gm, nav)
        h = w.add_hero("A", name, pos=(176.0, 230.0))
        tr = lone_trooper(w, "B", "close", (176.0, 230.0 + d), damage=0.0, speed=0.0)
        w.order_hold(h.uid)
        w.run_until(1.0)
        assert (tr.hp < tr.max_hp) == hit


def test_walls_block_line_of_sight(gm, nav):
    """Map Spec: walls block line of sight. A Hero can't pick a target behind a wall."""
    w = bare(gm, nav)
    a, b = (60.0, 120.0), (69.0, 120.0)
    assert any(segs_intersect(a, b, p, q) for p, q in gm.walls)
    h = w.add_hero("A", "Diplomat", pos=a)
    tr = lone_trooper(w, "B", "close", b, damage=0.0, speed=0.0)
    w.order_hold(h.uid)
    w.run_until(3.0)
    assert tr.hp == tr.max_hp


# ---------- souls, levels, respawns ----------

def test_last_hits_pay_souls_and_nothing_else_does(gm, nav):
    """Dan: souls from last hits (League style), close 120 / ranged 160, +3% every 2 minutes.
    Troopers killed by troopers pay nobody. Every soul a Hero earned traces to a log line."""
    w = World(gm, nav)
    spots = {"Warden": (44, 212), "Captain": (176, 210), "Diplomat": (308, 210)}
    for i, (n, s) in enumerate(spots.items()):
        for team in "AB":
            u = w.add_hero(team, n, slot=i)
            w.order_attack_move(u.uid, s if team == "A" else w.map.rot(s))
    w.run_until(600.0)
    heroes = {u.uid: u for u in w.units.values() if u.kind == "hero"}
    names = {u.name for u in heroes.values()}
    earned = {}
    for e in w.log:
        if e["e"] == "trooper_death":
            if e["by"] in names:
                role = "ranged" if e["name"].endswith("-4" if "-mid-" in e["name"] else "-5") else "close"  # side: 5th is ranged (Dec 11)
                want = TROOPER[role]["souls"] * 1.03 ** int(e["t"] // 120)
                assert e["last_hit"] and math.isclose(e["souls"], round(want, 1))
            else:
                assert not e["last_hit"] and e["souls"] == 0
    total_logged = sum(e["souls"] for e in w.log if e["e"] == "trooper_death")
    total_logged += sum(sum(e.get("paid", {}).values()) for e in w.log if e["e"] == "hero_death")   # Phase 3: kills pay
    total_heroes = sum(u.souls_earned for u in heroes.values())
    assert abs(total_logged - total_heroes) < 0.1 * len(heroes)       # log rounds to 0.1
    for u in heroes.values():
        assert math.isclose(u.souls, 600 + u.souls_earned)


def test_level_table_and_stats():
    """Dan's level table: total souls earned (starting 600 excluded), cap 16 (Dec 9)."""
    assert [level_for(x) for x in (0, 499, 500, 1149, 1150, 23799, 23800, 10 ** 9)] == [1, 1, 2, 2, 3, 15, 16, 16]
    assert len(LEVEL_SOULS) == 16
    w = World(waves=False, structures=False)
    h = w.add_hero("A", "Warden")
    w._give(h, 3000)                                   # level 5
    assert h.level == 5
    assert h.max_hp == 797 + 48 * 4
    assert math.isclose(h.damage, 84.8 * (1 + 0.0225 * 4))
    assert h.hp == h.max_hp                            # gained health is added, as in League


def test_respawn_timer(gm, nav):
    """Map Spec: 8 s + 1.5 s per minute of game time, capped at 60 s."""
    assert respawn_time(0) == 8.0
    assert math.isclose(respawn_time(8 * 60), 23.2)       # Dan, Dec 21: 8 s + 1.9 s a minute, capped at 73.6 s
    assert math.isclose(respawn_time(25 * 60), 55.5)
    assert respawn_time(60 * 60) == 73.6
    w = bare(gm, nav)
    h = w.add_hero("A", "Warden", pos=(176.0, 262.0))
    w.order_hold(h.uid)
    w.run_until(20.0)
    death = next(e for e in w.log if e["e"] == "hero_death")
    back = next(e for e in w.log if e["e"] == "respawn")
    assert death["t"] == 4.1 and death["respawn_at"] == round(4.1 + respawn_time(4.1), 1)   # tower heat-up
    assert back["t"] == round(4.1 + respawn_time(4.1) + 0.05, 1) and h.pos == w.map.mainframe("A") \
        and h.hp == h.max_hp


def test_base_heals(gm, nav):
    """Map Spec: within 15 m of its own Mainframe a Hero heals 5% of max health per second."""
    w = bare(gm, nav)
    h = w.add_hero("A", "Warden")
    h.hp = 100.0
    w.run_until(1.0)
    assert math.isclose(h.hp, 100.0 + 0.05 * 797 + 2.0, rel_tol=1e-9)


# ---------- determinism and speed ----------

def test_deterministic_with_heroes(gm, nav):
    def run():
        w = World(gm, nav)
        for i, n in enumerate(("Warden", "Captain")):
            for team in "AB":
                u = w.add_hero(team, n, slot=i)
                s = (44, 212) if i == 0 else (176, 210)
                w.order_attack_move(u.uid, s if team == "A" else w.map.rot(s))
        w.run_until(240.0)
        return w.snapshot(), w.log
    assert run() == run()


@pytest.mark.serial
def test_speed(gm, nav):
    """Build Plan speed check: 10 minutes of game time with 6 Heroes, waves and structures."""
    w = World(gm, nav)
    spots = {"Warden": (44, 212), "Captain": (176, 210), "Diplomat": (308, 210)}
    for i, (n, s) in enumerate(spots.items()):
        for team in "AB":
            u = w.add_hero(team, n, slot=i)
            w.order_attack_move(u.uid, s if team == "A" else w.map.rot(s))
    t0 = time.process_time()                   # Dan, Dec 14: the game's own CPU time, not the wall clock, so
    w.run_until(600.0)                         # other tests running at the same time can't push it over
    assert time.process_time() - t0 < 20.0


def test_trooper_prefers_troopers_over_heroes(gm, nav):
    """League minion priority: the closest enemy trooper (5) beats a nearer enemy Hero (6)."""
    w = bare(gm, nav)
    tb = lone_trooper(w, "B", "ranged", (176.0, 240.0), damage=0.0, speed=0.0)
    w._spawn_wave()
    ta = next(u for u in w.units.values() if u.kind == "trooper" and u.team == "A" and u.role == "close")
    for u in list(w.units.values()):
        if u.kind == "trooper" and u not in (ta, tb):
            del w.units[u.uid]
    ta.pos, ta.progress, ta.path, ta.speed, ta.damage = (176.0, 249.0), 0.0, [], 0.0, 0.0
    h = w.add_hero("A", "Warden", pos=(176.0, 237.0))      # 3 m away, the trooper is 9 m away
    w.order_hold(h.uid)
    h.range = 0.0
    w.run_until(1.0)
    assert tb.target == ta.uid
    assert h.hp == h.max_hp
