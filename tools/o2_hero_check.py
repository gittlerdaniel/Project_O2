"""Hero check game (Dec 14; the Ability Build Plan's 20-minute check that every move gets used).

Plays one random-lineup game with HERO forced into Team A at POSITION (replacing Team A's Hero there; if Team B
rolled HERO, Team B's is swapped for another Hero of that position, so there is no mirror), then prints how often
each of HERO's moves was cast, its damage to Heroes, minions and monsters, and its K/D/A.

Usage: python tools/o2_hero_check.py HERO POSITION [SEED=37] [MINUTES=20]
   e.g. python tools/o2_hero_check.py Uma Tank
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import phase6a                     # noqa: E402
import o2.draft as draft           # noqa: E402

hero, pos = sys.argv[1], sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 37
minutes = float(sys.argv[4]) if len(sys.argv) > 4 else 20.0
_roll = draft.roll_game


def forced(s):
    g = _roll(s)
    la, fa = g["A"]
    if any(n == hero and p == pos for n, l, p in la):
        return _no_mirror(g)                       # Team A already rolled HERO at POSITION: play it as rolled
    if any(n == hero for n, l, p in la):           # Team A rolled HERO elsewhere: swap it for another Hero there
        j = next(k for k, (n, _, _) in enumerate(la) if n == hero)
        spare = [n for n in draft.pools()[la[j][2]] if n != hero and n not in {x for x, _, _ in la}
                 and n not in {x for x, _, _ in g["B"][0]}]
        old = la[j][0]
        la = [(spare[0], l, p) if k == j else (n, l, p) for k, (n, l, p) in enumerate(la)]
        fa = {spare[0] if n == old else n for n in fa}
    i = next((k for k, (n, l, p) in enumerate(la) if p == pos), None)
    if i is None:
        raise SystemExit("Team A's lineup has no %s slot this seed (it rolls Tank or Support as its flex)" % pos)
    old = la[i][0]
    la = [(hero, l, p) if k == i else (n, l, p) for k, (n, l, p) in enumerate(la)]
    fa = {hero if n == old else n for n in fa}
    return _no_mirror({"A": (la, fa), "B": g["B"]})


def _no_mirror(g):
    la, fa = g["A"]
    lb, fb = g["B"]
    taken = {n for n, _, _ in la}
    if hero in {n for n, _, _ in lb}:
        j = next(k for k, (n, _, _) in enumerate(lb) if n == hero)
        spare = [n for n in draft.pools()[lb[j][2]] if n not in taken and n not in {x for x, _, _ in lb}]
        lb = [(spare[0], l, p) if k == j else (n, l, p) for k, (n, l, p) in enumerate(lb)]
        fb = {spare[0] if n == hero else n for n in fb}
    return {"A": (la, fa), "B": (lb, fb)}


draft.roll_game = forced
w, b, x = phase6a.run_laning(seed, 75, 75, minutes=minutes, jungle=True, roster="random")
u = next(h for h in w.units.values() if h.kind == "hero" and h.team == "A" and h.name == hero)
casts = {}
for e in w.log:
    if e["e"] == "cast" and e.get("team") == "A" and e.get("name") == hero:
        casts[e["ability"]] = casts.get(e["ability"], 0) + 1
print("%s (%s), seed %d, %.0f minutes; lineups A %s | B %s" % (
    hero, pos, seed, minutes, [n for n, _, _ in forced(seed)["A"][0]], [n for n, _, _ in forced(seed)["B"][0]]))
print("K/D/A %d/%d/%d, souls %d, level %d" % (u.kills, u.deaths, u.assists, u.souls_earned, u.level))
for a in u.kit:
    dmg = {k: round(v) for (uid, ab, k), v in w.dmg_stats.items() if uid == u.uid and ab == a["name"]}
    print("  %-18s casts %3d   damage %s%s" % (a["name"], casts.get(a["name"], 0), dmg or "-",
                                             "   (passive)" if a.get("passive") else ""))
evs = {}
for e in w.log:
    if e.get("name") == hero and e.get("team") == "A" and e["e"] not in ("cast",):
        evs[e["e"]] = evs.get(e["e"], 0) + 1
print("  events: %s" % ", ".join("%s %d" % kv for kv in sorted(evs.items()) if kv[0] in (
    "hoofquake", "bull_rush", "stampede", "stampede_hit", "wall_slam", "skip_stone", "tune", "choir", "nymphs")))
