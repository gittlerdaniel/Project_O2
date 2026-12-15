"""Squire4Hire logging (Dec 15, design chat; logging only): per-Hero damage by type, damage taken and mitigated,
healing received and prevented, crowd control by kind, structure damage."""
import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import World
from tests.test_phase4 import arena, hero, run, lost


def hit(w, a, v, amt, typ):
    """A hit for the next tick (damage queued between ticks goes through World.carry)."""
    w.carry.append({"src": a, "tgt": v, "amt": amt, "type": typ, "basic": False, "ability": "test", "heal_frac": 0.0})


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def test_damage_by_type_taken_and_mitigated(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Mara", (100.0, 200.0), dummy=True)
    v = hero(w, "B", "Grimstag", (104.0, 200.0), dummy=True)
    for amt, typ in ((100.0, "ad"), (50.0, "sd"), (30.0, "pure")):
        hit(w, a, v, amt, typ)
    run(w, 0.1)
    s = a.stats
    assert s["dmg_hero_ad"] == pytest.approx(100 * (1 - w.resist(v, "ad")))
    assert s["dmg_hero_sd"] == pytest.approx(50 * (1 - w.resist(v, "sd")))
    assert s["dmg_hero_pure"] == pytest.approx(30.0)
    assert v.stats["dmg_taken"] == pytest.approx(lost(v))
    assert v.stats["dmg_mitigated"] == pytest.approx(180.0 - lost(v))      # resisted, no barrier


def test_barrier_absorption_counts_as_mitigated(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Mara", (100.0, 200.0), dummy=True)
    v = hero(w, "B", "Grimstag", (104.0, 200.0), dummy=True)
    w.grant_barrier(v, 40.0, w.t + 5.0, v)
    hit(w, a, v, 30.0, "pure")
    run(w, 0.1)
    assert v.stats["dmg_taken"] == 0 and v.stats["dmg_mitigated"] == pytest.approx(30.0)


def test_healing_received_and_prevented_and_cc_by_kind(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Mara", (100.0, 200.0), dummy=True)
    v = hero(w, "B", "Grimstag", (104.0, 200.0), dummy=True)
    v.hp = v.max_hp - 200.0
    w.cc(v, "heal_cut", 0.4, 5.0, a)
    w.cc(v, "stun", 1, 1.0, a)
    w.cc(v, "slow", 0.3, 2.0, a)
    run(w, 0.1)
    w.heal_q.append((v, 100.0, v))
    run(w, 0.1)
    assert v.stats["heal_recv"] == pytest.approx(60.0, abs=1.0)
    assert a.stats["heal_prevented"] == pytest.approx(40.0, abs=1.0)
    assert a.stats["cc_by_kind"]["stun"] == [1, 1.0] and a.stats["cc_by_kind"]["slow"] == [1, 2.0]


def test_structure_damage(gm, nav):
    w = World(gm, nav, waves=False, structures=True, jungle=False)
    s = next(x for x in w.units.values() if x.kind == "structure" and x.team == "B")
    a = hero(w, "A", "Mara", (s.pos[0], s.pos[1] - 8.0), dummy=True)
    w.dmg_q.append({"src": a, "tgt": s, "amt": 50.0, "type": "ad", "basic": True, "ability": None, "heal_frac": 0.0})
    w._resolve({})
    assert a.stats["dmg_structure"] > 0


def test_damage_by_resist_band(gm, nav):
    """Bands on the resist that applied: low < 20% <= mid < 35% <= high (Dec 15)."""
    from o2.world import RESIST_BANDS
    w = arena(gm, nav)
    a = hero(w, "A", "Mara", (100.0, 200.0), dummy=True)
    v = hero(w, "B", "Grimstag", (104.0, 200.0), dummy=True)
    hit(w, a, v, 100.0, "ad")
    run(w, 0.1)
    assert RESIST_BANDS == (0.20, 0.35) and a.stats["dmg_by_resist"]["low"] > 0
    v.items = v.items + ["Resilience", "Chainmail"]                      # well past 35% AD Resist
    hit(w, a, v, 100.0, "ad")
    run(w, 0.1)
    assert w.resist(v, "ad") >= 0.35 and a.stats["dmg_by_resist"]["high"] > 0
