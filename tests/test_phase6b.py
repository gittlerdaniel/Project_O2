"""Phase 6b: jungle and objectives. Proofs from the Phase 6 plan: the jungler's income against the jungle's
full value; teams contest when stronger and concede when weaker; every objective is answered on time."""
import pytest

from o2.brain import Brain
from o2.world import World, MANTICORE, BASILISK, TITHE, TARRASQUE
from tests.test_phase4 import gm, nav  # noqa: F401
from tools.phase6a import run_laning
from tools.phase6b import jungle_share

ROSTER = [("Warden", "left"), ("Sunshine", "left"), ("Captain", "mid"), ("Diplomat", "right"), ("Firefighter", "right"),
          ("Peace", "jungle")]


def _teams(gm, nav, n_a=6, n_b=6, near_a=None, near_b=None):
    """Both teams at full health; the first `near_*` Heroes of each team stand by the Manticore."""
    w = World(gm, nav, waves=False, structures=True, jungle=True)
    w.t = MANTICORE["first"] - 1.0
    lanes = {}
    spot = w.map.objectives["manticore"]
    for team, n, near in (("A", n_a, near_a), ("B", n_b, near_b)):
        for i, (name, lane) in enumerate(ROSTER[:n]):
            u = w.add_hero(team, name, slot=i)
            if near is not None and i < near:
                dy = -10.0 if team == "A" else 10.0
                u.pos = (spot[0] + i - 2.5, spot[1] + dy)
            u.damage *= 6                                      # strong enough to kill the Manticore, so only
            lanes[u.uid] = lane                                # the contest check decides
    b = Brain(w, lanes)
    w.update_vision(force=True)
    return w, b


def test_contest_when_stronger_concede_when_weaker(gm, nav, monkeypatch):
    """The strength rule (still used for dens, the Tithe, and a Manticore a team may give up)."""
    import o2.teamplan as tp
    monkeypatch.setattr(tp, "MUST_CONTEST", False)
    w, b = _teams(gm, nav, near_a=6, near_b=2)            # 6 of A by the Manticore, 2 of B
    ca, cb = b.plan_team("A")["manticore"], b.plan_team("B")["manticore"]
    assert ca["call"] == "go" and ca["ratio"] >= 0.9
    assert cb["call"] == "concede" and cb["ratio"] < 0.75


def test_wait_between_75_and_90_percent(gm, nav, monkeypatch):
    w, b = _teams(gm, nav, near_a=6, near_b=6)
    import o2.teamplan as tp
    monkeypatch.setattr(tp, "MUST_CONTEST", False)
    orig = b.strength
    b.strength = lambda team, side, pos: 82.0 if side == team else 100.0   # 82% of the enemy's strength
    assert b.plan_team("A")["manticore"]["call"] == "wait"
    b.strength = lambda team, side, pos: 95.0 if side == team else 100.0
    assert b.plan_team("A")["manticore"]["call"] == "go"
    b.strength = lambda team, side, pos: 80.0 if side == team else 100.0   # once going, stays until under 75%
    assert b.plan_team("A")["manticore"]["call"] == "go"
    b.strength = lambda team, side, pos: 70.0 if side == team else 100.0
    assert b.plan_team("A")["manticore"]["call"] == "concede"
    b.strength = orig


def test_manticore_is_contested_not_given_up(gm, nav):
    """Dan, Dec 12: a team that isn't clearly behind contests the Manticore instead of giving it up."""
    w, b = _teams(gm, nav, near_a=6, near_b=2)
    cb = b.plan_team("B")["manticore"]
    assert cb["call"] in ("go", "wait") and cb.get("must")


def test_tarrasque_needs_the_whole_team(gm, nav):
    w, b = _teams(gm, nav)
    hs = [h for h in w.units.values() if h.kind == "hero" and h.team == "A"]   # damage x6: a strong late team
    assert b.can_kill(hs, TARRASQUE["hp"], TARRASQUE["dps"], "tarrasque")
    assert not b.can_kill(hs[:5], TARRASQUE["hp"], TARRASQUE["dps"], "tarrasque")   # 5 Heroes: 20% resist


def _game(seed):
    w, b, extra = run_laning(seed, minutes=30, jungle=True, swap_b=True)
    calls = [(e["t"], e["team"], e["objective"], e["call"]) for e in w.log if e["e"] == "team_call"]
    spawns = []
    for e in w.log:
        if e["e"] == "basilisk_spawn":
            spawns.append((e["t"], e["den"]))
        elif e["e"] == "tithe_spawn":
            spawns.append((e["t"], "tithe"))
        elif e["e"] in ("manticore_spawn", "tarrasque_spawn"):
            spawns.append((e["t"], e["e"].split("_")[0]))
    dens = {d["id"]: d["pos"] for d in w.dens}
    from o2.brain import GROUP_LATE, JUNGLER_GROUPS, GROUP_FROM
    share = jungle_share(w, until=GROUP_FROM if GROUP_LATE and JUNGLER_GROUPS else None)   # Dan, Dec 14
    return calls, spawns, dens, share, w.map.river_y


@pytest.fixture(scope="module")
def games():
    from multiprocessing import Pool
    with Pool(2) as pool:
        return pool.map(_game, [61, 62, 63, 64])   # Dan, Dec 15: 4 games (was 2) so one odd game can't flip the shares


def test_jungler_takes_its_jungle(games):
    """The jungler (Lilith since the Dec 14 OVERDRIVE removal; was the Peace dummy) takes most of her own jungle's
    value; her team takes at least 80% of it. Judged up to 25:00 (Dan, Dec 14), when the jungler joins the group."""
    from o2.kits_o2 import O2_JUNGLER
    full_all = peace_all = mine_all = 0.0          # Dan, Dec 15: judged over all the games together, not one at a time
    for calls, spawns, dens, share, ry in games:
        for team, (full, took) in share.items():
            full_all += full
            peace_all += took.get((team, O2_JUNGLER), 0.0)
            mine_all += sum(v for (t, n), v in took.items() if t == team)
    assert peace_all >= 0.60 * full_all, (peace_all, full_all)   # 60% (Dan, Dec 22: was 70% (Dec 10), 75% before; mid-game ganks and fight roams cost camps - 64% on the suite seeds)
    assert mine_all >= 0.80 * full_all, (mine_all, full_all)     # 80% (Dan, Dec 9; was 85% before 6c-1 fights)


def test_every_objective_answered_on_time(games):
    """The Manticore and the Tarrasque: each team has made its call by the time they appear. The Tithe and the
    Basilisk dens (Dan, Dec 11): laners farm first and rotate for these only with a good wave state, so a call
    can wait or never come; each team still calls the Tithe and at least one den of its own during the game."""
    for calls, spawns, dens, share, ry in games:
        for t, key in spawns:
            if key.startswith("den-") or key == "tithe":
                continue
            for team in ("A", "B"):
                made = [c for c in calls if c[1] == team and c[2] == key and c[0] <= t + 2.0]
                assert made, (key, team, t)
        for team in ("A", "B"):
            assert any(c[1] == team and c[2] == "tithe" for c in calls), (team, "tithe")
            own = [k for k, p in dens.items() if abs(p[1] - ry) < 1.0 or ((p[1] < ry) == (team == "A"))]
            assert any(c[1] == team and c[2] in own for c in calls), (team, "dens")
