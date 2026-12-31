"""Phase 6: fog of war, recall and shop locations (Dan, Dec 9). A mixin used by World.

Fog of war (simple first version): a team sees an enemy unit or monster within 28 m of one of its Heroes,
28 m of one of its structures, or 20 m of one of its troopers, when no wall is in between. Structures are
always known (they never move). Brains use only what their team sees, plus where they last saw each enemy.
Vision is worked out every 0.5 s (each brain decision), on start-of-tick positions.

Recall: 8 s standing still, cancelled by damage, crowd control or any other order; lands at the Mainframe.

Shops: buy and sell in base (within 15 m of the Mainframe) or within 8 m of a neutral lane shop.
"""
from .geometry import dist, segs_intersect, point_seg_dist

SIGHT = {"hero": 28.0, "structure": 28.0, "trooper": 20.0}     # League turret sight 1350 units = 28 m
VISION_EVERY = 0.5
RECALL_TIME = 8.0
SHOPS = [(44.0, 220.0), (308.0, 220.0), (164.0, 220.0)]       # Dan, Dec 9
SHOP_RADIUS = 8.0
BASE_SHOP_RADIUS = 15.0
SEEN_FOR, SEEN_DODGE, FOG_DODGE = 2.0, 1.25, 0.75      # Dan, Dec 9 (6c-2), placeholders


class VisionMixin:
    def _init_vision(self):
        self.vis = {"A": set(), "B": set()}
        self.last_seen = {"A": {}, "B": {}}
        self.seen_since = {"A": {}, "B": {}}
        self.next_vision = 0.0
        boxes = []
        for (team, side), (x0, y0, x1, y1) in self.map.sectors.items():
            boxes.append((x0 - 1, y0 - 1, x1 + 1, y1 + 1))
        self._wall_boxes = boxes

    def _seg_near_walls(self, a, b):
        """Cheap test first: can segment a-b reach any walled Sector at all?"""
        lx, hx = min(a[0], b[0]), max(a[0], b[0])
        ly, hy = min(a[1], b[1]), max(a[1], b[1])
        return any(not (hx < x0 or lx > x1 or hy < y0 or ly > y1) for x0, y0, x1, y1 in self._wall_boxes)

    def sight_line(self, a, b, cling=()):
        """cling: positions of Heroes clinging to a wall (Szaro, 1.3) - the wall they are on hides nothing from them,
        nor them from anyone."""
        if not self._seg_near_walls(a, b):
            return True
        return not any(segs_intersect(a, b, w0, w1) and not any(point_seg_dist(c, w0, w1) <= self.ON_WALL + 1e-9
                                                                for c in cling) for w0, w1 in self.map.walls)

    def update_vision(self, force=False):
        if not force and self.t + 1e-9 < self.next_vision:
            return
        self.next_vision = round(self.t + VISION_EVERY, 6)
        if getattr(self, "strips", None):
            self.strips = [sp for sp in self.strips if sp["until"] > self.t + 1e-9]
        clingers = {u.pos for u in self.units.values() if getattr(u, "edge_on", False) and u.alive and self.on_wall(u)}
        for team in ("A", "B"):
            srcs = [(u.pos, min(SIGHT[u.kind], self.eff_range(u)) if u.kind == "hero" and self.nearsighted(u)
                     else SIGHT[u.kind]) for u in self.units.values() if u.alive and u.team == team
                    and u.kind in SIGHT and (u.kind != "trooper" or u.progress >= 0)]
            seen = set()
            for v in self.units.values():
                if not v.alive or v.team == team or v.kind not in ("hero", "trooper", "neutral", "trap"):
                    continue
                if v.kind == "trooper" and v.progress < 0:
                    continue
                if v.kind == "trap" and not v.revealed:
                    continue
                for p, r in srcs:
                    if dist(p, v.pos) <= r + 1e-9 and self.sight_line(
                            p, v.pos, [c for c in (p, v.pos) if c in clingers] if clingers else ()):
                        seen.add(v.uid)
                        self.last_seen[team][v.uid] = (v.pos, self.t)
                        break
                else:
                    if v.st.get("revealed") and any(s_[1] > self.t + 1e-9 and s_[2] in self.units and
                                                    self.units[s_[2]].team == team for s_ in v.st["revealed"]):
                        seen.add(v.uid)                          # Puffball: revealed for 4 s
                        self.last_seen[team][v.uid] = (v.pos, self.t)
                        continue
                    for sp in getattr(self, "strips", ()):      # Trailblazer: a revealed strip across the map
                        if sp["team"] == team and sp["until"] > self.t + 1e-9 and \
                                point_seg_dist(v.pos, sp["a"], sp["b"]) <= sp["half"] + 1e-9:
                            seen.add(v.uid)
                            self.last_seen[team][v.uid] = (v.pos, self.t)
                            break
            for uid in seen:                              # 6c-2: how long each enemy has been in sight
                if uid not in self.vis[team]:
                    self.seen_since[team][uid] = self.t
            for uid in list(self.seen_since[team]):
                if uid not in seen:
                    del self.seen_since[team][uid]
            self.vis[team] = seen

    def sight_factor(self, team, src, lead):
        """Dan, Dec 9 (6c-2): dodging is easier when the engager was in sight for 2 s before it struck (x1.25)
        and harder when it came out of fog (x0.75). `lead`: how long ago the attack started."""
        start = self.t - lead
        since = self.seen_since[team].get(src.uid)
        if since is not None and since <= start - SEEN_FOR + 1e-9:
            return SEEN_DODGE
        seen = self.last_seen[team].get(src.uid)
        if seen is None or seen[1] < start - SEEN_FOR - 1e-9:
            return FOG_DODGE
        return 1.0

    def sees(self, team, v):
        """Does `team` see unit v right now? Structures are always known; own units are always seen."""
        if v.team != team and v.kind == "hero" and self.invisible(v):
            return False                            # Vanish
        return v.team == team or v.kind == "structure" or v.uid in self.vis[team]

    # ---------------- recall ----------------
    def order_recall(self, uid):
        u = self.units[uid]
        if not u.alive or self.stunned(u) or self.untouchable(u) or self.taunter(u) is not None:
            return False
        u.mode, u.target, u.path, u.anchor = "recall", None, [], None
        u.recall = {"start": self.t, "until": round(self.t + RECALL_TIME, 6)}
        self.event("recall_start", uid=uid, name=u.name, team=u.team)
        return True

    def _recall_tick(self):
        for u in self.units.values():
            r = getattr(u, "recall", None)
            if u.kind != "hero" or r is None:
                continue
            why = None
            if not u.alive:
                why = "died"
            elif u.mode != "recall":
                why = "gave another order"
            elif u.damaged_at > r["start"] + 1e-9:
                why = "took damage"
            elif self.stunned(u) or self._has(u, "root") or u.motion is not None:
                why = "crowd control"
            if why:
                u.recall = None
                if u.mode == "recall":
                    u.mode = "idle"
                if u.alive:
                    self.event("recall_cancel", uid=u.uid, name=u.name, team=u.team, why=why)
                continue
            if self.t + 1e-9 >= r["until"]:
                u.recall = None
                u.pos, u.mode, u.path = u.base, "idle", []
                self.event("recall_done", uid=u.uid, name=u.name, team=u.team)

    # ---------------- shops ----------------
    def at_shop(self, u):
        if dist(u.pos, u.base) <= BASE_SHOP_RADIUS + 1e-9:
            return "base"
        for p in SHOPS:
            if dist(u.pos, p) <= SHOP_RADIUS + 1e-9:
                return "shop"
        return None
