"""Dan, Dec 13: ultimates are used where they're worth the most; 2+ enemies or a kill is a guide, not a gate."""
import collections

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, trooper


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def brain(w):
    from o2.brain import Brain
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.state = collections.defaultdict(dict)
    return b


def test_self_buff_ult_in_a_called_fight_with_an_enemy_in_reach(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Miyabi", (100.0, 220.0), tiers=(None, None, None, 0))
    f = hero(w, "B", "Captain", (104.0, 220.0), dummy=True)
    b = brain(w)
    a = m.kit[3]
    assert b.ult_worth(m, a, 0, f, [f], [], {"call": "fight", "target": f.uid})
    assert not b.ult_worth(m, a, 0, f, [f], [], {})                           # no fight called, full health


def test_targeted_ult_on_focus_or_carry_but_never_on_minions(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None, None, None, 0))
    tank = hero(w, "B", "Nadaar", (110.0, 220.0), dummy=True)
    carry = hero(w, "B", "Mara", (112.0, 226.0), dummy=True)
    b = brain(w)
    a = k.kit[3]
    fight = {"call": "fight", "target": None}
    assert b.ult_worth(k, a, 0, carry, [tank, carry], [], fight)
    assert not b.ult_worth(k, a, 0, tank, [tank, carry], [], fight)
    assert b.ult_worth(k, a, 0, tank, [tank, carry], [], dict(fight, target=tank.uid))
    assert not b.ult_worth(k, a, 0, None, [], [], fight)


def test_dont_waste_it_when_low_in_a_fight(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Wickward", (100.0, 220.0), tiers=(None, None, None, 0))
    tank = hero(w, "B", "Nadaar", (108.0, 220.0), dummy=True)
    b = brain(w)
    k.hp = 0.3 * k.max_hp
    assert b.ult_worth(k, k.kit[3], 0, tank, [tank], [], {})
