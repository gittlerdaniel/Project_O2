"""Fight length the way the 2021 LCS study counted it (5+ Heroes involved, 2+ a side, 1+ death; from the first Hero
damage until 3 s without Hero damage), time to kill by Hero when focused (2+ enemies hit it in the last 3 s), and
how mid spends its first 10 minutes. Prints JSON for one 30-minute game."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import Counter
from o2.world import World
from phase6a import run_laning
fights, cur = [], None
hits = {}                        # victim uid -> list of (t, attacker uid)
start = {}                       # victim uid -> time it was first focused (2+ attackers within 3 s)
ttk = []
mid = Counter()


def close(t):
    global cur
    if cur and len(cur["heroes"]) >= 5 and min(Counter(cur["teams"].values()).values()) >= 2 and \
            len(cur["teams"]) and cur["deaths"] >= 1 and len(set(cur["teams"].values())) == 2:
        fights.append(round(cur["last"] - cur["t0"], 1))
    cur = None


_res = World._resolve
def resolve(self, hit_ok):
    global cur
    for e in self.dmg_q:
        v, s = e["tgt"], e["src"]
        if v.kind == "hero" and s is not None and s.kind == "hero":
            if cur and self.t - cur["last"] > 3.0:
                close(self.t)
            if cur is None:
                cur = {"t0": self.t, "last": self.t, "heroes": set(), "teams": {}, "deaths": 0}
            cur["last"] = self.t
            for h in (v, s):
                cur["heroes"].add(h.uid); cur["teams"][h.uid] = h.team
            L = [x for x in hits.get(v.uid, []) if x[0] > self.t - 3.0] + [(self.t, s.uid)]
            hits[v.uid] = L
            if len({a for _, a in L}) >= 2 and v.uid not in start:
                start[v.uid] = self.t
    return _res(self, hit_ok)
World._resolve = resolve
_ev = World.event
def event(self, _k, **kw):
    if _k == "hero_death":
        if cur:
            cur["deaths"] += 1
        uid = kw.get("uid")
        if uid in start:
            ttk.append((kw.get("name"), round(self.t - start.pop(uid), 1)))
        hits.pop(uid, None)
    return _ev(self, _k, **kw)
World.event = event


def on_tick(w, b):
    for uid, t in list(start.items()):          # focus over: no hits for 3 s
        if not [x for x in hits.get(uid, []) if x[0] > w.t - 3.0]:
            start.pop(uid, None)
    if w.t <= 600 and int(round(w.t * 10)) % 5 == 0:
        for uid, lane in b.lanes.items():
            u = w.units[uid]
            if lane != "mid" or u.team != "A":
                continue
            st = b.state[uid]
            if not u.alive: k = "dead"
            elif u.mode == "recall" or w.at_shop(u) == "base": k = "base or recall"
            elif st.get("fight"): k = "fight"
            elif st.get("task"): k = "objective"
            elif st.get("roam"): k = "roam"
            elif st.get("losing"): k = "lane (playing safe)"
            else: k = "lane"
            mid[k] += 0.5
run_ = {}
_tk = on_tick
def on_tick2(w, b):
    _tk(w, b)
    for uid in b.lanes:
        h = w.units[uid]; f = b.state[uid].get("fight")
        if h.alive and f and f["call"] == "retreat" and h.hp < 0.5 * h.max_hp:
            run_.setdefault(uid, w.t)
        elif uid in run_ and not (f and f["call"] == "retreat"):
            run_.pop(uid, None)
_ev2 = World.event
running_deaths = [0, 0]
def event2(self, _k, **kw):
    if _k == "hero_death":
        running_deaths[1] += 1
        if kw.get("uid") in run_:
            running_deaths[0] += 1
            run_.pop(kw.get("uid"), None)
    return _ev2(self, _k, **kw)
World.event = event2
seed = int(sys.argv[2]) if sys.argv[1] == "game" else int(sys.argv[1])
w, b, x = run_laning(seed, minutes=30, jungle=True, on_tick=on_tick2)
close(w.t)
k = next(u for u in w.units.values() if u.kind == "hero" and u.team == "A" and u.name == "Captain")
print(json.dumps({"fights": fights, "ttk": ttk, "mid_time": dict(mid), "captain_lh": k.last_hits,
                  "running_deaths": running_deaths}))
