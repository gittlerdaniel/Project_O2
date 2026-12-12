"""Lane suspects (Dec 11). For Dan's six (camps at the test setting), first 15 min, sampled each second for every
side and mid laner:
 1. where it is: dead / at base or recalling / on a task, fight, roam, siege or defence / clearing a camp /
    in lane - and if in lane, its distance to the nearest enemy trooper of its own lane (the wave it farms);
 2. trooper deaths in its lane: last-hit by it or its partner / died with it within attack range + 3 m but someone
    else got the kill (and whether its attack was ready) / died with it farther away;
 3. the walk: metres and seconds from its fountain to where its lane's waves meet (median trooper death spot).
Usage: o2_lanes.py seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter, defaultdict
import statistics as S
import o2.world as W
# (Dec 11) the camp changes are in the engine now; no test scaling here
import o2.brain as _B2
if os.environ.get('O2_BEHIND_MELEE'):
    _B2.BEHIND["melee"] = float(os.environ['O2_BEHIND_MELEE'])
if os.environ.get('O2_POKE_BACK'):
    _B2.POKE_BACK_HP = float(os.environ['O2_POKE_BACK'])
import phase6a
from o2.geometry import dist
LIMIT = 60.0 * float(os.environ.get("O2_MIN", 15))
src = defaultdict(Counter)                                         # souls by where they came from (caller and line)
_give = W.World._give
def give(self, h, value, **kw):
    f = sys._getframe(1)
    src[h.name][f"{f.f_code.co_name}:{f.f_lineno}"] += value
    src[h.name + ("|lane" if self.t < 840 else "|after")][f"{f.f_code.co_name}:{f.f_lineno}"] += value
    return _give(self, h, value, **kw)
W.World._give = give
PHYS = {"left": "right", "right": "left", "mid": "mid"}
ref = {}
class B2(phase6a.Brain):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); ref["b"] = s
phase6a.Brain = B2
why = defaultdict(Counter); away_at = defaultdict(Counter); where = defaultdict(Counter); gaps = defaultdict(list); deaths = defaultdict(Counter); spots = defaultdict(list)
_die = W.World._die
def die(self, v, killer):
    b = ref.get("b")
    if b and v.kind == "trooper" and v.alive and self.t < LIMIT:
        lane = PHYS[v.lane]                                         # the lane name for the team that farms it
        spots[(v.team, v.lane)].append(v.pos)
        for h in self.units.values():
            if h.kind == "hero" and h.team != v.team and b.lanes.get(h.uid) == lane and h.alive:
                key = b.lanes[h.uid] + ":" + h.name
                if killer is h:
                    deaths[key]["last-hit by it"] += 1
                elif killer is not None and killer.kind == "hero" and killer.team == h.team:
                    deaths[key]["partner's last hit"] += 1
                elif dist(h.pos, v.pos) <= self.eff_range(h) + 3.0:
                    deaths[key]["in reach, attack ready" if h.cd <= 0.1 else "in reach, mid-attack"] += 1
                else:
                    deaths[key]["out of reach"] += 1
    return _die(self, v, killer)
W.World._die = die
stack_s = Counter(); dens_by = Counter()
_down = W.World._monster_down
def monster_down(self, v, killer):
    if v.role == "copperhead" and self.t < LIMIT:
        b = ref.get("b")
        dens_by[("jungler" if b and killer is not None and b.lanes.get(killer.uid) == "jungle" else
                 "laner" if killer is not None and killer.kind == "hero" else "other")] += 1
    return _down(self, v, killer)
W.World._monster_down = monster_down
def on_tick(w, b):
    if w.t >= LIMIT or int(round(w.t * 10)) % 10:
        return
    for h in w.units.values():
        if h.kind == "hero" and h.alive and h.stacks:
            stack_s[h.team] += h.stacks
    for h in w.units.values():
        if h.kind != "hero" or b.lanes[h.uid] == "jungle":
            continue
        key, st = b.lanes[h.uid] + ":" + h.name, b.state[h.uid]
        if not h.alive:
            s = "dead"
        elif h.mode == "recall" or w.at_shop(h) == "base":
            s = "base/recall"
        elif any(st.get(k) for k in ("task", "fight", "roam", "siege", "defend")):
            k = next(k for k in ("task", "fight", "roam", "siege", "defend") if st.get(k))
            s = "job:" + k + (":" + str(st["task"].get("key", "?"))[:12] if k == "task" else "")
        elif h.mode == "camp":
            s = "lane camp"
        else:
            ts = [t for t in w.units.values() if t.kind == "trooper" and t.alive and t.team != h.team
                  and PHYS[t.lane] == b.lanes[h.uid]]
            d = min((dist(h.pos, t.pos) for t in ts), default=None)
            if d is None:
                s = "in lane, no enemy wave"
            else:
                gaps[key].append(d)
                s = "at the wave" if d <= w.eff_range(h) + 3.0 else "near (<=25 m)" if d <= 25 else "far (>25 m)"
        where[key][s] += 1
        if s != "at the wave":                                       # what the brain was doing while off the wave
            r = st.get("why") or ("attack/poke" if h.alive else "dead")
            if r == "lane" and s.startswith("far"):
                fr, en = b._front(h, b.lanes[h.uid]), b._enemy_front(h, b.lanes[h.uid])
                r = "lane far: " + ("no own wave" if fr is None else "enemy wave unseen" if en is None else
                                    "enemy wave behind own front" if en <= fr else "gap %d m" % (min(4, int((en - fr) // 25)) * 25))
            why[key][r] += 1
        else:
            away_at[key][st.get("why") or "attack/poke"] += 1
w, b, x = phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=LIMIT / 60, jungle=True, roster="o2", on_tick=on_tick,
                              swap_b=bool(os.environ.get("O2_SWAP_B")))
walk = {}
for h in w.units.values():
    if h.kind == "hero" and b.lanes[h.uid] != "jungle" and h.team == "A":
        sp = spots.get(("B", {"left": "right", "right": "left", "mid": "mid"}[b.lanes[h.uid]]), [])
        if sp:
            mid = (S.median(p[0] for p in sp), S.median(p[1] for p in sp))
            path = w._path(h, h.base, mid)
            L = sum(dist(path[i], path[i + 1]) for i in range(len(path) - 1)) if path and len(path) > 1 else dist(h.base, mid)
            walk[b.lanes[h.uid] + ":" + h.name] = {"m": round(L), "s": round(L / h.speed)}
lv = {}
for h in w.units.values():
    if h.kind == "hero":
        lv.setdefault(h.name, []).append(h.level)
print(json.dumps({"stack_s": dict(stack_s), "dens_by": dict(dens_by), "levels": lv, "souls_src": {k: {a: round(b) for a, b in v.most_common()} for k, v in src.items()},
                  "why_off_wave": {k: dict(v.most_common()) for k, v in why.items()},
                  "why_at_wave": {k: dict(v.most_common()) for k, v in away_at.items()}, "where": {k: dict(v) for k, v in where.items()},
                  "gap_median": {k: round(S.median(v), 1) for k, v in gaps.items()},
                  "deaths": {k: dict(v) for k, v in deaths.items()}, "walk": walk}))
