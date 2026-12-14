"""Jungler check: for each team's jungler, every camp it cleared (time from first hit to clear, health lost), its level
and souls against the laners' average at 5/10/15/20 min. Usage: o2_jungle.py seed roster(test|o2) [minutes].
Prints JSON. Camp numbers can be scaled with env O2_CAMP_HP / O2_CAMP_DPS (test settings only)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import o2.world as W
for k in W.STRAY:
    W.STRAY[k]["hp"] *= float(os.environ.get("O2_CAMP_HP", 1)); W.STRAY[k]["dps"] *= float(os.environ.get("O2_CAMP_DPS", 1))
from phase6a import run_laning
seed, roster = int(sys.argv[1]), sys.argv[2]
mins = float(sys.argv[3]) if len(sys.argv) > 3 else 20
snaps = []
def on_tick(w, b):
    if int(round(w.t * 10)) % 3000 == 0 and w.t > 0:
        row = {"min": round(w.t / 60)}
        for t in "AB":
            hs = [h for h in w.units.values() if h.kind == "hero" and h.team == t]
            jg = [h for h in hs if b.lanes[h.uid] == "jungle"][0]
            lan = [h for h in hs if h is not jg]
            row[t] = {"jg_lv": jg.level, "lane_lv": round(sum(h.level for h in lan) / len(lan), 1),
                      "jg_souls": round(jg.souls_earned), "lane_souls": round(sum(h.souls_earned for h in lan) / len(lan)),
                      "jg_deaths": jg.deaths}
        snaps.append(row)
w, b, x = run_laning(seed, 75, 75, minutes=mins, jungle=True, roster="dummies" if roster == "test" else "o2", on_tick=on_tick)
clears, start = [], {}
kinds = {c["id"]: c["kind"] for c in w.camps}
for e in w.log:
    if e["e"] == "order_clear_camp" and b.lanes.get(e["uid"]) == "jungle":
        start.setdefault(e["camp"], e["t"])
    elif e["e"] == "camp_cleared" and e["camp"] in start:
        clears.append({"kind": kinds[e["camp"]], "secs": round(e["t"] - start.pop(e["camp"]), 1),
                       "at": round(e["t"] / 60, 1)})
print(json.dumps({"seed": seed, "roster": roster, "snaps": snaps, "clears": clears}))
