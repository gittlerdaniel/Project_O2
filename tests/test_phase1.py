"""Phase 1 tests: the map in motion. Each test is tied to a rule in the Map Spec or Build Plan."""
import math
import random

import pytest

from o2.gamemap import GameMap
from o2.geometry import dist, path_length, seg_seg_dist
from o2.nav import Nav, CLEARANCE
from o2.world import World, DT, WAVE_MAKEUP, TROOPER_SPEED, _physical_lane as _phys, WAVE_MAKEUP_SIDE


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


# ---------- the map matches the spec ----------

def test_map_size(gm):
    assert (gm.W, gm.H) == (352, 440)          # spec: 352 m x 440 m


def test_structure_counts(gm):
    for team in "AB":
        kinds = [s["kind"] for s in gm.structures if s["team"] == team]
        assert kinds.count("pillar") == 3 and kinds.count("bastion") == 3
        assert kinds.count("battery") == 2 and kinds.count("mainframe") == 1


def test_teams_are_mirror_images(gm):
    """Every Team B structure, camp and wall is Team A's turned half a turn."""
    a = sorted(gm.rot(s["pos"]) for s in gm.structures if s["team"] == "A")
    b = sorted(s["pos"] for s in gm.structures if s["team"] == "B")
    assert a == b
    ca = sorted(gm.rot(c["pos"]) for c in gm.camps if c["team"] == "A")
    cb = sorted(c["pos"] for c in gm.camps if c["team"] == "B")
    assert ca == cb
    walls = {tuple(sorted(w)) for w in gm.walls}
    assert all(tuple(sorted((gm.rot(a), gm.rot(b)))) in walls for a, b in gm.walls)


def test_camp_counts(gm):
    for team in "AB":
        k = [c["kind"] for c in gm.camps if c["team"] == team]
        assert (k.count("small"), k.count("medium"), k.count("large")) == (4, 4, 3)   # spec: 4 / 4 / 3


def test_objectives_on_river(gm):
    for p in [gm.objectives["centre"], gm.objectives["behemoth"], gm.objectives["data_cache"]]:
        assert p[1] == gm.river_y
        assert math.isclose(dist(p, gm.mainframe("A")), dist(p, gm.mainframe("B")))


def test_lanes_and_camps_clear_of_walls(gm):
    for team in "AB":
        for pts in gm.lane_paths[team].values():
            for i in range(len(pts) - 1):
                assert all(seg_seg_dist(pts[i], pts[i + 1], a, b) > 5 for a, b in gm.walls)
    for c in gm.camps:
        assert gm.clear_of_walls(c["pos"], 3)


# ---------- walls block movement ----------

def test_paths_never_cross_walls(gm, nav):
    """2,000 random trips across the map: no path segment passes through or touches a wall."""
    rng = random.Random(20261208)
    for _ in range(2000):
        while True:
            a = (rng.uniform(2, gm.W - 2), rng.uniform(2, gm.H - 2))
            b = (rng.uniform(2, gm.W - 2), rng.uniform(2, gm.H - 2))
            if gm.clear_of_walls(a, CLEARANCE + 1) and gm.clear_of_walls(b, CLEARANCE + 1):
                break
        p = nav.find_path(a, b)
        assert p[0] == a and p[-1] == b
        for i in range(len(p) - 1):
            for w0, w1 in gm.walls:
                assert seg_seg_dist(p[i], p[i + 1], w0, w1) > CLEARANCE * 0.99


def test_sector_entered_through_entrances(gm, nav):
    """A trip from a lane into a walled Sector crosses the Sector's edge only through a gap."""
    x0, y0, x1, y1 = gm.sectors[("A", "West")]
    inside = (110.0, 140.0)
    for start in [(20.0, 130.0), (176.0, 300.0), (110.0, 30.0), (200.0, 120.0)]:
        p = nav.find_path(start, inside)
        for i in range(len(p) - 1):
            for w0, w1 in gm.walls:
                assert seg_seg_dist(p[i], p[i + 1], w0, w1) > CLEARANCE * 0.99


# ---------- travel times match the map spec ----------

def _walk_time(start, goal, speed):
    w = World(waves=False)
    w.heroes_data = {"T": {"role": "test", "move_speed": speed}}
    u = w.add_hero("A", "T", pos=start)
    w.order_move(u.uid, goal)
    length = path_length(u.path)
    while u.wp < len(u.path):
        w.step()
        assert w.t < 600
    return w.t, length


@pytest.mark.parametrize("goal,spec_m,spec_s", [
    ((176.0, 165.0), 143, 20),      # Mainframe to own mid Pillar, 7.0 m/s: spec 143 m, 20 s
    ((176.0, 220.0), 198, 28),      # Mainframe to river centre: spec 198 m, 28 s
])
def test_travel_times_match_spec(gm, goal, spec_m, spec_s):
    t, length = _walk_time(gm.mainframe("A"), goal, 7.0)
    assert round(length) == spec_m
    assert abs(t - length / 7.0) <= DT + 1e-9          # walked at exactly 7.0 m/s, to the step
    assert round(t) == spec_s


def test_walls_lengthen_the_behemoth_trip(gm):
    """Spec: 212 m in a straight line; 'the walls add a little'."""
    t, length = _walk_time(gm.mainframe("A"), gm.objectives["behemoth"], 7.0)
    assert 212 <= length <= 212 * 1.10


# ---------- trooper waves ----------

def test_waves_spawn_on_time():
    w = World()
    w.run_until(125.0)
    spawns = [e["t"] for e in w.log if e["e"] == "wave_spawn"]
    assert spawns == [30.0, 60.0, 90.0, 120.0]       # spec: first at 0:30, then every 30 s
    names = [u.name for u in w.units.values() if u.kind == "trooper"]
    names += [e["name"] for e in w.log if e["e"] == "trooper_death"]      # since Phase 2 troopers die
    # mid: 3 close + 1 ranged; side lanes: 4 close + 1 ranged (Dan, Dec 11)
    assert len(names) == len(set(names)) == 4 * 2 * (len(WAVE_MAKEUP) + 2 * len(WAVE_MAKEUP_SIDE))
    for team in "AB":
        for lane in ("left", "mid", "right"):
            mine = [n for n in names if n.startswith("%s-%s-" % (team, lane))]
            last = len(WAVE_MAKEUP) if lane == "mid" else len(WAVE_MAKEUP_SIDE)
            assert sum(n.endswith("-%d" % last) for n in mine) == 4 and len(mine) == 4 * last


def test_first_waves_meet_at_the_river():
    """With no Heroes, both teams' first waves meet at the river in every lane, at the same moment and
    the same distance from the river. (Since Phase 2 they fight where they meet; first contact is a
    ranged trooper firing from 11.5 m, so each side is within about 8 m of the river.)"""
    w = World()
    w.run_until(70.0)
    first = {}
    for e in w.log:
        if e["e"] == "trooper_engage":
            team, lane = e["name"].split("-")[0], e["name"].split("-")[1]
            first.setdefault((team, _phys(team, lane)), e)
    assert len(first) == 6
    for e in first.values():
        assert abs(e["pos"][1] - w.map.river_y) <= 8.0
    for lane in ("left", "mid", "right"):
        a, b = first[("A", lane)], first[("B", lane)]
        assert a["t"] == b["t"]
        assert abs((a["pos"][1] - w.map.river_y) + (b["pos"][1] - w.map.river_y)) < 1e-6


def test_troopers_walk_at_their_speed():
    w = World()
    w.run_until(40.0)                         # first wave spawned at 30.0, walked 10 s
    lead = [u for u in w.units.values() if u.kind == "trooper" and u.name.endswith("-1")]
    for u in lead:
        assert math.isclose(u.progress, TROOPER_SPEED * 10.0, abs_tol=TROOPER_SPEED * DT + 1e-6)


def test_deterministic():
    a, b = World(), World()
    a.run_until(90.0)
    b.run_until(90.0)
    assert a.snapshot() == b.snapshot() and a.log == b.log


def test_troopers_queue_without_overlap():
    """Troopers walking their lane (not fighting) never stand on the same spot as a teammate."""
    w = World()
    w.run_until(150.0)
    for team in "AB":
        for lane in ("left", "mid", "right"):
            ps = sorted(u.progress for u in w.units.values() if u.kind == "trooper" and u.team == team
                        and u.lane == lane and u.progress > 0 and u.target is None and not u.engaged)
            assert all(b - a >= 1.0 for a, b in zip(ps, ps[1:]))
