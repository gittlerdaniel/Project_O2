"""Seira (phase 3, Dec 15): stats and every move against the Hero Roster.
Dan's Dec 15 call: the AI uses Dimension Door to join fights, and as an escape only once damage can't interrupt it."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run, level, ev
from tests.test_elowen import trooper, cast


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def test_seira_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 220.0), tiers=(None,) * 4)
    assert (u.max_hp, u.damage, u.attack_speed, u.range) == (630, 58, 0.665, 11.5)   # 1.0.8 (Dan, Dec 18): 630;  # 1.0.E (Dan, Dec 17): 58 AD
    level(w, u, 16)
    assert math.isclose(u.max_hp, 1935)   # 630 + 15 x 87


def test_seira_drafts_as_sdc_or_adc_with_the_roster_orders():
    from o2.draft import pools, POSITION_SKILL_ORDER, POSITION_BUILDS
    from o2.kits_o2 import SKILL_ORDER_O2
    p = pools()
    assert "Seira" in p["SDC"] and "Seira" in p["ADC"]
    assert SKILL_ORDER_O2["Seira"] == [0, 2, 1]
    assert POSITION_SKILL_ORDER[("Seira", "ADC")][0] == "Pact's Power"
    assert "Longbow of the Marches" in POSITION_BUILDS[("Seira", "ADC")]


def test_minds_eye_bursts_after_a_second_and_gives_vision(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(0, None, None, None))
    f = hero(w, "B", "Captain", (100.0, 222.0), dummy=True)
    g = hero(w, "B", "Diplomat", (100.0, 232.0), dummy=True)     # 10 m from the centre: outside the 8 m
    cast(w, u, 0, point=(100.0, 222.0))
    run(w, 1.35)
    assert lost(f) == 0                                            # 0.5 s cast + 1 s delay
    run(w, 0.3)
    dmg = 40 + 0.65 * w.spirit(u)                                  # Dec 16 2nd round (Dan)
    assert math.isclose(lost(f), dmg * (1 - w.resist(f, "sd")), rel_tol=1e-6) and lost(g) == 0
    assert any(sp["team"] == "A" and sp["half"] == 8 for sp in w.strips)
    assert f.uid in w.vis["A"]


def test_phase_shot_blinks_and_darts_the_nearest_enemy(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, 2, None, None))
    m = trooper(w, "B", (100.0, 214.0))
    f = hero(w, "B", "Captain", (100.0, 222.0), dummy=True)
    cast(w, u, 1, point=(100.0, 220.0))
    run(w, 0.4)
    assert u.pos[1] == pytest.approx(208.0)                         # 8 m blink
    assert lost(m) > 0 and lost(f) == 0                              # the nearest enemy, a minion here
    assert sum(b[0] for b in u.barriers) == pytest.approx(90 + 0.30 * w.spirit(u))   # T2 barrier
    # 2nd round Dec 16 (Dan): 40 (45 in 1.0.9) + 20% SD + 20% AD, split by source: half the base + the AD share as AD damage
    ad = (30 + 0.60 * u.damage) * (1 - w.resist(m, "ad"))          # 1.1: 60% AD, no SD
    sd = 30 * (1 - w.resist(m, "sd"))
    assert lost(m) == pytest.approx(ad + sd)


def test_phase_shot_split_scales_with_ad_only(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, 0, None, None))
    w.spirit = lambda x: 100.0 if x is u else 0.0                   # 100 SD, to see the SD share
    f = hero(w, "B", "Captain", (100.0, 214.0), dummy=True)
    real = w.resist
    w.resist = lambda v, t, *a, **k: 0.5 if (v is f and t == "ad") else real(v, t, *a, **k)   # 50% AD Resist only
    cast(w, u, 1, point=(100.0, 210.0))
    run(w, 0.4)
    want = (30 + 0.60 * u.damage) * 0.5 + 30         # only the AD half is resisted; SD adds nothing (1.1)
    assert lost(f) == pytest.approx(want)
    assert lost(f) != pytest.approx((60 + 0.60 * u.damage) * 0.5)   # not all AD...
    assert lost(f) != pytest.approx(60 + 0.60 * u.damage)           # ...and not all SD


def test_pacts_power_adds_spell_damage_to_darts_and_attack_speed(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, None, 0, None))
    w.spirit = lambda x: 100.0 if x is u else 0.0                   # 100 Spell Power, to see the scaling
    as0 = w.eff_attack_speed(u)
    m = trooper(w, "B", (100.0, 205.0))
    m.hp = m.max_hp = 90000.0
    m.damage = 0.0
    w.order_attack(u.uid, m.uid)
    run(w, 3.05)
    hits = w.dmg_stats.get((u.uid, "Pact's Power", "trooper"), 0)
    n = round(hits / (0.08 * 100 * (1 - w.resist(m, "sd"))))
    assert n >= 1 and math.isclose(hits, n * 8.0 * (1 - w.resist(m, "sd")), rel_tol=1e-6)   # passive: 8% SD a dart
    cast(w, u, 2)
    run(w, 0.1)
    assert math.isclose(w.eff_attack_speed(u), as0 * 1.25, rel_tol=1e-6)   # 1.0.12: +25%
    h0 = w.dmg_stats.get((u.uid, "Pact's Power", "trooper"), 0)
    run(w, 3.0)
    gained = w.dmg_stats.get((u.uid, "Pact's Power", "trooper"), 0) - h0
    per = (8.0 + 25 + 10.0) * (1 - w.resist(m, "sd"))              # passive + 25 (1.0.12) + 10% SD while active
    assert gained > 0 and math.isclose(gained / per, round(gained / per), rel_tol=1e-6)
    run(w, 2.5)
    assert math.isclose(w.eff_attack_speed(u), as0, rel_tol=1e-6)    # 5 s at base


def test_dimension_door_waits_standing_still_then_teleports(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, None, None, 3))
    cast(w, u, 3, point=(200.0, 300.0))
    run(w, 1.0)
    assert u.pos == (100.0, 200.0) and not w.can_move(u) and not w.can_attack(u)
    assert not w.order_cast(u.uid, 3, point=(150.0, 150.0))
    run(w, 2.2)
    assert u.pos == (200.0, 300.0) and ev(w, "door_arrive")
    assert u.ab[3]["cd_until"] == pytest.approx(ev(w, "door_arrive")[0]["t"] + 110, abs=0.11)                          # 1.0.E: 140 - 30
    assert any(s_[0] == 0.20 for s_ in u.st.get("attack_speed", []))          # T3: +20% for 5 s


def test_dimension_door_is_interrupted_by_damage_until_t2_and_by_cc(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Captain", (104.0, 200.0), dummy=True)
    cast(w, u, 3, point=(200.0, 300.0))
    run(w, 1.0)
    w.order_attack(f.uid, u.uid)                                     # a real hit
    run(w, 1.2)
    assert ev(w, "door_cancel")[0]["why"] == "damage" and u.pos == (100.0, 200.0)
    assert u.ab[3]["cd_until"] == pytest.approx(ev(w, "door_cancel")[0]["t"] + 5, abs=0.11)   # 5 s, no cooldown

    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, None, None, 2))
    f = hero(w, "B", "Captain", (104.0, 200.0), dummy=True)
    cast(w, u, 3, point=(200.0, 300.0))
    run(w, 1.0)
    u.damaged_at = w.t                                               # T2: damage no longer interrupts
    run(w, 0.5)
    assert not ev(w, "door_cancel")
    w.cc(u, "silence", 1, 1.0, f)
    run(w, 0.2)
    assert ev(w, "door_cancel")[0]["why"] == "crowd control"


def test_seira_ai_doors_to_a_far_fight_and_escapes_only_at_t2(gm, nav):
    import collections
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Seira", (60.0, 60.0), tiers=(None, None, None, 0))
    ally = hero(w, "A", "Warden", (200.0, 300.0), dummy=True)
    foe = hero(w, "B", "Captain", (200.0, 310.0), dummy=True)
    br = Brain.__new__(Brain)
    br.w = w
    br.stats = collections.defaultdict(dict)
    br.state = collections.defaultdict(dict)
    br.state[ally.uid]["fight"] = {"call": "fight", "target": foe.uid}
    run(w, 0.1)
    br.o2_upkeep(u)
    run(w, 0.15)
    assert u.door and u.door["to"] == pytest.approx((200.0, 294.0))     # 6 m behind the ally, away from the target

    w = arena(gm, nav)                                                  # low with an enemy on her, before T2: no
    u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, None, None, 1))
    foe = hero(w, "B", "Captain", (106.0, 200.0), dummy=True)
    br.w, br.state = w, collections.defaultdict(dict)
    u.hp = 0.2 * u.max_hp
    run(w, 0.1)
    br.o2_upkeep(u)
    run(w, 0.15)
    assert not getattr(u, "door", None)
    u.ab[3]["tier"] = 2                                                 # at T2: home
    br.o2_upkeep(u)
    run(w, 0.15)
    assert u.door and u.door["to"] == u.base


def _brain(w):
    import collections
    from o2.brain import Brain
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    return b


def test_phase_shot_ai_attacks_when_winning_or_for_a_kill(gm, nav, monkeypatch):
    """1.3 (Dan, Dec 31): not only an escape. Winning: she darts a Hero and lands 8 m or more from it; losing: she
    keeps it, unless the dart kills."""
    from o2 import jobs
    monkeypatch.setattr(jobs, "right_chance", lambda u: 1.0)
    for ratio, hp, want in ((1.5, 1.0, True), (0.9, 1.0, False), (0.9, 0.03, True)):
        w = arena(gm, nav)
        u = hero(w, "A", "Seira", (100.0, 200.0), tiers=(None, 2, None, None))
        f = hero(w, "B", "Captain", (100.0, 211.0), dummy=True)
        f.hp = hp * f.max_hp
        w.update_vision(force=True)
        h0 = f.hp
        assert _brain(w).phase_attack(u, [f], {"call": "fight", "ratio": ratio}) is want
        run(w, 0.5)
        assert (f.hp < h0) is want
        assert math.dist(u.pos, f.pos) >= 8.0
