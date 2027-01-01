"""Phase 6a: the laning brain (Project O2: Phase 6 Plan, step 6a).

One Brain runs every Hero on the map. It only uses what the Hero's team can see (fog of war), plus where it
last saw each enemy. It decides every 0.5 s; last hits are a per-tick reflex, because a basic attack lands the
tick it is fired.

What a laner does, in order of priority:
  1. dead: nothing.  recalling: wait.  in base: shop, then walk to lane.
  2. enemy troopers attacking it (and under 90% health): step 8 m back along the lane.
     health under 30%: walk back toward its own tower and recall once no enemy Hero is in sight within 20 m
     and no trooper is attacking it.
  3. next item affordable and no enemy trooper within 15 m: recall to shop.
  4. kill attempt: its (and a lane partner's) 3 s burst beats the enemy Hero's health, and the enemy is not
     under its own tower: attack with everything.
  5. trade: ahead on health by 10 points or more, enemy Hero in reach and not under its tower, at most one
     enemy trooper near: basic attacks (and its self-buffs) for 2 s, then back off.
  6. poke: a damage ability that reaches the enemy Hero is ready, and no enemy trooper is within 11.5 m
     (poking a Hero pulls the enemy wave onto the poker, League minion rule).
  7. otherwise stand behind its own wave and last hit; never inside an enemy structure's range. While an enemy
     Hero has a poke ready that reaches it, it waits out of reach (up to 20 m back) and steps in only for a
     trooper that is about to be last-hittable.

Skill: each last-hit chance succeeds with a chance set by the Hero's rating (PLACEHOLDER curve, see LH_CHANCE).
"""
from .geometry import dist as _raw_dist


def dist(a, b):
    """Distances the brain compares are rounded, so mirrored positions (equal up to float noise) decide alike."""
    return round(_raw_dist(a, b), 4)
from .items import ITEMS, TIER_COST, MAX_ITEMS, FLASK, KEEPS
from .item_fit import HEALERS, OWN_HEAL_CUT
from .kits import stat
from .world import DT, STRUCT_RANGE, ACQUIRE
from .teamplan import TeamPlanMixin, PLAN_EVERY
from .jobs import JobsMixin
from .siege import SiegeMixin
from .fights import FightMixin

DECIDE_EVERY = 0.5
SAFE_MARGIN = 2.0              # m outside an enemy structure's range
LOW_HP = 0.30                  # back under 30% (Phase 6 plan)
LOW_CLEAR = 0.50               # ...and stays backing until healed to this (Dec 10)
SHOVE_WAIT = 20.0              # s a laner who can afford its item spends pushing the wave before it recalls (Dan)
TEMPO_HP = 0.40                # recall under this health when its wave is pushed (Dan, Dec 10; 0.60 -> 0.40 Dec 11)
RESET_BEFORE = (60.0, 75.0)    # s before a Manticore or Tarrasque spawn: hurt Heroes reset (Dan, Dec 10)
RESET_HP = 0.85                # "hurt" for that reset
TRADE_LEAD = 0.10
TRADE_TIME = 2.0
BEHIND = {"melee": 3.0, "ranged": 6.0}   # m behind the front of the own wave (placeholder)
FARM_NEAR = 25.0               # m: a lane partner leaves last hits to its farmer within this distance (Dec 11; was
                               # the farmer's attack range + 2 m)
import os as _os
FARM_FIRST = _os.environ.get("O2_FARM_FIRST", "1") not in ("", "0")  # Dec 11: on (Claude's pick after the 8-game check)
# Dan, Dec 22 (test switch, off by default): a Hero on this kill streak (kills since its last death) stops being
# farm-first and joins sieges and team plays; 0 = off
STREAK_PLAYS = int(_os.environ.get("O2_STREAK_PLAYS", "0") or 0)
MEET = _os.environ.get("O2_MEET", "1") not in ("", "0")   # Dec 11: on (Claude's pick): wait where the waves will meet
DEN_ROTATE = _os.environ.get("O2_DEN_ROTATE", "1") not in ("", "0")   # test switch: farm-first laners rotate on a good wave
EARLY_LOW = float(_os.environ.get("O2_EARLY_LOW", "0.20") or 0)   # Dan, Dec 11 (standard; 20%, was 18%): during the laning phase a
                           # laner counts as low (backs off, recalls) only under this; 0 = off. Hurt (tempo) recalls
                           # are off during laning too (Claude's pick)
HOLDER_LOW = 0.15          # Dec 11 (O2_TARRASQUE_V2): Tarrasque holders back off and recall only under 15%
ROAM_IN_LANING = _os.environ.get("O2_ROAM_LANING", "1") not in ("", "0")   # standard (Dan, Dec 12)   # test (Dec 12): farm-first no longer blocks roams
MID_PRIO = _os.environ.get("O2_MID_PRIO", "1") not in ("", "0")   # standard (Dan, Dec 12)   # test (Dec 12): see 2b in _decide
SOAKERS = tuple(x for x in _os.environ.get("O2_SOAKERS", "").split(",") if x)   # off: all-three soaking halved kills in full games (Dec 12)
SOAK_GROUP = tuple(x for x in _os.environ.get("O2_SOAK_GROUP", "").split(",") if x)   # soakers who still join sieges,
                           # defending and objective plays (Dec 12 middle ground, e.g. "Vaelos")
SPIKE_PRIORITY = _os.environ.get("O2_SPIKE_PRIO", "") not in ("", "0")   # Dec 12 test: after laning, teammates leave
                           # last hits to a late-spike carry who hasn't spiked yet   # Dec 12 test: Heroes who
                           # stay farm-first all game (e.g. "Mara,Rev")
JUNGLER_GROUPS = _os.environ.get("O2_JUNGLER_GROUPS", "1") not in ("", "0")   # Dan, Dec 14 (C)
GROUP_LATE = _os.environ.get("O2_GROUP", "1") not in ("", "0")   # standard (Dan, Dec 12): late game the team groups up
GROUP_FROM = 25 * 60                             # from 25:00 the five laners share one lane (the jungler keeps jungling)
# Dan, Dec 23 (test switch, off by default): "14 kills pre 20 minutes without just ending the game is stupid". A team this
# many kills ahead stops farming first and groups up right away instead of at GROUP_FROM; one-way (it stays grouped). 0 = off
END_KILLS = int(_os.environ.get("O2_END_KILLS", "0") or 0)
GROUP_SWITCH = 0.10                              # moves to another lane only if that wave is 10% of the lane further up
SAME_SNAPSHOT = _os.environ.get("O2_SAME_SNAPSHOT", "1") not in ("", "0")   # Dan, Dec 13: fix 2 (standard)
ALT_ORDER = _os.environ.get("O2_ALT_ORDER", "1") not in ("", "0")   # standard (Dan, Dec 12): fixes the team-B side bias
LANE_SWAP = _os.environ.get("O2_LANE_SWAP", "") not in ("", "0")   # Dec 12 test: see lane_swaps
MEET_AHEAD = 15.0
SIDE_HG = float(_os.environ.get("O2_SIDE_HG", "0") or 0)   # Dec 11 test (Dan): side laners' speed bonus walking
SIDE_HG_MAX = 45.0         # back from base; 0.16 makes the 37 s walk about 32 s. Ends near an enemy, when hurt, or
                           # after this many seconds          # m: at most this far ahead of its own wave's front
FARM_FIRST_NEAR = 60.0     # m: a farm-first laner still joins the Manticore when it is this close to it
FARM_AFTER = float(_os.environ['O2_FARM_AFTER']) if _os.environ.get('O2_FARM_AFTER') else None   # test switch (s)
POKE_BACKOFF = 20.0            # m: furthest a laner backs off to wait out an enemy poke (placeholder)
POKE_BACK_HP = 1.01            # it backs off for a ready enemy poke only under this health share (1.01 = always;
                               # Dec 11 test: 0.70 - healthy laners hold at the wave and take the poke)
POKE_KINDS = ("bolt", "orb", "net", "chill_cone", "drain_cone", "spray", "cone_strike",
              "fireball", "chain", "heckle", "sweep", "dot", "appraise", "salvo",
              "cask", "pierce_line", "band", "ink_blot", "paint_wall", "barbed_bolt", "curse", "ball", "stars", "rot", "proof", "kindle",
              "skip_stone", "ricochet", "minds_eye", "scatter", "overcast")   # + O2 Heroes (Poke-tagged, Dec 13)
SELF_KINDS = ("self_barrier", "self_buff", "reflect_barrier", "stance", "rally", "empower", "ward", "chug", "gallop",
              "vessel", "gloaming", "still_point", "deflect", "scales", "overcharge", "echo", "pact")
NO_DMG_KINDS = SELF_KINDS + ("trap", "ascend", "hailfire", "fan", "roll", "vanish", "inspire", "ally_heal", "mark",
                             "trailblazer", "tonic", "whet", "shell", "warding", "roar", "chalice", "blessing", "puffball", "infestation",
                             "talon", "fang", "shed", "edge")
O2_SELF_ULTS = ("ascend", "hailfire", "fan", "banner", "nailstorm", "warpath", "typhoon", "sentinels", "kitsune",
                "storm")       # self-cast ultimates (only when asked for by kind)
NEAR_KINDS = ("aura", "spin", "self_bomb", "pulse", "slam", "global_pulse", "tether", "shared_round", "ripple", "whirl",
              "shove", "roar", "thunderclap", "hoofquake")
LEAP_KINDS = ("leap_slam", "launch", "bull_rush")

from .kits_o2 import BUILDS_O2      # noqa: E402
BUILDS = {   # draft role build lists (Phase 6 plan); bought in order
    "Warden": ["Hearty Charm", "Chainmail", "Titan Carapace", "Resilience", "Guardian Banner", "Warded Bulwark",
              "Duelist's Sash"],
    "Sunshine": ["Focus Charm", "Magic Talisman", "Guardian Banner", "Echo Stone", "Titan Carapace", "Archmage's Orb",
              "Last Stand"],
    "Captain": ["Crystal Essence", "Focus Charm", "Archmage's Orb", "Echo Stone", "Spellshredder", "Soul Drinker",
              "Last Stand"],
    "Diplomat": ["Hip Dagger", "Squire's Sword", "Giant's Blade", "Storm Gauntlet", "Bloodthirst", "Wound Fester",
              "Resilience"],
    "Firefighter": ["Hearty Charm", "Crystal Essence", "Warded Bulwark", "Soul Drinker", "Duelist's Sash",
               "Titan Carapace", "Resilience"],
    "Peace": ["Hunter's Knife", "Squire's Sword", "Wound Fester", "Giant's Blade", "Blink", "Bloodthirst",
             "Resilience"],
}
BUILDS.update(BUILDS_O2)
# Dan, Dec 14: starter items. O2_STARTERS=0 skips the starter and flask buys (Hunter's Knife and Beggar's Purse are
# starters either way).
STARTERS_ON = __import__("os").environ.get("O2_STARTERS", "1") not in ("", "0")
DRINK_AT = 0.65                                   # PICK
_ROSTER = {}


def _roster():
    if not _ROSTER:
        import json as _j, os as _o
        p = _o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), "data", "dragnarok_heroes.json")
        _ROSTER.update(_j.load(open(p))["heroes"])
    return _ROSTER


LH_CURVE = [(25, 0.564), (45, 0.70), (70, 0.87), (80, 0.92), (98, 0.99)]   # Dan, Dec 9 (straight lines between points);
                                                                            # 25 point: the 45-70 slope continued (Dan, Dec 16)
SKILL_FLOOR = 25.0      # Dan, Dec 16: every skill curve continues at its 45 slope down to 25 (public players); 45+ unchanged


def lh_chance(rating):
    """Chance a last-hit attempt is timed right, from the Last hitting skill (Dan, Dec 9)."""
    r = max(SKILL_FLOOR, min(98.0, float(rating)))
    for (r0, p0), (r1, p1) in zip(LH_CURVE, LH_CURVE[1:]):
        if r <= r1:
            return p0 + (p1 - p0) * (r - r0) / (r1 - r0)
    return LH_CURVE[-1][1]


def tower_lh(rating):
    """Dec 11 (Dan: farming under tower should be harder; Claude's numbers): a last-hit attempt on a trooper your
    own structure is shooting lands this much as often - 45 rating x0.80, 98 rating x0.97, straight line between
    (Dan, Dec 11: gentler; was x0.65 to x0.95)."""
    r = max(SKILL_FLOOR, min(98.0, float(rating)))
    return 0.80 + 0.17 * (r - 45.0) / 53.0


SKILL_GAP = __import__("os").environ.get("O2_SKILL_GAP", "") not in ("", "0")   # Dec 21 test switch (Claude's picks)
JUDGE_45, JUDGE_98 = (0.37, 0.03) if SKILL_GAP else (0.30, 0.05)


def judge_spread(fighting):
    """Fighting skill: how far off a Hero's read of a fight can be (PLACEHOLDER): 45 -> +/-30%, 98 -> +/-5%
    (O2_SKILL_GAP: 45 -> +/-37%, 98 -> +/-3%)."""
    f = max(SKILL_FLOOR, min(98.0, float(fighting)))
    return JUDGE_45 - (f - 45.0) / 53.0 * (JUDGE_45 - JUDGE_98)


def danger_factor(positioning):
    """Positioning skill: a Hero backs off once the visible enemy burst reaches this share of its health
    (PLACEHOLDER): 45 -> 130% (notices late), 75 -> 96%, 98 -> 70% (backs off early)."""
    p = max(SKILL_FLOOR, min(98.0, float(positioning)))
    return 1.30 - (p - 45.0) / 53.0 * 0.60


LOSING_RULE = False        # "losing lane plays safe" retired (Dan, Dec 12): no effect on lane deaths (112 vs 114, 8 games) or contests (3.46 vs 3.46 a game, 24 games)
LOSING_AT = 1.25           # a lane is lost for now when the enemies there read 25% stronger (Dan, Dec 11; was 1.1)...
BEATEN_FOR = 60.0          # ...and it was beaten there in the last 60 s: died, or lost a trade (Dec 11; was 90 s and
LOST_TRADE = 0.35          #    any retreat call). Lost trade = 35% of max health gone in 10 s with an enemy Hero near
LOSING_MAX = 60.0          # s: a losing lane re-checks after this long (Dec 11)
LOSING_HOLD = 15.0         # s the lane stays "losing" after the enemies were last seen
SAFE_AHEAD = 6.0           # m a laner on a losing lane may stand ahead of its own outermost structure


def _point_at(path, s):
    """The point `s` metres along a polyline."""
    s = max(0.0, s)
    for a, b in zip(path, path[1:]):
        L = _raw_dist(a, b)
        if s <= L:
            f = s / L if L > 0 else 0.0
            return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        s -= L
    return tuple(path[-1])


def _length(path):
    return sum(_raw_dist(a, b) for a, b in zip(path, path[1:]))


BASE_HEAL_TO = 0.95           # a Hero in base waits until it has healed this far before leaving (PLACEHOLDER)



def _snap(d):
    """A copy of a unit's or brain state's attributes deep enough that later changes to the live one don't show:
    containers are copied two levels down (statuses' lists, ability dicts, paths, barriers)."""
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out[k] = {kk: (list(vv) if isinstance(vv, list) else dict(vv) if isinstance(vv, dict) else vv)
                      for kk, vv in v.items()}
        elif isinstance(v, list):
            out[k] = [list(x) if isinstance(x, list) else dict(x) if isinstance(x, dict) else x for x in v]
        elif isinstance(v, set):
            out[k] = set(v)
        else:
            out[k] = v
    return out

class Brain(TeamPlanMixin, FightMixin, JobsMixin, SiegeMixin):
    def __init__(self, world, lanes):
        """lanes: Hero uid -> 'left' | 'mid' | 'right' (named as that Hero's team sees them)."""
        self.w = world
        self.lanes = dict(lanes)
        self.next_decide = 0.0
        self.next_plan = 0.0
        self.plan, self.calls_seen = {"A": {}, "B": {}}, {}
        self.standoff, self.conceded = {}, {}       # 6c-2: stand-off start times; objectives left until a time
        self.state = {uid: {"trade_until": -1.0, "missed": set(), "goal": None, "duo": None} for uid in lanes}
        self.stats = {uid: {"lh_tries": 0, "lh_ok": 0, "recalls_low": 0, "recalls_shop": 0, "trades": 0,
                            "pokes": 0, "allins": 0, "escapes": 0, "ganks": 0, "laner_camps": 0} for uid in lanes}
        # lane partner (two Heroes of a team in one lane): stand 1.5 m either side of the lane line
        for uid, lane in lanes.items():
            u = world.units[uid]
            mates = sorted((v for v, l2 in lanes.items() if l2 == lane and world.units[v].team == u.team),
                           key=lambda v: world.units[v].sym)
            self.state[uid]["side"] = (mates.index(uid) * 2 - 1) * 1.5 if len(mates) == 2 else 0.0
            self.state[uid]["duo"] = next((v for v in mates if v != uid), None)
        # where each enemy structure's range covers each lane path (sampled every 0.5 m)
        self.danger = {}
        structs = [s for s in world.units.values() if s.kind == "structure"]
        for team in ("A", "B"):
            for lane, path in world.map.lane_paths[team].items():
                L = _length(path)
                spans = []
                for s in structs:
                    if s.team == team:
                        continue
                    inside = [k * 0.5 for k in range(int(L / 0.5) + 1)
                              if dist(_point_at(path, k * 0.5), s.pos) <= STRUCT_RANGE + SAFE_MARGIN]
                    if inside:
                        spans.append((inside[0], s.uid))
                self.danger[(team, lane)] = sorted(spans)
        self.own_towers = {}
        for team in ("A", "B"):
            for lane, path in world.map.lane_paths[team].items():
                L = _length(path)
                self.own_towers[(team, lane)] = [
                    (s.uid, float(min(range(0, int(L) + 1), key=lambda k: dist(_point_at(path, k), s.pos))))
                    for s in structs if s.team == team and s.skind in ("pillar", "bastion") and s.lane == lane]

    # ---------------- helpers ----------------
    def _melee(self, u):
        return "melee" if u.range < 5 else "ranged"

    def _safe_s(self, u, lane):
        """How far along its lane path the Hero may stand: before the first live enemy structure's range."""
        for s0, sid in self.danger[(u.team, lane)]:
            st = self.w.units.get(sid)
            if st is not None and st.alive:
                return s0 - 0.5
        return 1e9

    def _front(self, u, lane):
        """How far along the lane its own wave's front trooper is (None if no own trooper is out)."""
        ps = [t.progress for t in self.w.units.values() if t.kind == "trooper" and t.alive and t.team == u.team
              and t.lane == lane and t.progress >= 0]
        return max(ps) if ps else None

    def _enemy_front(self, u, lane):
        """How far along this Hero's lane path the nearest seen enemy trooper of this lane is (None if none)."""
        w = self.w
        phys = {"left": "right", "right": "left", "mid": "mid"}[lane]
        ts = [t for t in w.units.values() if t.kind == "trooper" and t.alive and t.team != u.team
              and t.lane == phys and t.progress >= 0 and w.sees(u.team, t)]
        if not ts:
            return None
        lead = max(ts, key=lambda t: (t.progress, t.sym))      # the furthest-advanced one is its front
        return self._lane_s(lead, w.map.lane_paths[u.team][lane])

    def _own_tower_s(self, u, lane):
        """Distance along the lane of the Hero's own outermost live structure in that lane (0 if none)."""
        best = 0.0
        for sid, k in self.own_towers[(u.team, lane)]:
            st = self.w.units.get(sid)
            if st is not None and st.alive:
                best = max(best, k)
        return best

    def _visible_enemies(self, u, kind, radius, at=None):
        at = at or u.pos
        return [v for v in self.w.units.values() if v.alive and v.team != u.team and v.kind == kind
                and (v.kind != "trooper" or v.progress >= 0) and self.w.sees(u.team, v)
                and dist(at, v.pos) <= radius]

    def _under_enemy_tower(self, team, p):
        return any(s.kind == "structure" and s.alive and s.team != team and dist(s.pos, p) <= STRUCT_RANGE + SAFE_MARGIN
                   for s in self.w.units.values())

    def _tower_exit(self, u):
        """1.0.11 (Dec 19): out of enemy structure range straight away from the structure, when that line is clear;
        the walk home toward its own tower can run along the edge of the range (seed 9: Allegro 1.3 s under fire)."""
        w = self.w
        near = [s for s in w.units.values() if s.kind == "structure" and s.alive and s.team != u.team
                and dist(s.pos, u.pos) <= STRUCT_RANGE + SAFE_MARGIN]
        if not near:
            return self._retreat_point(u)
        s = min(near, key=lambda s: (round(dist(s.pos, u.pos), 4), s.sym))
        dx, dy = u.pos[0] - s.pos[0], u.pos[1] - s.pos[1]
        L = (dx * dx + dy * dy) ** 0.5
        if L < 1e-6:
            return self._retreat_point(u)
        r = STRUCT_RANGE + SAFE_MARGIN + 0.5
        p = (round(s.pos[0] + dx / L * r, 3), round(s.pos[1] + dy / L * r, 3))
        home = self._retreat_point(u)
        if dist(p, home) > dist(u.pos, home) + 1.0:
            # Dec 21: behind the tower after a dive, "straight away" leads deeper into enemy ground and the way home
            # goes back past the tower, so the two calls took turns and the Hero stood on the range line (seed 10:
            # Rev died there). Commit to the walk home, the way out of a dive.
            self.state[u.uid]["dive_out"] = True
            return home
        if not w.nav.walkable_line(u.pos, p):
            return home
        return p

    def _hit(self, u, v):
        return u.damage * self.w._dealt_mult(u, v) * (1 - self.w.resist(v, "ad"))

    def _ab_damage(self, u, i):
        a, ab = u.kit[i], u.ab[i]
        t = ab["tier"]
        g = lambda k: stat(a, k, t) if k in a else 0.0
        d = g("damage") + g("ad") * u.damage + g("sd") * self.w.spirit(u)
        if "dps" in a:
            d += (g("dps") + g("sd") * self.w.spirit(u)) * g("duration")
        return d

    def _ready(self, u, i):
        ab = u.ab[i]
        a = u.kit[i]
        if not ab["unlocked"]:
            return False
        return ab["charges"] > 0 if "charges" in a else self.w.t + 1e-9 >= ab["cd_until"]

    def _burst(self, u, v, reach_only=False):
        """Rough 3 s damage: basic attacks plus every ready damage ability (Phase 6 plan).
        reach_only: only what reaches from where u stands now (basic attacks within its reach + 3 m)."""
        gap = dist(u.pos, v.pos)
        d = 0.0
        if not reach_only or gap <= self.w.eff_range(u) + 3.0:
            d += self._hit(u, v) * self.w.eff_attack_speed(u) * 3.0
        for i in range(len(u.ab or [])):
            a = u.kit[i]
            if not self._ready(u, i) or a["kind"] in NO_DMG_KINDS:
                continue
            if reach_only:
                t = u.ab[i]["tier"]
                r = max([stat(a, k, t) for k in ("range", "distance", "radius") if k in a] or [0.0])
                if gap > r + 1.0:
                    continue
            d += self._ab_damage(u, i) * (1 - self.w.resist(v, "sd"))
        if v.kind == "hero":
            from . import world
            d *= 1 - world.SOFT_HITS
        return d

    def _threat_range(self, f):
        """How far enemy Hero f can hurt from right now: its reach, or its longest ready damage ability."""
        r = self.w.eff_range(f)
        for i in range(len(f.ab or [])):
            a = f.kit[i]
            if not self._ready(f, i) or a["kind"] in NO_DMG_KINDS:
                continue
            t = f.ab[i]["tier"]
            for k in ("range", "distance", "radius"):
                if k in a:
                    r = max(r, stat(a, k, t))
        return r + 3.0

    def _poke_range(self, f):
        """Longest ready poke of enemy Hero f, plus 2 m of margin (0 if none is ready)."""
        r = 0.0
        for i in range(len(f.ab or [])):
            a = f.kit[i]
            if a["kind"] in POKE_KINDS and "range" in a and self._ready(f, i):
                r = max(r, stat(a, "range", f.ab[i]["tier"]) + 2.0)
        return r

    def _danger(self, u, foes):
        """Enemy Heroes that can reach it, and whether their burst could kill it (read through Positioning)."""
        near = [f for f in foes if dist(u.pos, f.pos) <= self._threat_range(f)]
        burst = sum(self._burst(f, u, reach_only=True) for f in near)
        return near, burst >= u.hp * danger_factor(u.skills["positioning"])

    def _lane_losing(self, u, foes):
        if not LOSING_RULE:
            return False                                 # retired (Dan, Dec 12): made no difference in 8 games
        """6c-3 (Dan, Dec 10): is this laner's lane lost for now? The enemy Heroes near it (seen in the last 15 s)
        would start a fight on it and its lane mates (their strength 1.1+ of ours), read through the Positioning
        skill (the same spread as the Fighting skill's read of a fight). Then it plays near its own structure."""
        w, st = self.w, self.state[u.uid]
        if foes:
            st["lane_foes"] = (w.t, [f.uid for f in foes])
        t0, ids = st.get("lane_foes", (-1e9, []))
        if w.t - t0 > LOSING_HOLD:
            return False
        enemies = [w.units[i] for i in ids if i in w.units and w.units[i].alive]
        if not enemies:
            return False
        if foes and self._lost_recently(u) >= LOST_TRADE * u.max_hp:
            st["beaten_at"] = w.t                         # a clearly lost trade (Dec 11: retreat calls no longer count)
        if u.deaths != st.get("deaths_seen", 0):
            st["deaths_seen"] = u.deaths
            st["beaten_at"] = w.t
        if w.t - st.get("beaten_at", -1e9) > BEATEN_FOR and not st.get("losing"):
            return False                                  # (Dec 10) even lanes no longer flip on a misread
        mates = [m for m in w.units.values() if m.kind == "hero" and m.team == u.team and m.alive
                 and dist(m.pos, u.pos) <= 25.0]
        ratio = self._side_strength(enemies) / max(1e-9, self._side_strength(mates))
        spread = judge_spread(u.skills["positioning"])
        ratio *= 1.0 + (w.roll("lane_read", u.name, int(w.t // 10)) * 2.0 - 1.0) * spread
        was = st.get("losing", False)
        now = ratio >= (LOSING_AT if not was else 1.0)    # once losing, stays so until it's back under even...
        if was and now and w.t - st.get("losing_since", w.t) > LOSING_MAX:
            now = False                                   # ...or for at most 60 s, then it needs a new beating
            st["beaten_at"] = -1e9
        if now and not was:
            st["losing_since"] = w.t
        if now != was:
            w.event("lane_losing" if now else "lane_even", name=u.name, team=u.team, ratio=round(ratio, 2))
        st["losing"] = now
        return now

    def _enemy_mid_away(self, u):
        """The enemy mid laner is dead, or seen at least 45 m away from this Hero (pushed off, roaming or home)."""
        w = self.w
        for h in w.units.values():
            if h.kind == "hero" and h.team != u.team and self.lanes.get(h.uid) == "mid":
                if not h.alive:
                    return True
                return w.sees(u.team, h) and dist(h.pos, u.pos) >= 45.0
        return False

    def _shove(self, u, ets):
        """Push the wave before leaving: hit the nearest enemy trooper and use Waveclear-tagged abilities."""
        from .kits import JOBS
        w = self.w
        v = min(ets, key=lambda x: (round(dist(u.pos, x.pos), 4), x.sym))
        if u.mode != "attack" or u.target != v.uid:
            w.order_attack(u.uid, v.uid)
        for i in range(len(u.ab or [])):
            a = u.kit[i]
            prim, secs = JOBS.get(u.name, {}).get(a["name"], (None, ()))
            if "Waveclear" in (prim,) + tuple(secs) and self._ready(u, i) and not getattr(u, "cast", None) \
                    and a["kind"] != "sentinels":            # 1.0.11: Soul Sentinels clears camps, not lane waves
                ok, kw = self._reach(u, a, u.ab[i]["tier"], v)
                if ok and w.order_cast(u.uid, i, **kw):
                    break

    def _escape(self, u, foe, away):
        """Simple escape (6c will do more): a leap, a launch, Captain's jet (it pushes him backwards) or Blink."""
        w = self.w
        used = self.exit_defence(u)                     # Dan, Dec 16: a ready Self-defence or Peel move first
        if used:
            return used
        used = self.escape_ability(u, foe, away)        # 6c-3: only abilities tagged Escape (Dan, Dec 10)
        if used:
            return used
        if "Blink" in u.items and w.t + 1e-9 >= u.item_cd.get("Blink", 0.0):
            if w.order_item(u.uid, "Blink", away):
                return "Blink"
        from .jobs import ITEM_ACTIVES
        if ITEM_ACTIVES:                                 # Dec 13 test: escape items (PICK order)
            for n in ("Shadow Cloak", "Warhorn of Marching", "Blessed Boots"):
                if n in u.items and w.t + 1e-9 >= u.item_cd.get(n, 0.0) and w.order_item(u.uid, n):
                    return n
        return None

    def _cast_at(self, u, v, kinds):
        """Cast the ready abilities of `kinds` that can reach v. Returns how many started."""
        n = 0
        for i in range(len(u.ab or [])):
            a = u.kit[i]
            if a["kind"] not in kinds or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            d = dist(u.pos, v.pos)
            ok, kw = False, {}
            from .abilities_o2 import TARGET_KINDS, ALLY_KINDS
            if a["kind"] in ALLY_KINDS or a["kind"] in ("portrait", "wish", "shelter", "kinship", "respite", "swap"):
                continue                                          # aimed at allies, or decided in o2_upkeep
            if a["kind"] in SELF_KINDS or a["kind"] in O2_SELF_ULTS:
                ok = True
            elif a["kind"] in TARGET_KINDS:
                ok, kw = d <= stat(a, "range", t), {"target": v.uid}
                if a["kind"] in ("appraise", "mark", "heckle", "strike", "dominion", "magnet") and v.kind != "hero":
                    ok = False
            elif a["kind"] in ("chalice", "blessing", "infestation", "cannon", "turret", "stillness", "flamewake"):
                continue                                          # o2_upkeep decides these
            elif a["kind"] == "emberwall":
                L = d or 1.0
                pt = (v.pos[0] + (v.pos[0] - u.pos[0]) / L * 2.0, v.pos[1] + (v.pos[1] - u.pos[1]) / L * 2.0)
                ok, kw = dist(u.pos, pt) <= stat(a, "range", t), {"point": pt}
            elif a["kind"] == "flicker":
                ok, kw = d <= stat(a, "distance", t) + stat(a, "radius", t), {"point": v.pos}
            elif a["kind"] == "draw":
                ok, kw = d <= stat(a, "max_dist", t), {"point": v.pos, "target": v.uid}
            elif a["kind"] in ("swing", "phase_shot", "door", "carve", "flight"):
                continue                                          # Zhari: o2_upkeep decides it
            elif a["kind"] == "cannonade":                        # Zhari: the lane starts just short of the Hero
                ok, kw = self.w.cannonade_aim(u, a, t, v)
            elif a["kind"] == "stampede":                         # Uma: steers toward her target (Dec 14)
                ok, kw = d <= stat(a, "range", t), {"point": v.pos, "target": v.uid}
            elif a["kind"] == "breath":
                ok, kw = d <= stat(a, "length", t), {"point": v.pos}
            elif a["kind"] in ("forge_drop", "molten_pour"):     # Crucible (Dec 16)
                ok, kw = d <= stat(a, "range", t), {"point": v.pos}
            elif a["kind"] in ("searing_lava", "stoking", "mason", "scramble", "here_marcy", "tailwind"):
                continue                                          # o2_upkeep decides (Crucible, Hildy, Flynn)
            elif a["kind"] == "talon":                            # Perra (Dec 16)
                ok = d <= self.w.eff_range(u) + 1.0
            elif a["kind"] == "fang":                             # Szaro (Dec 16)
                ok = d <= self.w.eff_range(u) + 1.0
            elif a["kind"] in ("wingbeat", "sky_dive", "shed", "edge"):
                continue                                          # Perra: escapes, peel and o2_upkeep decide these
            elif a["kind"] in ("lasso", "corral"):                # Flynn (Dec 16)
                ok, kw = d <= stat(a, "range", t), {"point": v.pos}
                if a["kind"] == "lasso":                          # 1.3: not at a Hero who'll walk out of range first
                    ok = ok and self._gap_soon(u, v, stat(a, "cast", t)) <= stat(a, "range", t) - 0.2
            elif a["kind"] == "outrun":
                continue                                          # _outrun_upkeep decides it (1.2.1)
            elif a["kind"] == "warding":
                ok = any(m.kind == "hero" and m.alive and m.team == u.team and m is not u
                         and dist(m.pos, u.pos) <= stat(a, "radius", t) and dist(m.pos, v.pos) <= 12.0
                         for m in self.w.units.values())
            elif a["kind"] in NEAR_KINDS:
                ok = d <= stat(a, "radius", t)
            elif a["kind"] in LEAP_KINDS:
                ok, kw = d <= stat(a, "distance", t), {"point": v.pos}
            elif a["kind"] == "kick":
                ok, kw = d <= stat(a, "range", t), {"target": v.uid}
            elif a["kind"] in ("portrait", "wish", "shelter", "kinship", "respite", "swap"):
                continue                                          # o2_upkeep decides these
            elif a["kind"] == "breach":
                ok, kw = d <= stat(a, "range", t), {"point": v.pos, "direction": self.breach_direction(u, v)}
            elif a["kind"] == "overcast":                         # Vyx: led onto a walking Hero (1.3)
                ok, kw = self._reach(u, a, t, v)
            elif "range" in a:
                ok, kw = d <= stat(a, "range", t), {"point": v.pos}
            if ok and self.w.order_cast(u.uid, i, **kw):
                n += 1
        return n

    def _goto(self, u, p):
        st = self.state[u.uid]
        walking = u.path and u.wp < len(u.path)        # a knockback or pull clears the path but not the mode
        if u.mode == "move" and st["goal"] is not None and dist(st["goal"], p) < 1.5 and \
                (walking or dist(u.pos, p) < 1.5):
            return
        if dist(u.pos, p) < 0.5:
            st["goal"] = p
            if u.mode not in ("idle", "move"):
                self.w.order_hold(u.uid)
            return
        st["goal"] = p
        self.w.order_move(u.uid, p)

    def _can_recall(self, u):
        """Never start a recall where it will be cancelled: inside enemy structure range or just after taking
        damage (Dec 9 fix: a Hero kept retrying a recall under an enemy tower and stood still)."""
        return not self._under_enemy_tower(u.team, u.pos) and self.w.t - u.damaged_at > 2.0

    def _lane_s(self, u, path):
        """Roughly how far along its lane path the Hero stands (nearest of 1 m samples)."""
        L = _length(path)
        return float(min(range(0, int(L) + 1), key=lambda k: (dist(_point_at(path, k), u.pos), k)))

    # ---------------- shopping ----------------
    def fester_buyers(self, team):
        """Dan, Dec 28 (1.2): who on `team` buys Wound Fester. One big healer (item_fit.HEALERS) on the enemy team: one
        player; two or more: two. The Support first, then the Flex (the other laner who doesn't farm); never a carry,
        the farming Tank or the jungler."""
        hs = [h for h in self.w.units.values() if h.kind == "hero"]
        n = min(2, sum(h.team != team and h.name in HEALERS for h in hs))
        if not n:
            return []
        able = [h for h in hs if h.team == team and (self.position_of(h) == "Support" or (
            self.position_of(h) == "Tank" and getattr(self.w, "farmers", None) is not None and not self.is_farmer(h)))]
        able.sort(key=lambda h: (h.name in OWN_HEAL_CUT, self.position_of(h) != "Support",
                                 self.lanes.get(h.uid) != "right", h.sym))      # right: the Support, left: the Flex
        return [h.uid for h in able[:n]]

    def buy_list(self, u):
        """The build, with Wound Fester as the second big item for the players who answer the enemy's healing."""
        b = self.build_of(u)
        if "Wound Fester" not in b and u.uid in self.fester_buyers(u.team):
            first = next((i for i, n in enumerate(b) if ITEMS[n]["tier"] == 2), len(b) - 1)
            b.insert(first + 1, "Wound Fester")
        return b

    def _next_item(self, u):
        sold = self.state[u.uid].setdefault("sold", set())
        return next((n for n in self.buy_list(u) if n not in u.items and n not in sold), None)

    def build_of(self, u):
        """The Hero's build: its second position's build when it plays one (o2/draft.py), else its own. The lists hold
        no starters (Dec 15, synced to the Hero Roster); the Dec 14 swap of Hunter's Knife and Beggar's Purse for
        Prowler and Safeguard is gone with them."""
        return list(getattr(u, "build", None) or BUILDS.get(u.name, []))

    def position_of(self, u):
        """The Hero's position: set by the random lineups, else its lane and the Hero Roster."""
        p = getattr(u, "position", None)
        if p:
            return p
        if self.lanes.get(u.uid) == "jungle":
            return "Jungle"
        r = _roster().get(u.name)
        if r and r.get("positions"):
            return r["positions"][0]
        role = (u.data.get("role") or "").lower()
        return {"support": "Support", "frontline": "Tank", "frontliner": "Tank", "marksman": "ADC"}.get(role, "SDC")

    def starter_of(self, u):
        """Dan, Dec 14 (Items doc, Starter items): junglers Hunter's Knife, supports and Flex Tanks Beggar's Purse, Tanks and
        mid/late or late laners Shield, other ADCs Blade and other SDCs Ring (a hybrid by the position it plays)."""
        pos = self.position_of(u)
        if pos == "Jungle":
            return "Hunter's Knife"
        if pos == "Support" or (pos == "Tank" and getattr(self.w, "farmers", None) is not None and not self.is_farmer(u)):
            return "Beggar's Purse"                      # 1.1 (Dan, Dec 27): a Flex Tank too; he doesn't farm
        spike = (_roster().get(u.name) or {}).get("power_spike", "Mid")
        if pos == "Tank" or spike in ("Mid/Late", "Late"):
            return "Shield"
        return "Blade" if pos == "ADC" else "Ring"

    def is_farmer(self, h):
        """The lane's farmer: set per Hero by the random lineups (Dec 13), else the six-Hero lineup's FARMERS."""
        from .kits_o2 import FARMERS
        f = getattr(self.w, "farmers", None)
        return h.uid in f if f is not None else h.name in FARMERS

    def _next_cost(self, u):
        n = self._next_item(u)
        return ITEMS[n]["cost"] if n else None

    def shop(self, u):
        st = self.state[u.uid]
        if STARTERS_ON and not st.get("started"):        # Dan, Dec 14: a starter and the flask, once, at the start
            st["started"] = True
            for n in (self.starter_of(u), FLASK):
                if n not in u.items and len(u.items) < MAX_ITEMS and u.souls + 1e-9 >= ITEMS[n]["cost"]:
                    self.w.buy(u.uid, n)
        while True:
            n = self._next_item(u)
            if n is None:
                return
            cost = ITEMS[n]["cost"]
            if len(u.items) >= MAX_ITEMS:
                cheap = [x for x in (FLASK,) + tuple(x for x in u.items if ITEMS[x]["tier"] == 0)
                         if x in u.items and x not in KEEPS]
                if cheap:                                # the flask first, then a laner's starter (Dan, Dec 14)
                    out = cheap[0]
                    if u.souls + ITEMS[out]["cost"] * 0.5 + 1e-9 < cost:
                        return
                    if not self.w.sell(u.uid, out):
                        return
                else:
                    t1 = [x for x in u.items if ITEMS[x]["tier"] == 1]
                    if ITEMS[n]["tier"] == 1 or not t1 or u.souls + TIER_COST[1] * 0.5 < cost:
                        return
                    build = self.buy_list(u)
                    out = min(t1, key=lambda x: (x in build, build.index(x) if x in build else 0, x))   # off-build first
                    if self.w.sell(u.uid, out):
                        self.state[u.uid].setdefault("sold", set()).add(out)
            if u.souls + 1e-9 < cost or not self.w.buy(u.uid, n):
                return

    def _drink(self, u):
        """Dan, Dec 14: the Vital Tonic (75 health over 5 s, keeps healing through damage). PICK: drink under
        DRINK_AT of max health, away from base, not while recalling, one charge at a time."""
        w = self.w
        if not u.alive or FLASK not in u.items or u.flask_charges <= 0 or u.mode == "recall":
            return
        if u.hp >= DRINK_AT * u.max_hp or w.t + 1e-9 < u.item_cd.get(FLASK, 0.0) or w.at_shop(u) == "base":
            return
        w.order_item(u.uid, FLASK)

    # ---------------- per tick ----------------
    def lane_swaps(self):
        """Dan, Dec 12 (test switch O2_LANE_SWAP): when laning ends, a melee late-spike carry facing a ranged carry
        swaps side lanes with its team's other side carry - but only one team swaps: the team whose melee carry
        would gain more (enemy carry's souls minus its own, a seeded coin on a tie) decides first, then the other
        re-checks against the new lanes."""
        import json as _json, os as _o
        from .kits_o2 import SPIKES, FARMERS
        w = self.w
        stats = _json.load(open(_o.path.join(_o.path.dirname(_o.path.dirname(__file__)), "data", "o2_heroes.json")))
        melee = lambda h: stats.get(h.name, {}).get("attack_type", "").lower().startswith("melee")
        phys = {"left": "right", "right": "left"}
        def carries(team):
            return {self.lanes[u]: w.units[u] for u in self.lanes
                    if w.units[u].team == team and self.is_farmer(w.units[u]) and self.lanes[u] in ("left", "right")}
        def gain(team):
            mine, theirs = carries(team), carries("B" if team == "A" else "A")
            for lane, h in mine.items():
                foe = theirs.get(phys[lane])
                if foe is not None and melee(h) and SPIKES.get(h.name) == ("items", 3) and not melee(foe):
                    return foe.souls_earned - h.souls_earned, lane
            return None
        order = sorted(("A", "B"), key=lambda t: (-(gain(t) or (-1e18,))[0], w.roll("laneswap", t)))
        for team in order:
            g = gain(team)
            if g is None:
                continue
            mine = carries(team)
            if len(mine) == 2:
                a, b = mine["left"], mine["right"]
                self.lanes[a.uid], self.lanes[b.uid] = "right", "left"
                w.event("lane_swap", team=team, names=[a.name, b.name])

    def ending(self, team):
        """O2_END_KILLS: True once this team has led by END_KILLS kills (it then plays to end the game)."""
        if not END_KILLS:
            return False
        on = self.__dict__.setdefault("end_teams", {})
        if team not in on:
            w = self.w
            k = {"A": 0, "B": 0}
            for h in w.units.values():
                if h.kind == "hero":
                    k[h.team] += h.kills
            if k[team] - k["B" if team == "A" else "A"] < END_KILLS:
                return False
            on[team] = w.t
            w.event("end_mode", team=team, kills=dict(k))
        return True

    def group_pass(self, team):
        """Dan, Dec 12 (test switch O2_GROUP): from GROUP_FROM the team's five laners all take the lane where
        their own wave is furthest up (share of the lane walked), and move to another lane only when its wave is
        GROUP_SWITCH further up. Everything else (farming, last-hit priority, waiting behind the wave, sieges,
        fights) then runs as before, now with the whole team in one place."""
        from .geometry import dist as _dd
        w = self.w
        paths = w.map.lane_paths[team]
        def share(lane):
            ps = [t.progress for t in w.units.values() if t.kind == "trooper" and t.alive and t.team == team
                  and t.lane == lane and t.progress >= 0]
            if not ps:
                return -1.0
            P = paths[lane]
            L = sum(_dd(P[i], P[i + 1]) for i in range(len(P) - 1)) or 1.0
            return max(ps) / L
        cur = getattr(self, "group_lane", {}).get(team)
        scores = {ln: share(ln) for ln in ("mid", "left", "right")}
        best = max(("mid", "left", "right"), key=lambda ln: scores[ln])    # ties: mid, then left
        if cur is None or (best != cur and scores[best] >= scores[cur] + GROUP_SWITCH):
            self.group_lane = getattr(self, "group_lane", {})
            self.group_lane[team] = best
            w.event("group_lane", team=team, lane=best, scores={k: round(v, 2) for k, v in scores.items()})
        lane = self.group_lane[team]
        for uid in sorted(self.lanes, key=lambda k: w.units[k].sym):
            if w.units[uid].team == team:
                if self.lanes[uid] == "jungle":          # Dan, Dec 14 (C): the jungler joins the group too
                    if not JUNGLER_GROUPS:
                        continue
                    self.was_jungler = getattr(self, "was_jungler", set()) | {uid}
                    w.event("jungler_groups", name=w.units[uid].name, team=team, lane=lane)
                self.lanes[uid] = lane

    def tick(self):
        """Call once before every World.step()."""
        w = self.w
        if LANE_SWAP and not getattr(self, "_swapped", False):
            from .siege import LANE_PHASE as _LP
            if w.t >= _LP:
                self._swapped = True
                self.lane_swaps()
        # Dan, Dec 13 (fix 2): both teams decide from the same snapshot. The team that goes second sees the first
        # team's Heroes as they were before this tick's decisions (orders, brain state), so neither can react to the
        # other's same-tick choice, whatever the timing (team plans every 2 s used to run A first every time).
        order = ("A", "B") if not ALT_ORDER or int(round(w.t / DT)) % 2 == 0 else ("B", "A")
        plan_now = w.t + 1e-9 >= self.next_plan
        if plan_now:
            self.next_plan = round(w.t + PLAN_EVERY, 6)
        for uid in self.lanes:                   # 1.3: Perra steers Sky Dive all the way to the smash, not per decision
            m = w.units[uid].motion
            if m and m.get("kind") == "sky_dive" and w.units[uid].alive:
                self._steer_dive(w.units[uid])
        hot = self.track()                       # 6c-1: react the moment something happens (Dan, Dec 9)
        decide_now = w.t + 1e-9 >= self.next_decide
        if decide_now:
            self.next_decide = round(w.t + DECIDE_EVERY, 6)
            self.track_hp()
        teams = [t for t in order if any(w.units[u].team == t for u in self.lanes)]
        pre = {uid: (_snap(w.units[uid].__dict__), _snap(self.state[uid])) for uid in self.lanes} if SAME_SNAPSHOT \
            else None
        held = {}
        for k, team in enumerate(teams):
            if pre is not None and k > 0:        # the teams that already decided are shown as they were before it
                for uid in self.lanes:
                    if w.units[uid].team in teams[:k] and uid not in held:
                        held[uid] = (w.units[uid].__dict__, self.state[uid])
                        w.units[uid].__dict__ = _snap(pre[uid][0])
                        self.state[uid] = _snap(pre[uid][1])
            mine = sorted((uid for uid in self.lanes if w.units[uid].team == team), key=lambda q: w.units[q].sym)
            if plan_now:
                if GROUP_LATE and (self.ending(team) or w.t >= GROUP_FROM):
                    self.group_pass(team)
                if w.jungle_on:
                    self.plan_team(team)
                if w.structs:                        # 6d-1: defend first, then push
                    self.clear_pass(team)
                    self.defend_pass(team)
                    self.siege_pass(team)
            if not decide_now and team in hot:
                self.fight_pass(team)
                for uid in mine:
                    h = w.units[uid]
                    if h.alive and self.state[uid].get("fight") and \
                            not self.stays_on_push(h) and not self.commits(h) and (self.state[uid]["fight"]["call"] == "retreat" or
                             h.hp >= __import__("o2.fights", fromlist=["x"]).commit_curve(w.t)[1] * h.max_hp):
                        self.fight_act(h)
            if decide_now:
                self.fight_pass(team)
                self.roam_pass(team)
                for uid in mine:
                    self._decide(w.units[uid])
            for uid in mine:
                self._last_hit(w.units[uid])
                if STARTERS_ON:
                    self._drink(w.units[uid])
        for uid, (d, st) in held.items():           # their own decisions stand
            w.units[uid].__dict__ = d
            self.state[uid] = st
        for uid in self.lanes:                      # 1.3: Szaro finishes crossing the wall he started over
            if getattr(w.units[uid], "edge_run", None) is not None:
                self._edge_run(w.units[uid])
            elif getattr(w.units[uid], "edge_on", False):
                self._wall_walk(w.units[uid])

    def _last_hit(self, u):
        w, st = self.w, self.state[u.uid]
        if not u.alive or u.mode not in ("idle", "move", "hold") or st.get("busy"):
            return
        if u.cd - DT > 1e-9 or not w.can_attack(u):
            return
        reach = w.eff_range(u)
        best = None
        for v in self._visible_enemies(u, "trooper", reach):
            if v.uid in st["missed"] or not w._los(u.pos, v.pos):
                continue
            incoming = sum(t.damage for t in w.units.values() if t.alive and t.team == u.team and t.target == v.uid
                           and t.kind in ("trooper", "structure") and t.cd - DT <= 1e-9
                           and dist(t.pos, v.pos) <= w._reach(t, v) + 1e-6)
            if v.hp - incoming <= self._hit(u, v) + 1e-9:
                key = (round(v.hp, 6), round(dist(u.pos, v.pos), 6), v.sym)
                if best is None or key < best[0]:
                    best = (key, v)
        best = best[1] if best else None
        if best is None:
            return
        if self._leave_to_farmer(u, best):
            return
        s = self.stats[u.uid]
        s["lh_tries"] += 1
        chance = lh_chance(u.skills["last_hit"])
        from .world import TOWER_FARM
        if TOWER_FARM and any(t.kind == "structure" and t.alive and t.team == u.team and t.target == best.uid
                              for t in w.structs):
            chance *= tower_lh(u.skills["last_hit"])          # timing around your own tower's shots (Dec 11)
        if w.roll("lh", u.name, self.lanes[u.uid], best.sym, round(w.t, 1)) < chance:
            s["lh_ok"] += 1
            w.order_attack(u.uid, best.uid)
        else:
            st["missed"].add(best.uid)
            w.event("lh_miss", name=u.name, team=u.team, trooper=best.name)

    def spiked(self, h):
        """Has this Hero hit its power spike (kits_o2.SPIKES)? Heroes without a spike count as spiked."""
        from .kits_o2 import SPIKES
        sp = SPIKES.get(h.name)
        if sp is None:
            return True
        kind, n = sp
        return h.level >= n if kind == "level" else len(h.items) >= n

    def farm_first(self, h):
        """Dan, Dec 11: farming is the core of the laning phase, and a laner farms until its power spike. A
        farm-first laner skips team jobs: the Tithe, the Basilisk dens, roams, sieges, and defending
        structures outside its own lane; it joins the Manticore only when close to it, and the Tarrasque always."""
        from .siege import LANE_PHASE
        if not FARM_FIRST or self.lanes.get(h.uid) in (None, "jungle") or self.holds_tarrasque(h.team):
            return False
        if STREAK_PLAYS and getattr(h, "streak", 0) >= STREAK_PLAYS:
            return False             # Dan, Dec 22 (test switch): a Hero on a kill streak plays for the map, not farm
        if self.ending(h.team):
            return False             # Dan, Dec 23 (test switch): far enough ahead to play for the end, not farm
        if h.name in SOAKERS:
            return True              # Dec 12 test: the carries keep farming after laning (big objectives excepted)
        return self.w.t < LANE_PHASE or not self.spiked(h)

    def good_wave(self, h):
        """Dan, Dec 11: a laner rotates for a Basilisk den (or the Tithe) when its wave state is good.
        Claude's reading (second version, Dan "yes"): its own wave is pushing into an enemy structure (its front
        trooper within that structure's range + 5 m), so the enemy has to stay and clear it, and no enemy trooper
        is within 25 m of the laner."""
        w = self.w
        lane = self.lanes.get(h.uid)
        if not DEN_ROTATE or lane in (None, "jungle") or self._visible_enemies(h, "trooper", 25.0):
            return False
        own = [t for t in w.units.values() if t.kind == "trooper" and t.alive and t.team == h.team
               and t.lane == lane and t.progress >= 0]
        if not own:
            return False
        lead = max(own, key=lambda t: (t.progress, t.sym))
        from .world import STRUCT_RANGE
        return any(s.alive and s.team != h.team and dist(s.pos, lead.pos) <= STRUCT_RANGE + 5.0 for s in w.structs)

    def joins_team_plays(self, h):
        """Not farm-first, or a soaker who still joins sieges, defending and objective plays (SOAK_GROUP)."""
        return not self.farm_first(h) or h.name in SOAK_GROUP

    def priority_farmer(self, h):
        """After laning, a late-spike carry (3-item spike) that hasn't spiked yet has the team's farm priority."""
        from .kits_o2 import SPIKES
        from .siege import LANE_PHASE
        sp = SPIKES.get(h.name)
        return SPIKE_PRIORITY and self.w.t >= LANE_PHASE and sp == ("items", 3) and not self.spiked(h)

    def _leave_to_farmer(self, u, v):
        """Farm priority (Dan, Dec 11): a lane partner leaves a last hit to its lane's farmer when the farmer is alive
        and within FARM_NEAR of the trooper; it still takes what happens away from the farmer."""
        from .kits_o2 import FARMERS
        w = self.w
        if not self.priority_farmer(u):                  # spike priority (Dec 12): any teammate defers to a
            for m in w.units.values():                   # late-spike carry that hasn't spiked, near the trooper
                if m.kind == "hero" and m.team == u.team and m.alive and m is not u and self.priority_farmer(m) \
                        and dist(m.pos, v.pos) <= FARM_NEAR:
                    return True
        if self.is_farmer(u) or self.lanes[u.uid] not in ("left", "right"):
            return False
        for m in w.units.values():
            if m.kind == "hero" and m.team == u.team and m.alive and m is not u and self.is_farmer(m) and \
                    self.lanes.get(m.uid) == self.lanes[u.uid]:
                if dist(m.pos, v.pos) <= FARM_NEAR:
                    return True
                ms = self.state[m.uid]
                if FARM_AFTER is not None and w.t >= FARM_AFTER and m.mode != "recall" and \
                        w.at_shop(m) != "base" and not any(ms.get(k) for k in ("task", "fight", "roam", "siege", "defend")):
                    return True          # test: after laning the partner leaves the wave to a farmer who is in lane
        return False

    def _decide(self, u):
        w, st = self.w, self.state[u.uid]
        lane = self.lanes[u.uid]
        st["busy"] = False
        st["why"] = None                                 # which branch decided (for measurement only)
        from .siege import CLOSE_OUT
        if CLOSE_OUT and st.get("low") and u.hp >= LOW_CLEAR * u.max_hp:
            st["low"] = False                            # healed (Dec 25: a task used to skip the check further down)
        if not u.alive or u.mode == "recall" or getattr(u, "cast", None) or getattr(u, "door", None) or \
                getattr(u, "flight", None):
            st["busy"] = u.alive
            st["why"] = "recall/cast"
            return
        self.o2_upkeep(u)                                # Rally's recast; Fanfare and Lullaby on allies
        self.item_actives(u)                             # item actives (Dec 13 test switch O2_ITEM_ACTIVES)
        self.scout(u)                                    # Thalia's Trailblazer arrow
        ch = getattr(u, "channel", None)
        if ch and ch.get("wave") and not self._visible_enemies(u, "hero", 15.0):
            mins = [m for m in self._visible_enemies(u, "trooper", 14.0)]
            if mins:                                     # Starfire Breath on a wave: walk into the cone's reach
                m = min(mins, key=lambda x: (round(dist(u.pos, x.pos), 4), x.sym))
                L = dist(u.pos, m.pos)
                if L > 4.5:
                    w.order_move(u.uid, (u.pos[0] + (m.pos[0] - u.pos[0]) * (L - 4.0) / L,
                                         u.pos[1] + (m.pos[1] - u.pos[1]) * (L - 4.0) / L))
                st["busy"] = True
                st["why"] = "breath waveclear"
                return
        if SIDE_HG and lane in ("left", "right"):
            if w.at_shop(u) == "base":
                u.side_hg, st["hg_from"], st["hg_hp"] = True, w.t, u.hp
            elif getattr(u, "side_hg", False) and (u.hp < st["hg_hp"] - 1e-6 or w.t - st["hg_from"] > SIDE_HG_MAX
                                                   or self._visible_enemies(u, "trooper", 25.0)
                                                   or self._visible_enemies(u, "hero", 25.0)):
                u.side_hg = False
        if st.get("clear"):                              # Troopers at its Roost or Effigy (Dec 25)
            if w.at_shop(u) == "base":
                self.shop(u)
            if self.clear_act(u):
                st["busy"] = True
                st["why"] = "base clear"
                return
        # 1. in base: shop, and heal before leaving
        if w.at_shop(u) == "base":
            self.shop(u)
            if u.hp < BASE_HEAL_TO * u.max_hp:
                st["busy"] = True
                st["why"] = "base heal"
                if u.mode not in ("idle", "hold"):
                    w.order_hold(u.uid)
                return
        if self.commit_act(u):                           # 1.2 hotfix (Dan, Dec 29): a nearly dead Manticore comes first
            st["busy"] = True
            st["why"] = "finish Manticore"
            return
        if self.hold_back(u):                            # Dan, Dec 23 (test): two or more down, wait at a tower
            st["busy"] = True
            st["why"] = "men down"
            return
        if lane == "jungle":
            st["busy"] = True
            return self.decide_jungle(u)
        path = w.map.lane_paths[u.team][lane]
        hp = u.hp / u.max_hp
        foes = self._visible_enemies(u, "hero", 40.0)
        foe = min(foes, key=lambda v: (round(dist(u.pos, v.pos), 6), v.sym)) if foes else None
        safe = self._safe_s(u, lane)
        home_s = min(self._own_tower_s(u, lane), safe)
        losing = self._lane_losing(u, foes)
        if losing and self._danger(u, foes)[0]:          # 6c-3: play near its own structure while an enemy Hero
            safe = min(safe, home_s + SAFE_AHEAD)        # who could punish it is in range; else farm (Dec 11)
        # 1a. its group's fight call (6c-1; at a contested objective it fights first, 6c-2); a Hero under 30%
        #     health in a fight looks after itself (rule 2)
        f = st.get("fight")
        from .fights import commit_curve
        if f and (f["call"] == "retreat" or hp >= commit_curve(w.t)[1]) and not self.stays_on_push(u) and \
                self.fight_act(u):
            st["busy"] = True
            st["why"] = "fight"
            return
        # 1a0. Dan, Dec 14: follow up the jungler's gank
        if hp >= LOW_HP and not st.get("low") and self.gank_follow(u):
            st["busy"] = True
            st["why"] = "gank follow"
            return
        # 1a1. roaming to a fight elsewhere (6c-2)
        if st.get("roam") and hp >= LOW_HP and self.roam_act(u):
            st["busy"] = True
            st["why"] = "roam"
            return
        # 1a1b. defending a structure, or sieging one (6d-1)
        if st.get("defend") and hp >= LOW_HP and self.defend_act(u):
            st["busy"] = True
            st["why"] = "defend"
            return
        if st.get("siege") and hp >= LOW_HP and self.siege_act(u):
            st["busy"] = True
            st["why"] = "siege"
            return
        # 1a2. the team plan wants it at an objective: only low health overrides that
        if st.get("task") and hp >= LOW_HP:
            st["busy"] = True
            st["why"] = "task"
            return self.do_task(u, st["task"])
        # 1a3. outside a fight, never stay inside enemy structure range (e.g. after being pushed in)
        if st.get("dive_out") and not self._under_enemy_tower(u.team, u.pos):
            st["dive_out"] = False                                  # out of range: the walk out of the dive is over
        if self._under_enemy_tower(u.team, u.pos) and not st.get("fight") and \
                self._protected(u.team, u.pos):
            self._goto(u, self._tower_exit(u))
            st["busy"] = True
            st["why"] = "out of enemy tower"
            return
        # 1b. enemy troopers have turned on it: step back out of their reach
        aggro = [t for t in self._visible_enemies(u, "trooper", 20.0) if t.target == u.uid]
        if aggro and hp < 0.9:
            back = _point_at(path, max(0.0, self._lane_s(u, path) - 8.0))
            near = [x for x in self.w.units.values() if x.kind == "structure" and x.alive and x.team != u.team
                    and dist(x.pos, u.pos) <= STRUCT_RANGE + SAFE_MARGIN]
            if near or self._under_enemy_tower(u.team, back):  # Dec 21: next to an enemy tower, step away from the
                back = self._tower_exit(u)                     # tower, never along a line back into its range
            self._goto(u, back)                                # (seed 10: Rev bounced on the range line and died)
            st["busy"] = True
            st["why"] = "trooper aggro"
            return
        # 2. low health, or the enemy burst in reach could kill it: back off toward its own tower; escape if
        #    an enemy Hero is on top of it; recall only once no enemy Hero who could reach it is in sight
        threats, deadly = self._danger(u, foes)
        if st.get("task"):
            deadly = False          # on a team task the team's contest check has already weighed the enemy
        # (Dec 10) once under 30% it stays "low" until healed to half or back at base: a Hero who regenerates
        # to 31% doesn't walk back into lane
        from .siege import LANE_PHASE
        early = EARLY_LOW > 0 and w.t < LANE_PHASE and not st.get("fight")   # the 18% line is for laning, not fights
        if hp < (EARLY_LOW if early else HOLDER_LOW if self.holds_tarrasque(u.team) else LOW_HP):
            st["low"] = True
        elif hp >= LOW_CLEAR or w.at_shop(u) == "base":
            st["low"] = False
        if st.get("low") or deadly:
            away = _point_at(path, max(0.0, home_s - 10.0))
            close = [f for f in threats if dist(u.pos, f.pos) <= 10.0]
            if deadly and close and w.t - max(u.hero_hits.values(), default=-1e9) <= 1.0:
                used = self._escape(u, close[0], away)
                if used:
                    self.stats[u.uid]["escapes"] += 1
                    w.event("escape", name=u.name, team=u.team, using=used)
                    st["busy"] = True
                    return
            if st.get("low") and not threats and not aggro and w.at_shop(u) != "base" and self._can_recall(u):
                if w.order_recall(u.uid):
                    self.stats[u.uid]["recalls_low"] += 1
                    st["busy"] = True
                    return
            self._goto(u, _point_at(path, max(0.0, home_s - 8.0)))
            st["busy"] = True
            st["why"] = "low health" if st.get("low") else "deadly enemy"
            return
        # 2b. mid priority (Dan, Dec 12, test switch O2_MID_PRIO): with the enemy mid laner off his lane (pushed
        #     off by a roam, gone home or dead), the mid laner shoves the wave into the enemy tower
        if MID_PRIO and lane == "mid" and not st.get("low") and self._enemy_mid_away(u):
            from .siege import LANE_PHASE as _LP
            pets = [t for t in self._visible_enemies(u, "trooper", 30.0)
                    if not self._under_enemy_tower(u.team, t.pos)] if w.t < _LP else []   # not into tower range
            if pets:
                self._shove(u, pets)
                st["busy"] = True
                st["why"] = "shove (priority)"
                return
        # 3. recall timing (Dan, Dec 10): shove the wave, then shop; a tempo recall when hurt with the wave
        #    pushed; a reset before the Manticore or the Tarrasque
        cost = self._next_cost(u)
        on_job = st.get("task") and st["task"]["call"] == "go"
        ets = [v for v in self._visible_enemies(u, "trooper", 15.0)
               if not self._under_enemy_tower(u.team, v.pos)]          # never shove under their tower
        can_go = not on_job and w.at_shop(u) != "base" and not threats
        afford = cost is not None and u.souls >= cost
        if afford:
            st.setdefault("afford_at", w.t)
        else:
            st.pop("afford_at", None)
        why = None
        if afford:
            why = "shop"
        elif hp < TEMPO_HP and not ets and not early:
            why = "tempo"
        else:
            for ob in self.objectives():
                if ob["kind"] in ("manticore", "tarrasque") and ob["at"] is not None and \
                        RESET_BEFORE[0] <= ob["at"] - w.t <= RESET_BEFORE[1] and \
                        st.get("reset_for") != (ob["key"], ob["at"]) and hp < RESET_HP:
                    why = "reset"
                    st["reset_for"] = (ob["key"], ob["at"])
                    break
        if why and can_go:
            waited = w.t - st.get("afford_at", w.t)
            if ets and why in ("shop", "reset") and waited <= SHOVE_WAIT:
                self._shove(u, ets)                       # clear the wave first, so leaving costs no farm
                st["busy"] = True
                st["why"] = "shove before shop"
                return
            if not ets and self._can_recall(u) and w.order_recall(u.uid):
                self.stats[u.uid]["recalls_" + why] = self.stats[u.uid].get("recalls_" + why, 0) + 1
                w.event("recall_why", name=u.name, team=u.team, why=why, wave_pushed=True)
                st["busy"] = True
                return
            if ets and waited > SHOVE_WAIT and why == "shop":
                self._goto(u, _point_at(path, max(0.0, home_s - 8.0)))   # out of the wave's reach, then recall
                if dist(u.pos, _point_at(path, max(0.0, home_s - 8.0))) < 3.0 and self._can_recall(u):
                    if w.order_recall(u.uid):
                        self.stats[u.uid]["recalls_shop"] += 1
                        w.event("recall_why", name=u.name, team=u.team, why="shop", wave_pushed=False)
                st["busy"] = True
                st["why"] = "walk out to shop"
                return
        # 3b. the team plan wants it at an objective
        if st.get("task"):
            st["busy"] = True
            return self.do_task(u, st["task"])
        if foe is not None and not losing and not self._under_enemy_tower(u.team, foe.pos) and \
                not self._under_enemy_tower(u.team, u.pos):
            # 4. (kill attempts are now fights: o2/fights.py, step 6c-1)
            # 5. trade
            if w.t < st["trade_until"]:
                if hp < 0.5 or not w.sees(u.team, foe):
                    st["trade_until"] = -1.0
                else:
                    st["busy"] = True
                    st["why"] = "trade"
                    return
            elif hp - foe.hp / foe.max_hp >= TRADE_LEAD and dist(u.pos, foe.pos) <= w.eff_range(u) + 1.0 and \
                    len(self._visible_enemies(u, "trooper", ACQUIRE)) <= 1:
                st["trade_until"] = w.t + TRADE_TIME
                self.stats[u.uid]["trades"] += 1
                w.event("trade", name=u.name, team=u.team, at=foe.name)
                w.order_attack(u.uid, foe.uid)
                self._cast_at(u, foe, SELF_KINDS)
                st["busy"] = True
                return
            # 6. poke, but not while standing where the enemy wave would turn on it (minion aggro)
            # (Dec 10) and only when the enemy can't poke straight back: its own poke is down or out of reach
            if not self._visible_enemies(u, "trooper", ACQUIRE + 1.0) and \
                    dist(u.pos, foe.pos) > self._poke_range(foe) and self._cast_at(u, foe, POKE_KINDS):
                self.stats[u.uid]["pokes"] += 1
                return
        if u.mode == "attack":
            tgt = w.units.get(u.target)
            if tgt is not None and tgt.alive and tgt.kind == "trooper":
                return                                   # a last hit in flight
        # 6b. the small camp beside the lane, when the lane is quiet
        if self.laner_camp(u):
            st["busy"] = True
            st["why"] = "lane camp"
            return
        # 7. stand behind the own wave, outside enemy structure range
        front = self._front(u, lane)
        s = home_s + 3.0 if front is None else front - BEHIND[self._melee(u)]
        if MEET and front is not None and not losing:
            # (Dec 11) the waves walk toward each other at the same speed, so they meet halfway between the two
            # fronts: wait there instead of behind its own wave as it walks up. Not on a losing lane (it stays
            # behind its wave there), and never inside an enemy structure's range.
            en = self._enemy_front(u, lane)
            if en is not None and en > front:
                base_s = s
                s = min((front + en) / 2.0, front + MEET_AHEAD) - BEHIND[self._melee(u)]
                while s > base_s and self._under_enemy_tower(u.team, _point_at(path, s)):
                    s = max(base_s, s - 2.0)
        st["why"] = "held back (losing lane)" if (losing and s > safe) else "held back (structure)" if s > safe \
            else "lane (no wave)" if front is None else "lane"
        s = max(0.0, min(s, safe))
        p = _point_at(path, s)
        q = _point_at(path, s + 1.0)
        L = dist(p, q) or 1.0
        nx, ny = -(q[1] - p[1]) / L, (q[0] - p[0]) / L
        side = st["side"]
        spot = (p[0] + nx * side, p[1] + ny * side)
        # enemy Heroes with a damage ability ready that would reach this spot (a pro plays around cooldowns)
        poke_r = [(f, r) for f in self._visible_enemies(u, "hero", 45.0) for r in [self._poke_range(f)]
                  if r > 0 and dist(f.pos, spot) <= r]
        # within last-hit reach of the nearest enemy trooper, if that spot is safe
        ets = self._visible_enemies(u, "trooper", 30.0)
        if ets:
            # step toward a trooper that will be last-hittable by the time it gets there; with none, a ranged
            # Hero stays just inside reach of the nearest enemy trooper and a melee Hero stays behind its wave
            soon = []
            for v in ets:
                dps = sum(t.damage * t.attack_speed for t in w.units.values() if t.alive and t.team == u.team
                          and t.target == v.uid and t.kind in ("trooper", "structure"))
                walk = max(0.0, dist(u.pos, v.pos) - w.eff_range(u)) / max(1.0, w.eff_speed(u))
                if v.hp - self._hit(u, v) <= dps * (walk + 0.5) and v.uid not in st["missed"]:
                    soon.append(v)
            if soon or self._melee(u) == "melee" or (poke_r and hp < POKE_BACK_HP):
                ets = soon
        if not ets and poke_r and hp < POKE_BACK_HP:
            # nothing to last hit and an enemy poke is ready: wait outside its reach, back along the lane
            back = s
            while back > 0 and any(dist(_point_at(path, back), f.pos) <= r for f, r in poke_r):
                back -= 2.0
                if s - back >= POKE_BACKOFF:
                    break
            p = _point_at(path, max(0.0, back))
            spot = (p[0] + nx * side, p[1] + ny * side)
        if ets:
            e = min(ets, key=lambda v: (round(dist(spot, v.pos), 6), v.sym))
            d = dist(e.pos, spot)
            want = w.eff_range(u) - (0.5 if self._melee(u) == "melee" else 1.0)
            if d > want:
                f = want / d
                cand = (e.pos[0] + (spot[0] - e.pos[0]) * f, e.pos[1] + (spot[1] - e.pos[1]) * f)
                if not self._under_enemy_tower(u.team, cand) and w.map.clear_of_walls(cand, 0.5):
                    spot = cand
        self._goto(u, (round(spot[0], 3), round(spot[1], 3)))
