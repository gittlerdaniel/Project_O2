"""When each structure first drops under 10% / 25% health vs when it falls (or never), and the siege that took it
there. One game, respawn-curve test setting optional. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from phase6a import run_laning
seed, ra, rb, mins = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
under = {}
def on_tick(w, b):
    if int(round(w.t * 10)) % 10:
        return
    for s in w.structs:
        if s.alive:
            f = s.hp / s.max_hp
            for cut in (0.25, 0.10):
                if f < cut:
                    under.setdefault((s.name, cut), w.t)
w, b, x = run_laning(seed, ra, rb, minutes=mins, jungle=True, on_tick=on_tick)
downs = {e["name"]: e["t"] for e in w.log if e["e"] == "structure_down"}
out = []
for s in w.structs:
    if "pillar" in s.name: continue
    u10 = under.get((s.name, 0.10)); u25 = under.get((s.name, 0.25))
    if u25 is None: continue
    out.append({"name": s.name, "under25": round(u25 / 60, 1), "under10": round(u10 / 60, 1) if u10 else None,
                "down": round(downs[s.name] / 60, 1) if s.name in downs else None,
                "hp_end": round(s.hp / s.max_hp, 3) if s.alive else 0})
print(json.dumps({"seed": seed, "structs": out}))
