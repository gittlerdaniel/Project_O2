"""Dan, Dec 23 (defaults since batch nosoft, except O2_SOFT_HITS): fewer kills. O2_SOFT_HITS, O2_MAN_UP, O2_LET_GO, O2_CASH_IN,
O2_MEN_DOWN."""
import math

import pytest

import o2.fights as ft
import o2.siege as sg
import o2.world as W
from o2.brain import Brain
from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import STRUCT_RANGE, World
from tests.test_phase4 import arena, hero, lost

A6 = ("Lilith", "Thalia", "Vaelos", "Grimstag", "Dorla", "Rev")
B6 = ("Miyabi", "Mara", "Seira", "Uma", "Puck", "Nadaar")
LANES = ("jungle", "left", "mid", "right", "left", "right")


@pytest.fixture(scope="module")
def world():
    gm = GameMap()
    return gm, Nav(gm)


def full(world, t=900.0, waves=False):
    """Both teams of six at 15:00, A in a clump in mid, B's living at their base."""
    w = World(*world, waves=waves, jungle=True)
    w.t = t
    c = w.map.W / 2
    a = [hero(w, "A", n, (c - 5 + 2 * i, w.map.mainframe("A")[1])) for i, n in enumerate(A6)]
    b = [hero(w, "B", n, (c - 5 + 2 * i, w.map.mainframe("B")[1])) for i, n in enumerate(B6)]
    br = Brain(w, {h.uid: ln for hs in (a, b) for h, ln in zip(hs, LANES)})
    w.update_vision(force=True)
    return w, br, a, b


def kill(w, *hs):
    for h in hs:
        w._die(h, None)


def test_defaults():
    assert W.MAN_UP == 0.156 and ft.LET_GO and sg.CASH_IN and sg.MEN_DOWN and not W.SOFT_HITS


def test_soft_hits_shrink_hero_damage_heals_and_barriers_together(world, monkeypatch):
    out = []
    for x in (0.0, 0.156):
        monkeypatch.setattr(W, "SOFT_HITS", x)
        w = arena(*world)
        k, v = hero(w, "A", "Mara", (100.0, 200.0), dummy=True), hero(w, "B", "Thalia", (100.0, 206.0), dummy=True)
        w.deal(k, v, 200.0, "ad")
        w._resolve({})
        w.heal_q = []
        w.heal(v, 100.0, src=v)
        w.heal(v, 100.0, src=v, power=False)              # lifesteal: already smaller with the hit
        w.grant_barrier(v, 100.0, w.t + 5, src=v)
        out.append((lost(v), w.heal_q[0][1], w.heal_q[1][1], v.barriers[-1][0]))
    for i in (0, 1, 3):
        assert out[1][i] == pytest.approx(out[0][i] * 0.844)
    assert out[1][2] == out[0][2]


def test_men_up_makes_buildings_softer(world, monkeypatch):
    monkeypatch.setattr(W, "MAN_UP", 0.156)
    dmg = []
    for dead in (0, 2):
        w, br, a, b = full(world)
        kill(w, *b[:dead])
        s = next(x for x in w.structs if x.name == "B-pillar-mid")
        hp = s.hp
        w.dmg_q.append({"src": a[1], "tgt": s, "amt": 100.0, "type": "ad", "basic": True, "ability": None,
                        "heal_frac": 0.0})
        w._resolve({s.uid: True})
        dmg.append(hp - s.hp)
        assert w.men_up("A") == dead and w.men_up("B") == -dead
    assert dmg[0] > 0 and dmg[1] == pytest.approx(dmg[0] * 1.312)


def test_a_chaser_lets_go_of_a_target_that_got_away(world, monkeypatch):
    w, br, a, b = full(world)
    u, tgt = a[1], b[1]
    u.pos, tgt.pos = (100.0, 200.0), (100.0, 200.0 + w.eff_range(u) + 5.0)
    f = {"start": (100.0, tgt.pos[1] - 9.0)}
    monkeypatch.setattr(ft, "LET_GO", False)
    assert not br.lets_go(u, tgt, f)                       # switch off
    monkeypatch.setattr(ft, "LET_GO", True)
    assert br.lets_go(u, tgt, f)
    assert not br.lets_go(u, tgt, {"start": tgt.pos})      # it hasn't gone anywhere yet
    tgt.pos = (100.0, 204.0)
    assert not br.lets_go(u, tgt, f)                       # in reach: keep hitting
    w.t = 600.0
    tgt.pos = (100.0, 200.0 + w.eff_range(u) + 5.0)
    assert not br.lets_go(u, tgt, f)                       # laning is unchanged


def test_two_down_waits_at_a_safe_building(world, monkeypatch):
    monkeypatch.setattr(sg, "MEN_DOWN", True)
    w, br, a, b = full(world)
    u = a[1]
    u.pos = (w.map.W / 2, w.map.L / 2 if hasattr(w.map, "L") else 200.0)
    kill(w, a[2])
    assert not br.hold_back(u)                             # one down: play on
    kill(w, a[3])
    br.state[u.uid]["siege"] = {"sid": 0}
    assert br.hold_back(u) and br.state[u.uid]["siege"] is None
    end = u.path[-1] if u.path else u.pos
    assert min(math.dist(end, s.pos) for s in w.structs if s.alive and s.team == "A") <= STRUCT_RANGE
    br.state[u.uid]["task"] = {"kind": "tarrasque"}
    assert not br.hold_back(u)                             # the Tarrasque is always contested


def test_two_up_brings_everyone_to_the_push(world, monkeypatch):
    w, br, a, b = full(world)
    monkeypatch.setattr(br, "joins_team_plays", lambda h: True)
    br.state[a[1].uid]["task"] = {"kind": "den"}
    br.state[a[2].uid]["task"] = {"kind": "manticore"}
    kill(w, b[0], b[1])
    monkeypatch.setattr(sg, "CASH_IN", False)
    def ids(): return {h.uid for h in br._pushers(br._free_for("A", (200.0, 200.0), None))}
    before = ids()
    assert a[0].uid not in before and a[1].uid not in before
    monkeypatch.setattr(sg, "CASH_IN", True)
    assert ids() - before == {a[0].uid, a[1].uid}          # not the one at the Manticore


def test_fifteen_seconds_of_play_with_everything_on(world, monkeypatch):
    """No crash: both teams play from 15:00 with two of B dead and every switch on."""
    monkeypatch.setattr(W, "SOFT_HITS", 0.156)
    monkeypatch.setattr(W, "MAN_UP", 0.156)
    monkeypatch.setattr(ft, "LET_GO", True)
    monkeypatch.setattr(sg, "CASH_IN", True)
    monkeypatch.setattr(sg, "MEN_DOWN", True)
    w, br, a, b = full(world, waves=True)
    c = w.map.W / 2
    for i, h in enumerate(a + b[2:]):
        h.pos = (c - 6 + i, 200.0 + (-7 if h.team == "A" else 7))
    kill(w, b[0], b[1])
    why = set()
    while w.t < 915.0:
        br.tick()
        w.step()
        why |= {br.state[h.uid].get("why") for h in b if h.alive}
    assert "men down" in why
