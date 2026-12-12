"""Fight outcomes (Dec 12): one full game (cap 50 min); Hero deaths are grouped into fights - a death joins the
current fight if it comes within 12 s of the fight's last death and within 40 m of any death in it. For each fight:
start minute, deaths per team, total. Usage: o2_fights_out.py seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phase6a
from o2.geometry import dist

import o2.world as W
deaths = []
_event = W.World.event
def event(self, e, **kw):
    if e == "hero_death":
        u = self.units[kw["uid"]]
        deaths.append((self.t, tuple(u.pos), u.team))
    return _event(self, e, **kw)
W.World.event = event
w, b, x = phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=50, jungle=True, roster="o2")
fights = []
for t, p, team in sorted(deaths, key=lambda d: d[0]):
    f = fights[-1] if fights else None
    if f and t - f["last"] <= 12.0 and any(dist(p, q) <= 40.0 for q in f["pos"]):
        f["last"] = t; f["pos"].append(p); f[team] += 1
    else:
        fights.append({"t": round(t / 60, 1), "last": t, "pos": [p], "A": int(team == "A"), "B": int(team == "B")})
print(json.dumps({"winner": w.winner, "end": round(w.t / 60, 1),
                  "fights": [{"t": f["t"], "A": f["A"], "B": f["B"]} for f in fights]}))
