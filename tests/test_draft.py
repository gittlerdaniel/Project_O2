"""Random test lineups (Dan, Dec 13): a random built Hero per position for each team."""
from o2.draft import roll_team, roll_game, pools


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


def test_lineups_are_fixed_by_seed_and_never_mirror():
    """Dan, Dec 14: no mirror picks, as in a pro draft. Team A's roll is unchanged; Team B rolls from the rest."""
    assert roll_game(5) == roll_game(5)
    pl = pools()
    for s in range(200):
        g = roll_game(s)
        assert g["A"] == roll_team(s, "A")
        a, b = ({n for n, _, _ in g[t][0]} for t in "AB")
        assert not a & b, (s, a & b)
        assert len(b) == 6 and all(n in pl[p] for n, _, p in g["B"][0])


def test_feature_share_1_puts_the_hero_in_every_game(monkeypatch):
    """Dan, Dec 17: a focused batch (O2_FEATURE_SHARE=1) has the featured Hero in every game; O2_FEATURE_TEAM pins the side."""
    monkeypatch.setenv("O2_FEATURE_SHARE", "1")
    sides = set()
    for seed in range(1703, 1733):
        g = roll_game(seed, featured=["Yago"])
        on = [t for t in "AB" if "Yago" in [n for n, _, _ in g[t][0]]]
        assert len(on) == 1
        sides.add(on[0])
    assert sides == {"A", "B"}
    monkeypatch.setenv("O2_FEATURE_TEAM", "A")
    assert all("Yago" in [n for n, _, _ in roll_game(s, featured=["Yago"])["A"][0]] for s in range(1703, 1733))


def test_yago_and_miyabi_jungle_only():
    """Dan, Dec 18: Yago's position is Jungle (was Tank); Miyabi is Jungle only (was Tank, then Jungle)."""
    p = pools()
    assert "Yago" in p["Jungle"] and "Yago" not in p["Tank"]
    assert "Miyabi" in p["Jungle"] and "Miyabi" not in p["Tank"]


def test_yago_jungle_build():
    """Dan, Dec 18: Yago's Jungle build - Beastbane Harness leads his core, Titan Carapace moves to his finish."""
    from o2.kits_o2 import BUILDS_O2
    assert BUILDS_O2["Yago"] == ["Squire's Sword", "Hearty Charm", "Beastbane Harness", "Pit Fighter's Belt",
                                 "Duelist's Sash", "Titan Carapace", "Resilience"]


def test_featured_two_position_hero_takes_either_position(monkeypatch):
    """Dec 19 (Dan, Year 1 release check): a featured Hero with two positions is forced into either one at random,
    so both are tested (Perra was always forced in as a Tank)."""
    monkeypatch.setenv("O2_UNLOCK", "Perra")
    monkeypatch.setenv("O2_FEATURE_SHARE", "1")
    seen = []
    for seed in range(1703, 1763):
        g = roll_game(seed, featured=["Perra"])
        seen += [pos for t in "AB" for n, _, pos in g[t][0] if n == "Perra"]
    assert len(seen) == 60                                           # in every game, once
    assert seen.count("Tank") >= 15 and seen.count("Jungle") >= 15   # both positions, not always the first


def test_duel_puts_two_heroes_against_each_other_every_game(monkeypatch):
    """Dan, Dec 27: O2_DUEL=Lilith,Jiao for a focused batch: one a side, trading sides by seed, the rest random."""
    from o2.draft import roll_game
    monkeypatch.setenv("O2_DUEL", "Lilith,Jiao")
    for seed in range(8815, 8835):
        g = roll_game(seed)
        jg = {t: next(n for n, _, p in g[t][0] if p == "Jungle") for t in "AB"}
        assert jg == ({"A": "Lilith", "B": "Jiao"} if seed % 2 else {"A": "Jiao", "B": "Lilith"})
        assert not {n for n, _, _ in g["A"][0]} & {n for n, _, _ in g["B"][0]}


def test_style_and_position_switches(monkeypatch):
    """O2_STYLE and O2_FEATURE_POS (Dan, Dec 31): Perra in the asked position in every game, with the asked build."""
    from o2.draft import roll_game, roll_style
    monkeypatch.setenv("O2_UNLOCK", "Perra")
    monkeypatch.setenv("O2_FEATURE_SHARE", "1")
    for want in ("Jungle", "Tank"):
        monkeypatch.setenv("O2_FEATURE_POS", want)
        for seed in range(20):
            g = roll_game(seed, featured=["Perra"])
            assert [pos for t in "AB" for n, _, pos in g[t][0] if n == "Perra"] == [want]
    for style in ("AD", "SD"):
        monkeypatch.setenv("O2_STYLE", style)
        assert all(roll_style("Perra", "Jungle", s, "A")[0] == style for s in range(20))
