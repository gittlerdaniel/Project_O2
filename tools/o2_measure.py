"""Full games with Dan's six O2 Heroes under test scales (env, test settings only - not the engine's numbers):
O2_ITEM_AD, O2_ITEM_SP (item AD and spell power multipliers), O2_CAMP_HP, O2_CAMP_DPS.
Records: kills, teamfights (LCS definition: 5+ Heroes, 2+ a side, 1+ death, ends after 3 s without Hero damage) with
length and deaths, structures lost, jungler level minus laners at 10/20/30 min, winner. Usage: seed minutes. JSON out."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter
import o2.world as W
import o2.items as I
fa, fs = float(os.environ.get("O2_ITEM_AD", 1)), float(os.environ.get("O2_ITEM_SP", 1))
for it in I.ITEMS.values():
    if "ad" in it: it["ad"] = round(it["ad"] * fa)
    if "spirit" in it: it["spirit"] = round(it["spirit"] * fs)
for k in W.STRAY:
    W.STRAY[k]["hp"] *= float(os.environ.get("O2_CAMP_HP", 1)); W.STRAY[k]["dps"] *= float(os.environ.get("O2_CAMP_DPS", 1))
    W.STRAY[k]["souls"] *= float(os.environ.get("O2_CAMP_SOULS", 1)); W.STRAY[k]["grow"] *= float(os.environ.get("O2_CAMP_SOULS", 1))
import o2.brain as B
if os.environ.get("O2_TEMPO"):
    B.TEMPO_HP = float(os.environ["O2_TEMPO"])                # test setting
if os.environ.get('O2_POKE_BACK'):
    B.POKE_BACK_HP = float(os.environ['O2_POKE_BACK'])
for k in W.TROOPER:
    W.TROOPER[k]["souls"] *= float(os.environ.get("O2_TROOPER_SOULS", 1))      # test setting
from phase6a import run_laning
seed, mins = int(sys.argv[1]), float(sys.argv[2])
fights, cur, jg = [], None, []

def close():
    global cur
    c, cur = cur, None
    if c and len(c["h"]) >= 5 and sum(c["d"].values()) >= 1 and min(Counter(c["tm"].values()).get(t, 0) for t in "AB") >= 2:
        fights.append({"t0": round(c["t0"], 1), "len": round(c["last"] - c["t0"], 1), "d": c["d"]})

_res = W.World._resolve
def resolve(self, hit_ok):
    global cur
    for e in self.dmg_q:
        v, s = e["tgt"], e["src"]
        if v.kind == "hero" and s is not None and s.kind == "hero" and v.team != s.team:
            if cur and self.t - cur["last"] > 3.0:
                close()
            if cur is None:
                cur = {"t0": self.t, "last": self.t, "h": set(), "tm": {}, "d": {"A": 0, "B": 0}}
            cur["last"] = self.t
            for h in (v, s):
                cur["h"].add(h.uid); cur["tm"][h.uid] = h.team
    return _res(self, hit_ok)
W.World._resolve = resolve
_ev = W.World.event
def event(self, _k, **kw):
    if _k == "hero_death" and cur:
        cur["d"][kw["team"]] += 1
    return _ev(self, _k, **kw)
W.World.event = event

at15, at30 = {}, {}
def on_tick(w, b):
    if cur and w.t - cur["last"] > 3.0:
        close()
    if not at30 and w.t >= 1800:
        for h in w.units.values():
            if h.kind == "hero":
                at30[h.team + h.name] = round(h.souls_earned)
    if not at15 and w.t >= 900:
        for h in w.units.values():
            if h.kind == "hero":
                at15[h.team + h.name] = {"lh": h.last_hits, "deaths": h.deaths, "souls": round(h.souls_earned)}
    if int(round(w.t * 10)) % 6000 == 0 and w.t > 0:
        for t in "AB":
            hs = [h for h in w.units.values() if h.kind == "hero" and h.team == t]
            j = [h for h in hs if b.lanes[h.uid] == "jungle"][0]
            jg.append((round(w.t / 60), round(j.level - sum(h.level for h in hs if h is not j) / 5, 1)))

w, b, x = run_laning(seed, 75, 75, minutes=mins, jungle=True, roster="o2", on_tick=on_tick)
close()
hs = [h for h in w.units.values() if h.kind == "hero"]
print(json.dumps({"seed": seed, "winner": w.winner, "end": round(w.t / 60, 1), "kills": sum(h.kills for h in hs),
                  "fights": fights, "downs": [(round(e["t"] / 60, 1), e["name"]) for e in w.log if e["e"] == "structure_down"],
                  "jg": jg, "levels": sorted(h.level for h in hs),
                  "souls": {h.team + h.name: round(h.souls_earned) for h in hs},
                  "items": {h.team + h.name: len(h.items) for h in hs}, "at15": at15, "at30": at30,
                  "tempo": sum(1 for e in w.log if e["e"] == "recall_why" and e["why"] == "tempo"),
                  "objectives": [(round(e["t"] / 60, 1), e["e"], e.get("team")) for e in w.log
                                 if e["e"] in ("manticore_down", "tarrasque_down", "tarrasque_taken")],
                  "kills_by_team": {t: sum(h.kills for h in hs if h.team == t) for t in "AB"},
                  "souls_by_team": {t: round(sum(h.souls_earned for h in hs if h.team == t)) for t in "AB"}}))
