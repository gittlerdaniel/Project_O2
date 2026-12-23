"""Dan, Dec 23: the Year 1 score seed comes from the current engine, a running Year 1 picks it up, and Standouts of
played BvT-TV weeks can be redone from the saved games."""
import json
import os

from o2.league import setup_year0
from o2.scores import ROOT, ScoreBook
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory
from tools.o2_score_seed import build
from tools.o2_season import refresh_seed, rescore, week_report


def test_seed_is_from_the_new_engine():
    raw = json.load(open(os.path.join(ROOT, "data", "score_seed.json"), encoding="utf-8"))
    for pos in ("ADC", "SDC", "Tank", "Jungle", "Support"):
        d = raw[pos]["deaths"]
        assert len(d) >= 200 and d[len(d) // 2] <= 4        # a median Hero dies 2-4 times, not 5-6 as in p113


def test_build_reads_batch_rows():
    h = {"team": "A", "position": "ADC", "hero_dmg": 3000, "dmg_taken": 100, "dmg_mitigated": 50, "heal_ally": 0,
         "shield_ally": 0, "dmg_structure": 600, "kp": 0.5, "d": 2, "souls": 10, "engage_team_kills": None}
    out = build([{"end": 30.0, "heroes": [h, dict(h, souls=30, position="SDC", engage_team_kills=3)]}], "n")
    assert out["ADC"]["dmg_heroes"] == [100.0] and out["ADC"]["souls"] == [0.25] and out["ADC"]["engage"] == []
    assert out["SDC"]["engage"] == [3]


def test_a_running_year_takes_the_new_seed_and_redoes_its_standouts():
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_step()
    sb = y.league.scores
    sb.seed = {}                                           # an old book
    games = week_report(y, 0)
    old = [g["standout"]["score"] for g in games]
    refresh_seed(y)
    assert sb.seed == ScoreBook(1).seed
    kills = [g["kills"] for g in games]
    rescore(y, games)
    assert [g["standout"]["score"] for g in games] != old and [g["kills"] for g in games] == kills
    for g in games:
        top = max(p["score"] for p in g["players"] if p["team"] == g["winner"])
        assert g["standout"]["score"] == top
    sb.use_seed, sb.seed = False, {}                       # after its first event a year keeps its own games
    refresh_seed(y)
    assert sb.seed == {}
