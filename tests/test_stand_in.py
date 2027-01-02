"""Dan, Dec 29 (1.2 hotfix): year1h #1193, 27:20-29:50. DAON had the Manticore buff at the last Battery with no Troopers and
no front-liner, and waited outside for 150 s."""
import pytest

import o2.siege as sg
from o2.brain import Brain
from o2.world import World
from tests.test_phase4 import gm, level, nav  # noqa: F401

SQUAD = (("Ivar", "left"), ("Bluffstone", "mid"), ("Elowen", "right"), ("Dorla", "left"), ("Lilith", "jungle"))


def base(gm, nav, squad=SQUAD, buff=True):
    w = World(gm, nav, waves=False, structures=True, jungle=True)
    w.t = 27.3 * 60
    for s in w.structs:
        if s.team == "B" and s.skind not in ("battery", "mainframe") or s.name == "B-battery-2":
            s.hp, s.alive = 0, False
    s = next(x for x in w.structs if x.name == "B-battery-1")
    lanes = {}
    for i, (name, lane) in enumerate(squad):
        u = w.add_hero("A", name, slot=i)
        level(w, u, 14)
        u.hp, lanes[u.uid] = u.max_hp, lane
        u.manticore_until = w.t + 300 if buff else 0.0
    b = Brain(w, lanes)
    at = b._stage_point("A", s)
    hs = [w.units[k] for k in lanes]
    for i, u in enumerate(hs):
        u.pos = (at[0] + i, at[1])
        b.state[u.uid]["siege"] = {"sid": s.uid, "name": s.name, "until": w.t + 120, "go_at": w.t, "need": 3,
                                   "group": [x.uid for x in hs], "closer": True, "in": True}
    w.update_vision(force=True)
    return w, b, s, hs


def hitters(b, hs, s, waited=20.0):
    for u in hs:
        b.siege_act(u)
    b.w.t += waited
    for u in hs:
        b.siege_act(u)
    return [u.name for u in hs if u.mode == "attack" and u.target == s.uid]


def test_the_healthiest_takes_the_shots(gm, nav):
    w, b, s, hs = base(gm, nav)
    assert hitters(b, hs, s) == [max(hs, key=lambda u: u.hp).name]


def test_everyone_hits_once_he_holds_them(gm, nav):
    w, b, s, hs = base(gm, nav)
    hitters(b, hs, s)
    s.target = max(hs, key=lambda u: u.hp).uid
    assert len(hitters(b, hs, s)) == 5


def test_the_next_one_takes_over(gm, nav):
    w, b, s, hs = base(gm, nav)
    top = max(hs, key=lambda u: u.hp)
    top.hp = 0.45 * top.max_hp
    got = hitters(b, hs, s)
    assert len(got) == 1 and got != [top.name]


def test_as_before_without_the_fix(gm, nav, monkeypatch):
    monkeypatch.setattr(sg, "STAND_IN", False)
    w, b, s, hs = base(gm, nav)
    assert hitters(b, hs, s) == []


def test_as_before_without_the_buff(gm, nav):
    w, b, s, hs = base(gm, nav, buff=False)
    assert hitters(b, hs, s) == []


def test_a_front_liner_still_goes_first(gm, nav):
    w, b, s, hs = base(gm, nav, SQUAD[:4] + (("Uma", "right"),))
    assert hitters(b, hs, s) == ["Uma"]


def test_two_heroes_wait(gm, nav):
    w, b, s, hs = base(gm, nav, SQUAD[:2])
    assert hitters(b, hs, s) == []


def test_not_before_twenty_seconds(gm, nav):
    w, b, s, hs = base(gm, nav)
    assert hitters(b, hs, s, waited=19.0) == []


def test_the_next_one_does_not_wait_again(gm, nav):
    w, b, s, hs = base(gm, nav)
    first = hitters(b, hs, s)[0]
    top = next(u for u in hs if u.name == first)
    s.target = top.uid
    hitters(b, hs, s, waited=1.0)
    top.hp, s.target = 0.45 * top.max_hp, None
    got = [n for n in hitters(b, hs, s, waited=1.0) if n != first]
    assert got


def test_being_shot_at_does_not_skip_the_wait(gm, nav):
    w, b, s, hs = base(gm, nav)
    s.target = hs[0].uid
    b.siege_act(hs[0])
    assert hs[0].mode != "attack"


def test_a_hurt_hero_goes_home_to_heal_instead_of_standing_by_the_siege(gm, nav, monkeypatch):
    """Dan, Jan 2 (1.4): batch game 12841, Elowen stood outside a Battery for 1.5 minutes at a third of her health."""
    w, b, s, hs = base(gm, nav)
    u = next(h for h in hs if h.name == "Elowen")
    u.hp, u.damaged_at = 0.35 * u.max_hp, -99.0
    assert b.siege_act(u) and u.mode == "recall" and b.state[u.uid]["siege"] is None
    w, b, s, hs = base(gm, nav)                           # an enemy Hero beside it: it steps back as before
    u = next(h for h in hs if h.name == "Elowen")
    u.hp, u.damaged_at = 0.35 * u.max_hp, -99.0
    f = w.add_hero("B", "Uma", slot=0)
    f.pos = (u.pos[0] + 6, u.pos[1])
    w.update_vision(force=True)
    assert b.siege_act(u) and u.mode != "recall" and b.state[u.uid]["siege"]
    monkeypatch.setattr(sg, "REST_HEAL", False)            # the old way
    w, b, s, hs = base(gm, nav)
    u = next(h for h in hs if h.name == "Elowen")
    u.hp, u.damaged_at = 0.35 * u.max_hp, -99.0
    assert b.siege_act(u) and u.mode != "recall"
