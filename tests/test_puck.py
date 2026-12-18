"""Puck (phase 1, Dec 13): stats and every move against the Hero Roster."""
import collections
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, trooper, lost, run, level


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def cast(w, u, slot, **kw):
    assert w.order_cast(u.uid, slot, **kw), [e for e in w.log if e["e"] == "cast_fail"][-1:]


def test_puck_stats_match_roster(gm, nav):
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(None,) * 4)
    assert (p.max_hp, p.damage, p.attack_speed, p.range) == (745, 55, 0.65, 2.6)   # 1.0.8 (Dan, Dec 18): 0.65;  # Dec 16 3rd round (Dan)
    level(w, p, 16)
    assert math.isclose(p.max_hp, 745 + 15 * 63)   # Dec 16 3rd round (Dan)


def test_ripple_slam_damages_and_knocks_up_around_him(gm, nav):
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(0, None, None, None))
    v = hero(w, "B", "Captain", (103.0, 220.0), dummy=True)
    far = hero(w, "B", "Diplomat", (106.0, 220.0), dummy=True)
    cast(w, p, 0)
    run(w, 0.1)
    assert math.isclose(lost(v), (80 + 0.5 * p.damage)   # 1.0.E: 80
                        * (1 - w.resist(v, "ad"))) and lost(far) == 0
    assert w.stunned(v)                                                # knocked up


def test_shelter_step_short_dash_or_long_dash_to_an_ally_with_barriers(gm, nav):
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(None, 0, None, None))
    cast(w, p, 1, point=(90.0, 220.0))
    run(w, 0.4)
    assert math.isclose(p.pos[0], 97.0, abs_tol=0.05) and p.barriers
    w2 = arena(gm, nav)
    p2 = hero(w2, "A", "Puck", (100.0, 220.0), tiers=(None, 0, None, None))
    m = hero(w2, "A", "Mara", (109.0, 220.0))
    cast(w2, p2, 1, target=m.uid)
    run(w2, 0.4)
    shield = 70 + 0.3 * w2.spirit(p2)   # 1.0.8 (Dan, Dec 18): 70
    assert math.isclose(p2.pos[0], 108.0, abs_tol=0.05)
    assert math.isclose(m.barriers[-1][0], shield) and math.isclose(p2.barriers[-1][0], shield)
    w3 = arena(gm, nav)
    p3 = hero(w3, "A", "Puck", (100.0, 220.0), tiers=(None, 0, None, None))
    tr = trooper(w3, "A", (106.0, 220.0))                              # an allied trooper counts
    cast(w3, p3, 1, target=tr.uid)
    run(w3, 0.4)
    assert math.isclose(p3.pos[0], 105.0, abs_tol=0.05)


def test_kinship_resists_double_up_close(gm, nav):
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(None, None, 0, None))
    m = hero(w, "A", "Mara", (104.0, 220.0))
    r0 = w.resist(m, "ad")
    cast(w, p, 2, target=m.uid)
    run(w, 0.2)
    scale = 0.01 * w.spirit(p) / 50
    assert math.isclose(1 - w.resist(m, "ad"), (1 - r0) * (1 - (0.10 + scale)))      # within 6 m: doubled (5% base, 3rd round Dec 16)
    m.pos = (109.0, 220.0)
    run(w, 0.3)
    assert math.isclose(1 - w.resist(m, "ad"), (1 - r0) * (1 - (0.05 + scale)))
    m2 = hero(w, "A", "Diplomat", (102.0, 222.0))
    p.ab[2]["cd_until"] = 0.0
    cast(w, p, 2, target=m2.uid)                                       # bonding someone new ends the old bond
    run(w, 0.3)
    assert math.isclose(w.resist(m, "ad"), r0)


def test_respite_full_dispels_allies_and_weakens_enemies(gm, nav):
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Mara", (104.0, 220.0))
    v = hero(w, "B", "Captain", (105.0, 222.0))
    w.cc(m, "stun", 1, 3.0, v)
    w.cc(m, "slow", 0.3, 3.0, v)
    w._apply_cc()
    cast(w, p, 3)
    run(w, 0.1)
    assert not w.stunned(m) and not w._has(m, "slow")
    assert math.isclose(w.weaken_mult(v), 1 - (0.12 + 0.01 * p.damage / 20))


def test_puck_ai_shelters_a_hurt_ally_and_bonds_the_marksman(gm, nav):
    from o2.brain import Brain
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(None, 0, 0, None))
    mara = hero(w, "A", "Mara", (106.0, 220.0))
    tank = hero(w, "A", "Warden", (98.0, 222.0))
    v = hero(w, "B", "Captain", (110.0, 220.0))
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.o2_upkeep(p)
    assert p.cast is not None and p.cast["slot"] == 2 and p.cast["target"] == mara.uid    # bond the carry
    w.step()
    mara.hp = 0.40 * mara.max_hp
    mara.hero_hits[v.uid] = w.t
    p.cast = None
    b.o2_upkeep(p)
    assert p.cast is not None and p.cast["slot"] == 1 and p.cast["target"] == mara.uid    # rush to her


def test_respite_used_in_a_called_fight_with_one_held_ally(gm, nav):
    import collections
    from o2.brain import Brain
    from tests.test_phase4 import arena, hero
    w = arena(gm, nav)
    p = hero(w, "A", "Puck", (100.0, 220.0), tiers=(None, None, None, 0))
    m = hero(w, "A", "Mara", (103.0, 220.0))
    f = hero(w, "B", "Captain", (106.0, 220.0), dummy=True)
    w.add_status(m, "stun", 1, 2.0, f)
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.state = collections.defaultdict(dict)
    b.o2_upkeep(p)
    assert p.cast is None                                   # one held ally, no fight called: wait
    b.state[p.uid]["fight"] = {"call": "fight", "target": f.uid}
    b.o2_upkeep(p)
    assert p.cast is not None and p.kit[p.cast["slot"]]["kind"] == "respite"
