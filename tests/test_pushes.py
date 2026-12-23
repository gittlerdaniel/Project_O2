"""Dan, Dec 23, from five replays: the jungler never acted on the pushes he was counted in (bug fix); test switches
O2_PUSH_TOGETHER (gather before going in) and O2_PUSH_FOCUS (don't leave a push to chase)."""
import math

import pytest

import o2.siege as sg
import o2.teamplan as tp
from o2.brain import Brain
from o2.gamemap import GameMap
from o2.nav import Nav
from o2.world import STRUCT_RANGE, World
from tests.test_phase4 import hero


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def setup(gm, nav, back, names=("Lilith", "Thalia", "Vaelos", "Grimstag"), jungler=True):
    """15:00, team A at `back` metres down mid from B's mid Watchtower (half health); no troopers, no enemies near."""
    w = World(gm, nav, waves=False, jungle=True)
    w.t = 900.0
    s = next(x for x in w.structs if x.name == "B-pillar-mid")
    s.hp = 0.5 * s.max_hp
    base = w.map.mainframe("A")
    dx, dy = base[0] - s.pos[0], base[1] - s.pos[1]
    L = math.hypot(dx, dy)
    hs = [hero(w, "A", n, (s.pos[0] + dx / L * d, s.pos[1] + dy / L * d)) for n, d in zip(names, back)]
    far = hero(w, "B", "Mara", w.map.mainframe("B"))
    w.update_vision(force=True)
    lanes = {h.uid: "mid" for h in hs}
    if jungler:
        lanes[hs[0].uid] = "jungle"
    lanes[far.uid] = "left"
    return w, Brain(w, lanes), s, hs, far


def push(br, s, hs, go_at, need=0):
    for h in hs:
        br.state[h.uid]["siege"] = {"sid": s.uid, "name": s.name, "until": 1000.0, "go_at": go_at, "need": need,
                                    "group": [x.uid for x in hs]}


def test_the_jungler_goes_on_the_pushes_he_is_counted_in(gm, nav, monkeypatch):
    for on in (True, False):
        monkeypatch.setattr(tp, "JG_PUSH", on)
        w, br, s, hs, _ = setup(gm, nav, (70, 70, 70, 70))
        push(br, s, hs, 900.0)
        seen = []
        monkeypatch.setattr(br, "siege_act", lambda u: seen.append(u.uid) or True)
        br._decide(hs[0])
        assert seen == ([hs[0].uid] if on else [])


def test_defaults():
    assert tp.JG_PUSH
    assert sg.PUSH_TOGETHER and sg.PUSH_FOCUS and sg.JG_OFF_PUSH and not sg.JG_WAVE_WALK


def test_routine_pushes_leave_a_far_jungler_to_his_camps(gm, nav, monkeypatch):
    w, br, s, hs, _ = setup(gm, nav, (160, 40, 42, 44, 46), names=("Lilith", "Thalia", "Vaelos", "Grimstag", "Dorla"))
    monkeypatch.setattr(br, "_wave_at", lambda team, st: [1, 2, 3] if st is s else [])
    monkeypatch.setattr(br, "_side_strength", lambda hs: 1e9 * len(hs))
    monkeypatch.setattr(br, "joins_team_plays", lambda h: True)   # past their spikes: not farm-first
    monkeypatch.setattr(sg, "JG_OFF_PUSH", False)
    for limit, counted in ((0.0, True), (15.0, False)):
        monkeypatch.setattr(sg, "JG_WAVE_WALK", limit)
        for h in hs:
            br.state[h.uid]["siege"] = None
        br.siege_pass("A")
        assert all(br.state[h.uid]["siege"] for h in hs[1:])
        assert bool(br.state[hs[0].uid]["siege"]) is counted


def test_together_waits_for_three_then_goes_in(gm, nav, monkeypatch):
    monkeypatch.setattr(sg, "PUSH_TOGETHER", True)
    w, br, s, hs, _ = setup(gm, nav, (45, 50, 95, 110), jungler=False)
    wait, need = br._gather(hs, s, 0.0)
    assert need == 3 and wait > br._walk_time(hs[2], s)
    push(br, s, hs, w.t + wait, need)
    entered = None
    while w.t < 935.0 and entered is None:
        br.tick()
        w.step()
        if any(math.dist(h.pos, s.pos) < STRUCT_RANGE - 1.0 for h in hs):
            entered = sum(math.dist(h.pos, s.pos) <= STRUCT_RANGE + 18.0 for h in hs)
    assert entered is not None and entered >= 3              # nobody walks in alone


def test_together_calls_it_off_when_nobody_comes(gm, nav, monkeypatch):
    monkeypatch.setattr(sg, "PUSH_TOGETHER", True)
    w, br, s, hs, _ = setup(gm, nav, (30, 160, 170, 180), jungler=False)
    push(br, s, hs, w.t, need=3)                              # the wait is over and only one is there
    assert br.siege_act(hs[0]) is False
    assert not any(br.state[h.uid]["siege"] for h in hs)
    assert [e for e in w.log if e.get("e") == "siege_end"][0]["why"] == "never gathered"


def test_focus_ignores_a_far_fight_but_not_one_in_the_way(gm, nav, monkeypatch):
    w, br, s, hs, foe = setup(gm, nav, (70, 70, 70, 70), jungler=False)
    push(br, s, hs, 900.0)
    u = hs[1]
    br.state[u.uid]["fight"] = {"call": "fight", "target": foe.uid, "start": u.pos}
    monkeypatch.setattr(sg, "PUSH_FOCUS", False)
    assert not br.stays_on_push(u)                             # switch off
    monkeypatch.setattr(sg, "PUSH_FOCUS", True)
    assert br.stays_on_push(u)
    foe.pos = (u.pos[0] + 10.0, u.pos[1])
    w.update_vision(force=True)
    assert not br.stays_on_push(u)                             # in the way: fight
    foe.pos = (u.pos[0] + 35.0, u.pos[1])
    w.update_vision(force=True)
    assert br.stays_on_push(u)
    hs[2].hero_hits[foe.uid] = w.t                             # a teammate beside it is being hit: help
    assert not br.stays_on_push(u)
    br.state[u.uid]["fight"]["call"] = "retreat"
    hs[2].hero_hits.clear()
    assert not br.stays_on_push(u)                             # retreats always count
