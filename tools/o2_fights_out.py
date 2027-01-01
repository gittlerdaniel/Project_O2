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
    if e == "structure_down" and kw.get("by"):                  # Squire4Hire (Dec 15): taken while alone?
        k = next((h for h in self.units.values() if h.kind == "hero" and h.name == kw["by"] and h.team != kw["team"]),
                 None)
        if k is not None:
            alone = not any(h.kind == "hero" and h.alive and h.team == k.team and h is not k
                            and dist(h.pos, k.pos) <= SPLIT_ALONE for h in self.units.values())
            SQ["struct_alone"][k.uid] = SQ["struct_alone"].get(k.uid, 0) + int(alone)
    return _event(self, e, **kw)
W.World.event = event
if os.environ.get("O2_NO_MANTICORE"):                      # test: no Manticore at all (side-bias trace, Dec 12)
    W.MANTICORE["first"] = 1e9
# Squire4Hire identity signals (Dec 15; Dan: "judge this yourself"). Logging only.
SPLIT_ALONE = 40.0       # m: no allied Hero this close = alone
SPLIT_LANE = 25.0        # m: ... while within this of a lane path on the enemy half = split-pushing
ENGAGE_WINDOW = 6.0      # s after an engage ultimate that its team's kills count
COMEBACK_X = None        # souls; Dan, Dec 15: picked later from completed games
SPLIT_FROM = 840.0       # s: split-pushing counts after the laning phase (14:00), when laners leave their lanes
SQ = {"split_secs": {}, "struct_alone": {}}


TOWER_SNAPS = (600.0, 840.0)   # Dec 22 (Dan: "is there 0 tower damage before 14:00?"): structure health at 10 and 14 min


def _split_tick(w, b):
    """Once a second from 14:00: Heroes alone (no ally within 40 m) on the enemy half, within 25 m of a lane path."""
    if int(round(w.t * 10)) % 10:
        return
    for ts in TOWER_SNAPS:
        if ts <= w.t < ts + 1.0 and ts not in SQ.setdefault("tower_hp", {}):
            SQ["tower_hp"][ts] = {s.name: round(s.hp / s.max_hp, 3) if s.alive else 0.0
                                  for s in w.units.values() if s.kind == "structure"}
    if w.t < SPLIT_FROM:
        return
    # Dec 23: each push, the most of its Heroes at the building (30 m) at once, and whether the building fell
    live = {}
    for uid, st in b.state.items():
        sg = st.get("siege")
        if sg:
            live.setdefault((w.units[uid].team, sg["sid"], tuple(sg.get("group", ()))), []).append(w.units[uid])
    for (team, sid, grp), hs in live.items():
        tgt = w.units.get(sid)
        if tgt is None:
            continue
        rec = SQ.setdefault("pushes", {}).setdefault((team, sid, grp, round(b.state[hs[0].uid]["siege"]["until"])), {
            "t": round(w.t / 60, 2), "team": team, "name": tgt.name, "n": len(grp), "most": 0, "sid": sid,
            "jungler": any(b.lanes.get(x) == "jungle" for x in grp)})
        rec["most"] = max(rec["most"], sum(1 for x in grp if x in w.units and w.units[x].alive
                                           and dist(w.units[x].pos, tgt.pos) <= 30.0))
        rec["last"] = round(w.t / 60, 2)
    from o2.geometry import point_seg_dist
    for h in w.units.values():
        if h.kind != "hero" or not h.alive:
            continue
        enemy_half = h.pos[1] > w.map.river_y if h.team == "A" else h.pos[1] < w.map.river_y
        if not enemy_half or any(o.kind == "hero" and o.alive and o.team == h.team and o is not h
                                 and dist(o.pos, h.pos) <= SPLIT_ALONE for o in w.units.values()):
            continue
        paths = w.map.lane_paths[h.team]
        if any(point_seg_dist(h.pos, p, q) <= SPLIT_LANE for ln in paths.values() for p, q in zip(ln, ln[1:])):
            SQ["split_secs"][h.uid] = SQ["split_secs"].get(h.uid, 0) + 1


def comp_style(names):
    """Comp style tag from the Hero Roster's job tags (Dec 15, judged by Claude for Squire4Hire): each Hero's
    tags score its team (a move's main tag 2, its other tags 1). poke = Poke + Zone; dive = Engage + Burst from
    Assassins and Bruisers; front_to_back = Peel + Team buff, +4 per Frontliner, +2 per Marksman; pick = Lock-down
    + Finisher; split = 6 per Hero with Escape, Self-defence and Waveclear all in its kit (a side-laner who can
    clear and get away). The top score is the tag; within 10% of the next = "mixed"."""
    import json as _j
    from o2.kits_o2 import JOBS_O2
    roster = _j.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                       "data", "dragnarok_heroes.json")))["heroes"]
    sc = {"poke": 0, "dive": 0, "front_to_back": 0, "pick": 0, "split": 0}
    for n in names:
        tags = {}
        for main, other in JOBS_O2.get(n, {}).values():
            tags[main] = tags.get(main, 0) + 2
            for t in other:
                tags[t] = tags.get(t, 0) + 1
        role = roster.get(n, {}).get("role", "")
        sc["poke"] += tags.get("Poke", 0) + tags.get("Zone", 0)
        if role in ("Assassin", "Bruiser"):
            sc["dive"] += tags.get("Engage", 0) + tags.get("Burst", 0)
        sc["front_to_back"] += tags.get("Peel", 0) + tags.get("Team buff", 0) + \
            {"Frontliner": 4, "Marksman": 2}.get(role, 0)
        sc["pick"] += tags.get("Lock-down", 0) + tags.get("Finisher", 0)
        if all(t in tags for t in ("Escape", "Self-defence", "Waveclear")):
            sc["split"] += 6
    top = sorted(sc.items(), key=lambda kv: (-kv[1], kv[0]))
    tag = "mixed" if top[1][1] >= 0.9 * top[0][1] else top[0][0]
    return {"tag": tag, "scores": sc}


LINEUP = os.environ.get("O2_LINEUP", "random")        # Dan, Dec 13: random Heroes per position; "o2" = the fixed six
# Dan, Dec 14: what counts as a successful gank. Tracked live (measurement only): each gank from its start to its
# end (the jungler's commitment ending), plus a short window after.
GANK_AFTER = 5.0       # s after the gank ends that still count for chunks, recalls and escapes
GANK_DEATH = 12.0      # s after the end that a death still counts (the assist window)
GANK_CHUNK = 0.25      # share of max health lost = a successful gank
GANK_OFF = 20.0        # s: the target is "off its wave" if 20 s after the gank it is >25 m from where it was
_G = {"open": [], "done": []}
_real_event = W.World.event


def _gank_event(self, *a, **kw):
    r = _real_event(self, *a, **kw)
    if not a:
        return r
    k = a[0]
    if k == "gank":
        t = self.units[kw["at_uid"]]
        _G["open"].append({"t": self.t, "team": kw["team"], "jungler": kw["name"], "juid": kw["uid"], "target": kw["at"],
                           "tuid": kw["at_uid"], "hp0": t.hp, "pos0": t.pos, "end": None, "low": t.hp,
                           "recalled": False, "escaped": False, "died": False, "jungler_died": False})
    elif k == "gank_end":
        for g in _G["open"]:
            if g["end"] is None and g["jungler"] == kw["name"] and g["team"] == kw["team"]:
                g["end"] = self.t
    elif k in ("recall_start", "escape", "hero_death"):
        for g in _G["open"]:
            lim = (g["end"] if g["end"] is not None else self.t) + (GANK_DEATH if k == "hero_death" else GANK_AFTER)
            if self.t > lim:
                continue
            if kw.get("name") == g["target"] and kw.get("team") != g["team"]:
                g["recalled"] |= k == "recall_start"
                g["escaped"] |= k == "escape"
                g["died"] |= k == "hero_death"
            elif k == "hero_death" and kw.get("name") == g["jungler"] and kw.get("team") == g["team"]:
                g["jungler_died"] = True
    return r


W.World.event = _gank_event
_real_step = W.World.step


def _gank_step(self, *a, **kw):
    r = _real_step(self, *a, **kw)
    for g in list(_G["open"]):
        t = self.units[g["tuid"]]
        end = g["end"]
        if end is None and self.t > g["t"] + 10.0:           # no gank_end seen: treat 10 s as the end
            g["end"] = end = self.t
        if end is None or self.t <= end + GANK_AFTER:
            if t.alive:
                g["low"] = min(g["low"], t.hp)
        if end is not None and self.t >= end + max(GANK_DEATH, GANK_OFF):
            g["off"] = t.alive and not g["recalled"] and dist(t.pos, g["pos0"]) > 25.0
            _G["open"].remove(g)
            _G["done"].append(g)
    return r


W.World.step = _gank_step


def _ganks(w):
    out = []
    for g in _G["done"] + _G["open"]:
        t = w.units[g["tuid"]]
        chunk = (g["hp0"] - g["low"]) / t.max_hp
        if g["died"]:
            res = "great: target died"
        elif chunk >= GANK_CHUNK:
            res = "success: chunked"
        elif g["recalled"]:
            res = "success: forced recall"
        elif g.get("off"):
            res = "success: off its wave"
        elif g["escaped"]:
            res = "success: burned an escape"
        else:
            res = "failed"
        out.append({"t": round(g["t"] / 60, 2), "team": g["team"], "jungler": g["jungler"], "target": g["target"],
                    "result": res, "chunk": round(chunk, 3), "jungler_died": g["jungler_died"],
                    "length": round((g["end"] or w.t) - g["t"], 1)})
    return out


REPLAY = os.environ.get("O2_REPLAY")              # Dec 14: also record a replay to this file (o2_batch.py --replay)
rec = None
if REPLAY:
    from o2_replay import Recorder
    rec = Recorder()
PLAYERS = json.load(open(os.environ["O2_PLAYERS"])) if os.environ.get("O2_PLAYERS") else None   # Dec 14
PUBLIC = os.environ.get("O2_PUBLIC", "") not in ("", "0")       # Dan, Dec 16: a public lobby (o2/public.py)
if PUBLIC:
    from o2.public import public_players
    PLAYERS = public_players(int(sys.argv[1]))
def _lane_opponent(w, b, h):
    """The enemy Hero h faces: same position (if set) and nearest physical lane; the jungler faces the jungler."""
    foes = [u for u in w.units.values() if u.kind == "hero" and u.team != h.team]
    pos = getattr(h, "position", None)
    same = [u for u in foes if pos and getattr(u, "position", None) == pos] or foes
    lane = b.lanes.get(h.uid)
    if lane == "jungle":
        j = [u for u in same if b.lanes.get(u.uid) == "jungle"] or [u for u in foes if b.lanes.get(u.uid) == "jungle"]
        return j[0] if j else None

    def lane_x(u):
        path = w.map.lane_paths.get(u.team, {}).get(b.lanes.get(u.uid))
        return path[len(path) // 2][0] if path else None
    mx = lane_x(h)
    near = [u for u in same if lane_x(u) is not None]
    if mx is None or not near:
        return None
    return min(near, key=lambda u: (abs(lane_x(u) - mx), u.sym))


def _engage(w, h):
    """Engage ultimates (an ultimate whose Roster job tags include Engage): casts, enemy Heroes killed by its team in
    the next ENGAGE_WINDOW s, and the caster's own kills + assists among them."""
    from o2.kits_o2 import JOBS_O2
    ult = h.kit[3]["name"] if h.kit and len(h.kit) > 3 else None
    jobs = JOBS_O2.get(h.name, {}).get(ult)
    if not jobs or "Engage" not in (jobs[0],) + tuple(jobs[1]):
        return {"engage_ults": None, "engage_team_kills": None, "engage_own_ka": None}
    casts = [e["t"] for e in w.log if e.get("e") == "cast" and e.get("name") == h.name and e.get("team") == h.team
             and e.get("ability") == ult]
    kills = [e for e in w.log if e.get("e") == "hero_death" and e.get("team") != h.team]
    seen, team_k, own = set(), 0, 0
    for t in casts:
        for e in kills:
            if t <= e["t"] <= t + ENGAGE_WINDOW and id(e) not in seen:
                seen.add(id(e))
                team_k += 1
                own += int(e.get("killer") == h.name or h.name in e.get("assists", []))
    return {"engage_ults": len(casts), "engage_team_kills": team_k, "engage_own_ka": own}


def _hero_rows(w, b):
    """Per-game player stats (Dan, Dec 14): the old row (k/d/a, souls, hero damage) plus player, position, form,
    damage share, kill participation, healing and shielding, crowd control, and souls at 10:00 and 14:00 against
    the lane opponent."""
    heroes = [h for h in w.units.values() if h.kind == "hero"]
    dmg = {h.uid: sum(v for (uid, ab, kind), v in w.dmg_stats.items() if uid == h.uid and kind == "hero") for h in heroes}
    rows = []
    for h in heroes:
        team_dmg = sum(dmg[u.uid] for u in heroes if u.team == h.team)
        team_kills = sum(u.kills for u in heroes if u.team == h.team)
        opp = _lane_opponent(w, b, h)
        st = h.stats
        rows.append({"team": h.team, "name": h.name, "k": h.kills, "d": h.deaths, "a": h.assists,
                     "souls": round(h.souls_earned), "purse": round(st["purse_souls"]),
                     "camp_souls": round(st["camp_souls"]), "hero_dmg": round(dmg[h.uid]),
                     "player": h.player["id"] if h.player else None,
                     "handle": h.player["handle"] if h.player else None,
                     "position": getattr(h, "position", None), "lane": b.lanes.get(h.uid),
                     "form": round(h.form, 2),
                     "dmg_share": round(dmg[h.uid] / team_dmg, 3) if team_dmg else 0.0,
                     "kp": round((h.kills + h.assists) / team_kills, 3) if team_kills else 0.0,
                     # Dec 21 jungle cycle: gank trips started, ganks committed, idle seconds away from base
                     "trips": b.stats.get(h.uid, {}).get("trips", 0), "ganks": b.stats.get(h.uid, {}).get("ganks", 0),
                     "jg_idle_s": round(b.stats.get(h.uid, {}).get("jg_idle", 0.0)),
                     "trips_mid": b.stats.get(h.uid, {}).get("trips_mid", 0),
                     "max_streak": getattr(h, "max_streak", 0),
                     "jg_roams": b.stats.get(h.uid, {}).get("jg_roams", 0),
                     "heal_ally": round(st["heal_ally"]), "heal_self": round(st["heal_self"]),
                     "shield_ally": round(st["shield_ally"]), "cc_secs": round(st["cc_secs"], 1),
                     "slow_secs": round(st["slow_secs"], 1),
                     "souls_10": st["souls_10"], "souls_14": st["souls_14"],
                     "opp": opp.name if opp else None,
                     "souls_10_vs": round(st["souls_10"] - opp.stats["souls_10"], 1)
                     if opp and st["souls_10"] is not None and opp.stats["souls_10"] is not None else None,
                     "souls_14_vs": round(st["souls_14"] - opp.stats["souls_14"], 1)
                     if opp and st["souls_14"] is not None and opp.stats["souls_14"] is not None else None,
                     # Squire4Hire (Dec 15; logging only)
                     "win": (w.winner == h.team) if w.winner else None, "level": h.level,
                     "souls_20": st.get("souls_20"),
                     "dmg_hero_ad": round(st["dmg_hero_ad"]), "dmg_hero_sd": round(st["dmg_hero_sd"]),
                     "dmg_hero_pure": round(st["dmg_hero_pure"]), "dmg_structure": round(st["dmg_structure"]),
                     "dmg_taken": round(st["dmg_taken"]), "dmg_mitigated": round(st["dmg_mitigated"]),
                     "heal_recv": round(st["heal_recv"]), "heal_prevented": round(st.get("heal_prevented", 0.0)),
                     "cc_by_kind": {k: [c, round(sec, 1)] for k, (c, sec) in sorted(st["cc_by_kind"].items())},
                     "dmg_by_resist": {k: round(v) for k, v in st["dmg_by_resist"].items()},
                     "split_secs": SQ["split_secs"].get(h.uid, 0), "structures_alone": SQ["struct_alone"].get(h.uid, 0),
                     **_engage(w, h)})
    return rows


TRACE_FROM = float(os.environ.get("O2_TRACE_FROM", "-1"))   # Dec 15: end-game trace to stderr every 30 s from this second
_tr = {"next": TRACE_FROM}
def _trace_tick(w, b):
    if TRACE_FROM < 0 or w.t < _tr["next"]:
        return
    _tr["next"] += 30.0
    st = {t: [f"{s.name.split('-', 1)[1]}:{round(100 * s.hp / s.max_hp)}" for s in w.structs if s.team == t and s.alive]
          for t in "AB"}
    print(f"== {int(w.t // 60)}:{int(w.t % 60):02d}  A up {st['A']}  B up {st['B']}", file=sys.stderr)
    for t in "AB":
        print(f"   plan {t}: {json.dumps({k: (v.get('call'), v.get('ratio')) for k, v in b.plan.get(t, {}).items()})}",
              file=sys.stderr)
    for h in [u for u in w.units.values() if u.kind == "hero"]:
        ms = b.state.get(h.uid, {})
        print(f"   {h.team} {h.name:9} {'up ' if h.alive else 'DEAD'} hp {round(100 * h.hp / max(h.max_hp, 1)):3}% "
              f"at ({h.pos[0]:.0f},{h.pos[1]:.0f}) mode {h.mode} "
              f"tgt {getattr(w.units.get(h.target), 'name', None) if h.target is not None else None} "
              f"| " + " ".join(f"{k}={ms[k]}" for k in ("task", "fight", "roam", "siege", "defend", "goal") if ms.get(k)),
              file=sys.stderr)


# Dec 31 (Dan, new-Hero checks): O2_WATCH=Szaro records how that Hero uses its moves: each cast with the situation
# (health, call, nearest enemy, enemies and allies near), what its events hit, and which moves were ready at each death
WATCH = os.environ.get("O2_WATCH", "")
_wa = {"i": 0, "secs": 0, "next": 0.0, "uses": [], "events": [], "deaths": [], "ready": {}, "ready_fight": {}, "fight": 0}
def _watch_state(w, b, u):
    foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team]
    near = sorted(foes, key=lambda f: (dist(f.pos, u.pos), f.sym))
    allies = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and m is not u]
    return {"hp": round(u.hp / u.max_hp, 2), "call": (b.state[u.uid].get("fight") or {}).get("call"), "tgt": u.target,
            "foe": near[0].name if near else None, "d": round(dist(near[0].pos, u.pos), 1) if near else None,
            "foes12": sum(dist(f.pos, u.pos) <= 12 for f in foes), "allies12": sum(dist(m.pos, u.pos) <= 12 for m in allies),
            "minions": sum(1 for m in w.units.values() if m.kind in ("trooper", "neutral") and m.alive and m.team != u.team
                           and dist(m.pos, u.pos) <= 12), "ad": round(u.damage), "range": round(w.eff_range(u), 1),
            "stacks": w.stoke_stacks(u), "ready": [a["name"] for i, a in enumerate(u.kit) if b._ready(u, i)]}
def _watch_tick(w, b):
    if not WATCH:
        return
    u = next((x for x in w.units.values() if x.kind == "hero" and x.name == WATCH), None)
    if u is None:
        return
    while _wa["i"] < len(w.log):
        e = w.log[_wa["i"]]
        _wa["i"] += 1
        mine = e.get("name") == u.name and e.get("team", u.team) == u.team
        if e.get("e") == "cast" and mine:
            _wa["uses"].append({"t": round(e["t"], 1), "ability": e.get("ability"), **_watch_state(w, b, u)})
        elif e.get("e") == "job" and mine:
            _wa["events"].append([round(e["t"], 1), "job", e.get("ability"), e.get("job")])
        elif e.get("e") == "hero_death" and e.get("uid") == u.uid:
            _wa["deaths"].append({"t": round(e["t"], 1), "killer": e.get("killer"), **_watch_state(w, b, u)})
        elif mine and e.get("hit", 0) != 0:
            _wa["events"].append([round(e["t"], 1), e["e"], None, e.get("hit")])
    if u.alive and w.t + 1e-9 >= _wa["next"]:
        _wa["next"] = w.t + 1.0
        _wa["secs"] += 1
        if getattr(u, "edge_on", False):                    # Szaro's Scout's Edge: how much of it is spent on a wall
            _wa["edge"] = _wa.get("edge", 0) + 1
            _wa["on_wall"] = _wa.get("on_wall", 0) + int(w.on_wall(u))
            _wa["wall_near"] = _wa.get("wall_near", 0) + int(any(dist(u.pos, p) <= 12 for p in b._wall_points()))
        if getattr(u, "stoke", None) and w.t - getattr(u, "hero_contact", -1e9) <= 5.0:      # Crucible: stacks in combat
            k = str(w.stoke_stacks(u))
            _wa.setdefault("stacks", {})[k] = _wa.setdefault("stacks", {}).get(k, 0) + 1
        fight = (b.state[u.uid].get("fight") or {}).get("call") == "fight"
        _wa["fight"] += fight
        li = next((i for i, a in enumerate(u.kit) if a["kind"] == "searing_lava"), None)
        if fight and li is not None and u.ab[li]["unlocked"]:      # Crucible: why Searing Lava isn't used, each fight second
            fd = min((dist(f.pos, u.pos) for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                      and w.sees(u.team, f)), default=99.0)
            r = u.kit[li]["range"][u.ab[li]["tier"]]
            why = ("cooldown" if not b._ready(u, li) else "casting" if getattr(u, "cast", None) else
                   ("in reach, stacks %d" % w.stoke_stacks(u)) if fd <= r else "foe within 8 m" if fd <= 8 else
                   "foe within 15 m" if fd <= 15 else "no foe within 15 m")
            _wa.setdefault("lava_why", {})[why] = _wa.setdefault("lava_why", {}).get(why, 0) + 1
        for i, a in enumerate(u.kit):
            if b._ready(u, i):
                _wa["ready"][a["name"]] = _wa["ready"].get(a["name"], 0) + 1
                _wa["ready_fight"][a["name"]] = _wa["ready_fight"].get(a["name"], 0) + int(fight)
def _watch_out(w):
    u = next((x for x in w.units.values() if x.kind == "hero" and x.name == WATCH), None)
    if u is None:
        return None
    return {k: v for k, v in _wa.items() if k not in ("i", "next")} | {"edge_shots": getattr(u, "edge_shots", {}),
        "damage": {f"{ab}|{kind}": round(v) for (uid, ab, kind), v in w.dmg_stats.items() if uid == u.uid}}


# Dec 31 (Dan): bug watch (O2_BUGWATCH=1). Once a second, every Hero: impossible health, position or stats, standing in a
# wall, in the air / untouchable / stunned / mid-dash far too long, or standing still for a minute doing nothing.
BUGWATCH = os.environ.get("O2_BUGWATCH", "") not in ("", "0")
_bw = {"next": 0.0, "bugs": [], "seen": {}, "run": {}, "still": {}}
def _bug(w, u, what, detail=""):
    k = (u.uid, what)
    _bw["seen"][k] = _bw["seen"].get(k, 0) + 1
    if _bw["seen"][k] == 1:
        _bw["bugs"].append({"t": round(w.t, 1), "hero": u.name, "team": u.team, "what": what, "detail": str(detail)[:160],
                            "pos": [round(x, 1) for x in u.pos], "mode": u.mode})
def _bug_tick(w, b):
    if not BUGWATCH or w.t + 1e-9 < _bw["next"]:
        return
    _bw["next"] = w.t + 1.0
    import math
    for u in w.units.values():
        if u.kind != "hero" or not u.alive:
            _bw["still"].pop(u.uid, None)
            continue
        if not all(math.isfinite(x) for x in (u.hp, u.max_hp, *u.pos, u.damage)):
            _bug(w, u, "not a number", (u.hp, u.max_hp, u.pos, u.damage))
            continue
        if u.hp <= 0 or u.hp > u.max_hp + 1.0:
            _bug(w, u, "impossible health", (u.hp, u.max_hp))
        if not w.map.in_bounds(u.pos):
            _bug(w, u, "off the map")
        for what, v, top in (("attack speed", w.eff_attack_speed(u), 5.0), ("move speed", w.eff_speed(u), 23.0),
                             ("attack range", w.eff_range(u), 26.0), ("attack damage", u.damage, 900.0),
                             ("spell damage", w.spirit(u), 2000.0)):
            if not 0 <= v <= top:
                _bug(w, u, "odd " + what, round(v, 2))
        for what, on, lim in (("untouchable too long", w.untouchable(u), 8), ("stunned too long", w.stunned(u), 8),
                              ("dash or flight never ends", u.motion is not None, 8),
                              ("stuck in a wall", u.motion is None and not getattr(u, "edge_on", False)
                               and not w.map.clear_of_walls(u.pos, 0.2), 3),
                              ("casting too long", bool(getattr(u, "cast", None)), 10),
                              ("Scout's Edge too long", bool(getattr(u, "edge_on", False)), 12)):
            n = _bw["run"][(u.uid, what)] = _bw["run"].get((u.uid, what), 0) + 1 if on else 0
            if n > lim:
                _bug(w, u, what, n)
        p, since, dealt = _bw["still"].get(u.uid, (u.pos, w.t, None))
        busy = w.t - max([getattr(u, "hit_hero_at", -99.0), getattr(u, "damaged_at", -99.0)] + list(u.hero_hits.values())) < 30.0
        if dist(p, u.pos) > 1.5 or busy or dist(u.pos, u.base) <= 20.0 or u.cd > 0 or w.t < 150.0:   # junglers wait for the first camps
            _bw["still"][u.uid] = (u.pos, w.t, None)
        else:
            _bw["still"][u.uid] = (p, since, None)
            if w.t - since > 60.0:
                _bug(w, u, "stood still for a minute")
# Dec 31 (Dan, for 1.4's AI work): why moves go unused. Once a second, for every Hero in a called fight or a retreat and
# each basic ability it has: cd (on cooldown), busy (casting, stunned or silenced), near (ready and an enemy Hero within
# the move's own reach), far (ready, nobody in reach). Also the moves that were ready, with an enemy in reach, at death.
REACH_KEYS = ("range", "reach", "radius", "distance", "length", "leap")
_mu = {"next": 0.0, "secs": {}, "deaths": {}, "died": {}, "last": {}}
def _move_reach(w, u, i):
    a, t = u.kit[i], u.ab[i]["tier"]
    got = [v[t] if isinstance(v, (tuple, list)) else v for v in (a[k] for k in REACH_KEYS if k in a)]
    return max([float(x) for x in got if isinstance(x, (int, float))] or [w.eff_range(u)])
def _moves_tick(w, b):
    if not BUGWATCH or w.t + 1e-9 < _mu["next"]:
        return
    _mu["next"] = w.t + 1.0
    for u in w.units.values():
        if u.kind != "hero":
            continue
        if not u.alive:
            last = _mu["last"].pop(u.uid, None)
            if last:                                         # the second before this death
                _mu["died"][u.name] = _mu["died"].get(u.name, 0) + 1
                for m in last:
                    k = u.name + "|" + m
                    _mu["deaths"][k] = _mu["deaths"].get(k, 0) + 1
            continue
        call = (b.state[u.uid].get("fight") or {}).get("call")
        foe = min((dist(f.pos, u.pos) for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                   and w.sees(u.team, f)), default=99.0)
        busy = bool(getattr(u, "cast", None)) or w.stunned(u) or w._has(u, "silence")
        ready = [""]                                         # never empty, so a death with nothing ready still counts
        for i, a in enumerate(u.kit or []):
            if a.get("passive") or not u.ab[i]["unlocked"]:
                continue
            on, near = b._ready(u, i), foe <= _move_reach(w, u, i)
            if on and near:
                ready.append(a["name"])
            if call in ("fight", "retreat") and not a.get("ult"):
                k = "%s|%s|%s|%s" % (u.name, a["name"], call, "cd" if not on else "busy" if busy else "near" if near else "far")
                _mu["secs"][k] = _mu["secs"].get(k, 0) + 1
        _mu["last"][u.uid] = ready
def _bug_out(w):
    casts = {}
    for e in w.log:
        if e.get("e") == "cast" and e.get("tier") is not None:
            k = "%s|%s|%s" % (e["team"], e["name"], e["ability"])
            casts[k] = casts.get(k, 0) + 1
    dealt = {}
    for (uid, ab, kind), v in w.dmg_stats.items():
        u = w.units.get(uid)
        if u is not None and u.kind == "hero" and kind == "hero":
            dealt["%s|%s|%s" % (u.team, u.name, ab)] = round(v)
    return {"bugs": _bw["bugs"], "counts": {"%s|%s" % (w.units[k[0]].name, k[1]): n for k, n in _bw["seen"].items()},
            "casts": casts, "dealt": dealt,
            "kits": {u.name: [[a["name"], "damage" in a or "dps" in a or "blast" in a, u.ab[i]["unlocked"]]
                              for i, a in enumerate(u.kit) if not a.get("passive")]
                     for u in w.units.values() if u.kind == "hero"}}


RATING_A = float(os.environ.get("O2_RATING_A", 75))   # Dec 20 test switch: team ratings (every skill = the rating
RATING_B = float(os.environ.get("O2_RATING_B", 75))   # when no players file is given), to measure what a gap is worth
w, b, x = phase6a.run_laning(int(sys.argv[1]), RATING_A, RATING_B, minutes=float(os.environ.get("O2_MINUTES", 50)), jungle=True, roster=LINEUP,
                             swap_b=bool(os.environ.get("O2_SWAP_B")),
                             on_tick=(lambda w_, b_: (_split_tick(w_, b_), _trace_tick(w_, b_), _watch_tick(w_, b_), _bug_tick(w_, b_), _moves_tick(w_, b_), rec.on_tick(w_, b_) if rec else None)),
                             players=PLAYERS, public=PUBLIC)
if rec:
    rec.write(w, int(sys.argv[1]), REPLAY)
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
# Dec 21 push diagnosis: every structure that fell, every siege started (wave / press / closer) and why sieges ended
from collections import Counter as _C
STRUCTS = [{"t": round(e["t"] / 60, 2), "name": e["name"], "team": e["team"]} for e in w.log if e.get("e") == "structure_down"]
SIEGES = [{"t": round(e["t"] / 60, 2), "team": e["team"], "target": e["target"],
           "kind": "press" if e.get("press") else "closer" if e.get("closer") else "wave", "n": len(e.get("heroes", []))}
          for e in w.log if e.get("e") == "siege_start"]
SIEGE_ENDS = dict(_C(e.get("why") for e in w.log if e.get("e") == "siege_end"))
print(json.dumps({"structures": STRUCTS, "sieges": SIEGES, "siege_ends": SIEGE_ENDS,
                  "winner": w.winner, "end": round(w.t / 60, 1),
                  "teams": getattr(w, "team_names", {}) or {},
                  "fights": [{"t": f["t"], "A": f["A"], "B": f["B"]} for f in fights],
                  "objectives": objs, "manticore_calls": calls, "item_use": item_use, "item_buy": item_buy,
                  "buys": buys, "lineup": [e for e in w.log if e.get("e") == "lineup"],
                  "heroes": _hero_rows(w, b),
                  # Squire4Hire (Dec 15): labels the season layer will fill (env O2_PATCH / O2_REGION / O2_EVENT
                  # for now); the draft is the rolled lineup in slot order until a draft AI exists (no bans yet)
                  "public": PUBLIC,
                  "patch": os.environ.get("O2_PATCH"), "region": os.environ.get("O2_REGION"),
                  "event": os.environ.get("O2_EVENT"), "seed": int(sys.argv[1]),
                  "draft": {"picks": [{"team": e["team"], "heroes": e["heroes"]} for e in w.log if e.get("e") == "lineup"],
                            "bans": None},
                  "first_objective": ({"kind": min(objs, key=lambda o: o["t"])["kind"],
                                       "team": min(objs, key=lambda o: o["t"])["team"]} if objs else None),
                  "pushes": [{**{k: v for k, v in r.items() if k != "sid"},
                              "fell": any(q["name"] == r["name"] and r["t"] <= q["t"] <= r["last"] + 0.2 for q in STRUCTS)}
                             for r in SQ.get("pushes", {}).values()],
                  "retreats": sum(getattr(h, "retreats", 0) for h in w.units.values() if h.kind == "hero"),
                  "retreat_deaths": sum(getattr(h, "ret_deaths", 0) for h in w.units.values() if h.kind == "hero"),
                  "end_mode": {e["team"]: round(e["t"] / 60, 1) for e in w.log if e.get("e") == "end_mode"},
                  "tower_hp_10": SQ.get("tower_hp", {}).get(600.0), "tower_hp_14": SQ.get("tower_hp", {}).get(840.0),
                  "first_structure": next(({"t": round(e["t"] / 60, 2), "by_team": "B" if e["team"] == "A" else "A",
                                            "name": e["name"]} for e in w.log if e.get("e") == "structure_down"), None),
                  "soul_lead": [[t, a - b_] for t, a, b_ in getattr(w, "lead_log", [])],
                  # Dan, Dec 15: a comeback = won after trailing by a fixed X souls; X gets picked from completed
                  # games, so each record keeps the deepest soul deficit its winner came back from (0: never behind)
                  "winner_max_deficit": (max([0] + [(b_ - a) if w.winner == "A" else (a - b_)
                                                     for _, a, b_ in getattr(w, "lead_log", [])])
                                         if w.winner else None),
                  "comeback_x": COMEBACK_X,
                  "comeback": None if (COMEBACK_X is None or not w.winner) else
                  max([0] + [(b_ - a) if w.winner == "A" else (a - b_) for _, a, b_ in getattr(w, "lead_log", [])])
                  >= COMEBACK_X,
                  "comp_style": {e["team"]: comp_style([n for n, _, _ in e["heroes"]]) for e in w.log
                                 if e.get("e") == "lineup"},
                  # Dan, Dec 15: "how long the game took" after each big objective, and whether its taker won
                  "objective_outcomes": [{"kind": o["kind"], "t": o["t"], "team": o["team"],
                                          "mins_to_end": round(w.t / 60 - o["t"], 2),
                                          "taker_won": (w.winner == o["team"]) if w.winner else None} for o in objs],
                  "ganks": _ganks(w), "watch": _watch_out(w) if WATCH else None, "bugwatch": _bug_out(w) if BUGWATCH else None,
                  "moves": {k: _mu[k] for k in ("secs", "deaths", "died")} if BUGWATCH else None,
                  "flamewakes": [{"team": e["team"], "t": e["t"]} for e in w.log if e.get("e") == "flamewake"],
                  "ult_casts": [{"team": e["team"], "name": e["name"], "ability": e["ability"], "t": e["t"]}
                                for e in w.log if e.get("e") == "cast" and e.get("tier") is not None
                                and any(h.name == e["name"] and h.kind == "hero" and h.kit and h.kit[3]["name"] == e["ability"]
                                        for h in w.units.values())]}))
