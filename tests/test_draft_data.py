"""Dan, Dec 25: teams draft from the current engine's win rates, a running season drifts to a corrected table, and
roster moves are reported each week."""
import json
import os

from o2.drafter import MOVE_A_WEEK, PRIOR_GAMES, MetaRead
from o2.league import setup_year0
from o2.year import ROOT, Year, draft_reset, load_truth
from tests.fake_engine import fake_factory
from tools.o2_season import JUMPED, news, news_line, refresh_draft_data


def test_the_table_is_from_the_current_engine():
    d = json.load(open(os.path.join(ROOT, "data", "strength.json")))
    assert d["_reset"] and len(load_truth()) == 36     # 30 launch Heroes, the Spring and Summer drops
    assert d["Elowen"]["since"].startswith("1.3") and 50 < d["Elowen"]["strength"]


def test_no_tournament_feeds_the_table_and_no_viable_hero_becomes_unpickable():
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))
    # an entry may hold its counts itself, but only test games': every game has exactly twelve Heroes (Dec 27, patch 1.1)
    held = {p["patch"]: sum(r["games"] for r in p["record"].values()) / 12 for p in src["patches"] if "record" in p}
    assert held == {"1.1": 343 + 120, "1.2": 1000, "1.2 (second round)": 399, "1.2 (Mara and Elowen)": 239,
                    "1.3": 1000, "1.3 (Crucible and Jiao again)": 1000, "1.3 (last numbers)": 600}
    truth = load_truth()
    assert 42 <= min(truth.values()) and max(truth.values()) <= 59
    y = Year(setup_year0(), truth, fake_factory)
    for _ in range(8):
        y.run_step()
    seen = {h: 0 for h in truth}
    for g in y.records:
        for h in [h for _, h, _ in g["draft"]["picks"]] + [h for _, h in g["draft"]["bans"]]:
            seen[h] += 1
    low = {h: round(100 * n / len(y.records)) for h, n in seen.items()
           if n < 0.01 * len(y.records) and h not in y.live["locked"]}      # the Spring drop is out until May
    assert not low, low


def presence(records):
    n = {}
    for g in records:
        for h in [h for _, h, _ in g["draft"]["picks"]] + [h for _, h in g["draft"]["bans"]]:
            n[h] = n.get(h, 0) + 100.0 / len(records)
    return n


def before_table():
    """The launch Heroes' ratings before the Dec 23-25 engine fixes (kept in the sources' history)."""
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))["patches"]
    return dict(next(p["prior"] for p in src if p["tag"] == "sides"))


def test_only_the_last_test_feeds_the_coaches():
    """Dan, Jan 1: never combine results from before a change with results after it (Vyx's 58% from before her nerf)."""
    from tools.o2_strength import build
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))
    last, truth = src["patches"][-1], load_truth()
    assert set(truth) == set(last["record"])
    for h, r in last["record"].items():
        if h not in last.get("estimate", {}):
            assert abs(truth[h] - (100 * r["wins"] + 50 * PRIOR_GAMES) / (r["games"] + PRIOR_GAMES)) < 0.01, h
    old = json.loads(json.dumps(src))                        # older batches change nothing, whatever they say
    for p in old["patches"][:-1]:
        p["record"] = {h: {"games": 5000, "wins": 5000} for h in last["record"]}
    assert build(old) == build(src)


def test_teams_drift_to_a_corrected_table_and_the_meta_never_flips_in_a_week():
    was = {h: t + (2.0 if i % 2 else -2.0) for i, (h, t) in enumerate(sorted(load_truth().items()))}   # Jan 1's was 1.9 on average
    y = Year(setup_year0(), {h: was[h] for h in before_table()}, fake_factory)
    for _ in range(4):
        y.run_step()
    first = presence(y.records)
    y.draft_reset = "older"
    assert refresh_draft_data(y) and y.truth["Mara"] == load_truth()["Mara"] and not refresh_draft_data(y)
    reads = {t["name"]: dict(y.read_for(t).read) for t in y.all_teams()}
    n = len(y.records)
    y.run_step()
    for t in y.all_teams():
        if t["name"] in reads:
            assert all(abs(r - reads[t["name"]][h]) <= MOVE_A_WEEK + 1e-9 for h, r in y.read_for(t).read.items())
    now = presence(y.records[n:])
    moved = {h: abs(now.get(h, 0) - first.get(h, 0)) for h in before_table()}
    assert max(moved.values()) < 45 and sum(moved.values()) / len(moved) < 12, moved


def test_a_patched_hero_can_move_quickly():
    r = MetaRead({"Thalia": 50.0, "Mara": 50.0}, 95)
    r.week({"Thalia": 60.0, "Mara": 60.0}, (), {"Thalia"})
    assert r.read["Thalia"] > 53 and abs(r.read["Mara"] - 50 - MOVE_A_WEEK) < 1e-9


def test_the_week_5_jump_is_taken_back():
    old = before_table()
    y = Year(setup_year0(), dict(old), fake_factory)
    y.run_step()
    team = y.all_teams()[0]
    was = dict(y.read_for(team).read)
    wrong = {h: 50.0 + (t - 50.0) / 5 for h, t in old.items()}
    for r in y.reads.values():
        for h in old:
            r.read[h] += wrong[h] - y.truth[h]
    y.truth.update(wrong)
    y.draft_reset = JUMPED
    assert refresh_draft_data(y)
    assert all(abs(y.read_for(team).read[h] - was[h]) <= MOVE_A_WEEK + 1e-9 for h in old)


def test_roster_news_covers_a_month():
    y = Year(setup_year0(), load_truth(), fake_factory)
    for _ in range(4):
        y.run_step()
    got = news(y.league.log)
    assert any(e["kind"].startswith("orgless") for e in got)
    for e in got:
        assert e["region"] in news_line(e) and "None" not in news_line(e)


def test_news_says_who_replaced_an_orgless_player():
    y = Year(setup_year0(), load_truth(), fake_factory)
    for _ in range(7):
        y.run_step()
    log = [e for e in y.league.log if e["kind"].startswith("orgless")]
    walked = [i for i, e in enumerate(log) if e["kind"] == "orgless-leave" and e["reason"].startswith(("Dropped", "Left"))]   # a reason since Dec 28
    assert walked
    for i in walked:
        assert log[i + 1]["kind"] == "orgless-join" and log[i + 1]["team"] == log[i]["team"]
        assert log[i + 1]["who"] != log[i]["who"] and "joined" in news_line(log[i + 1])
    new = [e for e in log if e["kind"] == "orgless" and e["month"] > 0]
    assert new and all(len(e["players"]) == 6 and e["players"][0] in news_line(e) for e in new)
