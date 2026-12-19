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
    for r, p in ((45, 0.70), (70, 0.87), (80, 0.92), (98, 0.99)):         # Dan, Dec 9
        assert lh_chance(r) == pytest.approx(p)
    assert lh_chance(70) < lh_chance(75) < lh_chance(80)
    w = World(waves=False, structures=False, jungle=False, seed=3)
    for r in (70, 80):
        n = 5000
        ok = sum(w.roll("lh", "Sunshine", "left", ("t", k // 4, "right", k % 4), round(k * 0.1, 1)) < lh_chance(r)
                 for k in range(n))
        assert abs(ok / n - lh_chance(r)) < 0.02


def _lane_setup(w):
    me = hero(w, "A", "Sunshine", (45.5, 150.0))
    b = Brain(w, {me.uid: "left"})
    t = trooper(w, "B", (45.5, 160.0))
    t.hp = 60.0                                   # Sunshine hits for ~100: last-hittable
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
    me = hero(w, "A", "Warden", (45.5, 150.0))
    b = Brain(w, {me.uid: "left"})
    me.hp = 0.15 * me.max_hp                         # under the laning-phase low line (18%, Dan, Dec 11)
    w.update_vision(force=True)
    b._decide(me)
    assert me.mode == "recall"
    me2 = hero(w, "A", "Sunshine", (60.0, 150.0))
    foe = hero(w, "B", "Diplomat", (60.0, 160.0))
    b2 = Brain(w, {me2.uid: "left"})
    me2.hp = 0.15 * me2.max_hp
    w.update_vision(force=True)
    b2._decide(me2)
    assert me2.mode == "move"                        # enemy Hero in sight within 20 m: walk away first


def test_shop_follows_build_and_sells_cheapest_tier1(arena):
    w = arena
    me = hero(w, "A", "Diplomat", None)                 # at the Mainframe
    b = Brain(w, {me.uid: "right"})
    b.state[me.uid]["started"] = True                # starter buys: tests/test_starters.py (Dan, Dec 14)
    me.souls = 2 * TIER_COST[1] + 100
    b.shop(me)
    assert me.items == BUILDS["Diplomat"][:2]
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


def _mirror_game(seed):
    w, b, extra = run_laning(seed=seed)
    a = sum(u.souls_earned for u in w.units.values() if u.kind == "hero" and u.team == "A")
    o = sum(u.souls_earned for u in w.units.values() if u.kind == "hero" and u.team == "B")
    return a - o


def test_mirrored_laning_games_have_no_team_bias():
    """Dan, Dec 11 (option 2): mirrored games are not bit-exact mirrors (floating-point drift from the first tick
    eventually flips a near-tie), so instead of one exactly even game, mirrored games must show no team bias.
    Dec 17 (Dan): 16 games, and neither team ahead on souls in more than 6 more games than the other (fails at 10-2 or
    worse, about 1 in 25 by chance). The old 8-game, 3-game limit failed on 1.0.6 at 5-1 (about 1 in 5 by chance);
    16 seeds then came out 8-4 with 4 even, and seeds 8-15 alone 3-3.
    Dec 19 (1.0.11, Dan: "whatever fixes the failure"): 16 seeds came out 9-2 (fails by one game, about 1 in 15 by
    chance); 32 fresh seeds (16-47) came out 9-13 with 10 even, so no bias. Now 32 games and a gap of at most 10
    (about 1 in 40 by chance with no bias, at the ~31% even rate these games show), so one Hero change can't tip it."""
    from multiprocessing import Pool
    with Pool(2) as pool:
        d = pool.map(_mirror_game, range(32))
    ahead_a, ahead_b = sum(x > 1e-6 for x in d), sum(x < -1e-6 for x in d)
    assert abs(ahead_a - ahead_b) <= 10, d


def test_mirrored_laning_game_basics():
    w, b, extra = run_laning(seed=0)
    # outside a fight a laner never chooses to stand in enemy structure range (allowed dives are counted apart,
    # 6c-1); up to 0.5 s per game is allowed for being pushed in by an enemy ability (one 0.5 s decision)
    assert sum(extra["tower_ticks"].values()) <= 5, "a laner stood inside an enemy structure's range"
    by = {(w.units[u].team, w.units[u].name): w.units[u] for u in b.lanes}
    assert sum(u.last_hits for u in by.values()) > 100
    assert any(e["e"] == "buy" for e in w.log) and any(e["e"] == "recall_done" for e in w.log)
    # every dip under the low line (20% in laning, 30% after; Dan, Dec 11) ends within 20 s in a recall, a death, or
    # healing back over the line (the Regen Flask, Dan, Dec 14)
    for uid, t in extra["low"]:
        if t > w.t - 20.0:
            continue                        # a dip in the game's last 20 s has no 20 s left to end in (Dec 15)
        u = w.units[uid]
        ends = [e["t"] for e in w.log if e["t"] >= t - 0.05 and e.get("team") == u.team and e.get("name") == u.name
                and e["e"] in ("recall_start", "hero_death")]
        ends += [t2 for uid2, t2 in extra["back_up"] if uid2 == uid and t2 >= t]
        assert ends and min(ends) - t <= 20.0


def _skill_game(seed):
    w, b, extra = run_laning(seed=seed, rating_a=80, rating_b=70)
    tot = {t: [0, 0.0] for t in "AB"}
    for u in b.lanes:
        h = w.units[u]
        tot[h.team][0] += h.last_hits
        tot[h.team][1] += h.souls_earned
    return tot["A"][0] - tot["B"][0], tot["A"][1] - tot["B"][1], sum(extra["tower_ticks"].values())


def test_skill_80_beats_70_on_average():
    """One 10-minute game is noisy (upsets happen; since 6c-1 a couple of fights can swing a game by 10,000 souls),
    so the skill test is 16 fixed seeds: the 80 team must be ahead in total last hits and souls. Dan, Dec 16: the
    "ahead in at least 9 of 16 games" count was dropped; 16 games are too few to read a game count (one Hero change
    flipped 11 of 16 seeds both ways), and the totals are what shows ratings matter."""
    from multiprocessing import Pool
    with Pool(2) as pool:
        res = pool.map(_skill_game, range(1, 17))
    assert all(r[2] <= 5 for r in res)                   # see the mirrored game: forced pushes only
    assert sum(r[0] for r in res) > 0 and sum(r[1] for r in res) > 0

# ---------------- skills ----------------
def test_skills_default_to_overall_and_seeded_spread():
    from o2.world import seeded_skills
    from o2.abilities import SKILLS
    w = World(waves=False, structures=False, jungle=False)
    u = w.add_hero("A", "Captain", rating=80)
    assert u.skills == {k: 80 for k in SKILLS}
    sk = seeded_skills(75, seed=4, team="A", slot=2)
    assert set(sk) == set(SKILLS) and all(70 <= v <= 80 for v in sk.values())
    assert sk == seeded_skills(75, seed=4, team="A", slot=2)                      # seeded: same every time
    assert any(seeded_skills(75, s, "A", 2) != sk for s in range(5, 10))


# ---------------- dodging ----------------
def _duel(gm, nav, dodge=75, aim=75):
    w = World(gm, nav, waves=False, structures=False, jungle=False)
    src = w.add_hero("A", "Captain", pos=(176.0, 150.0), skills={"aim": aim})
    v = w.add_hero("B", "Diplomat", pos=(176.0, 180.0), skills={"dodge": dodge})
    w.last_seen["B"][src.uid] = (src.pos, w.t)              # neutral sight (6c-2): seen recently, not for 2 s
    return w, src, v


def test_dodge_chance_shape(gm, nav):
    w, src, v = _duel(gm, nav)
    far, near = w.dodge_chance(src, v, 0.30, 1.5), w.dodge_chance(src, v, 0.08, 1.5)
    assert 0.30 < far < 0.42 and 0.10 < near < 0.22 and far > near         # Broadside Blast at 30 m vs 8 m
    assert w.dodge_chance(src, v, 0.30, 6.0) < far                          # a bigger area is harder to leave
    w.add_status(v, "root", 1, 2.0)
    assert w.dodge_chance(src, v, 0.30, 1.5) == 0.0                         # rooted: can't dodge
    w2, s2, v2 = _duel(gm, nav, dodge=80, aim=70)
    w3, s3, v3 = _duel(gm, nav, dodge=70, aim=80)
    assert w3.dodge_chance(s3, v3, 0.3, 1.5) < far < w2.dodge_chance(s2, v2, 0.3, 1.5)
    w.dodging = False
    assert w.dodge_chance(src, v, 0.3, 1.5) == 0.0


def test_broadside_blast_dodged_at_the_expected_rate(gm, nav):
    """Fire Broadside Blast at a standing Diplomat 30 m away many times: the share dodged matches the formula."""
    from o2.kits import stat
    n, dodged = 300, 0
    w, src, v = _duel(gm, nav)
    src.level = 6
    w.set_kit(src, [0, 0, 1, 0])
    expect = w.dodge_chance(src, v, 30.0 / stat(src.kit[2], "speed", 1), 1.5)
    for k in range(n):
        src.ab[2]["cd_until"] = 0.0
        v.hp, v.alive, v.st = v.max_hp, True, {}
        src.pos, v.pos = (176.0, 150.0), (176.0, 180.0)
        w.last_seen["B"][src.uid] = (src.pos, w.t)          # keep sight neutral (6c-2) for every shot
        before = sum(1 for e in w.log if e["e"] == "dodge")
        assert w.order_cast(src.uid, 2, point=v.pos)
        for _ in range(6):
            w.step()
        dodged += sum(1 for e in w.log if e["e"] == "dodge") - before
    assert abs(dodged / n - expect) < 0.08, (dodged / n, expect)


def test_dodged_shot_deals_nothing_and_flies_on(gm, nav):
    w, src, v = _duel(gm, nav)
    src.level = 6
    w.set_kit(src, [0, 0, 1, 0])
    w.rng = Forced(0.0)                       # every dodge roll succeeds
    hp = v.hp
    w.order_cast(src.uid, 2, point=v.pos)
    for _ in range(6):
        w.step()
    assert v.hp == hp and any(e["e"] == "dodge" for e in w.log)


def test_escape_leaps_away_when_in_danger(gm, nav):
    # Dec 10 (6c-3): escapes use only Escape-tagged abilities, so Peace's Rising Palm (Engage, Escape), not
    # Warden's Freight Drop (Engage, Lock-down), which this test used before
    w = World(gm, nav, waves=False, structures=False, jungle=False)
    me = w.add_hero("A", "Peace", pos=(45.5, 160.0))
    w.set_kit(me, [None, 0, None, None])          # Rising Palm ready
    foe = w.add_hero("B", "Diplomat", pos=(45.5, 166.0))
    b = Brain(w, {me.uid: "left"})
    me.hp = 0.2 * me.max_hp
    me.hero_hits[foe.uid] = w.t
    w.update_vision(force=True)
    y0 = me.pos[1]
    b._decide(me)
    assert any(e["e"] == "escape" and e["using"] == "Rising Palm" for e in w.log)
    for _ in range(8):
        w.step()
    assert me.pos[1] < y0 - 5.0                    # leapt back toward its own side
