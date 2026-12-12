"""Waves per lane (Dec 12): for every trooper that dies in the first O2_MIN minutes (default 30), the lane it walked
(named by the team that is farming it, i.e. the killer side's lane name), the souls it was worth, and who got it:
the lane's farmer, its partner, the jungler, another Hero, or no Hero (troopers / structures).
Usage: o2_waves.py seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter, defaultdict
import o2.world as W
import phase6a

LIMIT = 60.0 * float(os.environ.get("O2_MIN", 30))
PHYS = {"left": "right", "right": "left", "mid": "mid"}
FARMER = {"mid": "Vaelos", "left": "Mara", "right": "Rev"}
PARTNER = {"left": "Grimstag", "right": "Allegro"}
ref = {}
class B2(phase6a.Brain):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); ref["b"] = s
phase6a.Brain = B2
count = defaultdict(Counter); souls = defaultdict(Counter); waves = Counter()

_die = W.World._die
def die(self, v, killer):
    if v.kind == "trooper" and v.alive and self.t < LIMIT:
        lane = PHYS[v.lane]                                  # the farming side's name for this lane
        other = "B" if v.team == "A" else "A"
        worth = W.TROOPER[v.role]["souls"] * (1 + W.TROOPER_SOUL_GROWTH) ** int(self.t // 120)
        if killer is None or killer.kind != "hero":
            who = "no Hero"
        elif killer.name == FARMER[lane]:
            who = "farmer"
        elif killer.name == PARTNER.get(lane):
            who = "partner"
        elif killer.name == "Lilith":
            who = "jungler"
        else:
            who = "other Hero"
        ph = "lane" if self.t < 840 else "after"
        count[lane][who] += 1
        souls[lane][who] += worth
        count[lane + ":" + ph][who] += 1
        souls[lane + ":" + ph][who] += worth
    return _die(self, v, killer)
W.World._die = die

w, b, x = phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=LIMIT / 60, jungle=True, roster="o2")
spawned = Counter()
for e in w.log:
    if e["e"] == "wave_spawn" and e["t"] < LIMIT:
        spawned[e.get("lane")] += 1
print(json.dumps({"count": count, "souls": {k: {a: round(b) for a, b in v.items()} for k, v in souls.items()},
                  "wave_events": dict(spawned)}))
