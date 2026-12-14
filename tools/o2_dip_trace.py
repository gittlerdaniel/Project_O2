"""Low-health dip trace (Dec 14): replays the laning game test_mirrored_laning_game_basics plays (seed 0, 10 minutes)
and, for every dip under the low line that is not followed by a recall or death within 20 s, prints the Hero's
health, mode and flask charges every second from 2 s before the dip to 30 s after, plus its flask, recall and death
events. Usage: python tools/o2_dip_trace.py [seed]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from phase6a import run_laning  # noqa: E402

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
samples = {}


def on_tick(w, b):
    if abs(w.t * 10 - round(w.t * 10)) < 1e-6 and int(round(w.t * 10)) % 10 == 0:
        for uid in b.lanes:
            u = w.units[uid]
            samples.setdefault(uid, []).append((round(w.t, 1), u.hp / u.max_hp if u.max_hp else 0.0, u.mode,
                                                getattr(u, "flask_charges", 0), u.alive))


w, b, extra = run_laning(seed=seed, on_tick=on_tick)
EVENTS = ("item_active", "recall_start", "recall_done", "hero_death", "respawn")
bad = 0
for uid, t in extra["low"]:
    u = w.units[uid]
    nxt = [e for e in w.log if e["t"] >= t - 0.05 and e.get("team") == u.team and e.get("name") == u.name
           and e["e"] in ("recall_start", "hero_death")]
    if nxt and nxt[0]["t"] - t <= 20.0:
        continue
    bad += 1
    print("=== %s (team %s) dipped under the low line at %.1f s; next recall/death: %s" %
          (u.name, u.team, t, ("%.1f s (%s)" % (nxt[0]["t"], nxt[0]["e"])) if nxt else "none"))
    print("   time  health  mode      flask")
    for (tt, hp, mode, fl, alive) in samples.get(uid, []):
        if t - 2 <= tt <= t + 30:
            print("  %5.1f  %5.1f%%  %-8s  %d%s" % (tt, hp * 100, mode, fl, "" if alive else "  (dead)"))
    for e in w.log:
        if t - 2 <= e["t"] <= t + 30 and e.get("name") == u.name and e.get("team") == u.team and e["e"] in EVENTS:
            print("  event %.1f s: %s %s" % (e["t"], e["e"], e.get("item", "")))
print("dips not followed by a recall or death within 20 s: %d" % bad)
