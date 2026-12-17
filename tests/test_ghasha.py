"""Ghasha (phase 2, Dec 13): stats and her moves against the Hero Roster export (Emberwall's barrier is phase 3)."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_ghasha_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(None,) * 4)
    assert (g.max_hp, g.damage, g.attack_speed, g.range) == (720, 61, 0.65, 11.5) and g.heat == 0.0   # 1.0.E (Dan, Dec 17): 720
    level(w, g, 16)
    assert math.isclose(g.max_hp, 1920)                                # 720 + 15 x 80


def test_kindle_bursts_on_impact_hits_all_in_burst_and_builds_heat(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (108.0, 220.0), dummy=True)          # 1.0.6 (Dan, Dec 17): 10 m range
    v2 = hero(w, "B", "Mara", (108.5, 221.0), dummy=True)            # within 2 m of where the arrow bursts
    cast(w, g, 0, point=v.pos)
    run(w, 0.8)
    dmg = 95 + 0.35 * g.damage   # 1.0.6 (Dan, Dec 17)
    assert math.isclose(lost(v), dmg * (1 - w.resist(v, "ad"))) and math.isclose(lost(v2), dmg * (1 - w.resist(v2, "ad")))
    assert math.isclose(g.heat, 20.0)


def test_heat_from_damage_taken_and_fades_after_5_s(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(0, None, None, None))
    foe = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    w.deal(foe, g, 150.0, "pure")
    w._resolve({})
    assert math.isclose(g.heat, 10.0)
    run(w, 4.5)
    assert math.isclose(g.heat, 10.0)
    run(w, 1.5)
    assert g.heat < 10.0


def test_flicker_dash_blast_speed_and_heat_heal(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (105.5, 220.0), dummy=True)
    g.heat, g.hp, g.heat_at = 50.0, 400.0, w.t
    cast(w, g, 2, point=(105.0, 220.0))
    run(w, 0.5)
    assert math.isclose(g.pos[0], 104.0, abs_tol=0.05) and math.isclose(g.heat, 20.0)   # 4 m dash (3rd round Dec 16)
    assert lost(v) > 0 and math.isclose(w.eff_speed(g), g.speed * 1.2) and g.hp >= 470.0 - 1e-6


def test_emberwall_rise_damage_and_heat_spend(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (108.0, 221.0), dummy=True)
    g.heat, g.heat_at = 35.0, w.t
    cast(w, g, 1, point=(108.0, 220.0))
    run(w, 0.6)
    assert math.isclose(lost(v), (90 + 0.3 * w.spirit(g)) * (1 - w.resist(v, "sd")))
    assert math.isclose(g.heat, 15.0)


def test_flamewake_revives_once_then_waits_for_its_cooldown(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(None, None, None, 0))
    foe = hero(w, "B", "Captain", (103.0, 220.0), dummy=True)
    assert not w.order_cast(g.uid, 3)                                  # no button
    w.deal(foe, g, 5000.0, "pure")
    w._resolve({})
    assert g.alive and math.isclose(g.hp, 200.0) and w._has(g, "immune")
    run(w, 0.2)
    assert lost(foe) > 0
    run(w, 0.6)
    w.deal(foe, g, 5000.0, "pure")
    w._resolve({})
    assert not g.alive


def test_emberwall_blocks_walking_and_lets_people_inside_walk_out(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (108.0, 221.0))          # on the line when it rises: may walk out
    x = hero(w, "B", "Mara", (112.0, 220.0))           # beyond it
    cast(w, g, 1, point=(108.0, 220.0))
    run(w, 0.5)
    assert len(w.walls) == 1 and v.uid in w.walls[0]["inside"] and x.uid not in w.walls[0]["inside"]
    w.order_move(x.uid, (100.0, 220.0))                # straight at Ghasha: the wall is in the way
    w.order_move(v.uid, (104.0, 221.0))
    crossed_inside = False
    for _ in range(40):
        run(w, 0.1)
        if 107.4 < x.pos[0] < 108.6 and abs(x.pos[1] - 220.0) < 3.0:
            crossed_inside = True
    assert not crossed_inside and x.pos[0] < 106.0      # it went round an end
    assert v.pos[0] < 106.0                             # the one caught inside walked out
    run(w, 4.0)
    assert w.walls == []


def test_emberwall_heat_spend_makes_it_stand_two_seconds_longer(gm, nav):
    w = arena(gm, nav)
    g = hero(w, "A", "Ghasha", (100.0, 220.0), tiers=(None, 0, None, None))
    g.heat, g.heat_at = 40.0, w.t
    cast(w, g, 1, point=(108.0, 220.0))
    run(w, 0.5)
    assert math.isclose(w.walls[0]["until"] - w.t, 6.0 - 0.1, abs_tol=0.11)
