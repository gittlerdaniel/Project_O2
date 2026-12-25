"""Dan, Dec 25 (bug fix): after a wipe a team takes a building before the Manticore or Tarrasque, a push isn't called off
with Heroes seconds away, and a healed Hero is no longer "low" (batch games 8305 and 8333s, year1h game 156)."""
import math

import pytest

import o2.siege as sg
from tests.test_fewer_kills import full, kill, world  # noqa: F401


def wiped(world, dead=5, t=2100.0):
    """35:00: B's Effigy is open, `dead` of B's six are down for 60+ s, A's six stand mid, the Tarrasque is up."""
    w, br, a, b = full(world, t=t)
    for s in w.structs:
        if s.team == "B" and s.skind != "mainframe":
            s.alive, s.hp = False, 0.0
    kill(w, *b[:dead])
    for h in b[:dead]:
        h.respawn_at = w.t + 60.0
    for i, h in enumerate(a):
        h.pos = (w.map.W / 2 - 8 + 3 * i, 230.0)
    w.update_vision(force=True)
    br.joins_team_plays = lambda h: True                      # late game: everyone groups, and the team is strong
    br._side_strength = lambda hs: 1e6 * len(hs)
    for h in a:
        br.state[h.uid]["task"] = {"kind": "tarrasque", "key": "tarrasque", "call": "go", "pos": (w.map.W / 2, 220.0),
                                   "heroes": [x.uid for x in a]}
    return w, br, a, b


def pushing(br, hs):
    return [h for h in hs if (br.state[h.uid].get("siege") or {}).get("name") == "B-mainframe"]


def test_the_effigy_comes_before_the_tarrasque_after_a_wipe(world, monkeypatch):  # noqa: F811
    w, br, a, b = wiped(world)
    br.plan_team("A")
    assert len(pushing(br, a)) >= sg.PRESS_MIN
    assert not any((br.state[h.uid].get("task") or {}).get("kind") in ("tarrasque", "manticore") for h in a)
    br.plan_team("A")                                         # and it stays that way on the next pass
    assert len(pushing(br, a)) >= sg.PRESS_MIN
    monkeypatch.setattr(sg, "CLOSE_OUT", False)               # before: nobody was free to push
    w, br, a, b = wiped(world)
    assert not br.close_out("A") and not br._press("A") and not pushing(br, a)


def test_no_push_without_time_or_a_wipe(world):  # noqa: F811
    w, br, a, b = wiped(world, dead=3)
    assert not br.close_out("A")
    w, br, a, b = wiped(world)
    for h in b[:5]:
        h.respawn_at = w.t + 8.0                              # back before anyone gets there
    before = [br.state[h.uid]["task"] for h in a]
    assert not br.close_out("A") and [br.state[h.uid]["task"] for h in a] == before


def test_a_push_waits_for_heroes_seconds_away_only(world):  # noqa: F811
    w, br, a, b = wiped(world)
    eff = next(s for s in w.structs if s.name == "B-mainframe")
    at = br._stage_point("A", eff)
    for i, h in enumerate(a):
        far = 0.0 if i < 2 else 30.0 if i == 2 else 150.0
        h.pos = (at[0], at[1] - math.copysign(far, at[1] - 200.0))
        br.state[h.uid]["task"] = None
        br.state[h.uid]["siege"] = {"sid": eff.uid, "name": eff.name, "until": w.t + 60, "go_at": w.t, "need": 3,
                                    "group": [x.uid for x in a], "press": True}
    assert br._nearly_gathered(a[0], eff)
    assert br.siege_act(a[0]) and br.state[a[0].uid]["siege"]
    a[2].pos = (at[0], at[1] - math.copysign(150.0, at[1] - 200.0))
    assert not br._nearly_gathered(a[0], eff)
    a[2].pos = (at[0], at[1] - math.copysign(30.0, at[1] - 200.0))
    w.t += sg.GATHER_MORE + 0.5
    assert not br._nearly_gathered(a[0], eff)                 # it doesn't wait forever


@pytest.mark.parametrize("i", (0, 2))                         # the jungler and the mid laner
def test_a_healed_hero_is_not_low_any_more(world, i):  # noqa: F811
    w, br, a, b = wiped(world)
    br.state[a[i].uid]["low"] = True
    a[i].hp = 0.45 * a[i].max_hp
    br._decide(a[i])
    assert br.state[a[i].uid]["low"]
    a[i].hp = 0.9 * a[i].max_hp
    br._decide(a[i])
    assert not br.state[a[i].uid]["low"]
