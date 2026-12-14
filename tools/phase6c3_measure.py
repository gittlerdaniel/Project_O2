"""Phase 6c-3 (a): what does the engine lack that makes holding an ability pay? Six measurements (Dan, Dec 10).

python3 tools/phase6c3_measure.py lab      -> 20 lined-up 6v6 lab fights, nobody opens, everyone uses everything
python3 tools/phase6c3_measure.py game S   -> one 30-minute game (light job rules), seed S; prints JSON
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import defaultdict
from o2.world import World
from o2.brain import Brain
from o2.kits import JOBS

LOCK = ("stun", "root", "knockup")
SKILLSHOT = ("bolt", "orb", "net", "chill_cone", "drain_cone", "spray", "cone_strike", "leap_slam", "kick", "ink")
BACK = ("Caster", "Marksman", "Support")
DIVE = ("Assassin", "Bruiser", "Frontline")
M = defaultdict(float)
HP = {}                    # uid -> list of (t, hp) for the last 2 s
CHASE = {}                 # uid -> time it started retreating (while hurt)


def _d(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _locked_left(w, u):
    return max([s[1] - w.t for k in LOCK for s in u.st.get(k, [])] + [0.0])


_cc = World._apply_cc
def apply_cc(self):                                            # (2) wasted crowd control
    for tgt, kind, value, dur, src, extra in self.cc_q:
        if kind in LOCK and tgt.alive and tgt.kind == "hero":
            left = _locked_left(self, tgt)
            M["cc_secs"] += dur
            M["cc_wasted"] += min(dur, left)
    return _cc(self)
World._apply_cc = apply_cc

_ev = World.event
def event(self, _k, **kw):
    if _k == "cast":                                          # (3) combos: skillshot thrown at a locked target?
        u = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw.get("name")
                  and x.team == kw.get("team")), None)
        a = next((a for a in (u.kit if u else []) if a["name"] == kw.get("ability")), None)
        if a and a["kind"] in SKILLSHOT:
            p = kw.get("point")
            tgt = None
            if kw.get("target"):
                tgt = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw["target"]
                            and x.team != u.team), None)
            elif p:
                foes = [x for x in self.units.values() if x.kind == "hero" and x.alive and x.team != u.team]
                tgt = min(foes, key=lambda x: _d(x.pos, p)) if foes else None
                if tgt is not None and _d(tgt.pos, p) > 3.0:
                    tgt = None
            if tgt is not None:
                M["shots"] += 1
                M["shots_on_locked"] += self.stunned(tgt) or self._has(tgt, "root")
    if _k == "dodge":
        M["dodges"] += 1
    if _k == "hero_death":                                    # (5) chases
        u = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw.get("name")
                  and x.team == kw.get("team")), None)
        M["deaths"] += 1
        if u is not None and u.uid in CHASE:
            M["died_running"] += 1
            M["run_secs"] += self.t - CHASE.pop(u.uid)
    return _ev(self, _k, **kw)
World.event = event

_res = World._resolve
def resolve(self, hit_ok):                                    # (1) burst
    for e in self.dmg_q:
        v, s = e["tgt"], e["src"]
        if v.kind == "hero" and s is not None and s.kind == "hero":
            M["hero_dmg"] += e["amt"]
            lost2 = sum(a for t, a in HP.get(v.uid, []) if t > self.t - 2.0) + e["amt"]
            if lost2 >= 0.20 * v.max_hp:
                M["dmg_in_burst"] += e["amt"]
            HP.setdefault(v.uid, []).append((self.t, e["amt"]))
            HP[v.uid] = [x for x in HP[v.uid] if x[0] > self.t - 2.0]
    return _res(self, hit_ok)
World._resolve = resolve

_tick = Brain.tick
def tick(self):
    w = self.w
    if int(round(w.t * 10)) % 5 == 0:
        heroes = [w.units[u] for u in self.lanes if w.units[u].alive]
        fighting = [h for h in heroes if self.state[h.uid].get("fight")]
        for h in fighting:                                     # (6) clumping
            mates = [m for m in heroes if m.team == h.team and m is not h and self.state[m.uid].get("fight")]
            foes = [f for f in heroes if f.team != h.team]
            M["clump_n"] += 1
            M["mates_6m"] += sum(1 for m in mates if _d(m.pos, h.pos) <= 6.0)
            M["foes_6m"] += sum(1 for f in foes if _d(f.pos, h.pos) <= 6.0)
            if mates:
                cx = sum(m.pos[0] for m in mates + [h]) / (len(mates) + 1)
                cy = sum(m.pos[1] for m in mates + [h]) / (len(mates) + 1)
                M["spread"] += _d(h.pos, (cx, cy)); M["spread_n"] += 1
        for h in heroes:                                       # (4) dives and peel
            if getattr(h, "role", None) not in BACK:
                continue
            divers = [f for f in heroes if f.team != h.team and getattr(f, "role", None) in DIVE
                      and _d(f.pos, h.pos) <= 8.0]
            if not divers:
                continue
            M["dived"] += 0.5
            peelers = [m for m in heroes if m.team == h.team and _d(m.pos, h.pos) <= 15.0]
            ready = any(self._ready(m, i) and "Peel" in (JOBS[m.name][m.kit[i]["name"]][0],) +
                        JOBS[m.name][m.kit[i]["name"]][1] for m in peelers for i in range(len(m.ab or [])))
            M["dived_peel_ready"] += 0.5 if ready else 0.0
        for h in heroes:                                       # (5) chases: started running while hurt
            f = self.state[h.uid].get("fight")
            if f and f["call"] == "retreat" and h.hp < 0.5 * h.max_hp:
                CHASE.setdefault(h.uid, w.t)
            elif h.uid in CHASE and not (f and f["call"] == "retreat"):
                if w.t - CHASE[h.uid] > 3.0:
                    M["survived_running"] += 1
                CHASE.pop(h.uid, None)
    return _tick(self)
Brain.tick = tick


def report():
    g = lambda k: M.get(k, 0.0)
    return {
        "1 burst: share of Hero damage landing while the target loses 20%+ of its health in 2 s":
            round(g("dmg_in_burst") / max(1, g("hero_dmg")), 2),
        "2 wasted lock-down: share of stun/root/knock-up time landing on an already locked target":
            round(g("cc_wasted") / max(1e-9, g("cc_secs")), 2),
        "3 combos: share of skillshots thrown at a locked (undodgeable) target": round(g("shots_on_locked") / max(1, g("shots")), 2),
        "3b dodges per skillshot": round(g("dodges") / max(1, g("shots")), 2),
        "4 dives: back-liner with a diver within 8 m, seconds": g("dived"),
        "4b of those seconds, a teammate within 15 m had a Peel ability ready": round(g("dived_peel_ready") / max(1e-9, g("dived")), 2),
        "5 chases: deaths while running hurt / all deaths": "%d / %d" % (g("died_running"), g("deaths")),
        "5b average seconds from starting to run to dying": round(g("run_secs") / max(1, g("died_running")), 1),
        "5c ran hurt and lived (3 s+)": int(g("survived_running")),
        "6 clumping: teammates within 6 m of a fighting Hero, average": round(g("mates_6m") / max(1, g("clump_n")), 2),
        "6b enemies within 6 m of a fighting Hero, average": round(g("foes_6m") / max(1, g("clump_n")), 2),
        "6c average distance from a fighting Hero to its team's centre, m": round(g("spread") / max(1, g("spread_n")), 1),
    }


if __name__ == "__main__":
    if sys.argv[1] == "lab":
        from fightlab import fight
        six = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]
        for s in range(20):
            HP.clear(); CHASE.clear()
            fight(six, six, seed=s, opener=None, formation=True, secs=40, dump=("A", "B"))
        print(json.dumps(report(), indent=1))
    else:
        from phase6a import run_laning
        run_laning(int(sys.argv[2]), minutes=30, jungle=True)
        print(json.dumps({k: M[k] for k in M}))
