"""The year loop (Dan, Dec 20): weeks, patches and releases, saving between weeks, parallel = sequential, Clutch and
Tilty, the 120-minute cap. Games here are coin flips through the real drafter, so no engine games run."""
import random

import pytest

from o2 import season as season_mod
from o2.drafter import cap_winner, draft, legal_heroes
from o2.draft import built_heroes
from o2.league import setup_year0
from o2.players import CLUTCH_BONUS, TILTY_PENALTY, series_mod, skills_for
from o2.season import is_elimination, play_series
from o2.year import DROPS, Year, load_truth


def coin_factory(data, reads, live, record):
    def g(blue, red, ctx):
        legal = legal_heroes(ctx, built_heroes(include_locked=True), live())
        d = draft(blue, red, ctx, data, reads, legal)
        key = repr(sorted((k, str(v)) for k, v in ctx.items() if k != "seed")) + blue["name"] + red["name"]
        win = blue if random.Random(key).random() < 0.5 else red
        record.append({"ctx": dict(ctx), "draft": d, "winner": win["name"], "blue": blue["name"], "red": red["name"]})
        return win
    return g


def new_year():
    return Year(setup_year0(), load_truth(), coin_factory)


def test_a_month_is_three_bvt_weeks_then_the_event():
    y = new_year()
    out = y.run_month(1)
    assert [o["kind"] for o in out] == ["bvt", "bvt", "bvt", "event"]
    assert y.week_no == 4 and (y.month, y.step) == (2, 0)
    assert all(len(o["bvt"]) == 4 for o in out[:3])                      # every region, every BvT-TV week
    assert [e["region"] for e in out[3]["events"]] == ["Korea", "China", "Europe", "Americas"]
    bvt = [g for g in y.records if g["ctx"]["event"] == "BvT-TV"]
    assert len(bvt) == 3 * 4 * 7                                         # 7 Bo1 games per region per week


def test_saving_between_weeks_replays_exactly(tmp_path):
    a = new_year()
    for _ in range(6):
        a.run_step()
    b = new_year()
    for _ in range(3):
        b.run_step()
    p = str(tmp_path / "y.pkl")
    b.save(p)
    b = Year.load(p, coin_factory)
    for _ in range(3):
        b.run_step()
    key = lambda y: [(g["blue"], g["red"], g["winner"], tuple(g["draft"]["B"].items())) for g in y.records]
    assert key(a) == key(b)
    assert a.season.points == b.season.points


def test_parallel_runs_match_one_at_a_time(monkeypatch):
    a = new_year()
    a.run_month(1)
    monkeypatch.setattr(season_mod, "PARALLEL", True)
    b = new_year()
    b.attach(coin_factory)
    season_mod.PARALLEL = True
    b.run_month(1)
    season_mod.PARALLEL = False
    key = lambda y: sorted((g["ctx"].get("region") or "", g["ctx"].get("stage") or "", g["blue"], g["red"],
                            g["ctx"].get("game_no", 0), g["winner"]) for g in y.records)
    assert key(a) == key(b)
    assert a.season.points == b.season.points


def test_patch_restarts_changed_reads_and_drops_release():
    y = new_year()
    for m in (1, 2, 3, 4):
        y.run_month(m)
    truth = dict(y.truth)
    truth["Allegro"] = 40.0
    y.patches = {"1.2": (truth, ["Allegro"])}
    out = y.run_step()                                                   # May week 1: patch 1.2 + the Spring drop
    assert out["patch"]["patch"] == "1.2" and out["patch"]["released"] == list(DROPS[5])
    assert all(h not in y.live["locked"] for h in DROPS[5])
    assert all(y.live["released"][h] == {"year": 1, "month": 5} for h in DROPS[5])
    assert y.truth["Allegro"] == 40.0
    reads = [r.read["Flynn"] for r in y.reads.values()]                  # Dan, Dec 28: every team guesses for itself
    assert len({round(x, 3) for x in reads}) > 20 and {"Flynn", "Allegro"} <= y.fresh_patch()
    # legal in BvT-TV right away, in official play only after May's regional event
    may_bvt = {"event": "BvT-TV", "year": 1, "month": 5}
    may_official = {"event": "Sunrise Invitational", "year": 1, "month": 5}
    june = {"event": "Busan Harbor Showdown", "year": 1, "month": 6}
    built = built_heroes(include_locked=True)
    assert "Flynn" in legal_heroes(may_bvt, built, y.live)
    assert "Flynn" not in legal_heroes(may_official, built, y.live)
    assert "Flynn" in legal_heroes(june, built, y.live)
    assert "Szaro" not in legal_heroes(may_bvt, built, y.live)          # Summer drop still locked


def test_clutch_and_tilty():
    clutch = {"personality": "Clutch"}
    tilty = {"personality": "Tilty"}
    steady = {"personality": "Steady"}
    elim = {"stage": "Lower round 1", "elim": True, "series_lost": {"A": 0, "B": 1}}
    upper = {"stage": "Upper round 1", "elim": False, "series_lost": {"A": 1, "B": 0}}
    assert series_mod(clutch, elim, "A") == CLUTCH_BONUS and series_mod(clutch, upper, "A") == 0.0
    assert series_mod(tilty, upper, "A") == -TILTY_PENALTY and series_mod(tilty, upper, "B") == 0.0
    assert series_mod(steady, elim, "A") == 0.0
    assert is_elimination({"stage": "Grand final"}) and is_elimination({"stage": "Play-in"})
    assert not is_elimination({"stage": "Upper final"}) and not is_elimination({"stage": "Group round robin"})
    p = {"handle": "x", "pos": "ADC", "personality": "Clutch", "pool": {"Mara": 100},
         "skills": {s: 70.0 for s in ("last_hit", "aim", "dodge", "fighting", "positioning")}}
    base, _, f0 = skills_for(p, "Mara", 1)
    up, _, f1 = skills_for(dict(p, _series_mod=CLUTCH_BONUS), "Mara", 1)
    assert round(f1 - f0, 6) == CLUTCH_BONUS and round(up["aim"] - base["aim"], 2) == CLUTCH_BONUS


def test_series_tells_each_game_who_has_lost():
    seen = []
    a, b = {"name": "A"}, {"name": "B"}

    def g(blue, red, ctx):
        seen.append(dict(ctx["series_lost"]))
        return a
    play_series(a, b, 5, g, {"stage": "Grand final"})
    assert seen == [{"A": 0, "B": 0}, {"A": 0, "B": 1}, {"A": 0, "B": 2}]


class _U:
    def __init__(self, kind, team, alive=True, souls=0.0):
        self.kind, self.team, self.alive, self.souls_earned = kind, team, alive, souls


class _W:
    def __init__(self, units):
        self.units = {i: u for i, u in enumerate(units)}


def test_cap_winner_structures_then_souls():
    w = _W([_U("structure", "B", alive=False), _U("structure", "A"), _U("hero", "A", souls=100), _U("hero", "B", souls=900)])
    assert cap_winner(w)[0] == "A"                                       # destroyed more structures
    w = _W([_U("structure", "B", alive=False), _U("structure", "A", alive=False),
            _U("hero", "A", souls=100), _U("hero", "B", souls=900)])
    assert cap_winner(w)[0] == "B"                                       # level on structures: souls
