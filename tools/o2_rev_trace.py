"""Rev trace (Dec 11): one game, Team A's Rev, every second from 10:00 to 20:00: where she is along her lane, how far
the nearest enemy trooper of her lane is, which brain branch decided, her mode, health, souls, and what she is
targeting. Also every enemy trooper death in her lane in that window, with who got it and what she was doing.
Usage: o2_rev_trace.py seed [hero] [team]. Writes JSON lines to stdout: {"tick":...} and {"death":...}."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import o2.world as W
import phase6a
from o2.geometry import dist

HERO = sys.argv[2] if len(sys.argv) > 2 else "Rev"
TEAM = sys.argv[3] if len(sys.argv) > 3 else "A"
T0, T1 = 600.0, 1200.0
PHYS = {"left": "right", "right": "left", "mid": "mid"}
ref = {}
class B2(phase6a.Brain):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); ref["b"] = s
phase6a.Brain = B2
out = []

def me(w):
    return next(h for h in w.units.values() if h.kind == "hero" and h.name == HERO and h.team == TEAM)

def snap(w, b, h):
    st = b.state[h.uid]
    lane = b.lanes[h.uid]
    path = w.map.lane_paths[h.team][lane]
    ets = [t for t in w.units.values() if t.kind == "trooper" and t.alive and t.team != h.team
           and PHYS[t.lane] == lane and t.progress >= 0]
    d = min((dist(h.pos, t.pos) for t in ets), default=None)
    tgt = w.units.get(h.target) if h.target is not None else None
    job = next((k for k in ("task", "fight", "roam", "siege", "defend") if st.get(k)), None)
    return {"t": round(w.t), "alive": h.alive, "s": round(b._lane_s(h, path), 1) if h.alive else None,
            "wave_d": None if d is None else round(d, 1), "why": st.get("why"), "mode": h.mode,
            "job": job if job != "task" else "task:" + str(st["task"].get("key")),
            "hp": round(h.hp / h.max_hp, 2), "souls": round(h.souls), "lh": h.last_hits,
            "tgt": None if tgt is None else tgt.kind + ":" + tgt.name, "low": bool(st.get("low")),
            "losing": bool(st.get("losing"))}

_die = W.World._die
def die(self, v, killer):
    b = ref.get("b")
    if b and v.kind == "trooper" and v.alive and T0 <= self.t < T1:
        h = me(self)
        if v.team != h.team and PHYS[v.lane] == b.lanes[h.uid]:
            out.append({"death": round(self.t, 1), "by": killer.name if killer else None,
                        "by_kind": killer.kind if killer else None, "rev_d": round(dist(h.pos, v.pos), 1) if h.alive else None,
                        "rev": snap(self, b, h)})
    return _die(self, v, killer)
W.World._die = die

def on_tick(w, b):
    if not (T0 <= w.t < T1) or int(round(w.t * 10)) % 10:
        return
    out.append({"tick": snap(w, b, me(w))})

phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=T1 / 60, jungle=True, roster="o2", on_tick=on_tick)
for o in out:
    print(json.dumps(o))
