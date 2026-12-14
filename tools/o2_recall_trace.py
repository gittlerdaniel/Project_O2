"""Recall trace (Dec 14): every recall, low-health episodes, and early fight burst. Measures only.
Usage: recall_trace.py SEED MINUTES OUT.json"""
import json
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import phase6a
from o2 import brain as B, world as W

seed, mins, out_path = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
recalls, episodes, bursts = [], [], []
st = {"why": {}, "dealt": {}, "low": {}, "fight_start": {}, "pending_burst": [], "in_fight": {}}


def d(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


real_resolve = W.World._resolve


def resolve(self, *a, **k):
    for e in self.dmg_q:
        s = e.get("src")
        if s is not None and s.kind == "hero" and e.get("amt", 0) > 0:
            st["dealt"][s.uid] = self.t
    return real_resolve(self, *a, **k)


W.World._resolve = resolve
real_event = W.World.event


def event(self, *a, **kw):
    if a and a[0] == "recall_why":
        st["why"][(kw["name"], kw["team"], round(self.t, 3))] = kw["why"]
    return real_event(self, *a, **kw)


W.World.event = event
real_recall = W.World.order_recall


def order_recall(self, uid):
    ok = real_recall(self, uid)
    if ok:
        u = self.units[uid]
        foes = [f for f in self.units.values() if f.kind == "hero" and f.alive and f.team != u.team]
        seen = [f for f in foes if self.sees(u.team, f)]
        nearest = min((d(u.pos, f.pos) for f in seen), default=None)
        last_hit = max(u.hero_hits.values(), default=None)
        b = BR[0]
        recalls.append({"t": self.t, "name": u.name, "team": u.team, "uid": uid,
                        "lane": b.lanes.get(uid), "hp": u.hp / u.max_hp,
                        "nearest_seen_foe": nearest,
                        "foes_within_25": sum(1 for f in seen if d(u.pos, f.pos) <= 25),
                        "since_hit_by_hero": (self.t - last_hit) if last_hit is not None else None,
                        "since_fight": (self.t - st["in_fight"][uid]) if uid in st["in_fight"] else None,
                        "done": None, "back": None})
    return ok


W.World.order_recall = order_recall
BR = [None]
real_tick = B.Brain.tick


def tick(self):
    BR[0] = self
    r = real_tick(self)
    w = self.w
    t = w.t
    for uid in self.lanes:
        u = w.units[uid]
        f = (self.state[uid].get("fight") or {}).get("call")
        if f == "fight":
            if uid not in st["fight_start"] or t - st["in_fight"].get(uid, -99) > 5.0:
                st["fight_start"][uid] = t
                st["pending_burst"].append((uid, t, u.hp))
            st["in_fight"][uid] = t
    for item in list(st["pending_burst"]):                 # damage taken in the first 2 s of a fight call
        uid, t0, hp0 = item
        if t >= t0 + 2.0:
            u = w.units[uid]
            taken = sum(x for tt, x in getattr(u, "taken", []) if t0 <= tt <= t0 + 2.0 + 1e-9)
            bursts.append({"name": u.name, "lane": self.lanes.get(uid), "t": t0, "taken_pct": taken / u.max_hp,
                           "hp_at_start": hp0 / u.max_hp, "died_in_2s": not u.alive})
            st["pending_burst"].remove(item)
    if abs(t * 2 - round(t * 2)) < 1e-6:                   # every 0.5 s
        for r_ in recalls:
            u = w.units[r_["uid"]]
            if r_["done"] is None and getattr(u, "recall", None) is None and t > r_["t"]:
                r_["done"] = t if w.at_shop(u) == "base" else -1.0     # -1: cancelled
            if r_["done"] and r_["done"] > 0 and r_["back"] is None and st["dealt"].get(u.uid, -1) > r_["done"]:
                r_["back"] = st["dealt"][u.uid] - r_["t"]
        for uid in self.lanes:                             # low-health episodes out of base
            u = w.units[uid]
            low = u.alive and u.hp < 0.40 * u.max_hp and w.at_shop(u) != "base" and getattr(u, "recall", None) is None
            if low and uid not in st["low"]:
                foes = [x for x in w.units.values() if x.kind == "hero" and x.alive and x.team != u.team
                        and w.sees(u.team, x)]
                near = min((d(u.pos, x.pos) for x in foes), default=None)
                st["low"][uid] = {"name": u.name, "lane": self.lanes.get(uid), "t": t, "hp": u.hp / u.max_hp,
                                  "nearest_seen_foe": near, "outcome": None}
            ep = st["low"].get(uid)
            if ep is not None:
                if not u.alive:
                    ep["outcome"], ep["after"] = "died", t - ep["t"]
                elif getattr(u, "recall", None) is not None or w.at_shop(u) == "base":
                    ep["outcome"], ep["after"] = "went home", t - ep["t"]
                elif u.hp >= 0.60 * u.max_hp:
                    ep["outcome"], ep["after"] = "healed up", t - ep["t"]
                elif t - ep["t"] >= 30.0:
                    ep["outcome"], ep["after"] = "still low 30 s", 30.0
                if ep["outcome"]:
                    episodes.append(ep)
                    del st["low"][uid]
    return r


B.Brain.tick = tick
w, b, x = phase6a.run_laning(seed, 75, 75, minutes=mins, jungle=True, roster="random")
for r_ in recalls:
    r_["why"] = st["why"].get((r_["name"], r_["team"], round(r_["t"], 3)), "low health or other")
json.dump({"seed": seed, "end": w.t, "recalls": recalls, "episodes": episodes, "bursts": bursts},
          open(out_path, "w"))
print("done", seed, len(recalls), len(episodes), len(bursts))
