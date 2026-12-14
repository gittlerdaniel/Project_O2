"""Does a souls lead win teamfights? For one full game (Team A rated RA, Team B RB), every teamfight (2021 LCS
definition, same as phase6c3_fights_len: 5+ Heroes, 2+ a side, 1+ death, ends after 3 s without Hero damage)
with both teams' souls earned and levels going in, and the deaths on each side. Also how many structures each team
took in the 60 s after the fight. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter
from o2.world import World
from phase6a import run_laning

seed, ra, rb = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
minutes = float(sys.argv[4]) if len(sys.argv) > 4 else 40
fights, cur = [], None


def snap(w):
    hs = [u for u in w.units.values() if u.kind == "hero"]
    return {t: {"souls": round(sum(u.souls_earned for u in hs if u.team == t)),
                "levels": sum(u.level for u in hs if u.team == t),
                "alive": sum(1 for u in hs if u.team == t and u.alive)} for t in "AB"}


def close():
    global cur
    c = cur
    cur = None
    if c and len(c["heroes"]) >= 5 and sum(c["deaths"].values()) >= 1 and \
            min(Counter(c["teams"].values()).get(t, 0) for t in "AB") >= 2:
        fights.append({"t0": round(c["t0"], 1), "len": round(c["last"] - c["t0"], 1), "in": c["in"],
                       "deaths": c["deaths"], "n": dict(Counter(c["teams"].values()))})


_res = World._resolve
def resolve(self, hit_ok):
    global cur
    for e in self.dmg_q:
        v, s = e["tgt"], e["src"]
        if v.kind == "hero" and s is not None and s.kind == "hero" and v.team != s.team:
            if cur and self.t - cur["last"] > 3.0:
                close()
            if cur is None:
                cur = {"t0": self.t, "last": self.t, "heroes": set(), "teams": {}, "deaths": {"A": 0, "B": 0},
                       "in": snap(self)}
            cur["last"] = self.t
            for h in (v, s):
                cur["heroes"].add(h.uid); cur["teams"][h.uid] = h.team
    return _res(self, hit_ok)
World._resolve = resolve

_ev = World.event
downs = []
def event(self, _k, **kw):
    if _k == "hero_death" and cur:
        cur["deaths"][kw["team"]] += 1
    if _k == "structure_down":
        downs.append((self.t, kw.get("team"), kw.get("name")))
    return _ev(self, _k, **kw)
World.event = event


def on_tick(w, b):
    if cur and w.t - cur["last"] > 3.0:
        close()


w, b, x = run_laning(seed, ra, rb, minutes=minutes, jungle=True, on_tick=on_tick)
close()
for f in fights:                      # structures lost by each team in the 60 s after the fight ended
    end = f["t0"] + f["len"]
    f["lost_after"] = dict(Counter(t for (tt, t, _) in downs if end <= tt <= end + 60))
L = w.log
press = [e for e in L if e["e"] == "siege_start" and e.get("press")]
pend = {}
for e in L:
    if e["e"] == "siege_end":
        pend.setdefault(e["why"], 0); pend[e["why"]] += 1
objs = [(round(e["t"] / 60, 1), e["e"], e.get("team")) for e in L if e["e"] in ("tarrasque_down", "manticore_down", "tarrasque_spawn")]
closers = [{"t": round(e["t"] / 60, 1), "team": e["team"], "target": e["target"], "n": len(e["heroes"]),
            "took": any(d[2] == e["target"] and e["t"] <= d[0] <= e["t"] + 150 for d in downs),
            "why": sorted({x["why"] for x in L if x["e"] == "siege_end" and x["team"] == e["team"] and
                           x["target"] == e["target"] and e["t"] <= x["t"] <= e["t"] + 150})}
           for e in L if e["e"] == "siege_start" and e.get("closer")]
print(json.dumps({"closers": closers, "objs": objs, "press": [{"t": round(e["t"] / 60, 1), "team": e["team"], "target": e["target"],
                             "n": len(e["heroes"]), "window": e["window"]} for e in press],
                  "siege_ends": pend, "downs": [(round(t / 60, 1), team, n) for t, team, n in downs],
                  "seed": seed, "ra": ra, "rb": rb, "winner": w.winner, "end": round(w.t / 60, 1),
                  "fights": fights, "final": snap(w)}))
