"""Phase 6c-3: job rules vs use-everything in full 30-minute mirrored games (one team each; sides swapped half way)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from phase6a import run_laning
seed = int(sys.argv[1]); dump = sys.argv[2]          # the team that uses everything
def on_tick(w, b):
    if not getattr(b, "dump_teams", None):
        b.dump_teams = {dump}
w, b, x = run_laning(seed, minutes=30, jungle=True, on_tick=on_tick)
hs = [u for u in w.units.values() if u.kind == "hero"]
jobs = "B" if dump == "A" else "A"
s = {t: round(sum(u.souls_earned for u in hs if u.team == t)) for t in "AB"}
k = {t: sum(u.kills for u in hs if u.team == t) for t in "AB"}
obj = {t: sum(1 for e in w.log if e["e"] in ("manticore_down", "tarrasque_down") and e.get("team") == t) for t in "AB"}
print(json.dumps({"seed": seed, "jobs_team": jobs, "jobs_ahead": s[jobs] > s[dump], "souls": s, "kills": k,
                  "big_objectives": obj}))
