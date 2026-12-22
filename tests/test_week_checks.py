"""Dan, Dec 22: a check after every season week that flags anything that looks off (catch bugs in week 1)."""
import types

from o2.gamestats import StillWatch
from tools.o2_season import week_checks


def game(players, minutes=32.4, capped=None):
    return {"game": 41, "blue": "Tianji Gaming", "red": "Team Sign Us", "minutes": minutes, "capped": capped,
            "players": players}


def player(kda="4/3/7", souls=20000.0, still=10, handle="P", hero="H", pos="ADC"):
    return {"handle": handle, "hero": hero, "position": pos, "kda": kda, "souls": souls, "still_s": still}


def test_a_normal_game_is_not_flagged():
    assert week_checks([game([player() for _ in range(10)])]) == []


def test_each_check_flags():
    ps = [player() for _ in range(7)] + [player(kda="0/0/0", handle="Moonwalk", hero="Syrelle", pos="Jungle"),
                                         player(souls=5000.0, handle="Poor"), player(still=125, handle="Stuck")]
    out = week_checks([game(ps)])
    assert any("Moonwalk (Syrelle, Jungle) went 0/0/0" in c for c in out)
    assert any("Poor" in c and "souls" in c for c in out)
    assert any("Stuck" in c and "125 s" in c for c in out)
    assert len(out) == 3
    assert week_checks([game([player()] * 10, minutes=55.0, capped=True)])[0].endswith("hit the time cap")


def test_still_watch_times_a_hero_standing_still():
    h = types.SimpleNamespace(uid=1, kind="hero", alive=True, pos=(100.0, 100.0))
    w = types.SimpleNamespace(t=0.0, units={1: h}, at_shop=lambda u: None)
    sw = StillWatch()
    for t in range(150, 300, 1):
        w.t = float(t)
        h.pos = (100.0 + (0.0 if t < 260 else 30.0), 100.0)
        sw(w, None)
    assert 105.0 <= sw.longest[1] <= 115.0                # stood from 150 s to about 260 s
    w.t, h.alive = 400.0, False
    sw(w, None)
    assert 1 not in sw.anchor                              # dead: not standing
