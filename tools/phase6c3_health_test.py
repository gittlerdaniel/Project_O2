"""Numbers or decisions? Same games with every Hero's health (and health per level) multiplied by MULT.
Measures fight length, focused time to kill, kills, deaths while running, and the lab opener effect.
python3 tools/phase6c3_health_test.py game SEED MULT | lab MULT"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from o2.world import World
mode = sys.argv[1]; mult = float(sys.argv[-1])
_init = World.__init__
_done = set()
def init(self, *a, **k):
    _init(self, *a, **k)
    for d in self.heroes_data.values():           # scale each data record once, even if it is shared
        if isinstance(d, dict) and "health" in d and id(d) not in _done:
            d["health"] = d["health"] * mult
            d["health_per_level"] = d["health_per_level"] * mult
            _done.add(id(d))
World.__init__ = init
if mode == "lab":
    from phase6c3_fights import run
    SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]
    a = run("A", ("A", "B"), n=20); n_ = run(None, ("A", "B"), n=20)
    print(json.dumps({"opener_A": a[:3], "nobody": n_[:3]}))
else:
    import phase6c3_fights_len as F               # runs one game with its measuring hooks
