"""Phase 6c-1: small fights. Set-up fights in an empty arena (tools/fightlab.py), 10-20 seeds each."""
from tools.fightlab import fight

THREE = ["Manzo", "Cyrus", "Krixx"]


def _wins(results, team):
    def winner(r):
        if r["A"]["kills"] != r["B"]["kills"]:
            return "A" if r["A"]["kills"] > r["B"]["kills"] else "B"
        return None
    return sum(winner(r) == team for r in results)


def _many(a, b, n=10, **kw):
    return [fight(a, b, seed=s, **kw)[0] for s in range(n)]


def test_stronger_side_wins():
    # 3v2, even when the smaller side opens
    for opener in ("A", "B"):
        res = _many(["Manzo", "Cyrus", "Zofia"], ["Krixx", "Okafor"], opener=opener)
        assert sum(r["A"]["kills"] for r in res) > 3 * sum(r["B"]["kills"] for r in res)
        assert _wins(res, "B") <= 1                       # the smaller side almost never wins on kills
    # 2v1: the lone Hero gets out, but only after losing much more health than the pair
    res = _many(["Zofia", "Cyrus"], ["Krixx"])
    assert sum(r["A"]["hp"] for r in res) > sum(r["B"]["hp"] for r in res) + 2.0


def test_even_mirror_when_nobody_is_forced():
    res = _many(THREE, THREE, opener=None)
    ka, kb = sum(r["A"]["kills"] for r in res), sum(r["B"]["kills"] for r in res)
    assert abs(ka - kb) <= max(2, 0.15 * (ka + kb))


def test_focus_beats_spread():
    """The same 3v3 with the spreading side opening: the focusing side still wins more fights than it does
    against a mirror that focuses too."""
    spread = _many(THREE, THREE, n=20, opener="B", spread="B")
    mirror = _many(THREE, THREE, n=20, opener="B")
    assert sum(r["A"]["kills"] for r in spread) > 2 * sum(r["A"]["kills"] for r in mirror)
    assert _wins(spread, "A") > _wins(mirror, "A")


def test_retreating_saves_heroes():
    beaten = ["Krixx", "Okafor"], ["Manzo", "Cyrus", "Zofia"]
    run = _many(*beaten, opener="B")
    stay = _many(*beaten, opener="B", no_retreat="A")
    assert sum(r["A"]["deaths"] for r in run) < sum(r["A"]["deaths"] for r in stay)


def test_chase_stops_at_a_tower():
    """2 on a healthy Hero who runs to its tower: the chase stops at tower range (no dive)."""
    from o2.brain import Brain
    from o2.world import World, STRUCT_RANGE
    from o2.geometry import dist
    w = World(waves=False, structures=True, jungle=False)
    pil = next(s for s in w.units.values() if s.kind == "structure" and s.team == "B" and s.skind == "pillar"
               and s.lane == "mid")
    lanes = {}
    vic = w.add_hero("B", "Krixx", pos=(176.0, pil.pos[1] - 18.0), slot=0)
    lanes[vic.uid] = "mid"
    att = []
    for i, n in enumerate(["Zofia", "Cyrus"]):
        a = w.add_hero("A", n, pos=(174.0 + 4 * i, pil.pos[1] - 30.0), slot=i + 1)
        lanes[a.uid] = "mid"
        att.append(a)
    b = Brain(w, lanes)
    w.update_vision(force=True)
    inside = 0
    for _ in range(200):
        b.tick()
        w.step()
        inside += sum(1 for a in att if a.alive and dist(a.pos, pil.pos) < STRUCT_RANGE - 1.0)
    assert inside == 0
    assert any(e["e"] == "chase_stop" and e["why"] == "tower" for e in w.log) or vic.alive
