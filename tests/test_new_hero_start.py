"""Dan, Dec 29: a new Hero's players don't all start flat. Naturals know it at once, skill carries over, and a season
under way (Hildy, Crucible and Flynn in week 19) gets it too."""
import statistics

import pytest

from o2 import comfort as cf
from o2.league import setup_year0
from o2.players import comfort
from o2.year import DROPS, Year, load_truth
from tests.fake_engine import fake_factory


def who(aff=0.0, overall=67.0, **k):
    return dict({"handle": "x", "pos": "Jungle", "age": 24, "overall": overall, "pool": {}, "affinity": {"Hildy": aff}}, **k)


def test_the_start_follows_feel_and_skill():
    assert cf.new_hero_start(who(), "Hildy", 67.0) == 84.6
    assert cf.new_hero_start(who(5.0), "Hildy", 67.0) == pytest.approx(90.6)
    assert cf.new_hero_start(who(0.0, 77.0), "Hildy", 67.0) == pytest.approx(87.6)
    assert cf.new_hero_start(who(-10.0), "Hildy", 67.0) == 75.0            # never under the floor
    assert cf.new_hero_start(who(-2.0, 99.0), "Hildy", 67.0) == pytest.approx(90.4)   # never over his cap


def test_what_a_player_already_learned_stays_and_off_position_gets_nothing():
    ps = {"a": who(comfort_extra={"Hildy": 84.9}), "b": who(comfort_extra={"Hildy": 72.0}), "c": who(9.0, pos="ADC")}
    assert comfort(ps["b"], "Hildy") == 75.0                               # a saved value under the floor counts as the floor
    cf.give_start(ps, "Hildy", 67.0)
    assert [comfort(ps[k], "Hildy") for k in "abc"] == [84.9, 84.6, 50.0]


def test_a_season_under_way_gets_it_once():
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.month, y.step, y.week_no = 5, 2, 18
    for h in DROPS[5]:
        y.live["locked"].remove(h)
        y.live["released"][h] = {"year": 1, "month": 5}
        cf.release(y.league.players, h, 1)
        y.league.released_rolled.add(h)
    y.run_step()
    lg = y.league
    team = [lg.players[h] for t in __import__("o2.inseason", fromlist=["x"]).teams_by_name(lg).values()
            for pos, h in t["starters"].items() if pos == "Jungle"]
    v = [comfort(p, "Hildy") for p in team]
    assert 82 < statistics.mean(v) < 87 and max(v) > 90 and min(v) >= 75
    assert lg.start_given == set(DROPS[5])
    p = lg.players[next(iter(lg.players))]
    was = dict(p.get("pool", {}))
    y.before_step[0](y, 5)                                                  # a second time changes nothing
    assert dict(p.get("pool", {})) == was


def test_flex_is_a_tank_or_support_never_a_jungler():
    """Dan, Dec 29: "flex should always mean tank/support"."""
    p = who(9.0, pos="Flex", affinity={"Hildy": 9.0, "Crucible": 0.0, "Flynn": 0.0})
    for h in ("Hildy", "Crucible", "Flynn"):
        cf.give_start({"p": p}, h, 67.0)
    assert [comfort(p, h) for h in ("Hildy", "Crucible", "Flynn")] == [50.0, 84.6, 84.6]
    old = who(pos="Flex", pool={"Hildy": 97.4, "Grimstag": 92.0}, comfort_extra={"Lilith": 78.0, "Uma": 80.0})
    jungler = who(pool={"Hildy": 90.0})
    cf.drop_flex_junglers({"o": old, "j": jungler})
    assert old["pool"] == {"Grimstag": 92.0} and old["comfort_extra"] == {"Uma": 80.0} and jungler["pool"] == {"Hildy": 90.0}
