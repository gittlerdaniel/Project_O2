"""Ability use for chosen Heroes (Dan, Dec 16): plays the same game as o2_fights_out.py (same seed, same result) and
adds a "casts" block for each Hero named in O2_WATCH who is in the game (Dec 17: default every Hero; was Yago,Rhomir):
  - casts per ability, and how many casts hit at least one enemy Hero within 2.5 s
  - damage per ability split by target: enemy Heroes or minions/monsters, with the number of separate hits on each
  - crowd control put on enemy Heroes, by kind, credited to the ability that Hero cast last
  - ultimates: who they were cast on (name and position), and whether the caster or the target died within 6 s
  - deaths: when, and which abilities were ready at that moment
  - jobs (Dec 17): why each ability was used, as the AI noted it (Engage, Escape, ready, misused, ...), counted
  - locks (Dec 17): per ability, [lock-downs put on enemy Heroes, followed up (a teammate damaged that Hero while it
    was locked or within 0.5 s after), killed (that Hero died while locked or within 3 s after)]
  - react / starts (Dec 18, engine steps 3-5): game-level counts of the group moments picked (peel, punish, follow,
    spent) and of fight calls started by kind (skirmish, pick, lock, spent, ...), each counted once per team and time
  - escapes (Dec 18): every cast of an Escape-tagged ability (primary or secondary job), with the caster's health,
    whether an enemy Hero was within 12 m, the job the AI noted for it, and whether the caster was alive 5 s later;
    summed per ability as "escapes": {ability: {"hurt": [n, alive 5 s], "other": [n, alive 5 s], "jobs": {...}}}
    (hurt = under 50% health with an enemy Hero within 12 m)
  - deaths (Dec 18) also carry "esc_ready" (Escape-tagged abilities ready), "held" (crowd control on the Hero in the
    last 0.5 s: stun, silence, knockup, displace, fear, taunt, tethered, root) and "drop" (seconds since the Hero was
    last at 40%+ health), to tell escapable deaths from ones no escape rule could prevent
It only records; nothing in the game changes. Usage: o2_casts.py seed  (prints JSON)
Through the batch runner: python tools/o2_batch.py --seeds ... --tag ... --tool o2_casts.py"""
import contextlib
import io
import json
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import o2.world as W
from o2.kits import JOBS

WATCH = set(n.strip() for n in os.environ.get("O2_WATCH", "").split(",") if n.strip()) or None   # None: every Hero
HIT_WINDOW = 2.5
REC = {}            # uid -> record
LOCK_KINDS = ("stun", "root", "knockup", "tethered", "fear", "taunt", "leash")
LOCKS = []          # one entry per lock-down put on an enemy Hero by a watched Hero
REACT, STARTS, _SEEN = {}, {}, set()
HELD_KINDS = ("stun", "silence", "knockup", "displace", "fear", "taunt", "tethered", "root")
HELD, LAST_OK = {}, {}   # uid -> [(kind, from, until)]; uid -> last time at 40%+ health


def rec_for(world, u):
    if u is None or getattr(u, "kind", None) != "hero" or (WATCH is not None and u.name not in WATCH):
        return None
    r = REC.get(u.uid)
    if r is None:
        r = REC[u.uid] = {"name": u.name, "team": u.team, "casts": {}, "cast_log": [], "hero_hits": [],
                          "dmg": {}, "cc": {}, "ults": [], "deaths": [], "last_cast": None, "jobs": {},
                          "esc": [], "last_job": {}}
    return r


_event = W.World.event


def event(self, e, **kw):
    if e == "react":
        REACT[kw["kind"]] = REACT.get(kw["kind"], 0) + 1
    if e == "fight_call" and kw.get("call") == "fight":
        key = (kw.get("team"), round(self.t, 2), kw.get("kind"))
        if key not in _SEEN:
            _SEEN.add(key)
            STARTS[kw.get("kind")] = STARTS.get(kw.get("kind"), 0) + 1
    if e == "job" and (WATCH is None or kw.get("name") in WATCH):
        u = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw["name"]
                  and x.team == kw["team"]), None)
        r = rec_for(self, u)
        if r is not None:
            j = r["jobs"].setdefault(kw["ability"], {})
            j[kw["job"]] = j.get(kw["job"], 0) + 1
            r["last_job"].setdefault(kw["ability"], []).append((round(self.t, 2), kw["job"]))
    if e == "cast" and (WATCH is None or kw.get("name") in WATCH):
        u = next((x for x in self.units.values() if x.kind == "hero" and x.name == kw["name"]
                  and x.team == kw["team"]), None)
        r = rec_for(self, u)
        if r is not None:
            a = kw["ability"]
            r["casts"][a] = r["casts"].get(a, 0) + 1
            r["cast_log"].append((round(self.t, 2), a))
            r["last_cast"] = a
            p_, s_ = JOBS.get(u.name, {}).get(a, (None, ()))
            if "Escape" in (p_,) + tuple(s_):
                near = any(x.kind == "hero" and x.alive and x.team != u.team
                           and ((x.pos[0] - u.pos[0]) ** 2 + (x.pos[1] - u.pos[1]) ** 2) ** 0.5 <= 12.0
                           for x in self.units.values())
                r["esc"].append({"t": round(self.t, 2), "ability": a, "hp": u.hp / u.max_hp, "near": near})
            kit = {k["name"]: k for k in u.kit}
            if kit.get(a, {}).get("ult"):
                r["ults"].append({"t": round(self.t, 2), "ability": a, "target": kw.get("target")})
    if e == "hero_death":
        u = self.units.get(kw.get("uid"))
        r = rec_for(self, u)
        if r is not None:
            ready = [u.kit[i]["name"] for i in range(len(u.kit))
                     if u.ab[i]["unlocked"] and ("charges" in u.kit[i] and u.ab[i]["charges"] > 0
                                                 or "charges" not in u.kit[i] and self.t + 1e-9 >= u.ab[i]["cd_until"])]
            esc = [a for a in ready if "Escape" in (lambda p_, s_: (p_,) + tuple(s_))(*JOBS.get(u.name, {}).get(a, (None, ())))]
            held = sorted({k for k, t0, t1 in HELD.get(u.uid, []) if t0 <= self.t and t1 >= self.t - 0.5})
            r["deaths"].append({"t": round(self.t, 2), "ready": ready, "by": kw.get("by"), "esc_ready": esc,
                                "held": held, "drop": round(self.t - LAST_OK.get(u.uid, 0.0), 2)})
        if u is not None:
            for L in LOCKS:
                if L["tgt"] == u.uid and L["t"] <= self.t <= L["until"] + 3.0:
                    L["killed"] = True
        for rr in REC.values():                 # did an ultimate's target die soon after?
            for ul in rr["ults"]:
                if u is not None and u.team != rr["team"] and u.name == ul.get("target") and 0 <= self.t - ul["t"] <= 6.0:
                    ul["target_died"] = True
    return _event(self, e, **kw)


_resolve = W.World._resolve


def resolve(self, hit_ok):
    q = list(self.dmg_q)
    out = _resolve(self, hit_ok)
    for h in self.units.values():
        if h.kind == "hero" and h.alive and h.hp >= 0.4 * h.max_hp:
            LAST_OK[h.uid] = self.t
    for e in q:
        src, v = e.get("src"), e.get("tgt")
        if src is not None and v is not None and "final" in e and getattr(v, "kind", None) == "hero" \
                and getattr(src, "kind", None) == "hero" and e["final"] > 0:
            for L in LOCKS:
                if L["tgt"] == v.uid and src.team == L["team"] and src.uid != L["caster"] \
                        and L["t"] <= self.t <= L["until"] + 0.5:
                    L["followed"] = True
        r = rec_for(self, src)
        if r is None or v is None or v.team == src.team or "final" not in e:
            continue
        a = e.get("ability") or ("basic attack" if e.get("basic") else "other")
        kind = "hero" if v.kind == "hero" else ("structure" if v.kind == "structure" else "minion_monster")
        d = r["dmg"].setdefault(a, {}).setdefault(kind, [0, 0.0])
        d[0] += 1
        d[1] += e["final"]
        if kind == "hero" and a not in ("basic attack", "other"):
            r["hero_hits"].append((round(self.t, 2), a))
    return out


_cc = W.World.cc


def cc(self, tgt, kind, value, dur, src=None, extra=None):
    if tgt is not None and getattr(tgt, "kind", None) == "hero" and kind in HELD_KINDS:
        d_ = float(extra["time"]) if kind == "displace" and extra and "time" in extra else float(dur)
        HELD.setdefault(tgt.uid, []).append((kind, self.t, self.t + d_))
    r = rec_for(self, src)
    if r is not None and tgt is not None and getattr(tgt, "kind", None) == "hero" and tgt.team != src.team:
        a = r["last_cast"] or "?"
        c = r["cc"].setdefault(a, {}).setdefault(kind, [0, 0.0])
        c[0] += 1
        c[1] += float(extra["time"]) if kind == "displace" and extra and "time" in extra else float(dur)
        if kind in LOCK_KINDS and not any(L["caster"] == src.uid and L["tgt"] == tgt.uid and self.t - L["t"] < 0.3
                                          for L in LOCKS):
            LOCKS.append({"team": src.team, "caster": src.uid, "tgt": tgt.uid, "ability": a, "t": self.t,
                          "until": self.t + float(dur), "followed": False, "killed": False})
    return _cc(self, tgt, kind, value, dur, src, extra)


W.World.event, W.World._resolve, W.World.cc = event, resolve, cc

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    runpy.run_path(os.path.join(HERE, "o2_fights_out.py"), run_name="__main__")
text = buf.getvalue().strip().splitlines()
game = json.loads(text[-1])
for line in text[:-1]:
    print(line, file=sys.stderr)

pos = {}
for e in game.get("lineup", []):
    for n, lane, p in e["heroes"]:
        pos[(e["team"], n)] = p
deaths_by = {}                                  # caster deaths, to mark ultimates where the caster died within 6 s
for r in REC.values():
    for d in r["deaths"]:
        deaths_by.setdefault(r["name"] + r["team"], []).append(d["t"])
out = []
for r in REC.values():
    locks = {}
    for L in LOCKS:
        if REC.get(L["caster"]) is r:
            x = locks.setdefault(L["ability"], [0, 0, 0])
            x[0] += 1
            x[1] += L["followed"]
            x[2] += L["killed"]
    r["locks"] = locks
    esc = {}
    for x in r["esc"]:
        alive = not any(0 <= d["t"] - x["t"] <= 5.0 for d in r["deaths"])
        e_ = esc.setdefault(x["ability"], {"hurt": [0, 0], "other": [0, 0], "jobs": {}})
        k = "hurt" if x["hp"] < 0.5 and x["near"] else "other"
        e_[k][0] += 1
        e_[k][1] += int(alive)
        js = [j for tj, j in r["last_job"].get(x["ability"], []) if abs(tj - x["t"]) <= 1.5]
        jk = js[0] if js else "none"      # the AI's note for it, within 1.5 s of the cast
        e_["jobs"][jk] = e_["jobs"].get(jk, 0) + 1
    casts_hit = {}
    for t, a in r["cast_log"]:
        hit = any(a == b and t <= tt <= t + HIT_WINDOW for tt, b in r["hero_hits"])
        casts_hit[a] = casts_hit.get(a, 0) + int(hit)
    foe = "B" if r["team"] == "A" else "A"
    for ul in r["ults"]:
        ul["target_pos"] = pos.get((foe, ul.get("target")))
        ul["caster_died"] = any(0 <= t - ul["t"] <= 6.0 for t in deaths_by.get(r["name"] + r["team"], []))
        ul.setdefault("target_died", False)
    out.append({"name": r["name"], "team": r["team"], "position": pos.get((r["team"], r["name"])),
                "win": game["winner"] == r["team"], "casts": r["casts"], "casts_hit_hero": casts_hit,
                "dmg": {a: {k: [v[0], round(v[1])] for k, v in d.items()} for a, d in r["dmg"].items()},
                "cc": {a: {k: [v[0], round(v[1], 1)] for k, v in d.items()} for a, d in r["cc"].items()},
                "ults": r["ults"], "deaths": r["deaths"], "jobs": r["jobs"], "locks": r["locks"], "escapes": esc})
game["casts"] = out
game["react"], game["starts"] = REACT, STARTS
print(json.dumps(game))
