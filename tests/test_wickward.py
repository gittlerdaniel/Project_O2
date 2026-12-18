"""Wickward (phase 2, Dec 13): stats and every move against the Hero Roster."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, trooper


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_wickward_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None,) * 4)
    assert (k.max_hp, k.damage, k.attack_speed, k.range) == (645, 60, 0.65, 11.5)  # 1.0.E (Dan, Dec 17): 645, +85 (still 1,920 at 16)
    level(w, k, 16)
    assert math.isclose(k.max_hp, 1920)


def test_pepperbox_shoots_heroes_twice_a_second_and_expires(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, k, 0, point=(105.0, 220.0))
    run(w, 0.3)
    hp0 = v.hp
    run(w, 1.0)
    shot = (10 + 0.2 * k.damage) * (1 - w.resist(v, "ad"))
    assert math.isclose(hp0 - v.hp, 2 * shot, rel_tol=0.01)
    run(w, 8.0)
    assert not any(getattr(x, "turret", None) and x.alive for x in w.units.values())


def test_proof_charge_charges_slowed_then_hits_first_enemy(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None, 0, None, None))
    v = hero(w, "B", "Captain", (110.0, 220.0), dummy=True)
    cast(w, k, 1, point=v.pos)
    run(w, 0.2)
    assert math.isclose(w.eff_speed(k), k.speed * 0.6)
    run(w, 1.4)
    assert math.isclose(lost(v), (70 + 1.2 * k.damage) * (1 - w.resist(v, "ad")))


def test_kickback_blasts_knocks_back_and_recoils(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None, None, 0, None))
    v = hero(w, "B", "Captain", (103.0, 220.0), dummy=True)
    cast(w, k, 2, point=v.pos)
    run(w, 0.8)
    assert math.isclose(lost(v), (30 + 0.55 * k.damage) * (1 - w.resist(v, "ad")))   # 1.0.8: 55% AD
    assert math.isclose(k.pos[0], 92.0, abs_tol=0.1) and math.isclose(v.pos[0], 107.0, abs_tol=0.1)


def test_eldritch_cannon_hits_everyone_in_the_line_within_30_m(gm, nav):
    """Dan, Dec 17: the shot travels 30 m (was the whole map)."""
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None, None, None, 0))
    v = hero(w, "B", "Captain", (118.0, 220.0), dummy=True)
    v2 = hero(w, "B", "Mara", (127.0, 222.0), dummy=True)
    far = hero(w, "B", "Diplomat", (136.0, 220.0), dummy=True)
    for x in (v, v2, far):
        x.skills = dict(x.skills, dodging=0)
    w.roll = lambda *a: 1.0                                          # no dodges in this test
    cast(w, k, 3, point=(140.0, 220.0))
    run(w, 2.5)
    dmg = 185 + 1.3 * k.damage   # Dec 16 2nd round (Dan)
    assert math.isclose(lost(v), dmg * (1 - w.resist(v, "ad"))) and math.isclose(lost(v2), dmg * (1 - w.resist(v2, "ad")))
    assert lost(far) == 0.0                                          # past the 30 m


def test_eldritch_cannon_ai_only_shoots_within_30_m(gm, nav):
    """Dan, Dec 17: the AI takes the execute only on a Hero within its 30 m range (was anywhere on the map); speed 75."""
    import collections
    from o2.brain import Brain
    for dist, fires in ((40.0, False), (25.0, True)):
        w = arena(gm, nav)
        k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None, None, None, 0))
        v = hero(w, "B", "Captain", (100.0 + dist, 220.0), dummy=True)
        v.hp = 50.0                                                  # the shot would kill it
        w.sees = lambda team, u: True                                # both in sight: only the distance differs
        br = Brain.__new__(Brain)
        br.w = w
        br.stats = collections.defaultdict(dict)
        br.state = collections.defaultdict(dict)
        run(w, 0.1)
        br._wickward_upkeep(k)
        assert bool(getattr(k, "cast", None)) == fires, dist
    assert [a for a in k.kit if a["name"] == "Eldritch Cannon"][0]["speed"][0] == 75
