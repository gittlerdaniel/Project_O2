"""In-season systems (Dan, Dec 20 spec sections 2-6): game scores, comfort, roster moves, orgless churn, voting and
event MVPs. Games are played by tests/fake_engine.py (no engine games)."""
import pytest

from o2 import comfort as cf
from o2 import rosters as ro
from o2.awards import PANEL, vote
from o2.league import ORGLESS_MAX, ORGLESS_MIN, setup_year0
from o2.players import comfort
from o2.scores import CLASS_WEIGHTS, WEIGHTS, ScoreBook, percentile
from o2.season import POSITIONS, REGIONS
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory


def test_weights_add_to_100():
    for pos, w in WEIGHTS.items():
        assert round(sum(w.values()), 6) == 100.0, pos
    assert set(CLASS_WEIGHTS.values()) <= set(WEIGHTS)


def test_percentile_counts_ties_half():
    assert percentile([1, 2, 3, 4], 3) == 62.5
    assert percentile([], 3) == 50.0


def test_score_spreads_missing_engage_and_support_utility():
    sb = ScoreBook(1, seed_path="/nonexistent")
    sb.use_seed = False
    sb.pools = {"Tank": {k: [0.0, 10.0] for k in ("absorbed", "kp", "engage", "deaths", "dmg_heroes")},
                "Support": {k: [0.0, 10.0] for k in ("heal_barrier", "kp", "engage", "deaths", "dmg_heroes")}}
    top = {"absorbed": 20, "kp": 20, "deaths": -1, "dmg_heroes": 20, "engage": None, "heal_barrier": 20}
    assert sb.score("Tank", "Uma", top) == 100.0                       # 15.2 spread over the other four
    low_engage = dict(top, engage=-1, heal_barrier=20)
    assert sb.score("Support", "Puck", low_engage) == 100.0            # utility = the higher of the two
    low_heal = dict(top, engage=20, heal_barrier=-1)
    assert sb.score("Support", "Puck", low_heal) == 100.0


def test_comfort_gain_multipliers_cap_and_pool():
    p = {"handle": "x", "pos": "ADC", "age": 20, "pool": {}, "affinity": {"Mara": 10.0, "Thalia": -10.0}}
    cf.gain(p, "Mara", 6.0, coach_dev=74.0)                            # 75 + 6 x 1.25 x 1.10 = 83.25
    assert comfort(p, "Mara") == 83.25 and "Mara" not in p["pool"]
    cf.gain(p, "Mara", 2.0, coach_dev=64.0)                            # within 5 of no cap yet (cap 100): +2.5
    assert comfort(p, "Mara") == 85.75 and "Mara" in p["pool"]         # joins at 85
    for _ in range(20):
        cf.gain(p, "Thalia", 5.0)
    assert comfort(p, "Thalia") == 84.0                                # cap 92 - 8 = 84: never joins
    cf.set_comfort(p, "Mara", 79.9)
    assert "Mara" not in p["pool"]                                     # leaves below 80


def test_comfort_decay_floors_and_soft_cap():
    pool = {h: 95.0 - i for i, h in enumerate(("Mara", "Thalia", "Zhari", "Wickward", "Seira", "Ivar"))}
    p = {"handle": "x", "pos": "ADC", "age": 24, "pool": dict(pool), "comfort_extra": {"Rhomir": 60.0},
         "affinity": {}}
    cf.decay(p, played={"Mara"})
    assert p["pool"]["Mara"] == 95.0                                   # played: no decay
    assert p["pool"]["Thalia"] == 93.0                                 # top 5: -1
    assert p["pool"]["Ivar"] == 90.0 - 2.3                             # past the top 5 with 6 in the pool: -2.3
    assert comfort(p, "Rhomir") == 59.0                                # off position, above its 50 floor
    q = {"handle": "y", "pos": "ADC", "age": 24, "pool": {}, "comfort_extra": {"Mara": 75.5}, "affinity": {}}
    cf.decay(q, played=set())
    assert comfort(q, "Mara") == 75.0                                  # never below 75 in position (Dec 29)


def test_vote_uses_ranked_ballots_and_keeps_them():
    short = [{"handle": "A", "score": 90.0, "region": "Korea"}, {"handle": "B", "score": 60.0, "region": "China"}]
    res = vote(short, ("t",))
    assert res["winner"] == "A" and len(res["ballots"]) == len(PANEL) == 10
    assert sum(res["points"].values()) == 10 * (2 + 1)


@pytest.fixture(scope="module")
def two_months():
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_month(1)
    first_pool_size = sum(len(v) for d in y.league.scores.pools.values() for v in d.values())
    y.run_month(2)
    return y, first_pool_size


def test_only_official_games_are_scored(two_months):
    y, _ = two_months
    sb = y.league.scores
    assert sb.games and all(g["event"] != "BvT-TV" for g in sb.games)
    assert sb.bvt and not sb.use_seed
    assert all(0.0 <= g["score"] <= 100.0 for g in sb.games)
    assert {g["position"] for g in sb.games} == set(POSITIONS)          # Flex players scored as Flex


def test_every_event_names_an_mvp(two_months):
    y, _ = two_months
    evs = [h for h in y.league.history]
    assert len(evs) == 8 and all(h["mvp"] and h["mvp"]["winner"] for h in evs)
    for h in evs:
        assert len(h["mvp"]["ballots"]) == 10 and len(h["mvp"]["shortlist"]) <= 5


def test_orgless_teams_stay_between_three_and_six(two_months):
    y, _ = two_months
    for r in REGIONS:
        org = y.league.orgless[r]
        assert ORGLESS_MIN <= len(org) <= ORGLESS_MAX
        assert len({t["name"] for t in org}) == len(org)
        pro = y.league.on_pro_roster(r)
        for t in org:
            assert not (set(y.league.roster(t)) & pro)


def test_pro_rosters_stay_legal(two_months):
    y, _ = two_months
    lg = y.league
    for r in REGIONS:
        for t in lg.teams[r]:
            hs = lg.roster(t)
            assert 6 <= len(hs) <= 7 and len(set(hs)) == len(hs)
            for pos, h in t["starters"].items():
                assert h and lg.players[h]["region"] == r


def test_signing_shortlist_stays_within_7_4():
    lg = setup_year0()
    team = lg.teams["Korea"][0]
    pos = "ADC"
    old = team["starters"][pos]
    ro.release(lg, team, old, 1, "test")
    cands = sorted(ro.candidates(lg, "Korea", pos), key=lambda p: -p["overall"])
    best = cands[0]["overall"]
    import random
    for k in range(30):
        h = ro.sign(lg, team, pos, random.Random(k), 1, "test")
        assert lg.players[h]["overall"] >= best - ro.WITHIN
        ro.release(lg, team, h, 1, "test")
