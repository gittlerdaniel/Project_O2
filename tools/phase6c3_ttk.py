"""How long a Hero lives once it starts taking Hero damage (time to kill), in full games. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from o2.world import World
from phase6a import run_laning
first, last, ttk = {}, {}, []
_res = World._resolve
def resolve(self, hit_ok):
    for e in self.dmg_q:
        v, s = e["tgt"], e["src"]
        if v.kind == "hero" and s is not None and s.kind == "hero":
            if v.uid not in last or self.t - last[v.uid] > 5.0:
                first[v.uid] = self.t                      # a new fight for this Hero
            last[v.uid] = self.t
    return _res(self, hit_ok)
World._resolve = resolve
_ev = World.event
def event(self, _k, **kw):
    if _k == "hero_death":
        u = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw.get("name") and x.team == kw.get("team")), None)
        if u is not None and u.uid in first and self.t - last.get(u.uid, -99) < 1.0:
            ttk.append((round(self.t - first[u.uid], 1), round(self.t / 60, 1), u.name))
            first.pop(u.uid, None); last.pop(u.uid, None)
    return _ev(self, _k, **kw)
World.event = event
run_laning(int(sys.argv[1]), minutes=30, jungle=True)
print(json.dumps(ttk))
