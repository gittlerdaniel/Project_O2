"""Random test lineups (Dan, Dec 13): a random built Hero per position for each team."""
from o2.draft import roll_team, pools


def test_lineup_shape_and_no_duplicates_within_a_team():
    pl = pools()
    for seed in range(40):
        for team in "AB":
            lineup, farmers = roll_team(seed, team)
            names = [n for n, _, _ in lineup]
            pos = [p for _, _, p in lineup]
            assert len(set(names)) == 6                                   # no Hero twice on one team
            assert pos.count("Jungle") == pos.count("SDC") == pos.count("ADC") == 1
            assert sorted((pos.count("Tank"), pos.count("Support"))) == [1, 2]   # the flex slot: Tank or Support
            for n, _, p in lineup:
                assert n in pl[p]                                         # every Hero can play its position
            lanes = {l for _, l, _ in lineup}
            assert lanes == {"left", "mid", "right", "jungle"}
            assert len(farmers) == 2


def test_lineups_are_fixed_by_seed_and_may_overlap_between_teams():
    assert roll_team(5, "A") == roll_team(5, "A")
    overlap = any({n for n, _, _ in roll_team(s, "A")[0]} & {n for n, _, _ in roll_team(s, "B")[0]} for s in range(20))
    assert overlap                                                        # both teams may have the same Hero
