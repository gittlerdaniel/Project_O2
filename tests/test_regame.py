"""Dan, Dec 29 (year1h #898): one game of the last BvT-TV week can be played again, and every other game keeps its result."""
import json
import os
import pickle

import pytest

import tools.o2_season as S
from o2.league import setup_year0
from o2.year import Year, load_truth
from tests.fake_engine import fake_engine, fake_factory


def narrated(job):
    return dict(fake_engine(job), events=[{"t": 5.0, "e": "hero_death", "name": "Uma", "team": "A", "killer": "Nia", "assists": []},
                                          {"t": 9.0, "e": "game_over", "winner": "B"}])


def flipped(job):
    res = narrated(job)
    res["winner"] = "B" if res["winner"] == "A" else "A"
    for r in res["rows"]:
        r["win"] = r["team"] == res["winner"]
    return res


def factory(data, reads, live, record):
    from o2.drafter import make_game_fn
    return make_game_fn(data, reads, record=record, live=live, engine=narrated)


def load(p, make=None, workers=None):
    y = pickle.load(open(p, "rb"))
    y.attach(make or factory)
    return y


@pytest.fixture
def season(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "path", lambda tag, name="state.pkl": os.path.join(tmp_path, name))
    monkeypatch.setattr(Year, "load", staticmethod(load))
    monkeypatch.setattr(S, "write_bvt_priority", lambda s, year: None)
    y = Year(setup_year0(), load_truth(), factory)
    y.save(S.path("t"))
    for _ in range(2):
        y = load(S.path("t"))
        S.play_week(y, "t")
    return tmp_path


def games():
    return {(g["region"], g["stage"], g["match"]): g for g in json.load(open(S.path("t", "week_02.json")))["games"]}


def test_only_the_game_and_its_final_change(season):
    was = games()
    g = next(g for g in was.values() if g["region"] == "Korea" and g["stage"] == "Semifinal")
    S.regame("t", g["game"], 0, load=load, engine=flipped)
    now = games()
    new = {k for k in now if now[k] != was[k]}
    assert (g["region"], g["stage"], g["match"]) in new and {k[:2] for k in new} == {("Korea", "Semifinal"), ("Korea", "Final")}
    assert len(new) <= 2 and now[(g["region"], g["stage"], g["match"])]["winner"] != g["winner"]
    assert {k for k in now if now[k].get("replayed")} == new
    assert now[(g["region"], g["stage"], g["match"])]["replayed"]["was"]["winner"] == g["winner"]
    y = load(S.path("t"))
    assert y.week_no == 2 and len(y.records) == 56 and os.path.exists(season / "undone_week_02" / "state.pkl")
    y.run_step()                                                 # and the season plays on
    assert y.week_no == 3


def test_a_week_that_would_change_elsewhere_goes_back(season):
    before = {f: open(S.path("t", f), "rb").read() for f in ("state.pkl", "week_02.json", "jobs/jobs_00028_00055.pkl.gz")}
    y = pickle.loads(before["state.pkl"])
    kept = os.path.join(season, "before", "state_before_week_02.pkl")
    b = pickle.load(open(kept, "rb"))
    for p in b.league.players.values():                          # another region's players are not who they were
        if p.get("region") == "China":
            p["skills"] = {k: v - 1 for k, v in p["skills"].items()}
    b.save(kept)
    i = next(g["game"] for g in games().values() if g["region"] == "Korea" and g["stage"] == "Semifinal")
    with pytest.raises(SystemExit, match="exactly as it was"):
        S.regame("t", i, 0, load=load, engine=flipped)
    assert {f: open(S.path("t", f), "rb").read() for f in before} == before and y.week_no == 2


def test_an_older_game_changes_nothing(season):
    before = open(S.path("t"), "rb").read()
    with pytest.raises(SystemExit):
        S.regame("t", 3, 0, load=load, engine=flipped)
    assert open(S.path("t"), "rb").read() == before
