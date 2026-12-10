"""Siege and defence record for one game (Team A rated RA, Team B RB): every siege's start strength, how it ended
and how low the structure got; every defence episode and whether the structure stood. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from phase6a import run_laning
seed, ra, rb = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
low = {}
def on_tick(w, b):
    if int(round(w.t * 10)) % 10:
        return
    for s in w.structs:
        if s.alive:
            low[s.name] = min(low.get(s.name, 1.0), s.hp / s.max_hp)
w, b, x = run_laning(seed, ra, rb, minutes=50, jungle=True, on_tick=on_tick)
L = w.log
sieges = []
open_ = {}
for e in L:
    if e["e"] == "siege_start":
        open_[(e["team"], e["target"])] = {"team": e["team"], "target": e["target"], "t": round(e["t"] / 60, 1),
                                          "ratio": e["ratio"], "n": len(e["heroes"])}
    elif e["e"] == "siege_end":
        k = (e["team"], e["target"])
        if k in open_ and "why" not in open_[k]:
            open_[k].update(why=e["why"], struct_hp=e["struct_hp"])
            sieges.append(open_.pop(k))
defs = []
last = {}
for e in L:
    if e["e"] == "defend":
        k = (e["team"], e["target"])
        if k not in last or e["t"] - last[k]["t_last"] > 10:
            if k in last:
                defs.append(last[k])
            last[k] = {"team": e["team"], "target": e["target"], "t0": e["t"], "t_last": e["t"], "ratio": e["ratio"]}
        last[k]["t_last"] = e["t"]
defs += list(last.values())
downs = {e["name"]: e["t"] for e in L if e["e"] == "structure_down"}
for d in defs:
    d["stood"] = not (d["target"] in downs and d["t0"] <= downs[d["target"]] <= d["t_last"] + 15)
hs = [u for u in w.units.values() if u.kind == "hero"]
print(json.dumps({"seed": seed, "winner": w.winner, "sieges": sieges,
                  "defences": [{k: (round(v / 60, 1) if k in ("t0", "t_last") else v) for k, v in d.items()} for d in defs],
                  "downs": {k: round(v / 60, 1) for k, v in downs.items()}, "lowest": {k: round(v, 2) for k, v in low.items()},
                  "souls": {t: round(sum(u.souls_earned for u in hs if u.team == t)) for t in "AB"}}))
