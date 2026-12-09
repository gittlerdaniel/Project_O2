"""Phase 6a: the laning brain. Proofs from the Phase 6 plan."""
import pytest

from o2.brain import Brain, BUILDS, lh_chance
from o2.items import ITEMS, TIER_COST
from o2.world import World, DT
from tests.test_phase4 import gm, nav, hero, trooper  # noqa: F401
from tools.phase6a import run_laning


class Forced:
    def __init__(self, x):
        self.x = x

    def random(self):
        return self.x


@pytest.fixture
def arena(gm, nav):
    return World(gm, nav, waves=False, structures=False, jungle=False)


def test_last_hit_chance_curve():
    assert lh_chance(45) == pytest.approx(0.50) and lh_chance(98) == pytest.approx(0.95)
    assert lh_chance(70) < lh_chance(75) < lh_chance(80)
    w = World(waves=False, structures=False, jungle=False, seed=3)
    for r in (70, 80):
        n = 5000
        ok = sum(w.roll("lh", "Cyrus", "left", ("t", k // 4, "right", k % 4), round(k * 0.1, 1)) < lh_chance(r)
                 for k in range(n))
        assert abs(ok / n - lh_chance(r)) < 0.02


def _lane_setup(w):
    me = hero(w, "A", "Cyrus", (45.5, 150.0))
    b = Brain(w, {me.uid: "left"})
    t = trooper(w, "B", (45.5, 160.0))
    t.hp = 60.0                                   # Cyrus hits for ~100: last-hittable
    w.update_vision(force=True)
    return me, b, t


def test_last_hit_taken_when_roll_succeeds(arena):
    w = arena
    me, b, t = _lane_setup(w)
    w.rng = Forced(0.0)
    b._last_hit(me)
    w.step()
    assert not t.alive and me.last_hits == 1


def test_missed_last_hit_is_not_retried(arena):
    w = arena
    me, b, t = _lane_setup(w)
    w.rng = Forced(0.99)
    b._last_hit(me)
    assert t.uid in b.state[me.uid]["missed"] and me.mode != "attack"
    w.rng = Forced(0.0)
    b._last_hit(me)
    assert me.mode != "attack"


def test_no_last_hit_on_a_healthy_trooper(arena):
    w = arena
    me, b, t = _lane_setup(w)
    t.hp = 400.0
    w.rng = Forced(0.0)
    b._last_hit(me)
    assert me.mode != "attack" and b.stats[me.uid]["lh_tries"] == 0


def test_low_health_recalls_or_retreats(arena):
    w = arena
    me = hero(w, "A", "Manzo", (45.5, 150.0))
    b = Brain(w, {me.uid: "left"})
    me.hp = 0.25 * me.max_hp
    w.update_vision(force=True)
    b._decide(me)
    assert me.mode == "recall"
    me2 = hero(w, "A", "Cyrus", (60.0, 150.0))
    foe = hero(w, "B", "Zofia", (60.0, 160.0))
    b2 = Brain(w, {me2.uid: "left"})
    me2.hp = 0.25 * me2.max_hp
    w.update_vision(force=True)
    b2._decide(me2)
    assert me2.mode == "move"                        # enemy Hero in sight within 20 m: walk away first


def test_shop_follows_build_and_sells_cheapest_tier1(arena):
    w = arena
    me = hero(w, "A", "Zofia", None)                 # at the Mainframe
    b = Brain(w, {me.uid: "right"})
    me.souls = 2 * TIER_COST[1] + 100
    b.shop(me)
    assert me.items == BUILDS["Zofia"][:2]
    me.items = ["Hip Dagger", "Squire's Sword", "Chainmail", "Hearty Charm", "Focus Charm"]
    me.souls = TIER_COST[2]
    b.shop(me)
    assert "Giant's Blade" in me.items and len(me.items) == 5
    assert "Hip Dagger" in me.items and "Squire's Sword" in me.items      # off-build items are sold first
    assert "Chainmail" not in me.items
    me.items = ["Hip Dagger", "Squire's Sword", "Giant's Blade", "Storm Gauntlet", "Bloodthirst"]
    me.souls = TIER_COST[2] + 100
    b.shop(me)                                       # full of build items: sells the earliest Tier 1, buys on
    assert me.items[-1] == "Wound Fester" and "Hip Dagger" not in me.items
    me.souls = 3 * TIER_COST[2]
    b.shop(me)                                       # never buys back what it sold
    assert "Hip Dagger" not in me.items and "Resilience" in me.items


def test_mirrored_laning_game_is_even():
    w, b, extra = run_laning(seed=0)
    assert sum(extra["tower_ticks"].values()) == 0, "a laner stood inside an enemy structure's range"
    by = {(w.units[u].team, w.units[u].name): w.units[u] for u in b.lanes}
    for (team, name), a in by.items():
        if team != "A":
            continue
        o = by[("B", name)]
        assert (a.last_hits, a.kills, a.deaths, a.level, round(a.souls_earned), a.items) == \
               (o.last_hits, o.kills, o.deaths, o.level, round(o.souls_earned), o.items), name
    assert sum(u.last_hits for u in by.values()) > 100
    assert any(e["e"] == "buy" for e in w.log) and any(e["e"] == "recall_done" for e in w.log)
    # every dip under 30% health ends in a recall or a death within 20 s
    for uid, t in extra["low"]:
        u = w.units[uid]
        nxt = [e for e in w.log if e["t"] >= t - 0.05 and e.get("team") == u.team and e.get("name") == u.name
               and e["e"] in ("recall_start", "hero_death")]
        assert nxt and nxt[0]["t"] - t <= 20.0


def test_skill_80_beats_70():
    w, b, extra = run_laning(seed=2, rating_a=80, rating_b=70)
    tot = {t: [0, 0.0] for t in "AB"}
    for u in b.lanes:
        h = w.units[u]
        tot[h.team][0] += h.last_hits
        tot[h.team][1] += h.souls_earned
    assert tot["A"][0] > tot["B"][0] and tot["A"][1] > tot["B"][1]
    assert sum(extra["tower_ticks"].values()) == 0
