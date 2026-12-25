"""The drafter (Dan, Dec 16): two ban phases, picks that fill every position, comfort and the meta read, the live
roster and the new-Hero lockout, the meta read's weekly catch-up, featured Heroes in balance batches."""
import collections
import math

import pytest

from o2.draft import built_heroes, roll_game
from o2.drafter import (BVT, OFFICIAL, MetaRead, catch_up, draft, fits, legal_heroes, lineup, start_read,
                        strength_from)
from o2.season import REGIONS, load_year0


@pytest.fixture(scope="module")
def data():
    return load_year0()


@pytest.fixture(scope="module")
def built():
    return built_heroes()


def reads_for(data, truth):
    return {t["name"]: MetaRead(truth, data["coaches"][t["coach"]]["drafting"]) for r in REGIONS
            for t in data["teams"][r]}


def test_draft_order():
    assert sum(1 for a, _ in OFFICIAL if a == "ban") == 6 and sum(1 for a, _ in OFFICIAL if a == "pick") == 12
    assert [s for a, s in OFFICIAL[:4]] == ["B", "R", "B", "R"] and [s for a, s in OFFICIAL[10:12]] == ["R", "B"]
    assert sum(1 for a, _ in BVT if a == "ban") == 4 and sum(1 for a, _ in BVT if a == "pick") == 12


def test_drafts_fill_every_position_with_no_repeats(data, built):
    truth = {h: 50.0 for h in built}
    reads = reads_for(data, truth)
    for r in REGIONS:
        ts = data["teams"][r]
        for g in range(12):
            blue, red = ts[g % 8], ts[(g * 3 + 1) % 8]
            if blue is red:
                continue
            for ev in ("Hanbit Winter Clash", "BvT-TV"):
                ctx = {"year": 1, "event": ev, "stage": "s", "game_no": g, "month": 1, "week": 1}
                x = draft(blue, red, ctx, data, reads, legal_heroes(ctx, built))
                heroes = [h for _, h, _ in x["picks"]] + [h for _, h in x["bans"]]
                assert len(heroes) == len(set(heroes))
                assert len(x["bans"]) == (4 if ev == "BvT-TV" else 6)
                for s in "BR":
                    assert set(x[s]) == {"ADC", "SDC", "Tank", "Jungle", "Support", "Flex"}
                    assert all(fits(h, p) for p, h in x[s].items())


def test_players_mostly_play_their_pools(data, built):
    reads = reads_for(data, {h: 50.0 for h in built})
    pool = n = 0
    ts = data["teams"]["Europe"]
    for g in range(20):
        blue, red = ts[g % 8], ts[(g + 3) % 8]
        ctx = {"year": 1, "event": "e", "stage": "s", "game_no": g, "month": 1}
        x = draft(blue, red, ctx, data, reads, legal_heroes(ctx, built))
        for s, team in (("B", blue), ("R", red)):
            lu, farm, pl = lineup(x[s], team)
            assert len(lu) == 6 and len(pl) == 6 and len(farm) == 2
            for (h, _, _), handle in zip(lu, pl):
                n += 1
                pool += h in data["players"][handle]["pool"]
    assert pool / n > 0.8


def test_strong_reads_get_banned_and_weak_ones_skipped(data, built):
    truth = {h: 50.0 for h in built}
    truth.update(Thalia=57.0, Yago=43.0)
    reads = reads_for(data, truth)
    bans, picks = collections.Counter(), collections.Counter()
    ts = data["teams"]["China"]
    for g in range(30):
        ctx = {"year": 1, "event": "e", "stage": "s", "game_no": g, "month": 1}
        x = draft(ts[g % 8], ts[(g + 1) % 8], ctx, data, reads, legal_heroes(ctx, built))
        bans.update(h for _, h in x["bans"])
        picks.update(h for _, h, _ in x["picks"])
    assert bans["Thalia"] >= 20 and picks["Yago"] <= 2


def test_locked_and_new_heroes(built):
    live = {"locked": ["Ormund"], "released": {"Thalia": {"year": 1, "month": 2}}}
    feb = legal_heroes({"year": 1, "month": 2, "event": "Lunar New Year Cup"}, built, live)
    assert "Ormund" not in feb and "Thalia" not in feb               # released in February: out of February's event
    assert "Thalia" in legal_heroes({"year": 1, "month": 2, "event": "BvT-TV"}, built, live)   # BvT-TV at once
    assert "Thalia" in legal_heroes({"year": 1, "month": 3, "event": "Seoul Open"}, built, live)
    assert "Ormund" not in legal_heroes({"year": 1, "month": 3, "event": "BvT-TV"}, built, live)


def test_meta_read_catch_up():
    assert math.isclose(catch_up(64), 0.237) and math.isclose(catch_up(40), 0.164) and math.isclose(catch_up(95), 0.319)
    r = MetaRead({"Thalia": 50.0}, 64.0)
    r.week({"Thalia": 60.0}, patched={"Thalia"})
    assert math.isclose(r.read["Thalia"], 52.37)
    r2 = MetaRead({"Thalia": 50.0}, 64.0)
    r2.week({"Thalia": 60.0}, ["Thalia"], {"Thalia"})                   # one BvT week: +6.8% to the catch-up
    assert math.isclose(r2.read["Thalia"], 50.0 + 10.0 * (0.237 + 0.068))


def test_strength_pulls_small_samples_to_50():
    st = strength_from({"A": {"games": 10, "wins": 8}, "B": {"games": 1000, "wins": 600}})
    assert 50.5 < st["A"] < 52 and 57 < st["B"] < 60      # Dan, Dec 25: a hot 10 games barely move the read


def test_featured_heroes_show_up_and_the_plain_roll_is_unchanged():
    plain = roll_game(77)
    assert roll_game(77, featured=None) == plain
    n = 120
    seen = sum("Thalia" in {h for t in "AB" for h, _, _ in roll_game(s, featured=["Thalia"])[t][0]}
               for s in range(5000, 5000 + n))
    assert seen / n > 0.5


def test_year_start_read_is_close_but_not_exact():
    truth = {"Thalia": 56.0, "Yago": 44.0, "Mara": 50.0}
    bad, good = start_read(truth, 40, "T1"), start_read(truth, 95, "T2")
    assert all(abs(bad[h] - t) <= 4.7 + 1e-9 for h, t in truth.items())
    assert all(abs(good[h] - t) <= 1.6 + 1e-9 for h, t in truth.items())
    assert bad != truth and start_read(truth, 40, "T1") == bad                  # seeded


def test_game_players_are_deep_copies():
    """Dec 21: the saved replay job must hold the players as they were at the game; a shallow copy shared the pool,
    comfort and skills with the league, so the week's comfort gains changed the job and replays didn't match."""
    from o2.drafter import game_players
    team = {"name": "T"}
    data = {"players": {"x": {"handle": "x", "pos": "ADC", "pool": {"Mara": 90}, "skills": {"aim": 70},
                              "personality": "Steady"}}}
    p = game_players(team, ["x"], data, {"stage": "Quarterfinal"})[0]
    data["players"]["x"]["pool"]["Mara"] = 99
    data["players"]["x"]["skills"]["aim"] = 50
    assert p["pool"]["Mara"] == 90 and p["skills"]["aim"] == 70
