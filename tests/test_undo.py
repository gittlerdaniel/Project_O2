"""Dan, Dec 26: week 5 of year1h is played again. The week is taken back exactly, and later weeks keep a copy to go
back to."""
import json
import os
import pickle

import pytest

import o2.drafter as D
import tools.o2_season as S
from o2.league import setup_year0
from o2.year import Year, draft_reset, load_truth
from tests.fake_engine import fake_factory

# parts the undo resets on purpose or that are worked out again before each week
FRESH = {"own", "pro", "trust"}


def same(a, b, at="", ok=1e-9):
    """Every difference between two saved things, floats within ok."""
    if isinstance(a, float) or isinstance(b, float):
        return [] if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= ok else [f"{at}: {a} {b}"]
    if type(a) is not type(b):
        return [f"{at}: {type(a)} {type(b)}"]
    if hasattr(a, "__dict__") and not isinstance(a, type):
        return same({k: v for k, v in vars(a).items() if k not in FRESH}, {k: v for k, v in vars(b).items() if k not in FRESH}, at)
    if isinstance(a, dict):
        out = [f"{at}: keys {set(a) ^ set(b)}"] if set(a) != set(b) else []
        return out + [d for k in a if k in b for d in same(a[k], b[k], f"{at}.{k}")]
    if isinstance(a, (list, tuple)):
        if len(a) != len(b):
            return [f"{at}: length {len(a)} {len(b)}"]
        return [d for i, (x, z) in enumerate(zip(a, b)) for d in same(x, z, f"{at}[{i}]")]
    return [] if a == b else [f"{at}: {a} {b}"]


def prior():
    """The launch Heroes' ratings before the Dec 23-25 engine fixes (kept in the sources' history)."""
    src = json.load(open(os.path.join(S.ROOT, "data", "strength_sources.json")))["patches"]
    return dict(next(p["prior"] for p in src if p["tag"] == "sides"))


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "path", lambda tag, name="state.pkl": os.path.join(tmp_path, name))
    monkeypatch.setattr(Year, "load", staticmethod(lambda p, *a, **k: _load(p)))
    return tmp_path


def _load(p):
    y = pickle.load(open(p, "rb"))
    y.attach(fake_factory)
    return y


@pytest.mark.parametrize("salt", ["", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j"])
def test_week_5_is_taken_back_exactly(folder, monkeypatch, salt):
    y = Year(setup_year0(), prior(), fake_factory)
    for b in y.bvt.values():
        b.salt = salt
    for _ in range(4):
        y.run_step()
    S.stash_jobs(y, "t")
    y.draft_reset = "before the kill fix"
    was = pickle.loads(pickle.dumps(y))

    jump = {h: 50 + (t - 50) / 5 for h, t in y.truth.items()}   # how week 5 was really played
    for r in y.reads.values():
        for h in jump:
            r.read[h] += jump[h] - y.truth[h]
    y.truth.update(jump)
    y.draft_reset = S.JUMPED
    monkeypatch.setattr(D, "MOVE_A_WEEK", 99.0)
    y.run_step()
    monkeypatch.setattr(D, "MOVE_A_WEEK", 0.6)
    S.stash_jobs(y, "t")
    y.save(S.path("t"))
    kinds = {e["kind"] for e in y.league.log if e["month"] == 2}
    if kinds - {"orgless-leave", "orgless-join"}:
        with pytest.raises(SystemExit):
            S.redo("t")
        return
    assert same(was, y)                                          # the week did change things
    S.redo("t")
    back = pickle.load(open(S.path("t"), "rb"))
    first_seen = {n for n in back.reads if n not in was.reads}   # teams whose first read was made in week 5
    for n in first_seen:
        back.reads.pop(n)
    for b in was.bvt.values():
        if b.champion:                                       # when it was formed isn't kept for a team that broke up
            b.champion = {k: v for k, v in b.champion.items() if k != "formed"}
    for b in back.bvt.values():
        if b.champion:
            b.champion = {k: v for k, v in b.champion.items() if k != "formed"}
    diff = same(was, back)
    assert not diff, diff[:8]
    assert os.path.exists(folder / "undone_week_05" / "state.pkl")

    back = _load(S.path("t"))
    assert S.refresh_draft_data(back) and back.draft_reset == draft_reset() and back.truth["Nia"] == load_truth()["Nia"]
    back.run_step()                                              # and the season plays on
    assert back.week_no == 5 and len(back.records) == len(was.records) + 28


def test_later_weeks_go_back_to_the_copy(folder):
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_step()
    S.stash_jobs(y, "t")
    y.save(S.path("t"))
    was = pickle.load(open(S.path("t"), "rb"))
    S.keep_before("t", 2)
    y.run_step()
    S.stash_jobs(y, "t")
    y.save(S.path("t"))
    S.redo("t")
    assert not same(was, pickle.load(open(S.path("t"), "rb")))


def test_no_copy_means_nothing_changes(folder):
    y = Year(setup_year0(), load_truth(), fake_factory)
    y.run_step()
    S.stash_jobs(y, "t")
    y.save(S.path("t"))
    before = open(S.path("t"), "rb").read()
    with pytest.raises(SystemExit):
        S.redo("t")
    assert open(S.path("t"), "rb").read() == before
