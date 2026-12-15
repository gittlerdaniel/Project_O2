"""Phase 6c-1: small fights. Set-up fights in an empty arena (tools/fightlab.py), 10-20 seeds each."""
import pytest

from tools.fightlab import fight

THREE = ["Warden", "Sunshine", "Captain"]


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
        res = _many(["Warden", "Sunshine", "Diplomat"], ["Captain", "Firefighter"], opener=opener)
        assert sum(r["A"]["kills"] for r in res) > 3 * sum(r["B"]["kills"] for r in res)
        assert _wins(res, "B") <= 1                       # the smaller side almost never wins on kills
    # 2v1: the lone Hero gets out, but loses more health than the pair (since Dec 9 reactions he runs on the
    # first hit, so the gap is smaller than before: about 80% vs 62% left on average)
    res = _many(["Diplomat", "Sunshine"], ["Captain"])
    assert sum(r["A"]["hp"] for r in res) > sum(r["B"]["hp"] for r in res) + 1.0


def test_even_mirror_when_nobody_is_forced():
    res = _many(THREE, THREE, opener=None)
    ka, kb = sum(r["A"]["kills"] for r in res), sum(r["B"]["kills"] for r in res)
    assert abs(ka - kb) <= max(2, 0.15 * (ka + kb))


@pytest.mark.xfail(strict=False, reason="Known gap (Dan, Dec 14): target focus is not driven by anything yet, so "
                   "spreading damage barely loses to focusing (120 fights after the OVERDRIVE rename: B +10 focusing, "
                   "+3 spreading). The old pass rested on a side bias in the rolls. Should pass once target focus is "
                   "built (Teamfighting rating work).")
def test_focus_beats_spread():
    """Dec 10 rewrite (flagged to Dan): the old 3v3 version had Team B open, and since fight movement went in the
    opener wins almost every fight, so Team A's few kills couldn't show anything. Now: lined-up 6v6 fights with
    nobody forced to open; Team B's kill margin must be clearly smaller when it spreads its damage than when it
    focuses (40 fights: about +14 spreading vs +31 focusing)."""
    SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]

    def margin(spread):
        # fights at 15:00 (Dec 11): 6v6 teamfights happen after the laning phase, whose 20% low line is for lanes
        rs = [fight(SIX, SIX, seed=s, opener=None, formation=True, secs=40, spread=spread, start=900.0)[0]
              for s in range(40)]
        return sum(r["B"]["kills"] - r["A"]["kills"] for r in rs)
    focus, spread = margin(None), margin("B")
    assert spread < focus - 5, (spread, focus)


BEATEN = (["Captain", "Firefighter"], ["Warden", "Sunshine", "Diplomat"])


def _beaten_deaths(job):
    s, no_retreat = job
    kw = {"no_retreat": "A"} if no_retreat else {}
    return fight(*BEATEN, seed=s, opener="B", **kw)[0]["A"]["deaths"]


def test_retreating_saves_heroes():
    """The saving is small, about 5 deaths per 40 fights: 40 fights was noise (Dec 14: after the OVERDRIVE rename the
    first 40 went 59 vs 57 the wrong way, while 120 fights went 171 vs 187), so 120 fights (was 10, then 40)."""
    from multiprocessing import Pool
    with Pool(2) as pool:
        run = sum(pool.map(_beaten_deaths, [(s, False) for s in range(120)]))
        stay = sum(pool.map(_beaten_deaths, [(s, True) for s in range(120)]))
    assert run < stay, (run, stay)


def test_chase_stops_at_a_tower():
    """2 on a healthy Hero who runs to its tower: the chase stops at tower range (no dive)."""
    from o2.brain import Brain
    from o2.world import World, STRUCT_RANGE
    from o2.geometry import dist
    w = World(waves=False, structures=True, jungle=False)
    pil = next(s for s in w.units.values() if s.kind == "structure" and s.team == "B" and s.skind == "pillar"
               and s.lane == "mid")
    lanes = {}
    vic = w.add_hero("B", "Captain", pos=(176.0, pil.pos[1] - 18.0), slot=0)
    lanes[vic.uid] = "mid"
    att = []
    for i, n in enumerate(["Diplomat", "Sunshine"]):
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


# ---------------- the opening: reactions (Dan, Dec 9) ----------------
def _lab(team_a, team_b, pos_a, pos_b, level=9):
    from o2.brain import Brain
    from o2.world import World, LEVEL_SOULS
    w = World(waves=False, structures=False, jungle=False)
    lanes = {}
    for team, names, ps in (("A", team_a, pos_a), ("B", team_b, pos_b)):
        for i, (n, p) in enumerate(zip(names, ps)):
            u = w.add_hero(team, n, pos=p, slot=i)
            u.souls_earned = float(LEVEL_SOULS[level - 1])
            w._apply_level(u, level, fresh=True)
            w._spend_points(u)
            u.skills["fighting"] = 98                       # always reads the moment, so the test is exact
            u.base = (p[0], 20.0) if team == "A" else (p[0], 420.0)
            lanes[u.uid] = "mid"
    b = Brain(w, lanes)
    w.update_vision(force=True)
    return w, b


def test_defenders_react_on_the_tick_they_are_hit():
    w, b = _lab(["Diplomat"], ["Captain"], [(176.0, 200.0)], [(176.0, 209.0)])
    z = next(u for u in w.units.values() if u.name == "Diplomat")
    k = next(u for u in w.units.values() if u.name == "Captain")
    b.next_decide = 99.0                                     # no regular half-second decision in this window
    w.order_attack(z.uid, k.uid)
    for _ in range(3):
        b.tick()
        w.step()
    calls = [e for e in w.log if e["e"] == "fight_call" and e["team"] == "B"]
    assert calls and calls[0]["t"] <= 0.25, calls[:1]


def test_a_missed_engage_is_punished():
    """Team A's Warden leaps in alone and stuns nobody; Team B turns on him (punish)."""
    from o2.kits import stat
    w, b = _lab(["Warden", "Sunshine"], ["Warden", "Sunshine", "Captain"],
                [(176.0, 170.0), (176.0, 150.0)], [(170.0, 200.0), (176.0, 203.0), (182.0, 200.0)])
    am = next(u for u in w.units.values() if u.name == "Warden" and u.team == "A")
    slot = next(i for i, a in enumerate(am.kit) if a["name"] == "Freight Drop")
    assert w.order_cast(am.uid, slot, point=(176.0, 193.0))   # lands 7-10 m from them: misses (6 m radius)
    for _ in range(30):
        b.tick()
        w.step()
    # Team B turns on him within 1.5 s (as a pick, punish or follow-up) and locks him down; nobody of B is stunned
    calls = [e for e in w.log if e["e"] in ("fight_call", "react") and e["team"] == "B" and e.get("target") == "Warden"]
    assert calls and calls[0]["t"] <= 1.5
    assert any(e["e"] in ("stun", "root") and e["team"] == "A" and e["name"] == "Warden" for e in w.log)
    assert not any(e["e"] == "stun" and e["team"] == "B" for e in w.log)


def test_peel_for_a_locked_down_teammate():
    """Team A's Captain is rooted with Team B's Warden on top of him; Team A's Warden peels: it targets the diver."""
    w, b = _lab(["Captain", "Warden"], ["Warden"], [(176.0, 200.0), (176.0, 192.0)], [(176.0, 203.0)])
    ak = next(u for u in w.units.values() if u.name == "Captain" and u.team == "A")
    bm = next(u for u in w.units.values() if u.name == "Warden" and u.team == "B")
    w.add_status(ak, "root", 1, 2.0)
    w.order_attack(bm.uid, ak.uid)
    for _ in range(5):
        b.tick()
        w.step()
    assert any(e["e"] == "react" and e["team"] == "A" and e["kind"] == "peel" and e["target"] == "Warden"
               for e in w.log)
