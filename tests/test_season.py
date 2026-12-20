"""Season layer, step 1 (Dan, Dec 16): Year 0 loading, series, brackets, points, prize money, BvT-TV. Games are a
seeded coin here (the season code has no win formula of its own; real games plug in through game_fn)."""
import collections
import random

import pytest

from o2.season import (BvT, POINTS, POSITIONS, REGIONS, Season, double_elim_8, load_year0, play_series, round_robin_3,
                       single_elim)


def coin(p=0.5):
    def g(blue, red, ctx):
        key = f"{ctx.get('event')}|{ctx.get('stage')}|{ctx.get('week')}|{blue['name']}|{red['name']}|{ctx['game_no']}"
        return blue if random.Random(key).random() < p else red
    return g


def favour(name):
    return lambda blue, red, ctx: blue if blue["name"] == name else red if red["name"] == name else blue


def T(n, kind="pro"):
    return {"name": n, "kind": kind}


@pytest.fixture(scope="module")
def data():
    return load_year0()


def test_year0_loads(data):
    assert len(data["players"]) == 468 and len(data["coaches"]) == 44       # 420 + the Dec 19 pool addition (48)
    assert all(len(data["teams"][r]) == 8 for r in REGIONS)
    assert sum(len(data["orgless"][r]) for r in REGIONS) == 11
    for r in REGIONS:
        for t in data["teams"][r] + data["orgless"][r]:
            assert set(t["starters"]) == {"ADC", "SDC", "Tank", "Jungle", "Support", "Flex"}
            assert all(h in data["players"] for h in t["starters"].values())


def test_dec19_pool_addition_is_48_free_agents(data):
    """Dec 19: 12 per region, 2 per position, marked "added", on no roster (free agents)."""
    from collections import Counter
    new = [p for p in data["players"].values() if p.get("added") == "Dec 19 pool addition"]
    assert len(new) == 48
    assert Counter((p["region"], p["pos"]) for p in new) == Counter({(r, pos): 2 for r in REGIONS for pos in POSITIONS})
    rostered = {h for r in REGIONS for t in data["teams"][r] + data["orgless"][r]
                for h in list(t["starters"].values()) + [t["sub"]] if h}
    assert not rostered & {p["handle"] for p in new}


def test_series_lengths_and_sides():
    a, b = T("A"), T("B")
    r = play_series(a, b, 5, favour("B"), {})
    assert r["winner"] == "B" and r["score"] == "3-0" and len(r["games"]) == 3
    seen = []
    play_series(a, b, 3, lambda bl, rd, c: (seen.append(bl["name"]), bl)[1], {})
    assert seen[:2] == ["A", "B"]                        # blue wins game 1, so B (the loser) takes blue in game 2
    with pytest.raises(ValueError):
        play_series(a, b, 1, lambda bl, rd, c: T("C"), {})


def test_double_elim_places_and_the_upper_winner_takes_it():
    seeds = [T(f"S{i}") for i in range(1, 9)]
    place, series = double_elim_8(seeds, 3, 5, favour("S3"), {})
    assert place["S3"] == "1st" and len(series) == 14
    assert collections.Counter(place.values()) == {"1st": 1, "2nd": 1, "3rd": 1, "4th": 1, "5th-6th": 2, "7th-8th": 2}
    assert series[-1]["best_of"] == 5 and all(s["best_of"] == 3 for s in series[:-1])


def test_round_robin_and_single_elim():
    ranked, series = round_robin_3([T("X"), T("Y"), T("Z")], 3, favour("Z"), {}, ("t",))
    assert ranked[0]["name"] == "Z" and len(series) == 3
    losers, champ, series = single_elim([T(f"Q{i}") for i in range(8)], 5, favour("Q5"), {})
    assert champ["name"] == "Q5" and [len(x) for x in losers] == [4, 2, 1] and len(series) == 7


def test_a_full_year_runs_with_points_and_prizes(data):
    s = Season(data)
    for m in range(1, 13):
        s.play_month(m, coin())
    jan = [e for e in s.events if e["month"] == 1]
    assert len(jan) == 4 and all(e["type"] == "Company" for e in jan)
    for e in jan:
        games = sum(len(x["games"]) for x in e["series"])
        assert 35 <= games <= 52                         # Pro Play: about 44 a regional event
    wor = next(e for e in s.events if e["type"] == "Worlds")
    for g in wor["groups"]:                              # no two teams of one region in a Worlds group
        assert len({s.region_of[n] for n in g}) == 3
    win = next(n for n, p in jan[0]["placements"].items() if p == "1st")
    if win in s.points:
        assert any(abs(e["points"] - POINTS["1st"] * 1.00) < 1e-9 for e in s.log if e["team"] == win and e["month"] == 1)
    assert all(e["points"] == 0.0 for e in s.log if e["month"] == 11)    # Worlds: prize money only
    assert sum(s.money.values()) > 0


def test_bvt_draw_odds_match_pro_play(data):
    pros = data["teams"]["Korea"]
    org4 = [T(f"O{i}", "orgless") for i in range(4)]
    cnt = collections.Counter()
    n = 4000
    for wk in range(n):
        for t in BvT("Korea").field(pros, org4, wk):
            cnt[t["name"]] += 1
    rate = [cnt[t["name"]] / n for t in pros]
    for i, want in enumerate((0.34, 0.34, 0.45, 0.45, 0.56, 0.56, 0.64, 0.64)):
        assert abs(rate[i] - want) < 0.04                # Pro Play: about 34% / 45% / 56% / 64% with 4 open spots


def test_bvt_pro_champion_sits_out_after_three(data):
    pros = data["teams"]["Korea"]
    b = BvT("Korea")
    b.champion, b.streak = next(t for t in pros if t["name"] == "Zenith Gaming"), 0
    for wk in range(1, 4):
        r = b.week(wk, pros, data["orgless"]["Korea"], favour("Zenith Gaming"))
        assert r["champion"] == "Zenith Gaming" and len(r["series"]) == 7
    assert r["sits_out_next"] == "Zenith Gaming"
    r = b.week(4, pros, data["orgless"]["Korea"], coin())
    assert "Zenith Gaming" not in r["teams"]


def test_bvt_orgless_champion_has_no_cap(data):
    b = BvT("Korea")
    for wk in range(1, 6):
        r = b.week(wk, data["teams"]["Korea"], data["orgless"]["Korea"], favour("Moby Dick"))
        assert r["champion"] == "Moby Dick" and r["sits_out_next"] is None


def test_higher_seed_picks_game_one_then_the_loser_picks():
    """Dan, Dec 19: the higher seed picks the side of game 1, then the loser of each game picks; a picker takes blue."""
    a, b = T("A"), T("B")
    seen = []
    def red_wins(bl, rd, c):
        seen.append(bl["name"])
        return rd
    play_series(a, b, 5, red_wins, {"seed": {"A": 4, "B": 1}})     # B is the higher seed though named second
    assert seen[0] == "B"
    assert seen[1:] == ["B", "B"]                       # red (A) keeps winning, so B keeps losing and keeps picking blue
    seen.clear()
    play_series(a, b, 5, lambda bl, rd, c: (seen.append(bl["name"]), bl)[1], {"seed": {"A": 2, "B": 7}})
    assert seen == ["A", "B", "A", "B", "A"]            # blue keeps winning, so the loser takes blue: sides flip, 3-2
    seen.clear()
    play_series(T("X", "orgless"), a, 1, lambda bl, rd, c: (seen.append(bl["name"]), bl)[1], {"seed": {"A": 8}})
    assert seen == ["A"]                                # an unranked (orgless) team is below every ranked team


def test_masters_groups_are_a_random_draw_within_the_rules(data):
    """Dan, Dec 19: each Masters group has one team from every region and two regional 1st seeds, drawn at random."""
    layouts = set()
    for year in range(1, 9):
        s = Season(data, year=year)
        for m in (1, 2, 3, 4):
            s.play_month(m, coin())
        ev = next(e for e in s.events if e["type"] == "Masters")
        op = [r for r in ev["series"] if r["stage"] == "Group opener"]   # two openers per group, group by group
        gs = [[op[0]["a"], op[0]["b"], op[1]["a"], op[1]["b"]], [op[2]["a"], op[2]["b"], op[3]["a"], op[3]["b"]]]
        firsts = {s.standings(reg, (1, 3))[0][0]["name"] for reg in REGIONS}
        assert len(gs) == 2
        for g in gs:
            assert len(g) == 4 and len({s.region_of[n] for n in g}) == 4
            assert len(firsts & set(g)) == 2
        layouts.add(frozenset(frozenset(g) & firsts for g in gs))
    assert len(layouts) > 1                             # not the same pairing of 1st seeds every year
