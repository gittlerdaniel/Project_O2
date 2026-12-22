"""Dan, Dec 22 (test switches): kill-streak structure damage, and a Hero on a kill streak stops being farm-first."""
import types

import o2.world as W


def test_streak_bonus_steps():
    u = types.SimpleNamespace(streak=0)
    for k, m in ((0, 1.0), (2, 1.0), (3, 1.15), (4, 1.30), (5, 1.50), (11, 1.50)):
        u.streak = k
        assert abs(W.streak_struct_mult(u) - m) < 1e-9


def test_switches_off_by_default():
    import o2.brain as B
    assert not W.STREAK_STRUCT
    assert B.STREAK_PLAYS == 0


def test_streak_ends_farm_first(monkeypatch):
    import o2.brain as B
    monkeypatch.setattr(B, "STREAK_PLAYS", 3)
    br = B.Brain.__new__(B.Brain)
    h = types.SimpleNamespace(uid=1, name="Thalia", team="A", streak=3)
    br.lanes = {1: "left"}
    br.w = types.SimpleNamespace(t=300.0)
    monkeypatch.setattr(B.Brain, "holds_tarrasque", lambda self, team: False, raising=False)
    assert br.farm_first(h) is False
    h.streak = 2
    assert br.farm_first(h) is True                  # laning: farm-first as before
