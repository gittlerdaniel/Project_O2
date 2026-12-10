"""How Heroes recall in full games: why (low health or shopping), whether their wave was pushed when they left,
and how many souls they carried around unspent. Prints JSON for one game."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter
from o2.world import World
from phase6a import run_laning
R = Counter(); carry = []; B = {}
_oc = World.order_recall
def order_recall(self, uid, *a, **k):
    u = self.units[uid]; b = B["b"]; lane = b.lanes.get(uid)
    ok = _oc(self, uid, *a, **k)
    if ok and lane not in (None, "jungle"):
        import inspect
        line = inspect.stack()[1].lineno
        st = b.state[uid]
        why = "low" if st.get("low") else ("shop" if u.souls >= (b._next_cost(u) or 1e9) else "other")
        ets = b._visible_enemies(u, "trooper", 30.0)
        own = [t for t in self.units.values() if t.kind == "trooper" and t.alive and t.team == u.team and t.lane == lane]
        pushed = not ets and bool(own)
        R[(why, "wave pushed" if pushed else "wave not pushed")] += 1
    return ok
World.order_recall = order_recall
def on_tick(w, b):
    B["b"] = b
    if int(round(w.t * 10)) % 50 == 0 and w.t > 60:
        for uid, lane in b.lanes.items():
            u = w.units[uid]
            c = b._next_cost(u)
            if lane != "jungle" and c and u.alive:
                carry.append(u.souls / c)
w, b, x = run_laning(int(sys.argv[1]), minutes=30, jungle=True, on_tick=on_tick)
print(json.dumps({"recalls": {"%s, %s" % k: v for k, v in R.items()},
                  "time_with_item_affordable": round(sum(1 for c in carry if c >= 1.0) / max(1, len(carry)), 2)}))
