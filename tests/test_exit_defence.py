"""Exit defence (Dan, Dec 16): a Hero getting out of a fight also uses a ready Self-defence or Peel ability on the
nearest enemy Hero it reaches, before running. Rhomir's Shove Off was ready at 94% of his deaths (casts1 batch),
because only Escape-tagged abilities were allowed on the way out."""
import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, lost, run


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


@pytest.fixture
def always_right(monkeypatch):
    import o2.jobs as J
    monkeypatch.setattr(J, "right_chance", lambda u: 1.0)       # the skill roll always passes


def setup(gm, nav, gap):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Rhomir", (100.0, 200.0), tiers=(None, None, 0, None))     # Shove Off only
    f = hero(w, "B", "Captain", (100.0, 200.0 + gap), dummy=True)
    return w, u, f, Brain(w, {u.uid: "mid", f.uid: "mid"})


def test_shove_off_on_the_way_out(gm, nav, always_right):
    w, u, f, b = setup(gm, nav, 3.0)
    assert b._escape(u, f, (100.0, 180.0)) == "Shove Off"
    run(w, 0.8)
    assert lost(f) > 0 and f.pos[1] > 203.0                        # hit and knocked back


def test_out_of_reach_nothing_is_used(gm, nav, always_right):
    w, u, f, b = setup(gm, nav, 8.0)                               # Shove Off reaches 5 m
    assert b._escape(u, f, (100.0, 180.0)) is None


def test_switch_off_keeps_the_old_rule(gm, nav, always_right, monkeypatch):
    import o2.jobs as J
    monkeypatch.setattr(J, "EXIT_DEFENCE", False)
    w, u, f, b = setup(gm, nav, 3.0)
    assert b._escape(u, f, (100.0, 180.0)) is None                 # Shove Off is not tagged Escape


def test_escape_abilities_are_not_taken_by_it(gm, nav, always_right):
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Perra", (100.0, 200.0), tiers=(None, None, 0, None))      # Wingbeat is tagged Escape
    f = hero(w, "B", "Captain", (100.0, 204.0), dummy=True)
    b = Brain(w, {u.uid: "mid", f.uid: "mid"})
    assert b.exit_defence(u) is None
    assert b._escape(u, f, (100.0, 180.0)) == "Wingbeat"
