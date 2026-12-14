"""Phase 6c-3 baseline: how the test Heroes use each ability in set-up 6v6 fights (before 6c-3)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import defaultdict
from o2.world import World
from fightlab import fight
rows = defaultdict(lambda: {"n": 0, "hp": 0.0, "near": 0, "first2s": 0, "fail": 0})
orig = World.event
def ev(self, _k, **kw):
    kind = _k
    if kind in ("cast", "cast_fail") and kw.get("name") in NAMES:
        u = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw["name"] and x.team == kw["team"]), None)
        r = rows[(kw["name"], kw.get("ability") or "fail: " + str(kw.get("why")))]
        if kind == "cast_fail":
            r["fail"] += 1
        elif u is not None:
            r["n"] += 1; r["hp"] += u.hp / u.max_hp
            p = kw.get("point") or u.pos
            r["near"] += sum(1 for v in self.units.values() if v.kind == "hero" and v.alive and v.team != u.team
                             and ((v.pos[0]-p[0])**2 + (v.pos[1]-p[1])**2) ** .5 <= 6.0)
            r["first2s"] += self.t - START[0] <= 2.0
    return orig(self, _k, **kw)
World.event = ev
NAMES = {"Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"}; START = [0.0]
six = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]
for s in range(20):
    fight(six, six, seed=s, opener="A", formation=True, secs=40)
print("%-8s %-20s %5s %8s %10s %9s %6s" % ("Hero", "Ability", "casts", "own hp", "enemies<6m", "in 1st 2s", "fails"))
for (h, a), r in sorted(rows.items()):
    n = max(1, r["n"])
    print("%-8s %-20s %5d %7.0f%% %10.2f %8.0f%% %6d" % (h, a, r["n"], 100*r["hp"]/n, r["near"]/n, 100*r["first2s"]/n, r["fail"]))
