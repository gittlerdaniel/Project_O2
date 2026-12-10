"""How much fight power a souls lead buys: every 4 min, each team's souls earned, levels, and full-health power
(sum over Heroes of full-health EHP x DPS, the brain's own fight-strength formula). One game; prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from phase6a import run_laning
seed, ra, rb, mins = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
out = []
def on_tick(w, b):
    if int(round(w.t * 10)) % 2400:
        return
    row = {"min": round(w.t / 60)}
    for t in "AB":
        hs = [u for u in w.units.values() if u.kind == "hero" and u.team == t]
        p = 0.0
        for h in hs:
            hp0 = h.hp; h.hp = h.max_hp
            p += b._ehp(h) * b._dps(h); h.hp = hp0
        row[t] = {"souls": round(sum(h.souls_earned for h in hs)), "lv": sum(h.level for h in hs), "power": round(p)}
    out.append(row)
run_laning(seed, ra, rb, minutes=mins, jungle=True, on_tick=on_tick)
print(json.dumps(out))
