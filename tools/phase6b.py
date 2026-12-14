"""Phase 6b: a 30-minute game with the jungler and objectives (team plan, contest check, objective calls).

python3 tools/phase6b.py [seed] [minutes]   -> out/phase6b_game.txt
Same pairs face each other in each physical lane (swap_b), every player rated 75.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from phase6a import run_laning, report, TEAM     # noqa: E402
from o2.world import STRAY                       # noqa: E402

OBJ_EVENTS = {"basilisk_spawn": "Basilisks up", "basilisk_down": "Basilisk taken",
              "tithe_spawn": "Tithe up", "tithe_taken": "Tithe taken",
              "manticore_spawn": "Manticore up", "manticore_down": "Manticore taken",
              "tarrasque_spawn": "Tarrasque up", "tarrasque_down": "Tarrasque taken"}


def jungle_share(w, until=None):
    """Each team's own-jungle value spawned, and how much of it each team took (souls). With `until` (s), only
    camps that spawned and kills made before then count (Dan, Dec 14: the jungler's 70% is judged up to 25:00,
    when it joins the late-game group)."""
    out = {}
    for team in ("A", "B"):
        full = 0.0
        for e in w.log:
            if e["e"] == "camp_spawn" and (until is None or e["t"] < until):
                c = next(c for c in w.camps if c["id"] == e["camp"])
                if c["team"] == team:
                    st = STRAY[c["kind"]]
                    full += st["n"] * (st["souls"] + st["grow"] * e["t"] / 60.0)
        took = {}
        for e in w.log:
            if e["e"] == "stray_death" and e.get("team") and e["camp"].startswith(team + "-") and \
                    (until is None or e["t"] < until):
                k = (e["team"], e["by"])
                took[k] = took.get(k, 0.0) + e["souls"]
        out[team] = (full, took)
    return out


def objective_report(w):
    lines = []
    for e in w.log:
        m, sec = divmod(e["t"], 60)
        ts = "%2d:%04.1f" % (m, sec)
        if e["e"] == "team_call":
            lines.append("%s  %s calls %s on %s (strength %s of enemy; %s)" % (
                ts, TEAM[e["team"]], e["call"].upper(), e["objective"], e["ratio"], ", ".join(e["heroes"])))
        elif e["e"] in OBJ_EVENTS:
            who = (" by %s %s" % (TEAM.get(e.get("team"), ""), e.get("by"))) if e.get("by") else ""
            lines.append("%s  %s%s" % (ts, OBJ_EVENTS[e["e"]], who))
        elif e["e"] == "gank":
            lines.append("%s  %s %s ganks %s" % (ts, TEAM[e["team"]], e["name"], e["at"]))
    return lines


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    mins = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    w, b, extra = run_laning(seed, minutes=mins, jungle=True, swap_b=True)
    out = ["Phase 6b game: seed %d, %.0f minutes, every player rated 75, same pairs in the same physical lanes"
           % (seed, mins), "", report(w, b, extra).split("Timeline")[0]]
    out.append("Jungle: own-jungle value spawned, and who took it")
    for team, (full, took) in jungle_share(w).items():
        parts = ", ".join("%s %s %d" % (TEAM[t], n, v) for (t, n), v in sorted(took.items(), key=lambda x: -x[1]))
        out.append("  %s jungle: %d spawned; taken: %s" % (TEAM[team], full, parts))
    out += ["", "Objectives and team calls"] + objective_report(w)
    os.makedirs("out", exist_ok=True)
    open("out/phase6b_game.txt", "w").write("\n".join(out) + "\n")
    print("\n".join(out[:40]))
