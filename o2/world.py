"""The game world for Phase 1: a clock, the map, Heroes walking, trooper waves walking their lanes.

Phase 1 has no combat. Troopers walk their lane and stop when they meet enemy troopers
(where Phase 2 will make them fight). Structures exist but take no damage yet.
"""
import json
import os

from .gamemap import GameMap, LANES
from .geometry import dist
from .nav import Nav

DT = 0.1                 # seconds per step (Dan, Dec 8)
WAVE_FIRST = 30.0        # first wave at 0:30 (map spec)
WAVE_EVERY = 30.0        # a wave every 30 s (map spec)
WAVE_MAKEUP = ("close", "close", "close", "ranged")   # map spec: 3 close-range + 1 ranged
TROOPER_SPEED = 5.5      # m/s. NOT in the map spec: placeholder, to confirm with Dan
TROOPER_GAP = 1.5        # spacing between troopers in a column (m)
TROOPER_STOP = 3.0       # a trooper halts when an enemy trooper is this close (Phase 2: fight instead)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Unit:
    __slots__ = ("uid", "kind", "team", "name", "pos", "speed", "path", "wp", "lane", "role", "progress", "halted")

    def __init__(self, uid, kind, team, name, pos, speed, lane=None, role=None):
        self.uid, self.kind, self.team, self.name = uid, kind, team, name
        self.pos, self.speed = (float(pos[0]), float(pos[1])), float(speed)
        self.path, self.wp = [], 0
        self.lane, self.role = lane, role
        self.progress = 0.0     # meters walked along its lane path (troopers)
        self.halted = False


class World:
    def __init__(self, gmap=None, nav=None, waves=True):
        self.map = gmap or GameMap()
        self.nav = nav or Nav(self.map)
        self.t = 0.0
        self.step_n = 0
        self.units = {}
        self._next_id = 1
        self.log = []            # list of dicts: {"t": seconds, "e": event, ...}
        self.waves_on = waves
        self.next_wave = WAVE_FIRST
        self.wave_n = 0
        self.heroes_data = json.load(open(os.path.join(ROOT, "data", "test_heroes.json")))

    # ---- log ----
    def event(self, e, **kw):
        rec = {"t": round(self.t, 1), "e": e}
        rec.update(kw)
        self.log.append(rec)

    # ---- spawning ----
    def _new(self, *a, **kw):
        u = Unit(self._next_id, *a, **kw)
        self.units[u.uid] = u
        self._next_id += 1
        return u

    def add_hero(self, team, name, pos=None):
        d = self.heroes_data[name]
        pos = pos or self.map.mainframe(team)
        u = self._new("hero", team, name, pos, d["move_speed"], role=d["role"])
        self.event("hero_spawn", uid=u.uid, team=team, name=name, pos=_r(u.pos))
        return u

    def order_move(self, uid, goal):
        u = self.units[uid]
        u.path = self.nav.find_path(u.pos, (float(goal[0]), float(goal[1])))
        u.wp = 1
        self.event("order_move", uid=uid, name=u.name, to=_r(goal), waypoints=[_r(p) for p in u.path])

    def _spawn_wave(self):
        self.wave_n += 1
        for team in ("A", "B"):
            for lane in LANES:
                path = self.map.lane_paths[team][lane]
                for k, role in enumerate(WAVE_MAKEUP):
                    back = k * TROOPER_GAP          # later troopers start further back along the path
                    u = self._new("trooper", team, "%s-%s-w%d-%d" % (team, lane, self.wave_n, k + 1),
                                  path[0], TROOPER_SPEED, lane=lane, role=role)
                    u.path, u.wp, u.progress = path, 1, -back
        self.event("wave_spawn", wave=self.wave_n, per_lane=len(WAVE_MAKEUP))

    # ---- movement ----
    def _walk(self, u, budget):
        """Move u along u.path by up to `budget` meters."""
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

    def step(self):
        """One 0.1 s tick. Every unit decides from positions at the START of the tick, then all move,
        so neither team gets an advantage from update order."""
        self.t = round(self.t + DT, 6)
        self.step_n += 1
        if self.waves_on and self.t + 1e-9 >= self.next_wave:
            self._spawn_wave()
            self.next_wave += WAVE_EVERY
        by_lane = {}
        for u in self.units.values():
            if u.kind == "trooper" and u.progress >= 0:
                by_lane.setdefault((u.team, _physical_lane(u.team, u.lane)), []).append(u)
        # decide (no unit moves yet)
        halt = {}
        for u in self.units.values():
            if u.kind == "trooper" and u.progress >= 0:
                enemy = "B" if u.team == "A" else "A"
                foes = by_lane.get((enemy, _physical_lane(u.team, u.lane)), ())
                blocked = any(dist(u.pos, f.pos) <= TROOPER_STOP for f in foes)
                # queue: stop behind an ally on the same lane that is already halted just ahead
                if not blocked:
                    blocked = any(a.halted and a.progress > u.progress and a.progress - u.progress <= TROOPER_GAP
                                  for a in by_lane.get((u.team, _physical_lane(u.team, u.lane)), ()))
                halt[u.uid] = blocked
        # move
        for u in list(self.units.values()):
            if u.kind == "hero" and u.path and u.wp < len(u.path):
                self._walk(u, u.speed * DT)
                if u.wp >= len(u.path):
                    self.event("arrive", uid=u.uid, name=u.name, pos=_r(u.pos))
            elif u.kind == "trooper":
                if u.progress < 0:
                    u.progress = min(0.0, u.progress + u.speed * DT)
                elif halt[u.uid]:
                    if not u.halted:
                        u.halted = True
                        self.event("trooper_halt", uid=u.uid, name=u.name, pos=_r(u.pos))
                else:
                    u.halted = False
                    before = u.pos
                    self._walk(u, u.speed * DT)
                    u.progress += dist(before, u.pos)

    def run_until(self, t_end):
        while self.t + 1e-9 < t_end:
            self.step()

    def snapshot(self):
        return {"t": round(self.t, 1),
                "units": [dict(uid=u.uid, kind=u.kind, team=u.team, name=u.name, role=u.role,
                               lane=u.lane, pos=_r(u.pos)) for u in self.units.values()]}


def _physical_lane(team, lane):
    """Name a lane as Team A sees it, whichever team's trooper is walking it."""
    if team == "A" or lane == "mid":
        return lane
    return "right" if lane == "left" else "left"


def _r(p):
    return (round(p[0], 2), round(p[1], 2))
