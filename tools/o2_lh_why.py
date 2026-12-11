"""Last-hit misses (Dec 11): for every enemy trooper that dies without a Hero's last hit while a laner of the
farming side is alive and within its attack reach + 1 m, why that laner didn't take it:
  mode:<m>        it was doing something else (attacking another target, casting, recalling...)
  busy:<why>      the brain had it on another branch this tick (no last-hit check runs then)
  cooling down    its attack wasn't ready
  rolled a miss   it had already rolled a failed attempt on this trooper (it never retries)
  left to farmer  partner rule
  no attempt      free, attack ready, never rolled: the timing check didn't see the kill coming
Also: attempts and successes per Hero, and last hits taken. Usage: o2_lh_why.py seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter, defaultdict
import o2.world as W
import phase6a
from o2.geometry import dist
from o2.world import DT

LIMIT = 60.0 * float(os.environ.get("O2_MIN", 30))
PHYS = {"left": "right", "right": "left", "mid": "mid"}
ref = {}
class B2(phase6a.Brain):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); ref["b"] = s
phase6a.Brain = B2
why = defaultdict(Counter); killer_kind = defaultdict(Counter)

_die = W.World._die
def die(self, v, killer):
    b = ref.get("b")
    if b and v.kind == "trooper" and v.alive and self.t < LIMIT and not (killer is not None and killer.kind == "hero"):
        for h in self.units.values():
            if h.kind != "hero" or h.team == v.team or not h.alive or b.lanes.get(h.uid) != PHYS[v.lane]:
                continue
            if dist(h.pos, v.pos) > self.eff_range(h) + 1.0:
                continue
            key = b.lanes[h.uid] + ":" + h.name
            st = b.state[h.uid]
            killer_kind[key][killer.kind if killer else "none"] += 1
            if h.mode not in ("idle", "move", "hold"):
                r = "mode:" + str(h.mode)
            elif st.get("busy"):
                r = "busy:" + str(st.get("why"))
            elif h.cd - DT > 1e-9 or not self.can_attack(h):
                r = "cooling down"
            elif v.uid in st["missed"]:
                r = "rolled a miss"
            elif b._leave_to_farmer(h, v):
                r = "left to farmer"
            else:
                r = "no attempt"
            why[key][r] += 1
    return _die(self, v, killer)
W.World._die = die

w, b, x = phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=LIMIT / 60, jungle=True, roster="o2")
out = {"why": {k: dict(v.most_common()) for k, v in why.items()},
       "killer": {k: dict(v) for k, v in killer_kind.items()}, "heroes": {}}
for h in w.units.values():
    if h.kind == "hero" and b.lanes[h.uid] != "jungle":
        s = b.stats[h.uid]
        out["heroes"].setdefault(b.lanes[h.uid] + ":" + h.name, []).append(
            {"tries": s.get("lh_tries", 0), "ok": s.get("lh_ok", 0), "lh": h.last_hits})
print(json.dumps(out))
