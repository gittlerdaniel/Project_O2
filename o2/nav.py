"""Path finding around walls.

A 1 m grid marks every cell too close to a wall as blocked. A* finds a route on the grid,
then the route is straightened: any corner that can be skipped without passing too close
to a wall is skipped. The result is a short list of waypoints a unit walks between.
"""
import heapq
import math

from .geometry import seg_seg_dist

CLEARANCE = 1.0   # meters a walking unit keeps from a wall's centre line


class Nav:
    def __init__(self, gmap, cell=1.0, clearance=CLEARANCE):
        self.m = gmap
        self.cell = cell
        self.clear = clearance
        self.nx = int(math.ceil(gmap.W / cell)) + 1
        self.ny = int(math.ceil(gmap.H / cell)) + 1
        self.blocked = self._block_grid(clearance + cell * 0.75)

    def _block_grid(self, r):
        """1 for every grid point within r of a wall segment (vectorised)."""
        import numpy as np
        xs = np.arange(self.nx) * self.cell
        ys = np.arange(self.ny) * self.cell
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        near = np.zeros(X.shape, dtype=bool)
        for (ax, ay), (bx, by) in self.m.walls:
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0.0, 1.0) if L2 else 0.0
            d = np.hypot(X - (ax + t * dx), Y - (ay + t * dy))
            near |= d <= r
        return bytearray(near.astype(np.uint8).ravel().tobytes())

    # ---- line of sight with clearance ----
    def walkable_line(self, a, b):
        return all(seg_seg_dist(a, b, w0, w1) > self.clear for w0, w1 in self.m.walls)

    # ---- grid helpers ----
    def _cell(self, p):
        return (min(self.nx - 1, max(0, int(round(p[0] / self.cell)))),
                min(self.ny - 1, max(0, int(round(p[1] / self.cell)))))

    def _free(self, i, j):
        return 0 <= i < self.nx and 0 <= j < self.ny and not self.blocked[i * self.ny + j]

    def _nearest_free(self, c):
        if self._free(*c):
            return c
        for r in range(1, 6):
            for di in range(-r, r + 1):
                for dj in range(-r, r + 1):
                    if self._free(c[0] + di, c[1] + dj):
                        return (c[0] + di, c[1] + dj)
        raise ValueError("no walkable cell near %r" % (c,))

    def find_path(self, start, goal):
        """Waypoints from start to goal (both included), walking around walls."""
        if self.walkable_line(start, goal):
            return [start, goal]
        s = self._nearest_free(self._cell(start))
        g = self._nearest_free(self._cell(goal))
        SQ2 = math.sqrt(2)
        steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, SQ2), (1, -1, SQ2), (-1, 1, SQ2), (-1, -1, SQ2)]

        def h(c):
            dx, dy = abs(c[0] - g[0]), abs(c[1] - g[1])
            return (dx + dy) + (SQ2 - 2) * min(dx, dy)

        openq = [(h(s), 0.0, s)]
        came = {s: None}
        cost = {s: 0.0}
        while openq:
            _, c0, c = heapq.heappop(openq)
            if c == g:
                break
            if c0 > cost[c]:
                continue
            for di, dj, w in steps:
                n = (c[0] + di, c[1] + dj)
                if not self._free(*n):
                    continue
                if di and dj and not (self._free(c[0] + di, c[1]) and self._free(c[0], c[1] + dj)):
                    continue
                nc = c0 + w
                if nc < cost.get(n, 1e18):
                    cost[n] = nc
                    came[n] = c
                    heapq.heappush(openq, (nc + h(n), nc, n))
        if g not in came:
            raise ValueError("no path from %r to %r" % (start, goal))
        cells = []
        c = g
        while c is not None:
            cells.append((c[0] * self.cell, c[1] * self.cell))
            c = came[c]
        cells.reverse()
        pts = [start] + cells[1:-1] + [goal]
        return self._straighten(pts)

    def _straighten(self, pts):
        out = [pts[0]]
        i = 0
        n = len(pts)
        while i < n - 1:
            j = i + 1
            while j + 1 < n and self.walkable_line(pts[i], pts[j + 1]):
                j += 1
            out.append(pts[j])
            i = j
        return out
