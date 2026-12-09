"""The game world.

Phase 1: clock, map, Heroes walking, trooper waves walking their lanes.
Phase 2: health and damage. Heroes, troopers and structures attack (League of Legends style basic
attacks), troopers and structures pick targets, units die, Heroes respawn, last hits pay souls,
structures pay their team, souls earned set levels.

Every tick is simultaneous: all units decide from the state at the start of the tick, then all
damage lands, then all units move. No unit gains from update order.

Not in Phase 2 (said plainly so nothing is oversold):
- Heroes make no decisions. They follow orders: move, attack-move to a spot, attack a unit, hold.
- Attacks land instantly: no wind-up, no projectile travel time.
- Units have no body size or collision (they can stand on the same spot), except structures,
  which have a 3 m radius for reach.
- No Hero kill bounty yet (not decided).
- The "enemy Heroes take heavy damage in the enemy base" rule is not built yet.
"""
import json
import os

import numpy as np

from .gamemap import GameMap, LANES
from .geometry import dist, segs_intersect
from .nav import Nav

DT = 0.1                 # seconds per tick (Dan, Dec 8)
UNIT = 0.021             # meters per League of Legends unit (Dan, Dec 8)

# ---- trooper waves (Map Spec) ----
WAVE_FIRST = 30.0
WAVE_EVERY = 30.0
WAVE_MAKEUP = ("close", "close", "close", "ranged")
TROOPER_SPEED = 5.5      # m/s (Dan, Dec 8; in the Map Spec)
TROOPER_GAP = 1.5        # spacing between troopers in a walking column (m)

TROOPER = {              # Map Spec placeholders; attack rate 1/s is Claude's placeholder (DPS kept)
    "close":  {"hp": 500, "damage": 25.0, "attack_speed": 1.0, "range": 2.6,  "souls": 120},
    "ranged": {"hp": 350, "damage": 30.0, "attack_speed": 1.0, "range": 11.5, "souls": 160},
}
TROOPER_SOUL_GROWTH = 0.03   # +3% every 2 minutes (Map Spec, kept from OVERDRIVE)
ACQUIRE = 500 * UNIT          # League minion acquisition range, 500 units = 10.5 m
CALL_FOR_HELP = 1000 * UNIT   # League: allied champion under attack within 1000 units = 21 m
AGGRO_MEMORY = 2.0            # s an enemy Hero stays "attacking our Hero" after a hit (placeholder)

# ---- structures (Map Spec) ----
STRUCT_RANGE = 750 * UNIT     # 15.75 m (League turret 750 units)
STRUCT_RADIUS = 3.0           # m, added to an attacker's reach (placeholder)
STRUCT_DAMAGE = {"pillar": 120, "bastion": 160, "battery": 200, "mainframe": 260}
STRUCT_ATTACK_SPEED = 1.0
STRUCT_SOULS = {"pillar": 1500, "bastion": 4000, "battery": 2000, "mainframe": 0}
TEAM_SIZE = 6

# ---- Heroes ----
START_SOULS = 600
LEVEL_SOULS = [0, 600, 1300, 2100, 3000, 4000, 5100, 6300, 7600, 9000,
               10500, 12100, 13800, 15600, 17500, 19500, 21600, 23800]   # levels 1-18 (Dan, Dec 8)
BASE_HEAL_RADIUS = 15.0
BASE_HEAL_PCT = 0.05
HERO_LEASH = 12.0             # attack-move: chase at most this far from the ordered spot (placeholder)
REPATH = 1.0                  # s between path recomputes while chasing round walls

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def respawn_time(t):
    """Map Spec: 8 s plus 1.5 s per minute of game time, capped at 60 s."""
    return min(60.0, 8.0 + 1.5 * t / 60.0)


def level_for(souls_earned):
    lv = 1
    for i, need in enumerate(LEVEL_SOULS):
        if souls_earned >= need:
            lv = i + 1
    return lv


class Unit:
    def __init__(self, uid, kind, team, name, pos, speed, lane=None, role=None, sym=None):
        self.uid, self.kind, self.team, self.name = uid, kind, team, name
        self.pos, self.speed = (float(pos[0]), float(pos[1])), float(speed)
        self.path, self.wp = [], 0
        self.lane, self.role = lane, role
        self.sym = sym                # mirror-invariant key, used to break exact ties
        self.progress = 0.0
        self.halted = False
        self.alive = True
        self.hp = self.max_hp = 0.0
        self.damage = 0.0
        self.attack_speed = 1.0
        self.range = 0.0
        self.cd = 0.0                 # seconds until the next attack is ready
        self.target = None
        self.engaged = False
        self.data = {}
        # Heroes
        self.mode = "idle"
        self.anchor = None
        self.goal = None
        self.next_repath = 0.0
        self.base = None
        self.level = 1
        self.souls = 0.0              # bank
        self.souls_earned = 0.0       # counts toward levels (starting souls excluded)
        self.last_hits = 0
        self.deaths = 0
        self.respawn_at = None
        self.hit_hero_at = -1e9       # last time this Hero damaged an enemy Hero
        self.hit_hero_victim = None
        # structures
        self.skind = None
        self.idx = None


class World:
    def __init__(self, gmap=None, nav=None, waves=True, structures=True):
        self.map = gmap or GameMap()
        self.nav = nav or Nav(self.map)
        self.t = 0.0
        self.step_n = 0
        self.units = {}
        self._next_id = 1
        self.log = []
        self.waves_on = waves
        self.next_wave = WAVE_FIRST
        self.wave_n = 0
        self.winner = None
        self.heroes_data = json.load(open(os.path.join(ROOT, "data", "test_heroes.json")))
        self.structs = []
        if structures:
            for s in self.map.structures:
                lane, i = s["lane"], s.get("idx")
                tag = lane if lane else (str(i) if i else "")
                u = self._new("structure", s["team"], "%s-%s%s" % (s["team"], s["kind"], "-" + tag if tag else ""),
                              s["pos"], 0.0, lane=lane, sym=("s", s["kind"], lane or "", i or 0))
                u.skind, u.idx = s["kind"], i
                u.hp = u.max_hp = float(s["hp"])
                u.damage = float(STRUCT_DAMAGE[s["kind"]])
                u.attack_speed = STRUCT_ATTACK_SPEED
                u.range = STRUCT_RANGE
                self.structs.append(u)

    # ---------------- log ----------------
    def event(self, e, **kw):
        rec = {"t": round(self.t, 1), "e": e}
        rec.update(kw)
        self.log.append(rec)

    # ---------------- spawning ----------------
    def _new(self, *a, **kw):
        u = Unit(self._next_id, *a, **kw)
        self.units[u.uid] = u
        self._next_id += 1
        return u

    def add_hero(self, team, name, pos=None, slot=0):
        d = self.heroes_data[name]
        base = self.map.mainframe(team)
        pos = pos or base
        u = self._new("hero", team, name, pos, d["move_speed"], role=d.get("role"), sym=("h", slot, name))
        u.base = base
        u.data = d
        u.souls = float(START_SOULS)
        u.attack_speed = d.get("attack_speed", 1.0)
        u.range = d.get("attack_range", 0.0)
        self._apply_level(u, 1, fresh=True)
        self.event("hero_spawn", uid=u.uid, team=team, name=name, pos=_r(u.pos))
        return u

    def _apply_level(self, u, lv, fresh=False):
        d = u.data
        old_max = u.max_hp
        u.level = lv
        u.max_hp = float(d.get("health", 0) + d.get("health_per_level", 0) * (lv - 1))
        u.damage = d.get("attack_damage", 0.0) * (1 + d.get("attack_growth_pct", 0.0) / 100.0 * (lv - 1))
        if fresh:
            u.hp = u.max_hp
        else:
            u.hp += u.max_hp - old_max          # League style: a level adds its health to current health too

    def _spawn_wave(self):
        self.wave_n += 1
        for team in ("A", "B"):
            for lane in LANES:
                path = self.map.lane_paths[team][lane]
                for k, role in enumerate(WAVE_MAKEUP):
                    st = TROOPER[role]
                    u = self._new("trooper", team, "%s-%s-w%d-%d" % (team, lane, self.wave_n, k + 1),
                                  path[0], TROOPER_SPEED, lane=lane, role=role, sym=("t", self.wave_n, lane, k))
                    u.path, u.wp, u.progress = path, 1, -k * TROOPER_GAP
                    u.hp = u.max_hp = float(st["hp"])
                    u.damage, u.attack_speed, u.range = st["damage"], st["attack_speed"], st["range"]
        self.event("wave_spawn", wave=self.wave_n, per_lane=len(WAVE_MAKEUP))

    # ---------------- orders (Heroes) ----------------
    def order_move(self, uid, goal):
        u = self.units[uid]
        u.mode, u.target, u.anchor = "move", None, None
        u.goal = (float(goal[0]), float(goal[1]))
        u.path = self.nav.find_path(u.pos, u.goal)
        u.wp = 1
        self.event("order_move", uid=uid, name=u.name, to=_r(goal), waypoints=[_r(p) for p in u.path])

    def order_attack_move(self, uid, spot):
        """Walk to `spot`; attack the nearest enemy that comes within reach, never chasing further than
        HERO_LEASH from the spot. A stand-in for Phase 5 decisions."""
        u = self.units[uid]
        u.mode, u.target = "attack_move", None
        u.anchor = (float(spot[0]), float(spot[1]))
        u.path = self.nav.find_path(u.pos, u.anchor)
        u.wp = 1
        self.event("order_attack_move", uid=uid, name=u.name, to=_r(spot))

    def order_attack(self, uid, target_uid):
        u = self.units[uid]
        u.mode, u.target, u.anchor = "attack", target_uid, None
        self.event("order_attack", uid=uid, name=u.name, target=self.units[target_uid].name)

    def order_hold(self, uid):
        u = self.units[uid]
        u.mode, u.target, u.anchor, u.path = "hold", None, None, []
        self.event("order_hold", uid=uid, name=u.name)

    # ---------------- rules ----------------
    def hittable(self, s):
        """Map Spec gating: Bastion after its lane's Pillar; Batteries after any Bastion;
        Mainframe after both Batteries."""
        if s.kind != "structure":
            return True
        mine = [x for x in self.structs if x.team == s.team]
        if s.skind == "pillar":
            return True
        if s.skind == "bastion":
            return not any(x.alive for x in mine if x.skind == "pillar" and x.lane == s.lane)
        if s.skind == "battery":
            return any(not x.alive for x in mine if x.skind == "bastion")
        return not any(x.alive for x in mine if x.skind == "battery")

    def _reach(self, a, b):
        return a.range + (STRUCT_RADIUS if b.kind == "structure" else 0.0)

    def _los(self, a, b):
        for w0, w1 in self.map.walls:
            if segs_intersect(a, b, w0, w1):
                return False
        return True

    # ---------------- one tick ----------------
    def step(self):
        if self.winner:
            return
        self.t = round(self.t + DT, 6)
        self.step_n += 1
        if self.waves_on and self.t + 1e-9 >= self.next_wave:
            self._spawn_wave()
            self.next_wave += WAVE_EVERY
        for u in self.units.values():
            if u.kind == "hero" and not u.alive and self.t + 1e-9 >= u.respawn_at:
                u.alive, u.pos, u.hp = True, u.base, u.max_hp
                u.mode, u.target, u.path, u.anchor = "idle", None, [], None
                u.cd = 0.0
                self.event("respawn", uid=u.uid, name=u.name, team=u.team)

        for u in self.units.values():          # troopers waiting their turn to leave the spawn point
            if u.kind == "trooper" and u.progress < 0:
                u.progress = min(0.0, u.progress + u.speed * DT)
        live = [u for u in self.units.values() if u.alive and (u.kind != "trooper" or u.progress >= 0)]
        idx = {u.uid: i for i, u in enumerate(live)}
        P = np.array([u.pos for u in live]) if live else np.zeros((0, 2))
        D = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(-1))
        hit_ok = {u.uid: self.hittable(u) for u in live if u.kind == "structure"}

        # ---- 1. decide targets (state at tick start) ----
        prev = {u.uid: u.target for u in live}
        for u in live:
            if u.kind == "trooper":
                u.target = self._pick_trooper_target(u, live, idx, D, hit_ok, prev)
            elif u.kind == "structure":
                u.target = self._pick_structure_target(u, live, idx, D)
            elif u.kind == "hero":
                self._hero_target(u, live, idx, D, hit_ok)

        # ---- 2. attacks (decided now, land together) ----
        hits = []                                  # (attacker, victim, damage)
        moving = []
        for u in live:
            u.cd = u.cd - DT if u.cd > 0 else 0.0    # only time that ran out mid-tick carries over
            tgt = self.units.get(u.target) if u.target is not None else None
            if tgt is not None and (not tgt.alive or tgt.uid not in idx):
                tgt, u.target = None, None
            if tgt is not None and D[idx[u.uid], idx[tgt.uid]] <= self._reach(u, tgt) + 1e-9:
                if u.kind == "trooper" and not u.engaged:
                    u.engaged = True
                    self.event("trooper_engage", uid=u.uid, name=u.name, pos=_r(u.pos), target=tgt.name)
                if u.cd <= 1e-9:
                    hits.append((u, tgt, u.damage))
                    u.cd += 1.0 / u.attack_speed      # leftover time carries over: exact attack speed over time
            else:
                u.cd = max(0.0, u.cd)                 # not attacking: ready, but no stored-up attacks
                if u.kind != "structure":
                    moving.append((u, tgt))

        # ---- 3. damage lands; deaths; credit ----
        dmg = {}
        for a, v, x in hits:
            dmg.setdefault(v.uid, []).append((a, x))
            if a.kind == "hero" and v.kind == "hero":
                a.hit_hero_at, a.hit_hero_victim = self.t, v.uid
        for vid, lst in dmg.items():
            v = self.units[vid]
            if v.kind == "structure" and not hit_ok.get(vid, True):
                continue                                         # gated: takes no damage
            v.hp -= sum(x for _, x in lst)
            if v.hp <= 1e-9:
                heroes = [(x, a.sym, a) for a, x in lst if a.kind == "hero"]
                killer = max(heroes, key=lambda p: (p[0], p[1]))[2] if heroes else None
                self._die(v, killer if killer else lst[0][0])

        # ---- 4. movement (everyone aims at where things were at the start of the tick) ----
        start = {u.uid: u.pos for u in live}
        for u, tgt in moving:
            if not u.alive:
                continue
            aim = start.get(tgt.uid, tgt.pos) if tgt is not None else None
            if u.kind == "trooper":
                self._move_trooper(u, tgt, aim)
            else:
                self._move_hero(u, tgt, aim)

        # ---- 5. regen and base healing ----
        for u in self.units.values():
            if u.kind == "hero" and u.alive:
                heal = u.data.get("health_regen", 0.0) * DT
                if dist(u.pos, u.base) <= BASE_HEAL_RADIUS:
                    heal += BASE_HEAL_PCT * u.max_hp * DT
                u.hp = min(u.max_hp, u.hp + heal)

        for uid in [k for k, u in self.units.items() if u.kind == "trooper" and not u.alive]:
            del self.units[uid]

    # ---------------- targeting ----------------
    def _nearest(self, u, live, idx, D, radius, ok):
        row = D[idx[u.uid]]
        best = None
        for v in live:
            if v.team == u.team:
                continue
            d = row[idx[v.uid]]
            if d <= radius + (STRUCT_RADIUS if v.kind == "structure" else 0.0) + 1e-9 and ok(v):
                key = (round(d, 6), v.sym)
                if best is None or key < best[0]:
                    best = (key, v)
        return best[1] if best else None

    def _trooper_priority(self, u, v, row, idx, prev, hit_ok):
        """League of Legends minion target priority (wiki, quoted in the Phase 2 report), lower is better:
        1 enemy Hero attacking an allied Hero (call for help: our Hero within 21 m)
        2 enemy trooper attacking an allied Hero   3 enemy trooper attacking an allied trooper
        4 enemy structure attacking an allied trooper   5 closest enemy trooper   6 closest enemy Hero
        7 closest hittable enemy structure (Claude's addition: League's list has no line for it)
        Returns None if v is not a valid target."""
        if v.team == u.team or not v.alive or v.uid not in idx:
            return None
        d = row[idx[v.uid]]
        if v.kind == "hero":
            if self.t - v.hit_hero_at <= AGGRO_MEMORY:
                vic = self.units.get(v.hit_hero_victim)
                if vic is not None and vic.alive and vic.uid in idx and row[idx[vic.uid]] <= CALL_FOR_HELP \
                        and d <= ACQUIRE:
                    return 1
            return 6 if d <= ACQUIRE else None
        if v.kind == "trooper":
            if d > ACQUIRE:
                return None
            t = self.units.get(prev.get(v.uid))
            if t is not None and t.team == u.team:
                return 2 if t.kind == "hero" else 3 if t.kind == "trooper" else 5
            return 5
        if v.kind == "structure":
            if d > ACQUIRE + STRUCT_RADIUS or not hit_ok.get(v.uid, True):
                return None
            t = self.units.get(prev.get(v.uid))
            return 4 if t is not None and t.team == u.team and t.kind == "trooper" else 7
        return None

    def _pick_trooper_target(self, u, live, idx, D, hit_ok, prev):
        row = D[idx[u.uid]]
        best = None
        for v in live:
            if v.team == u.team:
                continue
            p = self._trooper_priority(u, v, row, idx, prev, hit_ok)
            if p is None:
                continue
            key = (p, round(row[idx[v.uid]], 6), v.sym)
            if best is None or key < best[0]:
                best = (key, v)
        cur = self.units.get(u.target) if u.target is not None else None
        if cur is not None:
            pc = self._trooper_priority(u, cur, row, idx, prev, hit_ok)
            if pc is not None and (best is None or pc <= best[0][0]):
                return cur.uid              # switch only to a higher-priority target
        return best[1].uid if best else None

    def _pick_structure_target(self, s, live, idx, D):
        row = D[idx[s.uid]]
        rng = s.range
        cands = []          # an enemy Hero who damages an allied Hero inside this structure's range
        for h in live:
            if h.kind == "hero" and h.team != s.team and self.t - h.hit_hero_at <= DT + 1e-9:
                vic = self.units.get(h.hit_hero_victim)
                if vic is not None and vic.alive and vic.uid in idx and row[idx[vic.uid]] <= rng \
                        and row[idx[h.uid]] <= rng:
                    cands.append(((round(row[idx[h.uid]], 6), h.sym), h))
        if cands:
            return min(cands, key=lambda c: c[0])[1].uid
        cur = self.units.get(s.target) if s.target is not None else None
        if cur is not None and cur.alive and cur.uid in idx and row[idx[cur.uid]] <= rng:
            return cur.uid
        v = self._nearest(s, live, idx, D, rng, lambda v: v.kind == "trooper")      # troopers first
        if v is None:
            v = self._nearest(s, live, idx, D, rng, lambda v: v.kind == "hero")
        return v.uid if v else None

    def _hero_target(self, u, live, idx, D, hit_ok):
        if u.mode == "attack":
            t = self.units.get(u.target)
            if t is None or not t.alive:
                self.event("target_gone", uid=u.uid, name=u.name)
                u.mode, u.target = "idle", None
            return
        if u.mode not in ("attack_move", "hold"):
            u.target = None
            return
        row = D[idx[u.uid]]
        reach = u.range if u.mode == "hold" else max(u.range, ACQUIRE)
        cur = self.units.get(u.target) if u.target is not None else None
        if cur is not None and cur.alive and cur.uid in idx and hit_ok.get(cur.uid, True) \
                and row[idx[cur.uid]] <= reach + (STRUCT_RADIUS if cur.kind == "structure" else 0) \
                and (u.anchor is None or dist(cur.pos, u.anchor) <= HERO_LEASH + u.range):
            return
        if u.mode == "attack_move" and dist(u.pos, u.anchor) > HERO_LEASH:
            u.target = None                       # still walking to the spot
            return
        v = self._nearest(u, live, idx, D, reach,
                          lambda v: hit_ok.get(v.uid, True) and self._los(u.pos, v.pos)
                          and (u.anchor is None or dist(v.pos, u.anchor) <= HERO_LEASH + u.range))
        u.target = v.uid if v else None

    # ---------------- movement ----------------
    def _walk(self, u, budget):
        while budget > 1e-9 and u.wp < len(u.path):
            tgt = u.path[u.wp]
            d = dist(u.pos, tgt)
            if d <= budget:
                u.pos = (float(tgt[0]), float(tgt[1]))
                budget -= d
                u.wp += 1
            else:
                f = budget / d
                u.pos = (u.pos[0] + (tgt[0] - u.pos[0]) * f, u.pos[1] + (tgt[1] - u.pos[1]) * f)
                budget = 0
        return budget

    def _step_toward(self, u, p, stop_at):
        d = dist(u.pos, p)
        go = min(u.speed * DT, max(0.0, d - stop_at))
        if go > 0:
            f = go / d
            u.pos = (u.pos[0] + (p[0] - u.pos[0]) * f, u.pos[1] + (p[1] - u.pos[1]) * f)

    def _move_trooper(self, u, tgt, aim):
        if tgt is not None:
            self._step_toward(u, aim, self._reach(u, tgt))
            return
        for a in self.units.values():         # walking the lane: queue behind an engaged ally just ahead
            if a.kind == "trooper" and a.team == u.team and a.lane == u.lane and a.alive and a is not u \
                    and (a.engaged or a.halted) and 0 < a.progress - u.progress <= TROOPER_GAP:
                u.halted = True
                return
        u.halted = False
        u.engaged = False
        before = u.pos
        self._walk(u, u.speed * DT)
        u.progress += dist(before, u.pos)

    def _move_hero(self, u, tgt, aim):
        if tgt is not None:
            stop = self._reach(u, tgt)
            if self.nav.walkable_line(u.pos, aim):
                self._step_toward(u, aim, stop)
            else:
                if self.t >= u.next_repath or not u.path:
                    u.path, u.wp = self.nav.find_path(u.pos, aim), 1
                    u.next_repath = self.t + REPATH
                self._walk(u, u.speed * DT)
            return
        if u.mode == "attack_move" and u.anchor is not None and (not u.path or u.wp >= len(u.path)) \
                and dist(u.pos, u.anchor) > 0.5:
            u.path, u.wp = self.nav.find_path(u.pos, u.anchor), 1      # walk back to the spot after a chase
        if u.path and u.wp < len(u.path):
            self._walk(u, u.speed * DT)
            if u.wp >= len(u.path):
                self.event("arrive", uid=u.uid, name=u.name, pos=_r(u.pos))

    # ---------------- deaths and souls ----------------
    def _die(self, v, killer):
        v.alive, v.hp = False, 0.0
        if v.kind == "trooper":
            value = 0
            if killer is not None and killer.kind == "hero":
                value = TROOPER[v.role]["souls"] * (1 + TROOPER_SOUL_GROWTH) ** int(self.t // 120)
                killer.last_hits += 1
                self._give(killer, value)
            self.event("trooper_death", uid=v.uid, name=v.name, by=killer.name if killer else None,
                       last_hit=bool(value), souls=round(value, 1))
        elif v.kind == "hero":
            v.deaths += 1
            v.respawn_at = round(self.t + respawn_time(self.t), 6)
            v.target, v.path, v.mode = None, [], "dead"
            self.event("hero_death", uid=v.uid, name=v.name, team=v.team, by=killer.name if killer else None,
                       respawn_at=round(v.respawn_at, 1))
        elif v.kind == "structure":
            pay = STRUCT_SOULS[v.skind]
            enemy = "B" if v.team == "A" else "A"
            for h in self.units.values():
                if h.kind == "hero" and h.team == enemy and pay:
                    self._give(h, pay / TEAM_SIZE)
            self.event("structure_down", name=v.name, team=v.team, by=killer.name if killer else None,
                       team_souls=pay)
            if v.skind == "mainframe":
                self.winner = enemy
                self.event("game_over", winner=self.winner)

    def _give(self, h, value):
        h.souls += value
        h.souls_earned += value
        lv = level_for(h.souls_earned)
        if lv != h.level:
            self._apply_level(h, lv)
            self.event("level_up", uid=h.uid, name=h.name, level=lv)

    # ---------------- running ----------------
    def run_until(self, t_end):
        while self.t + 1e-9 < t_end and not self.winner:
            self.step()

    def snapshot(self):
        return {"t": round(self.t, 1),
                "units": [dict(uid=u.uid, kind=u.kind, team=u.team, name=u.name, role=u.role, lane=u.lane,
                               pos=_r(u.pos), hp=round(u.hp, 2), alive=u.alive)
                          for u in self.units.values()]}


def _physical_lane(team, lane):
    """Name a lane as Team A sees it, whichever team's trooper is walking it."""
    if team == "A" or lane == "mid":
        return lane
    return "right" if lane == "left" else "left"


def _r(p):
    return (round(p[0], 2), round(p[1], 2))
