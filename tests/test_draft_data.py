"""Dan, Dec 25: teams draft from the current engine's win rates, a running season takes the correction at once, and
roster moves are reported each week."""
import json
import os

from o2.league import setup_year0
from o2.year import ROOT, Year, draft_reset, load_truth
from tests.fake_engine import fake_factory
from tools.o2_season import news, news_line, refresh_draft_data


def test_the_table_is_from_the_current_engine():
    d = json.load(open(os.path.join(ROOT, "data", "strength.json")))
    assert d["_reset"] and len(load_truth()) == 30
    assert d["Vaelos"]["strength"] < 50 < 54 < d["Elowen"]["strength"]


def test_no_tournament_feeds_the_table_and_no_viable_hero_becomes_unpickable():
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))
    assert not any("record" in p for p in src["patches"])
    truth = load_truth()
    assert 44 <= min(truth.values()) and max(truth.values()) <= 56
    y = Year(setup_year0(), truth, fake_factory)
    for _ in range(8):
        y.run_step()
    seen = {h: 0 for h in truth}
    for g in y.records:
        for h in [h for _, h, _ in g["draft"]["picks"]] + [h for _, h in g["draft"]["bans"]]:
            seen[h] += 1
    low = {h: round(100 * n / len(y.records)) for h, n in seen.items() if n < 0.05 * len(y.records)}
    assert set(low) <= {"Miyabi", "Yago"}, low             # no Jungler starts with them as a signature (flagged)


def test_a_running_season_takes_the_correction_once_and_teams_keep_their_errors():
    old = dict(load_truth(), Vaelos=51.84, Elowen=54.02)
    y = Year(setup_year0(), old, fake_factory)
    del y.draft_reset                                       # a season saved before the correction existed
    team = y.all_teams()[0]
    y.run_step()
    read = y.read_for(team).read
    err = {h: read[h] - old[h] for h in ("Vaelos", "Elowen", "Rev")}
    assert refresh_draft_data(y) and y.draft_reset == draft_reset()
    new = load_truth()
    for h, e in err.items():
        assert abs(read[h] - new[h] - e) < 1e-9 and y.truth[h] == new[h]
    before = dict(read)
    assert not refresh_draft_data(y) and read == before     # once only
    y.run_step()                                            # the season plays on


def test_vaelos_is_drafted_less_and_elowen_more():
    def picks(vaelos, elowen):
        y = Year(setup_year0(), dict(load_truth(), Vaelos=vaelos, Elowen=elowen), fake_factory)
        for _ in range(3):
            y.run_step()
        p = [h for g in y.records for _, h, _ in g["draft"]["picks"]]
        b = [h for g in y.records for _, h in g["draft"]["bans"]]
        return p.count("Vaelos"), p.count("Elowen") + b.count("Elowen")
    was, now = picks(51.84, 54.02), picks(load_truth()["Vaelos"], load_truth()["Elowen"])
    print("Vaelos picks, Elowen picks and bans in 84 games:", was, now)
    assert now[0] < was[0] and now[1] >= was[1]


def test_roster_news_covers_a_month():
    y = Year(setup_year0(), load_truth(), fake_factory)
    for _ in range(4):
        y.run_step()
    got = news(y.league.log)
    assert any(e["kind"].startswith("orgless") for e in got)
    for e in got:
        assert e["region"] in news_line(e) and "None" not in news_line(e)
