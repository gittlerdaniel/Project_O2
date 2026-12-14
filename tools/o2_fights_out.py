"""Fight outcomes (Dec 12): one full game (cap 50 min); Hero deaths are grouped into fights - a death joins the
current fight if it comes within 12 s of the fight's last death and within 40 m of any death in it. For each fight:
start minute, deaths per team, total; and for each Manticore and Tarrasque taken, Heroes of each team within 40 m
(contested = 1+ defender there) and the Manticore team calls. Usage: o2_fights_out.py seed. Prints JSON."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phase6a
from o2.geometry import dist

import o2.world as W
deaths, objs, calls = [], [], []
item_use, item_buy = {}, {}                           # Dec 13: item actives pressed and items bought
buys = []                                             # Dec 13: (minute, Hero, item, items held after the buy)
_event = W.World.event
def event(self, e, **kw):
    if e in ("manticore_down", "tarrasque_down"):          # Dec 12: who was there when it fell (contest rate)
        p = self.map.objectives["manticore" if e == "manticore_down" else "centre"]
        hs = [h for h in self.units.values() if h.kind == "hero" and h.alive]
        objs.append({"kind": e.split("_")[0], "t": round(self.t / 60, 2), "team": kw.get("team"),
                     "near": {tm: sum(1 for h in hs if h.team == tm and dist(h.pos, p) <= 40.0) for tm in "AB"},
                     "alive": {tm: sum(1 for h in hs if h.team == tm) for tm in "AB"}})
    if e == "team_call" and kw.get("objective") == "manticore":
        calls.append({"t": round(self.t / 60, 2), "team": kw["team"], "call": kw["call"], "ratio": kw.get("ratio"),
                      "heroes": len(kw.get("heroes", []))})
    if e == "item_active":
        item_use[kw["item"]] = item_use.get(kw["item"], 0) + 1
    if e == "buy":
        item_buy[kw["item"]] = item_buy.get(kw["item"], 0) + 1
        buys.append((round(self.t / 60, 2), kw["name"], kw["item"], len(self.units[next(
            u for u, x in self.units.items() if x.kind == "hero" and x.name == kw["name"] and x.team == kw["team"])].items)))
    if e == "hero_death":
        u = self.units[kw["uid"]]
        deaths.append((self.t, tuple(u.pos), u.team))
    return _event(self, e, **kw)
W.World.event = event
if os.environ.get("O2_NO_MANTICORE"):                      # test: no Manticore at all (side-bias trace, Dec 12)
    W.MANTICORE["first"] = 1e9
LINEUP = os.environ.get("O2_LINEUP", "random")        # Dan, Dec 13: random Heroes per position; "o2" = the fixed six
def _ganks(w):
    """Dan, Dec 14: each gank the jungler starts (a new target), and what came of it within GANK_WINDOW s:
    the target died with the jungler as killer or assister ('takedown'), the target died without the jungler
    ('died, no credit'), the jungler died, or nothing."""
    GANK_WINDOW = 15.0
    deaths = [e for e in w.log if e.get("e") == "hero_death"]
    out = []
    for g in (e for e in w.log if e.get("e") == "gank"):
        foe_team = "B" if g["team"] == "A" else "A"
        later = [d for d in deaths if g["t"] < d["t"] <= g["t"] + GANK_WINDOW]
        tdie = next((d for d in later if d["name"] == g["at"] and d["team"] == foe_team), None)
        jdie = next((d for d in later if d["name"] == g["name"] and d["team"] == g["team"]), None)
        took = tdie is not None and (tdie.get("killer") == g["name"] or g["name"] in tdie.get("assists", []))
        out.append({"t": round(g["t"] / 60, 2), "team": g["team"], "jungler": g["name"], "target": g["at"],
                    "result": "takedown" if took else "died, no credit" if tdie else "nothing",
                    "jungler_died": jdie is not None})
    return out


w, b, x = phase6a.run_laning(int(sys.argv[1]), 75, 75, minutes=50, jungle=True, roster=LINEUP,
                             swap_b=bool(os.environ.get("O2_SWAP_B")))
fights = []
for t, p, team in sorted(deaths, key=lambda d: d[0]):
    f = fights[-1] if fights else None
    if f and t - f["last"] <= 12.0 and any(dist(p, q) <= 40.0 for q in f["pos"]):
        f["last"] = t; f["pos"].append(p); f[team] += 1
    else:
        fights.append({"t": round(t / 60, 1), "last": t, "pos": [p], "A": int(team == "A"), "B": int(team == "B")})
for o in objs:              # contested = 1+ defender within 40 m when it fell, or a defender died within 50 m of it in
    foe = "B" if o["team"] == "A" else "A"      # the 60 s before (they fought for it and lost)
    p = w.map.objectives["manticore" if o["kind"] == "manticore" else "centre"]
    o["died_there"] = sum(1 for t, q, tm in deaths if tm == foe and o["t"] * 60 - 60 <= t <= o["t"] * 60 + 0.1
                          and dist(q, p) <= 50.0)
    o["contested"] = o["near"][foe] >= 1 or o["died_there"] >= 1
print(json.dumps({"winner": w.winner, "end": round(w.t / 60, 1),
                  "fights": [{"t": f["t"], "A": f["A"], "B": f["B"]} for f in fights],
                  "objectives": objs, "manticore_calls": calls, "item_use": item_use, "item_buy": item_buy,
                  "buys": buys, "lineup": [e for e in w.log if e.get("e") == "lineup"],
                  "heroes": [{"team": h.team, "name": h.name, "k": h.kills, "d": h.deaths, "a": h.assists,
                              "souls": round(h.souls_earned), "hero_dmg": round(sum(v for (uid, ab, kind), v in
                                                                                   w.dmg_stats.items()
                                                                                   if uid == h.uid and kind == "hero"))}
                             for h in w.units.values() if h.kind == "hero"],
                  "ganks": _ganks(w),
                  "flamewakes": [{"team": e["team"], "t": e["t"]} for e in w.log if e.get("e") == "flamewake"],
                  "ult_casts": [{"team": e["team"], "name": e["name"], "ability": e["ability"], "t": e["t"]}
                                for e in w.log if e.get("e") == "cast" and e.get("tier") is not None
                                and any(h.name == e["name"] and h.kind == "hero" and h.kit and h.kit[3]["name"] == e["ability"]
                                        for h in w.units.values())]}))
