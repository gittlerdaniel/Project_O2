"""Dan, Dec 14: a jungler commits to a gank once started, and laners follow it up."""
import collections

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, run


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def brain(w):
    from o2.brain import Brain
    b = Brain.__new__(Brain)
    b.w = w
    b.stats = collections.defaultdict(dict)
    b.state = collections.defaultdict(dict)
    return b


def test_commitment_holds_until_the_target_escapes(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Grimstag", (100.0, 220.0))
    t = hero(w, "B", "Mara", (130.0, 220.0), dummy=True)
    w.update_vision(force=True)
    b = brain(w)
    b.state[j.uid]["gank"] = {"to": t.uid, "start": w.t, "until": w.t + 8.0, "seen": w.t}
    assert b.gank_committed(j) is t                       # no laner near now: still committed
    t.pos = (175.0, 220.0)                                # beyond the 60 m leash
    assert b.gank_committed(j) is None and b.state[j.uid]["gank"] is None


def test_commitment_ends_after_its_time(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Grimstag", (100.0, 220.0))
    t = hero(w, "B", "Mara", (110.0, 220.0), dummy=True)
    w.update_vision(force=True)
    b = brain(w)
    b.state[j.uid]["gank"] = {"to": t.uid, "start": w.t, "until": w.t + 8.0, "seen": w.t}
    run(w, 8.2)
    w.update_vision(force=True)
    assert b.gank_committed(j) is None


def test_laner_follows_its_junglers_gank(gm, nav):
    w = arena(gm, nav)
    j = hero(w, "A", "Grimstag", (100.0, 220.0))
    lan = hero(w, "A", "Thalia", (115.0, 228.0))
    far = hero(w, "A", "Vaelos", (100.0, 300.0))
    t = hero(w, "B", "Mara", (120.0, 220.0), dummy=True)
    w.update_vision(force=True)
    b = brain(w)
    b.state[j.uid]["gank"] = {"to": t.uid, "start": w.t, "until": w.t + 8.0, "seen": w.t}
    assert b.gank_follow(lan) and lan.target == t.uid
    assert not b.gank_follow(far)                         # too far away to join
