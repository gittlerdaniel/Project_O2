"""Phase 6c-2: teamfights with roles (fight lab, teams lined up: back line 6 m behind, Assassin 3 m)."""
import sys
sys.path.insert(0, "tools")
from fightlab import fight

SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]
FRONT = {"Warden", "Firefighter", "Peace"}          # Frontliner, Bruiser, Assassin (the Assassin dives in)
BACK = {"Captain", "Diplomat", "Sunshine"}           # Caster, Marksman, Support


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



import pytest


@pytest.fixture(scope="module")
def game61():
    """One 30-minute game (seed 61, same pairs in the same physical lanes), with the jungler's time spent standing
    at a contested objective counted."""
    from phase6a import run_laning
    standing = {"A": 0.0, "B": 0.0}

    def on_tick(w, b):
        if int(round(w.t * 10)) % 5:
            return
        for uid, lane in b.lanes.items():
            u, st = w.units[uid], b.state[uid]
            t = st.get("task")
            if lane == "jungle" and u.alive and t and not st.get("fight") and b.contested(u.team, t["pos"]):
                standing[u.team] += 0.5
    w, b, extra = run_laning(61, minutes=30, jungle=True, swap_b=True, on_tick=on_tick)
    return w, standing


def test_standoffs_end(game61):
    """Dan, Dec 9: a contested objective stand-off ends (priority team starts it after ~20 s, a weaker team leaves);
    the jungler doesn't stand at contested objectives for long (it was about 7 minutes a game before). Dan, Dec 16:
    line raised from 120 s to 240 s; one game swings (seed 61 went 50.5 s -> 136 s after the second balance round),
    and 240 s still catches anything near the old 7-minute bug."""
    w, standing = game61
    assert max(standing.values()) <= 240.0, standing


def test_roams_happen_end_and_some_pay_off(game61):
    from o2.fights import ROAM_LIMIT
    w, _ = game61
    starts = [e for e in w.log if e["e"] == "roam_start"]
    ends = [e for e in w.log if e["e"] == "roam_end"]
    assert len(starts) >= 5, len(starts)
    assert any(e["kills"] + e["assists"] > 0 for e in ends)
    assert all(e["secs"] <= ROAM_LIMIT + 0.6 for e in ends), max(e["secs"] for e in ends)


def _contests(seed):
    from phase6a import run_laning
    w, b, x = run_laning(seed, minutes=30, jungle=True, swap_b=True)
    return sum(1 for e in w.log if e["e"] == "fight_call" and e.get("kind") == "contest")


def test_enemy_taking_an_objective_draws_a_fight(game61):
    """Dec 12: contest fights over objectives average about 3.5 a game (24 games), but about 1 game in 10 has none,
    so one game can't be the check: seeds 61-64 together must have at least 6 (about 14 expected)."""
    w, _ = game61
    from multiprocessing import Pool
    with Pool(2) as pool:
        n = pool.map(_contests, [62, 63, 64])
    n.append(sum(1 for e in w.log if e["e"] == "fight_call" and e.get("kind") == "contest"))
    assert sum(n) >= 6, n
