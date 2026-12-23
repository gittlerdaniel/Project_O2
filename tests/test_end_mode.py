"""Dan, Dec 23 (test switch O2_END_KILLS, off by default): a team far enough ahead in kills stops farming first and
groups up right away instead of waiting for 25:00."""
import types

import o2.brain as B


def make(kills_a, kills_b, t=960.0):
    events = []
    units = {i: types.SimpleNamespace(uid=i, sym=i, kind="hero", name=f"H{i}", team="A" if i < 6 else "B", alive=True,
                                      kills=0) for i in range(12)}
    units[0].kills, units[6].kills = kills_a, kills_b
    paths = {ln: [(0.0, 0.0), (100.0, 0.0)] for ln in ("mid", "left", "right")}
    w = types.SimpleNamespace(t=t, units=units, map=types.SimpleNamespace(lane_paths={"A": paths, "B": paths}),
                              event=lambda e, **k: events.append((e, k)))
    b = B.Brain.__new__(B.Brain)
    b.w = w
    b.lanes = {i: ("left", "left", "mid", "right", "right", "jungle")[i % 6] for i in range(12)}
    return b, w, events


def test_off_by_default():
    assert B.END_KILLS == 0
    b, w, _ = make(20, 0)
    assert not b.ending("A")


def test_turns_on_at_the_lead_and_stays_on(monkeypatch):
    monkeypatch.setattr(B, "END_KILLS", 8)
    b, w, ev = make(9, 2)
    assert not b.ending("A") and not b.ending("B")          # 7 ahead: not yet
    w.units[0].kills = 10
    assert b.ending("A") and not b.ending("B")
    w.units[6].kills = 9                                    # the lead shrinks: still playing to end it
    assert b.ending("A")
    assert [e for e, _ in ev] == ["end_mode"]


def test_no_farm_first_for_the_team_ending_it(monkeypatch):
    monkeypatch.setattr(B, "END_KILLS", 8)
    monkeypatch.setattr(B.Brain, "holds_tarrasque", lambda self, team: False)
    monkeypatch.setattr(B.Brain, "spiked", lambda self, h: False)
    b, w, _ = make(10, 1)
    assert b.farm_first(w.units[0]) is False
    assert b.farm_first(w.units[6]) is True                 # the losing team keeps farming as before


def test_the_whole_team_takes_one_lane(monkeypatch):
    monkeypatch.setattr(B, "END_KILLS", 8)
    b, w, _ = make(10, 1)
    b.group_pass("A")
    assert len({b.lanes[i] for i in range(6)}) == 1
    assert len({b.lanes[i] for i in range(6, 12)}) > 1
