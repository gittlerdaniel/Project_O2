"""Dan, Dec 25 (bug fix): Troopers or summons alone at a Roost or the Effigy bring the nearest Heroes home (year1h game 76
was lost to a nymph spirit with all six defenders alive)."""
import math

import pytest

import o2.siege as sg
from tests.test_fewer_kills import full, kill, world  # noqa: F401


def raid(world, n=3):
    """B's Effigy is open and n of A's Troopers are at it; B's six are up mid, A's six at their own base."""
    w, br, a, b = full(world)
    for s in w.structs:
        if s.team == "B" and s.skind != "mainframe":
            s.alive, s.hp = False, 0.0
    eff = next(s for s in w.structs if s.team == "B" and s.skind == "mainframe")
    ts = []
    for k in range(n):
        path = w.map.lane_paths["A"]["mid"]
        t = w._new("trooper", "A", f"A-mid-x-{k}", (eff.pos[0] - 2 + 2 * k, eff.pos[1] - 6 if eff.pos[1] > 200
                                                    else eff.pos[1] + 6), 1.0, lane="mid", role="close", sym=("x", k))
        t.path, t.wp, t.progress, t.max_hp, t.hp = path, len(path) - 1, 100.0, 300.0, 300.0
        t.damage, t.attack_speed, t.range = 20.0, 1.0, 2.0
        ts.append(t)
    for i, h in enumerate(b):
        h.pos = (w.map.W / 2 - 8 + 3 * i, 200.0 + (4 * i if eff.pos[1] > 200 else -4 * i))
    w.update_vision(force=True)
    return w, br, a, b, eff, ts


def sent(br, b):
    return [h for h in b if br.state[h.uid].get("clear")]


def test_the_two_nearest_go_home_and_stop_when_it_is_clear(world):  # noqa: F811
    w, br, a, b, eff, ts = raid(world)
    br.clear_pass("B")
    out = sent(br, b)
    walk = sorted(b, key=lambda h: math.dist(h.pos, eff.pos) / w.eff_speed(h))
    assert {h.uid for h in out} == {h.uid for h in walk[:2]}
    br.clear_pass("B")
    assert len(sent(br, b)) == 2                              # two hands, not two more every pass
    assert br.clear_act(out[0]) and out[0].path
    assert out[0] not in br._free_for("B", eff.pos, None)     # pushes don't count him
    for t in ts:
        t.alive = False
    br.clear_pass("B")
    assert not sent(br, b)


def test_who_stays(world):  # noqa: F811
    w, br, a, b, eff, ts = raid(world)
    foe = next(s for s in w.structs if s.team == "A" and s.skind == "mainframe")
    near = sorted(b, key=lambda h: math.dist(h.pos, eff.pos) / w.eff_speed(h))
    br.state[near[0].uid]["siege"] = {"sid": foe.uid}         # hitting the enemy Effigy
    br.state[near[1].uid]["task"] = {"kind": "tarrasque"}
    near[2].hp = 0.2 * near[2].max_hp
    br.clear_pass("B")
    assert {h.uid for h in sent(br, b)} == {near[3].uid, near[4].uid}


def test_off_and_protected_buildings(world, monkeypatch):  # noqa: F811
    w, br, a, b, eff, ts = raid(world)
    monkeypatch.setattr(sg, "BASE_CLEAR", False)
    br.clear_pass("B")
    assert not sent(br, b)
    monkeypatch.setattr(sg, "BASE_CLEAR", True)
    for s in w.structs:
        if s.team == "B" and s.skind == "battery":
            s.alive, s.hp = True, s.max_hp                    # Roosts stand: the Effigy can't be hurt
            s.pos = (s.pos[0] + 500.0, s.pos[1])
    br.clear_pass("B")
    assert not sent(br, b)


@pytest.mark.parametrize("on", (True, False))
def test_played_out(world, monkeypatch, on):  # noqa: F811
    """As in game 76: a nearly dead Effigy, the last of a pack walking in down mid, no enemy Heroes, B's six 60 m away. With the fix
    two Heroes come home and it stands; without it nobody moves and the game is lost."""
    monkeypatch.setattr(sg, "BASE_CLEAR", on)
    w, br, a, b, eff, ts = raid(world, 3)
    d = 1 if eff.pos[1] < 200 else -1
    for i, h in enumerate(b):
        h.pos = (w.map.W / 2 - 8 + 3 * i, eff.pos[1] + d * 60.0)
    eff.hp = 300.0
    for k, t in enumerate(ts):
        t.pos, t.hp, t.max_hp, t.speed = (eff.pos[0] - 2 + k * .5, eff.pos[1] + d * 38.0), 900.0, 900.0, 5.0
    kill(w, *a)
    w.update_vision(force=True)
    while w.t < 935.0 and eff.alive and any(t.alive for t in ts):
        br.tick()
        w.step()
    print(on, "Effigy", round(eff.hp), "raiders left", sum(t.alive for t in ts), round(w.t - 900, 1))
    assert eff.alive == on
    assert on == any(e.get("e") == "base_clear" for e in w.log)
