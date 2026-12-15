"""Hero check game (Dec 14; the Ability Build Plan's 20-minute check that every move gets used).

Plays one random-lineup game with HERO forced into Team A at POSITION (replacing Team A's Hero there; if Team B
rolled HERO, Team B's is swapped for another Hero of that position, so there is no mirror), then prints how often
each of HERO's moves was cast, its damage to Heroes, minions and monsters, and its K/D/A.

Usage: python tools/o2_hero_check.py HERO POSITION [SEEDS=37] [MINUTES=20] [jt]
   jt: also a jungle trace (Dec 15; measures only): once a second, for each jungler, how far the best gank chance
       got through the gank rules (teamplan._gank_target) and what the jungler was doing
   e.g. python tools/o2_hero_check.py Uma Tank
        python tools/o2_hero_check.py Elowen SDC 41-44     (one line per game, then the averages)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import phase6a                     # noqa: E402
import o2.draft as draft           # noqa: E402

hero, pos = sys.argv[1], sys.argv[2]
_sd = sys.argv[3] if len(sys.argv) > 3 else "37"
SEEDS = list(range(int(_sd.split("-")[0]), int(_sd.split("-")[1]) + 1)) if "-" in _sd else [int(_sd)]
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
EV = ("hoofquake", "bull_rush", "stampede", "stampede_hit", "wall_slam", "skip_stone", "tune", "choir", "nymphs",
      "swing_hook", "swing_miss", "swing", "dismount", "swing_end", "hogtie", "ricochet", "cannonade", "cannonade_hit",
      "minds_eye", "phase_shot", "pact", "door", "door_cancel", "door_arrive",
      "scatter", "carve", "flight", "flight_end", "crescent",
      "gank", "gank_follow", "camp_hop")


TRACE = len(sys.argv) > 5 and sys.argv[5] == "jt"
STAGES = ("no enemy Hero seen within 70 m", "only under their tower", "too far (50 m; 70 m under 30%)",
          "healthy, not fighting our laner, not held", "no laner of ours within 15 m", "gankable")


def jungle_trace(w, b, out):
    """Once a second: each jungler's best gank stage (the furthest any enemy Hero gets through the rules, in
    _gank_target's order) and what it was doing."""
    if int(round(w.t * 10)) % 10:
        return
    from o2 import teamplan as T
    for j in w.units.values():
        if j.kind != "hero" or b.lanes.get(j.uid) != "jungle":
            continue
        rec = out.setdefault(j.team, {"name": j.name, "stage": {}, "doing": {}, "gankable_doing": {}})
        if not j.alive:
            rec["doing"]["dead"] = rec["doing"].get("dead", 0) + 1
            continue
        allies = [w.units[x] for x in b.lanes if w.units[x].team == j.team and w.units[x].alive
                  and b.lanes[x] != "jungle"]
        best = 0
        for f in b._visible_enemies(j, "hero", T.GANK_RANGE_LOW):
            st = 1
            if not b._under_enemy_tower(j.team, f.pos):
                st = 2
                if T._d(j.pos, f.pos) <= (T.GANK_RANGE_LOW if f.hp < T.GANK_LOW_HP * f.max_hp else T.GANK_RANGE):
                    st = 3
                    weak = f.hp < T.GANK_HP * f.max_hp
                    fighting = any(f.hero_hits.get(a.uid, -1e9) >= w.t - T.GANK_FIGHTING for a in allies)
                    held = bool(w._has(f, "slow") or w.stunned(f) or w._has(f, "root"))
                    if weak or fighting or (b._own_half(j.team, f.pos) and (held or fighting)):
                        st = 4
                        if any(T._d(a.pos, f.pos) <= T.GANK_HELP for a in allies):
                            st = 5
            best = max(best, st)
        rec["stage"][STAGES[best]] = rec["stage"].get(STAGES[best], 0) + 1
        sb = b.state[j.uid]
        doing = ("recall" if j.mode == "recall" else "flying" if getattr(j, "flight", None) else
                 "ganking" if sb.get("gank") else "fight call" if sb.get("fight") else
                 "camp" if j.mode == "camp" else j.mode)
        rec["doing"][doing] = rec["doing"].get(doing, 0) + 1
        if best == 5:
            rec["gankable_doing"][doing] = rec["gankable_doing"].get(doing, 0) + 1


def play(seed):
    jt = {}
    w, b, x = phase6a.run_laning(seed, 75, 75, minutes=minutes, jungle=True, roster="random",
                                 on_tick=(lambda w, b: jungle_trace(w, b, jt)) if TRACE else None)
    u = next(h for h in w.units.values() if h.kind == "hero" and h.team == "A" and h.name == hero)
    opp = next((h for h in w.units.values() if h.kind == "hero" and h.team == "B" and
                getattr(h, "position", None) == pos), None)
    casts = {}
    for e in w.log:
        if e["e"] == "cast" and e.get("team") == "A" and e.get("name") == hero:
            casts[e["ability"]] = casts.get(e["ability"], 0) + 1
    dmg = {a["name"]: {k: round(v) for (uid, ab, k), v in w.dmg_stats.items() if uid == u.uid and ab == a["name"]}
           for a in u.kit}
    evs = {}
    for e in w.log:
        if e.get("name") == hero and e.get("team") == "A" and e["e"] in EV:
            key = e["e"] + (":" + e["on"] if e["e"] == "swing_hook" else ":" + e["why"] if e["e"] in ("swing_end", "door_cancel", "flight_end")
                            else "")
            evs[key] = evs.get(key, 0) + 1
    return {"seed": seed, "A": [n for n, _, _ in forced(seed)["A"][0]], "B": [n for n, _, _ in forced(seed)["B"][0]],
            "k": u.kills, "d": u.deaths, "a": u.assists, "souls": round(u.souls_earned), "level": u.level,
            "opp": opp.name if opp else None, "opp_souls": round(opp.souls_earned) if opp else None,
            "opp_level": opp.level if opp else None, "casts": casts, "dmg": dmg, "evs": evs, "kit": u.kit,
            "swing_why": dict(getattr(w, "swing_why", {})),
            "ganks": sum(1 for e in w.log if e["e"] == "gank" and e.get("name") == hero and e.get("team") == "A"),
            "opp_ganks": sum(1 for e in w.log if e["e"] == "gank" and opp is not None and e.get("name") == opp.name
                             and e.get("team") == "B"),
            "jt": jt}


games = [play(s) for s in SEEDS]
if TRACE:
    for g in games:
        for team in ("A", "B"):
            r = g["jt"].get(team)
            if not r:
                continue
            print("jungle trace seed %d, %s (team %s), seconds:" % (g["seed"], r["name"], team))
            print("   best gank chance: %s" % ", ".join("%s %d" % (k, r["stage"].get(k, 0)) for k in STAGES))
            print("   doing: %s" % ", ".join("%s %d" % kv for kv in sorted(r["doing"].items(), key=lambda kv: -kv[1])))
            print("   doing when gankable: %s" % (", ".join("%s %d" % kv for kv in sorted(
                r["gankable_doing"].items(), key=lambda kv: -kv[1])) or "-"))
for g in games:
    if len(games) == 1:
        print("%s (%s), seed %d, %.0f minutes; lineups A %s | B %s" % (hero, pos, g["seed"], minutes, g["A"], g["B"]))
        print("K/D/A %d/%d/%d, souls %d, level %d" % (g["k"], g["d"], g["a"], g["souls"], g["level"]))
        for a in g["kit"]:
            print("  %-18s casts %3d   damage %s%s" % (a["name"], g["casts"].get(a["name"], 0), g["dmg"][a["name"]] or "-",
                                                     "   (passive)" if a.get("passive") else ""))
        print("  events: %s" % ", ".join("%s %d" % kv for kv in sorted(g["evs"].items())))
        if g.get("swing_why") and hero == "Zhari":             # the tally counts Zhari's checks, whoever is checked
            print("  swing checks (decision passes with an enemy Hero within 16 m): %s" %
                  ", ".join("%s %d" % kv for kv in sorted(g["swing_why"].items())))
    else:
        print("seed %d: K/D/A %d/%d/%d, souls %d, level %d | lane opponent %s: souls %s, level %s | casts %s%s" % (
            g["seed"], g["k"], g["d"], g["a"], g["souls"], g["level"], g["opp"], g["opp_souls"], g["opp_level"],
            ", ".join("%s %d" % (a["name"], g["casts"].get(a["name"], 0)) for a in g["kit"]),
            " | ganks %d (opponent %d)" % (g["ganks"], g["opp_ganks"]) if pos == "Jungle" else ""))
if len(games) > 1:
    n = len(games)
    avg = lambda k: sum(g[k] for g in games) / n
    opp = [g for g in games if g["opp_souls"] is not None]
    print("%s (%s), %d games, %.0f min: avg K/D/A %.1f/%.1f/%.1f, souls %.0f, level %.1f | lane opponents: souls %.0f, "
          "level %.1f" % (hero, pos, n, minutes, avg("k"), avg("d"), avg("a"), avg("souls"), avg("level"),
                          sum(g["opp_souls"] for g in opp) / max(1, len(opp)),
                          sum(g["opp_level"] for g in opp) / max(1, len(opp))))
