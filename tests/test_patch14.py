"""Patch 1.4, the September hotfix (Dan, Jan 2): roster and week report fixes. The siege and Stampede fixes are tested in
test_stand_in.py and test_uma.py."""
import random

import tools.o2_season as S
from o2 import rosters as ro
from o2.league import setup_year0


def test_a_player_who_just_left_isnt_signed_as_his_own_stand_in():
    for seed in range(12):
        lg = setup_year0()
        t = lg.teams["Korea"][0]
        h = t["starters"]["SDC"]
        t["sub"] = None
        ro.release(lg, t, h, 5, "needed time away")
        ro.fill_missing(lg, 5, random.Random(seed))
        assert t["starters"]["SDC"] not in (None, h)


def test_a_flex_player_is_scored_as_a_flex_after_he_moved():
    g = {"rows": [{"team": "A", "name": "Uma", "handle": "Kike"}, {"team": "B", "name": "Dorla", "handle": "Haggis"}],
         "draft": {"picks": [["B", "Uma", "Flex"], ["R", "Dorla", "Support"]]}}
    assert S.drafted(g) == {"Kike": "Flex", "Haggis": "Support"}
