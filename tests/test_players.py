"""Players, step 1 (Dan, Dec 14): ratings -> engine skills, comfort, affinity, the Consistency form roll, and the
per-game player stats (healing and shielding given, crowd control on enemy Heroes, souls at 10:00 and 14:00)."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.players import form_range, game_ratings, skills_for, NOT_LIVE
from tests.test_phase5 import arena, hero, run


def player(pid="p1", mech=80, lane=70, tf=75, gs=60, cons=75, comfort=None, affinity=None):
    return {"id": pid, "handle": pid.upper(),
            "ratings": {"mechanics": mech, "laning": lane, "teamfighting": tf, "game_sense": gs, "consistency": cons},
            "comfort": comfort or {}, "affinity": affinity or {}}


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def test_form_range_is_1_6_at_95_and_6_8_at_55():
    assert math.isclose(form_range(95), 1.6) and math.isclose(form_range(55), 6.8)
    assert math.isclose(form_range(75), 4.2) and form_range(140) == 0.0


def test_form_roll_is_seeded_within_range_and_varies_by_game():
    p = player(cons=55)
    rolls = [game_ratings(p, "Mara", s)[1] for s in range(200)]
    assert all(abs(r) <= 6.8 + 1e-9 for r in rolls)
    assert game_ratings(p, "Mara", 3) == game_ratings(p, "Mara", 3)
    assert max(rolls) > 5.0 and min(rolls) < -5.0                    # wide spread at low Consistency
    steady = [game_ratings(player(cons=95), "Mara", s)[1] for s in range(200)]
    assert max(abs(r) for r in steady) <= 1.6 + 1e-9


def test_comfort_and_affinity_move_every_rating():
    p = player(comfort={"Mara": 85.0}, affinity={"Mara": 5.0})
    gr, form = game_ratings(p, "Mara", 1)
    shift = -0.15 * 15 + 0.2 * 5                                     # -2.25 comfort, +1.0 affinity
    assert math.isclose(gr["mechanics"], 80 + shift + form)
    assert math.isclose(gr["consistency"], 75 + shift)               # the form roll doesn't move Consistency
    off, form2 = game_ratings(p, "Rev", 1)                           # not in the pool: comfort 70 by default
    assert math.isclose(off["laning"], 70 - 0.15 * 30 + form2)


def test_ratings_map_onto_the_engine_skills():
    sk, gr, _ = skills_for(player(), "Mara", 4)
    assert sk["aim"] == sk["dodge"] == round(gr["mechanics"], 2)
    assert sk["last_hit"] == round(gr["laning"], 2)
    assert sk["fighting"] == sk["positioning"] == round(gr["teamfighting"], 2)
    assert "game_sense" in NOT_LIVE                                   # flagged: drives nothing yet


def test_add_hero_with_and_without_a_player(gm, nav):
    w = arena(gm, nav)
    plain = w.add_hero("A", "Mara", slot=1, rating=75)
    assert set(plain.skills.values()) == {75} and plain.player is None and plain.form == 0.0
    p = player()
    u = w.add_hero("B", "Mara", slot=2, player=p)
    sk, _, form = skills_for(p, "Mara", w.seed)
    assert u.skills == sk and u.player == {"id": "p1", "handle": "P1"} and u.form == form


def test_healing_an_ally_and_yourself_is_counted(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Sunshine", (176.0, 220.0))
    a = hero(w, "A", "Warden", (180.0, 220.0))
    a.hp, h.hp = a.max_hp - 100.0, h.max_hp - 40.0
    a.data = dict(a.data, health_regen=0.0)
    h.data = dict(h.data, health_regen=0.0)
    w.heal(a, 60.0, h)
    w.heal(h, 25.0, h)
    w.heal(a, 500.0, h)                                               # only what lands counts: 40 left to fill
    run(w, 0.1)
    assert math.isclose(h.stats["heal_ally"], 100.0, abs_tol=1e-6)
    assert math.isclose(h.stats["heal_self"], 25.0, abs_tol=1e-6)


def test_shields_on_allies_are_counted_not_your_own(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Sunshine", (176.0, 220.0))
    a = hero(w, "A", "Warden", (180.0, 220.0))
    w.grant_barrier(a, 150.0, w.t + 3.0, h, power=False)
    w.grant_barrier(h, 80.0, w.t + 3.0, h, power=False)
    assert h.stats["shield_ally"] == 150.0


def test_crowd_control_on_enemy_heroes_is_counted(gm, nav):
    w = arena(gm, nav)
    h = hero(w, "A", "Sunshine", (176.0, 220.0))
    e = hero(w, "B", "Warden", (176.0, 228.0))
    a = hero(w, "A", "Diplomat", (170.0, 220.0))
    w.cc(e, "stun", 1.0, 1.5, h)
    w.cc(e, "slow", 0.3, 2.0, h)
    w.cc(a, "stun", 1.0, 1.0, h)                                      # an ally: not counted
    run(w, 0.1)
    assert 0.0 < h.stats["cc_secs"] <= 1.5 + 1e-9                    # the stun only (tenacity could shorten it)
    assert 0.0 < h.stats["slow_secs"] <= 2.0 + 1e-9


def test_souls_are_snapshot_at_10_and_14_minutes(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Mara", (176.0, 220.0))
    u.souls_earned = 1234.0
    w.t = 599.95
    run(w, 0.1)
    assert u.stats["souls_10"] == 1234.0 and u.stats["souls_14"] is None
    u.souls_earned = 2000.0
    run(w, 0.1)
    assert u.stats["souls_10"] == 1234.0                              # taken once
    w.t = 839.95
    run(w, 0.1)
    assert u.stats["souls_14"] == 2000.0
