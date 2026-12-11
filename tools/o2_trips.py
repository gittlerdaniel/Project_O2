"""Trips home (Dec 11): every completed recall per Hero, by the brain rule that ordered it (shop, hurt/tempo, reset
before an objective, low health, shop after walking out of the wave), plus deaths (a respawn is also a trip back).
For each trip: health share when it started, seconds spent at base before leaving, and souls spent there.
Usage: o2_trips.py seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter, defaultdict
import o2.world as W
import phase6a
from o2.geometry import dist

LIMIT = 60.0 * float(os.environ.get("O2_MIN", 30))
pending = {}                    # uid -> (reason, hp share, t)
trips = defaultdict(list)       # "lane:name" -> [{"why", "hp", "base_s", "spent"}]
deaths = Counter(); death_list = defaultdict(list)
ref = {}
class B2(phase6a.Brain):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); ref["b"] = s
phase6a.Brain = B2

_order = W.World.order_recall
def order_recall(self, uid):
    ok = _order(self, uid)
    if ok and self.t < LIMIT:
        f = sys._getframe(1)
        fn = os.path.basename(f.f_code.co_filename)
        if fn == "brain.py" and "why" in f.f_locals and f.f_locals.get("why"):
            why = f.f_locals["why"]
            if f.f_code.co_name == "_decide" and "waited" in f.f_locals and f.f_locals.get("ets"):
                why = "shop (walked out of the wave)"
        elif fn == "brain.py":
            why = "low health"
        else:
            why = "jungle: " + f.f_code.co_name
        u = self.units[uid]
        pending[uid] = (why, u.hp / u.max_hp, self.t, u.souls)
    return ok
W.World.order_recall = order_recall

at_base = {}                    # uid -> (t arrived, souls on arrival, why)
_event = W.World.event
def event(self, e, **kw):
    b = ref.get("b")
    if b and self.t < LIMIT:
        if e == "recall_done" and kw["uid"] in pending:
            why, hp, t0, souls = pending.pop(kw["uid"])
            at_base[kw["uid"]] = (self.t, self.units[kw["uid"]].souls, why, hp)
        elif e == "recall_cancel":
            pending.pop(kw["uid"], None)
        elif e == "hero_death":
            u = self.units[kw["uid"]]
            if b.lanes.get(u.uid) != "jungle":
                deaths[b.lanes[u.uid] + ":" + u.name] += 1
                death_list[b.lanes[u.uid] + ":" + u.name].append(
                    {"t": round(self.t), "respawn": round(kw.get("respawn_at", self.t) - self.t, 1),
                     "paid": round(sum((kw.get("paid") or {}).values()))})
    return _event(self, e, **kw)
W.World.event = event

def on_tick(w, b):
    if w.t >= LIMIT:
        return
    for uid, (t0, souls0, why, hp) in list(at_base.items()):
        u = w.units[uid]
        if not u.alive or dist(u.pos, u.base) > W.BASE_HEAL_RADIUS:
            trips[b.lanes[uid] + ":" + u.name].append({"why": why, "hp": round(hp, 2), "base_s": round(w.t - t0, 1),
                                                       "t": round(t0),
                                                       "spent": round(max(0.0, souls0 - u.souls))})
            del at_base[uid]

phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=LIMIT / 60, jungle=True, roster="o2", on_tick=on_tick)
print(json.dumps({"trips": trips, "deaths": dict(deaths), "death_list": death_list}))
