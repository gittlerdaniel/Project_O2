"""Players (Dan, Dec 14; Dec 16: the five official skills and personalities): skills -> engine, comfort, affinity,
the personality swing, personal fight lines, and the per-game player stats (healing and shielding given, crowd
control on enemy Heroes, souls at 10:00 and 14:00)."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.players import comfort, form_roll, skills_for, start_shift, stay_shift, SWING
from tests.test_phase5 import arena, hero, run


def player(handle="P1", pos="ADC", personality="Steady", pool=None, affinity=None, **sk):
    skills = {"last_hit": 70, "aim": 80, "dodge": 76, "fighting": 72, "positioning": 66}
    skills.update(sk)
    return {"handle": handle, "pos": pos, "personality": personality, "skills": skills,
            "pool": pool or {}, "affinity": affinity or {}}


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def test_swing_comes_from_personality():
    assert SWING == {"Steady": 5.0, "Reserved": 3.0, "Bold": 7.0, "Clutch": 5.0, "Tilty": 5.0}
    for pers, r in (("Steady", 5.0), ("Reserved", 3.0), ("Bold", 7.0)):
        rolls = [form_roll(player(personality=pers), s) for s in range(300)]
        assert all(abs(x) <= r + 1e-9 for x in rolls) and max(rolls) > r * 0.9 and min(rolls) < -r * 0.9
    assert form_roll(player(), 3) == form_roll(player(), 3)          # seeded by game and player


def test_form_moves_every_skill_by_the_same_amount():
    p = player(pool={"Mara": 100})
    sk, shift, form = skills_for(p, "Mara", 7)
    assert shift == 0.0
    for k, v in p["skills"].items():
        assert math.isclose(sk[k], round(v + form, 2))


def test_comfort_pool_in_position_and_outside():
    p = player(pos="ADC", pool={"Mara": 85})
    assert comfort(p, "Mara") == 85.0
    assert comfort(p, "Thalia") == 70.0                              # an ADC Hero not in his pool
    assert comfort(p, "Grimstag") == 50.0                            # outside his position
    flex = player(pos="Flex")
    assert comfort(flex, "Grimstag") == 70.0 and comfort(flex, "Mara") == 50.0   # Flex covers Tank/Support/Jungle


def test_comfort_and_affinity_shift_every_skill():
    p = player(pool={"Mara": 85}, affinity={"Mara": 5.0})
    sk, shift, form = skills_for(p, "Mara", 1)
    assert math.isclose(shift, -0.15 * 15 + 0.2 * 5)                 # -2.25 comfort, +1.0 affinity
    assert math.isclose(sk["aim"], round(80 + shift + form, 2))


def test_personal_fight_lines():
    assert start_shift(player(personality="Reserved")) == 0.07 and stay_shift(player(personality="Reserved")) == 0.06
    assert start_shift(player(personality="Bold")) == -0.07 and stay_shift(player(personality="Bold")) == -0.06
    for pers in ("Steady", "Clutch", "Tilty"):
        assert start_shift(player(personality=pers)) == 0.0 == stay_shift(player(personality=pers))
    assert start_shift(None) == 0.0 == stay_shift(None)


def test_add_hero_with_and_without_a_player(gm, nav):
    w = arena(gm, nav)
    plain = w.add_hero("A", "Mara", slot=1, rating=75)
    assert set(plain.skills.values()) == {75} and plain.player is None and plain.form == 0.0
    p = player(personality="Bold")
    u = w.add_hero("B", "Mara", slot=2, player=p)
    sk, _, form = skills_for(p, "Mara", w.seed)
    assert u.skills == sk and u.form == form
    assert u.player == {"id": "P1", "handle": "P1", "personality": "Bold"}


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
