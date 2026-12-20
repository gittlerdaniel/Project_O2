"""League state, section 1: Year 0 setup (Dan, Dec 20 engine spec and rulings)."""
import json
import os

import pytest

from o2.league import CEILING_ALLOWANCE, League, ceiling_for, coach_contract_years, contract_years, setup_year0
from o2.season import POSITIONS, REGIONS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def lg():
    return setup_year0()


def test_year0_rosters_are_kept(lg):
    """Dan, Dec 20: no re-run of Year 0 free agency; the 32 rosters and coaches stay as they were."""
    ros = json.load(open(os.path.join(ROOT, "data", "year0_rosters.json")))
    for r in REGIONS:
        assert len(lg.teams[r]) == 8
        for t in lg.teams[r]:
            src = ros[r][t["name"]]
            assert t["starters"] == src["starters"] and t["sub"] == src["sub"] and t["coach"] == src["coach"]
            assert t["founded_year"] == 0 and t["names"] == [t["name"]]


def test_orgless_teams_roll_three_to_five_from_the_unsigned(lg):
    seen = set()
    for r in REGIONS:
        org = lg.orgless[r]
        assert 3 <= len(org) <= 5
        assert len({t["name"] for t in org}) == len(org)                  # no two active teams share a name
        pro = lg.on_pro_roster(r)
        for t in org:
            assert t["sub"] is None and t["coach"] is None and set(t["starters"]) == set(POSITIONS)
            for pos, h in t["starters"].items():
                p = lg.players[h]
                assert p["region"] == r and p["pos"] == pos and h not in pro and h not in seen
                seen.add(h)


def test_new_players_start_unsigned(lg):
    new = [p for p in lg.players.values() if p.get("added") == "Dec 19 pool addition"]
    assert len(new) == 48
    for p in new:
        assert p["handle"] not in lg.on_pro_roster(p["region"]) and p["contract_years"] == 0
        assert not p["pro_roster_this_year"]


def test_contracts_by_rating(lg):
    assert (contract_years(85), contract_years(84.9), contract_years(70), contract_years(69.9)) == (3, 2, 2, 1)
    assert (coach_contract_years(80), coach_contract_years(79.9)) == (3, 2)
    for r in REGIONS:
        for t in lg.teams[r]:
            for h in lg.roster(t):
                p = lg.players[h]
                assert p["contract_years"] == contract_years(p["overall"]) and p["pro_roster_this_year"]
            c = lg.coaches[t["coach"]]
            assert c["contract_years"] == coach_contract_years(c["overall"]) and c["interim"] is False


def test_potential_ceilings():
    assert ceiling_for({"potential": "Elite", "age": 20, "overall": 67.3}) == round(67.3 + 26.1 * 2 / 5, 1)
    assert ceiling_for({"potential": "Low", "age": 17, "overall": 60.0}) == 66.4          # full allowance at 17
    assert ceiling_for({"potential": "High", "age": 17, "overall": 90.0}) == 99.0         # capped
    assert ceiling_for({"potential": None, "age": 22, "overall": 70.0}) == 72.5           # no tier, 22-23
    assert ceiling_for({"potential": None, "age": 24, "overall": 70.0}) is None
    assert set(CEILING_ALLOWANCE) == {"Low", "Medium", "High", "Elite"}


def test_setup_replays_exactly():
    a, b = setup_year0(), setup_year0()
    assert [[t["name"], t["starters"]] for r in REGIONS for t in a.orgless[r]] == \
           [[t["name"], t["starters"]] for r in REGIONS for t in b.orgless[r]]


def test_handle_bank_falls_back_to_placeholders(tmp_path):
    lg = League({"players": {}, "coaches": {}, "teams": {r: [] for r in REGIONS}})
    p = tmp_path / "bank.json"
    p.write_text(json.dumps({"Korea": {"players": [{"handle": "Haru", "country": "Korea"}], "coaches": []}}))
    lg.load_handles(str(p))
    assert lg.next_handle("Korea", "players") == ("Haru", "Korea")
    assert lg.next_handle("Korea", "players") == ("KR-Rookie-01", None)
    assert lg.next_handle("Europe", "coaches") == ("EU-Coach-01", None)
