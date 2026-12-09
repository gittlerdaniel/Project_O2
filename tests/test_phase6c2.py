"""Phase 6c-2: teamfights with roles (fight lab, teams lined up: back line 6 m behind, Assassin 3 m)."""
import sys
sys.path.insert(0, "tools")
from fightlab import fight

SIX = ["Manzo", "Okafor", "Krixx", "Zofia", "Cyrus", "Nyra"]
FRONT = {"Manzo", "Okafor", "Nyra"}          # Frontliner, Bruiser, Assassin (the Assassin dives in)
BACK = {"Krixx", "Zofia", "Cyrus"}           # Caster, Marksman, Support


def _score(r):
    return (r["A"]["kills"] - r["B"]["kills"], r["A"]["hp"] - r["B"]["hp"])


def test_bigger_team_wins_every_fight():
    for s in range(6):
        r, _ = fight(SIX, SIX[:5], seed=s, opener="B", formation=True, secs=40)
        assert _score(r) > (0, 0), (s, r)


def test_mirrored_teamfight_is_even():
    a = b = 0
    for s in range(10):
        r, _ = fight(SIX, SIX, seed=s, opener=None, formation=True, secs=40)
        a += _score(r) > (0, 0)
        b += _score(r) < (0, 0)
    assert abs(a - b) <= 4, (a, b)


def test_back_line_survives_more_than_front():
    front = back = 0
    for s in range(10):
        _, w = fight(SIX, SIX, seed=s, opener=None, formation=True, secs=40)
        for e in w.log:
            if e["e"] == "hero_death":
                front += e["name"] in FRONT
                back += e["name"] in BACK
    assert back < 0.6 * front, (front, back)
