"""Fight starts (Dec 12): one full game (cap 50 min). Hero-on-Hero damage is grouped into fights (a hit joins a
fight if it comes within 6 s of the fight's last hit and within 40 m of any hit in it). For each fight: start
minute, who on each side was within 30 m of the first hit, who joined later and how many seconds after the start,
who was alive within 60 m at the start but never hit or got hit, and deaths per side. Usage: o2_fight_starts.py
seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phase6a
from o2.geometry import dist
import o2.world as W

hits, deaths, snaps = [], [], {}
_deal = W.World.deal
def deal(self, src, tgt, amount, dtype, *a, **k):
    if src is not None and tgt is not None and getattr(src, "kind", None) == "hero" and tgt.kind == "hero" \
            and src.team != tgt.team and amount > 0:
        hits.append((self.t, src.name + src.team, tgt.name + tgt.team, tuple(tgt.pos)))
        key = round(self.t, 1)
        if key not in snaps:
            snaps[key] = {h.name + h.team: (tuple(h.pos), h.alive, h.team) for h in self.units.values() if h.kind == "hero"}
    return _deal(self, src, tgt, amount, dtype, *a, **k)
W.World.deal = deal
_event = W.World.event
def event(self, e, **kw):
    if e == "hero_death":
        u = self.units[kw["uid"]]
        deaths.append((self.t, u.name + u.team, tuple(u.pos)))
    return _event(self, e, **kw)
W.World.event = event

w, b, x = phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=50, jungle=True, roster="o2")
fights = []
for t, s, v, p in hits:
    f = fights[-1] if fights else None
    if f and t - f["last"] <= 6.0 and any(dist(p, q) <= 40.0 for q in f["pos"][-30:]):
        f["last"] = t; f["pos"].append(p)
        for n in (s, v):
            f["first"].setdefault(n, t)
    else:
        fights.append({"t0": t, "last": t, "pos": [p], "first": {s: t, v: t}, "snap": snaps[round(t, 1)]})
out = []
for f in fights:
    p0 = f["pos"][0]
    snap = f["snap"]
    near30 = {n for n, (q, alive, tm) in snap.items() if alive and dist(q, p0) <= 30.0}
    near60 = {n for n, (q, alive, tm) in snap.items() if alive and dist(q, p0) <= 60.0}
    joined = {n: round(t - f["t0"], 1) for n, t in f["first"].items() if n not in near30}
    idle = sorted(n for n in near60 if n not in f["first"])
    d = [n for t, n, q in deaths if f["t0"] - 0.1 <= t <= f["last"] + 2.0 and any(dist(q, z) <= 45.0 for z in f["pos"])]
    out.append({"t": round(f["t0"] / 60, 2), "len": round(f["last"] - f["t0"], 1),
                "start": {tm: sorted(n for n in near30 if n.endswith(tm)) for tm in "AB"},
                "joined": joined, "idle": idle,
                "deaths": {tm: sum(1 for n in d if n.endswith(tm)) for tm in "AB"},
                "fighters": {tm: sum(1 for n in f["first"] if n.endswith(tm)) for tm in "AB"}})
print(json.dumps({"winner": w.winner, "end": round(w.t / 60, 1), "fights": out}))
