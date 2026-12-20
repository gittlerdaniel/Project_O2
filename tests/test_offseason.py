"""End of the year (Dan, Dec 20 spec sections 7-9): awards, the ARC, December's 8 steps, the Year in Review and the
next year. One fake-engine year (tests/fake_engine.py), no engine games."""
import copy

import pytest

from o2.league import setup_year0
from o2.offseason import OVERALL_W, SKILLS, overall
from o2.season import POSITIONS, REGIONS
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory


@pytest.fixture(scope="module")
def done():
    y = Year(setup_year0(), load_truth(), fake_factory)
    for m in range(1, 12):
        y.run_month(m)
    before = {h: copy.deepcopy(p) for h, p in y.league.players.items()}
    games_before = len(y.league.scores.games)
    review = y.run_december()
    return y, review, before, games_before


def test_awards_have_winners_and_ballots(done):
    _, rv, _, _ = done
    a = rv["awards"]
    for k in ("MVP", "Rookie of the Year", "Most Improved", "Coach of the Year"):
        assert a[k] and a[k]["winner"] and len(a[k]["ballots"]) == 10, k
    for pos in POSITIONS:
        assert a["All-Pro"][pos]["first"] and a["All-Pro"][pos]["second"]
        assert a["All-Pro"][pos]["first"] != a["All-Pro"][pos]["second"]
    for r in REGIONS:
        assert all(a["All-Region"][r][pos]["winner"] for pos in POSITIONS)


def test_arc_counts_for_nothing(done):
    y, rv, _, games_before = done
    arc = rv["arc"]
    assert arc and arc["champion"] in REGIONS and len(arc["group"]) == 6 and arc["mvp"]
    assert len(y.league.scores.games) == games_before                 # never enters season stats
    assert sum(y.league.arc_wins.values()) == 1


def test_aging_and_growth(done):
    y, _, before, _ = done
    for h, old in before.items():
        p = y.league.players[h]
        assert p["age"] == old["age"] + 1
        assert p["overall"] == overall(p)
        if old.get("ceiling") is not None and p["overall"] > old["overall"]:
            assert p["overall"] <= old["ceiling"] + 0.1                 # growth stops at the ceiling


def test_rosters_after_december(done):
    y, _, _, _ = done
    lg = y.league
    for r in REGIONS:
        assert 8 <= len(lg.teams[r]) <= 12
        assert 3 <= len(lg.orgless[r]) <= 5
        seen = set()
        for t in lg.teams[r]:
            hs = lg.roster(t)
            assert 6 <= len(hs) <= 7 and all(t["starters"].values()) and t["coach"]
            for h in hs:
                p = lg.players[h]
                assert not p.get("retired") and p["contract_years"] >= 1 and p["pro_roster_this_year"]
                assert h not in seen
                seen.add(h)
        orgless = [h for t in lg.orgless[r] for h in lg.roster(t)]
        assert len(orgless) == len(set(orgless)) and not seen & set(orgless)   # nobody on two teams at once


def test_rookies_and_review(done):
    y, rv, _, _ = done
    lg = y.league
    for r in REGIONS:
        rook = rv["new"]["rookies"][r]
        assert 16 <= len(rook) <= 24
        for h in rook:
            p = lg.players[h]
            assert 17 <= p["age"] <= 20 and 44 <= p["overall"] <= 84 and p["ceiling"] >= p["overall"]
            assert 3 <= len(p["pool"]) <= 5 and p["pool"][p["signature"]] == 100
    for k in ("pool_start", "pool_after_retirements", "pool_after_rookies"):
        assert set(rv[k]) == set(REGIONS)
    assert rv["events"] and rv["moves"]


def test_next_year_starts(done):
    y, _, _, _ = done
    y2 = y.next_year()
    assert y2.year == 2 and not y2.live["locked"] and len(y2.live["released"]) == 6
    assert y2.league.scores.use_seed and y2.league.scores.seed
    out = y2.run_step()
    assert out["kind"] == "bvt" and out["games"] == 4 * 7
