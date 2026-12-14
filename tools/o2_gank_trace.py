"""Gank trace (Dec 14): why ganks succeed or fail. Measures only. Usage: o2_gank_trace.py SEED MINUTES OUT.json

At each gank start: distance to the target, the target's health, our laners near it, the target's distance to its
own nearest structure, whether it is slowed or held. Over the next 15 s: how close the jungler got, whether the
jungler and the laners hit the target, whether the target reached its structure, recalled, died or got away,
whether the jungler gave up (switched target), and whether the jungler died."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import phase6a
from o2 import brain as B, world as W

seed, mins, out_path = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
WINDOW = 15.0
ganks, open_ = [], []


def d(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def own_struct_dist(w, v):
    s = [x for x in w.units.values() if x.kind == "structure" and x.alive and x.team == v.team]
    return min((d(x.pos, v.pos) for x in s), default=None)


real_event = W.World.event


def event(self, *a, **kw):
    r = real_event(self, *a, **kw)
    if a and a[0] == "gank":
        j, t = self.units[kw["uid"]], self.units[kw["at_uid"]]
        mates = [m for m in self.units.values() if m.kind == "hero" and m.alive and m.team == j.team and m is not j]
        g = {"t": self.t, "jungler": j.name, "team": j.team, "target": t.name, "juid": j.uid, "tuid": t.uid,
             "start_dist": d(j.pos, t.pos), "target_hp": t.hp / t.max_hp, "jungler_hp": j.hp / j.max_hp,
             "laners_within_15": sum(1 for m in mates if d(m.pos, t.pos) <= 15),
             "nearest_laner": min((d(m.pos, t.pos) for m in mates), default=None),
             "target_to_own_structure": own_struct_dist(self, t),
             "target_held": bool(self._has(t, "slow") or self.stunned(t) or self._has(t, "root")),
             "min_dist": d(j.pos, t.pos), "jungler_hit": False, "laner_hit": False, "reached_structure": False,
             "recalled": False, "target_died": False, "jungler_died": False, "gave_up_at": None,
             "hp_lost_by_target": 0.0, "end_dist": None, "hp0": t.hp}
        ganks.append(g)
        open_.append(g)
    return r


W.World.event = event
real_tick = B.Brain.tick


def tick(self):
    r = real_tick(self)
    w = self.w
    for g in list(open_):
        j, t = w.units[g["juid"]], w.units[g["tuid"]]
        g["min_dist"] = min(g["min_dist"], d(j.pos, t.pos))
        if t.hero_hits.get(j.uid, -1) >= g["t"]:
            g["jungler_hit"] = True
        if any(w.units[k].team == j.team and k != j.uid and tt >= g["t"] for k, tt in t.hero_hits.items()
               if k in w.units):
            g["laner_hit"] = True
        sd = own_struct_dist(w, t)
        if sd is not None and sd <= 14.0:
            g["reached_structure"] = True
        if getattr(t, "recall", None) is not None:
            g["recalled"] = True
        if not t.alive:
            g["target_died"] = True
        if not j.alive:
            g["jungler_died"] = True
        if g["gave_up_at"] is None and j.alive and j.target != t.uid and w.t > g["t"] + 0.2:
            g["gave_up_at"] = w.t - g["t"]
        if w.t >= g["t"] + WINDOW or (not t.alive and not j.alive):
            g["end_dist"] = d(j.pos, t.pos)
            g["hp_lost_by_target"] = max(0.0, (g["hp0"] - t.hp) / t.max_hp) if t.alive else g["hp0"] / t.max_hp
            open_.remove(g)
    return r


B.Brain.tick = tick
w, b, x = phase6a.run_laning(seed, 75, 75, minutes=mins, jungle=True, roster="random")
for g in ganks:
    g.pop("hp0", None)
json.dump({"seed": seed, "end": w.t, "ganks": ganks}, open(out_path, "w"))
print("done", seed, len(ganks))
