"""The O2 map, built from map/map.json (the Project O2: Map Spec values).

Coordinates are meters. Team A's base is at the bottom (y = 0), Team B's at the top
(y = H). Team B's half is Team A's half turned half a turn: (x, y) -> (W - x, H - y).
"""
import json
import os

from .geometry import point_seg_dist

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP_FILE = os.path.join(ROOT, "map", "map.json")

# Structure health from the map spec (placeholders to tune).
STRUCTURE_HP = {"pillar": 3600, "bastion": 5400, "battery": 7200, "mainframe": 10800}
# Dan, Dec 11: rescaled to the O2 Heroes like the camps (health x0.6; was 6,000 / 9,000 / 12,000 / 18,000)
if os.environ.get("O2_STRUCT_OLD"):           # test switch: the old numbers
    STRUCTURE_HP = {"pillar": 6000, "bastion": 9000, "battery": 12000, "mainframe": 18000}
_SHP = float(os.environ.get("O2_STRUCT_HP_X", "1.2"))   # standard x1.2 (Dan, Dec 21; was x1.5 from Dec 12): the x1.5
                                                       # walls sent 62-64% of games to the Tarrasque
if _SHP != 1.0:
    STRUCTURE_HP = {k: round(v * _SHP) for k, v in STRUCTURE_HP.items()}
_TWX = float(os.environ.get("O2_TOWER_X", "0.6"))      # Watchtowers x0.6 (Dan, Dec 22: tower gradient; 4,320 -> 2,592)
if _TWX != 1.0:
    STRUCTURE_HP["pillar"] = round(STRUCTURE_HP["pillar"] * _TWX)
_RPX = float(os.environ.get("O2_RAMPART_X", "0.85"))   # Ramparts x0.85 (Dan, Dec 22: tower gradient; 6,480 -> 5,508)
if _RPX != 1.0:
    STRUCTURE_HP["bastion"] = round(STRUCTURE_HP["bastion"] * _RPX)
LANES = ("left", "mid", "right")   # named as Team A sees them


class GameMap:
    def __init__(self, path=MAP_FILE):
        m = json.load(open(path))
        self.W, self.H = m["W"], m["H"]
        self.river_y = self.H / 2
        # walls: list of segments ((x1, y1), (x2, y2)), both teams' Sectors
        self.walls = [(tuple(a), tuple(b)) for a, b in m["walls"]]
        self.sectors = {}   # (team, 'West'|'East') -> (x0, y0, x1, y1)
        for name, (x0, y0, x1, y1) in m["zs"].items():
            self.sectors[("A", name)] = (x0, y0, x1, y1)
            bx0, by0 = self.rot((x1, y1))
            bx1, by1 = self.rot((x0, y0))
            self.sectors[("B", "East" if name == "West" else "West")] = (bx0, by0, bx1, by1)
        self.structures = self._structures(m)
        self.camps = self._camps(m)
        self.objectives = {"basilisk_dens": [tuple(p) for p in m["dens"]], "centre": tuple(m["centre"]),
                           "manticore": tuple(m["beh"]), "tithe": tuple(m["tithe"])}
        self.lane_paths = self._lane_paths(m)

    # ---- symmetry ----
    def rot(self, p):
        return (round(self.W - p[0], 3), round(self.H - p[1], 3))

    # ---- structures ----
    def _structures(self, m):
        out = []
        for team in ("A", "B"):
            f = (lambda p: tuple(p)) if team == "A" else self.rot
            for lane, p in zip(LANES, m["pil"]):
                out.append(dict(team=team, kind="pillar", lane=lane, pos=f(p)))
            for lane, p in zip(LANES, m["bas"]):
                out.append(dict(team=team, kind="bastion", lane=lane, pos=f(p)))
            for i, p in enumerate(m["bat"]):
                out.append(dict(team=team, kind="battery", lane=None, idx=i + 1, pos=f(p)))
            out.append(dict(team=team, kind="mainframe", lane=None, pos=f(m["mf"])))
        for s in out:
            s["hp"] = s["max_hp"] = STRUCTURE_HP[s["kind"]]
        return out

    def mainframe(self, team):
        return next(s["pos"] for s in self.structures if s["team"] == team and s["kind"] == "mainframe")

    # ---- camps ----
    def _camps(self, m):
        out = []
        for team in ("A", "B"):
            for area, kinds in m["camps"].items():
                for kind, pts in kinds.items():
                    for p in pts:
                        pos = tuple(p) if team == "A" else self.rot(p)
                        out.append(dict(team=team, area=area, kind=kind.lower(), pos=pos))
        return out

    # ---- lanes ----
    def _lane_paths(self, m):
        """Trooper paths from each team's base end of a lane to the enemy Mainframe.
        Team A's lanes are named as A sees them; Team B's 'left' is the lane on B's left (A's right)."""
        mf = tuple(m["mf"])
        bat1, bat2 = tuple(m["bat"][0]), tuple(m["bat"][1])
        xl, xm, xr = m["pil"][0][0], m["pil"][1][0], m["pil"][2][0]
        y_side = 66.0                       # where side lanes turn toward the Batteries (spec: y 60 x 1.1)
        y_mid0 = 44.0                       # mid lane's base end (spec: y 40 x 1.1)
        A = {
            "left": [(xl, y_side), (xl, self.H - y_side), self.rot(bat2), self.rot(mf)],
            "mid": [(xm, y_mid0), (xm, self.H - y_mid0), self.rot(mf)],
            "right": [(xr, y_side), (xr, self.H - y_side), self.rot(bat1), self.rot(mf)],
        }
        B = {lane: [self.rot(p) for p in pts] for lane, pts in A.items()}
        return {"A": A, "B": B}

    # ---- queries ----
    def clear_of_walls(self, p, clearance):
        return all(point_seg_dist(p, a, b) > clearance for a, b in self.walls)

    def in_bounds(self, p):
        return 0 <= p[0] <= self.W and 0 <= p[1] <= self.H

    def sector_at(self, p):
        for key, (x0, y0, x1, y1) in self.sectors.items():
            if x0 < p[0] < x1 and y0 < p[1] < y1:
                return key
        return None
