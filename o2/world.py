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
Phase 3: the jungle and objectives. 11 Stray camps per team, five Basilisk dens, the Manticore,
the Tithe and the Tarrasque, with their timers, rewards and effects. Hero kills pay souls.
- The "enemy Heroes take heavy damage in the enemy base" rule is not built yet.
"""
import hashlib
import json
import os
import random

import numpy as np

from .abilities import AbilityMixin
from .abilities_o2 import O2AbilityMixin
from .itemsys import ItemMixin
from .vision import VisionMixin
from .abilities import SKILLS
from .items import ITEMS
from .gamemap import GameMap, LANES
from .geometry import dist, segs_intersect
from .nav import Nav

DT = 0.1                 # seconds per tick (Dan, Dec 8)
UNIT = 0.021             # meters per League of Legends unit (Dan, Dec 8)

# ---- trooper waves (Map Spec) ----
WAVE_FIRST = 30.0
WAVE_EVERY = 30.0
WAVE_MAKEUP = ("close", "close", "close", "ranged")
# Dec 11 test switch (Dan): side-lane waves get a 5th trooper, a close-range one
SIDE_FIFTH = os.environ.get("O2_SIDE_FIFTH", "1") not in ("", "0")   # standard (Dan, Dec 11)
WAVE_MAKEUP_SIDE = ("close", "close", "close", "close", "ranged")
# Dec 11 test switch (Dan): under-tower farming costs more - tower shots chunk troopers, and last hits on a trooper
# your own tower is shooting are harder (o2/brain.py TOWER_LH)
TOWER_FARM = os.environ.get("O2_TOWER_FARM", "1") not in ("", "0")   # standard (Dan, Dec 11: gentler version)
TOWER_TROOPER_SHARE = {"close": 0.30, "ranged": 0.50}   # Dan, Dec 11: gentler (was 0.45 / 0.70)
TROOPER_SPEED = 5.5      # m/s (Dan, Dec 8; in the Map Spec)
TROOPER_GAP = 1.5        # spacing between troopers in a walking column (m)

TROOPER = {              # Map Spec placeholders; attack rate 1/s is Claude's placeholder (DPS kept)
    "close":  {"hp": 500, "damage": 25.0, "attack_speed": 1.0, "range": 2.6,  "souls": 180},   # souls x1.5 (Dan, Dec 11)
    "ranged": {"hp": 350, "damage": 30.0, "attack_speed": 1.0, "range": 11.5, "souls": 240},
}
TROOPER_SOUL_GROWTH = 0.03   # +3% every 2 minutes (Map Spec, kept from OVERDRIVE)
ACQUIRE = 500 * UNIT          # League minion acquisition range, 500 units = 10.5 m
CALL_FOR_HELP = 1000 * UNIT   # League: allied champion under attack within 1000 units = 21 m
AGGRO_MEMORY = 2.0            # s an enemy Hero stays "attacking our Hero" after a hit (placeholder)

# ---- structures (Map Spec) ----
STRUCT_RANGE = 750 * UNIT     # 15.75 m (League turret 750 units)
STRUCT_RADIUS = 3.0           # m, added to an attacker's reach (placeholder)
STRUCT_DAMAGE = {"pillar": 96, "bastion": 128, "battery": 160, "mainframe": 208}   # Dan, Dec 11: x0.8 (was 120/160/200/260)
if os.environ.get("O2_STRUCT_OLD"):           # test switch: the old numbers
    STRUCT_DAMAGE = {"pillar": 120, "bastion": 160, "battery": 200, "mainframe": 260}
STRUCT_ATTACK_SPEED = 1.0
HEAT = {"step": 0.40, "max": 1.20, "reset": 3.0}   # structures heat up on Heroes (Dan, Dec 9; League's rule)
# Structure base damage is PRELIMINARY: it is set with the Project O2 characters (Dan, Dec 9).
STRUCT_SOULS = {"pillar": 1500, "bastion": 4000, "battery": 2000, "mainframe": 0}
TEAM_SIZE = 6

# ---- Heroes ----
START_SOULS = 600
LEVEL_SOULS = [0, 500, 1150, 1950, 2900, 4000, 5250, 6700, 8300, 10050,
               11950, 14000, 16200, 18600, 21100, 23800]   # levels 1-16 (Dan, Dec 9: cap 16; level 6 still at
                                                           # 4,000 and the cap still at 23,800)
BASE_HEAL_RADIUS = 15.0
BASE_HEAL_PCT = 0.05
HERO_LEASH = 12.0             # attack-move: chase at most this far from the ordered spot (placeholder)
REPATH = 1.0                  # s between path recomputes while chasing round walls

# ---- Hero kills (Dan, Dec 8) ----
KILL_BASE, KILL_PER_LEVEL = 300, 125      # 300 + 125 per victim level above 1
BOUNTY_SHARE, BOUNTY_CAP = 0.25, 1500     # only a victim above the 12-Hero average carries a bounty
# O2_KILL_SHARE (Dan, Dec 23, default since batch final_b; 0 = before): kills feed one player less. The killer and
# assisters split a kill more evenly for about the same team total, and a victim is worth FEED_CUT less for each death in a row
# without a kill or assist (never under FEED_FLOOR). Placeholder numbers; Dan sets them
KILL_SHARE = os.environ.get("O2_KILL_SHARE", "1") not in ("", "0")
FEED_CUT, FEED_FLOOR = 0.20, 0.40
SHARE_EVEN = {1: (1.0, 0), 2: (.65, .50), 3: (.35, .2495), 4: (.235, .155), 5: (.14, .1025), 6: (.11, .0776)}
ASSIST_WINDOW = 12.0                      # s (OVERDRIVE's assist window)
ASSIST = {1: (1.25, 0), 2: (.7906, .3594), 3: (.4447, .2021), 4: (.2962, .1346),
          5: (.1952, .0887), 6: (.1522, .0692)}     # (killer share, each assister's share), OVERDRIVE's table

# ---- jungle and objectives (Map Spec + Dan, Dec 8; HP/dps are placeholders) ----
ROUND = 120.0                             # an OVERDRIVE round: round r starts at minute 2(r-1)
# O2 Heroes' scale (Dan, Dec 11): health x0.6, damage x0.8, souls and growth x0.75 (was 300/700/1800 hp,
# 12/25/45 dps, 88/154/440 souls, +1.06/1.85/5.28 a minute)
STRAY = {"small":  {"hp": 180,  "dps": 9.6, "n": 3, "souls": 66,  "grow": 0.80, "first": 120, "every": 120},
         "medium": {"hp": 420,  "dps": 20,  "n": 2, "souls": 116, "grow": 1.39, "first": 240, "every": 240},
         "large":  {"hp": 1080, "dps": 36,  "n": 1, "souls": 330, "grow": 3.96, "first": 480, "every": 360}}   # Large first at 8:00 (Dan, Dec 9)
STRAY_OFFSETS = {3: [(-1.5, 0.0), (1.5, 0.0), (0.0, 1.5)], 2: [(-1.0, 0.0), (1.0, 0.0)], 1: [(0.0, 0.0)]}
NEUTRAL_REACH = 2.6                       # placeholder
NEUTRAL_SPEED = 7.0                       # placeholder
LEASH = 12.0                              # a monster pulled this far from home walks back and heals (Dan)
OBJECTIVE_AREA = 24.0                     # award log (Dec 20): the leash plus the longest attack range (12 m), so
                                          # every Hero who could be hitting the Manticore or Tarrasque counts
SWITCH_MEMORY = 3.0                       # s: a monster whose target dies turns on another recent attacker
RESET_HEAL = 0.10                         # of max health per second while walking home (placeholder)
BASILISK = {"hp": 2500, "dps": 40, "spawn": 360.0, "end": 1320.0, "radius": 20.0, "max": 3,   # spawn 6:00 (Dan, Dec 9)
          "dmg": 0.04, "taken": 0.03}
MANTICORE = {"hp": 12000, "dps": 100, "first": 840.0, "back": (360.0, 480.0, 600.0), "buff": 360.0,
            "vs_structure": 0.25, "vs_trooper": 0.15, "souls": 2500, "grow": 100}   # 2,500 from 1.2 (Dan, Dec 28; was 3,000)
if os.environ.get("O2_MANTICORE_V2", "1") not in ("", "0"):   # standard (Dan, Dec 12: buff a tiny bit stronger and longer)
    MANTICORE.update({"buff": 360.0, "vs_structure": 0.35, "vs_trooper": 0.20})   # buff 6:00 from 1.1 (Dan, Dec 27; was 7:00)   # Claude's picks; was 360 s, +25%, +15%
TITHE = {"times": tuple(720.0 + 360.0 * i for i in range(10)) if os.environ.get("O2_TITHE_ALL", "1") not in ("", "0")
         else (720.0, 1080.0, 1440.0),   # every 6 min from 12:00 all game (Dan, Dec 12; was 12/18/24 only)
         "radius": 3.0, "contest": 10.0, "channel": 5.0,
         "taker": 700, "each": 500, "behind": 1.4}     # x1.4 from 1.2 (Dan, Dec 28; was 1.2). Dan, Dec 9: 5 s; 700 to the taker, 500 to each teammate
                                                       # (3,200 for a full team, every time); x1.2 if behind
TARRASQUE = {"hp": 50000, "dps": 95, "spawn": float(os.environ.get("O2_TARRASQUE_AT", "1980")),   # 33:00 from 1.2 (Dan, Dec 28); 32:00 from 1.1 (Dan, Dec 27); 35:00 (Dan, Dec 12)   # 30:00 (Dan, Dec 11; was 35:00 from Dec 10, 22:00 before) -    # 50,000 / 95 (Dan, Dec 9; tried 54,000 / 100 and 45,000 / 90)
           "resist": {6: 0.0, 5: 0.20, 4: 0.40}, "resist_else": 0.60, "headcount_radius": 20.0, "execute": 0.15, "burn": 0.03, "burn_time": 3.0,
           "revive_hp": 0.75}                # revive at 75% health where the Hero fell (Dan, Dec 9)
# Dec 11 (Dan: Tarrasque buffs so large the holders force fights at all costs; numbers are Claude's picks, switch
# O2_TARRASQUE_V2): the holding team deals +25% damage (+50% more to structures), takes 20% less, executes under 20%
TARRASQUE_V2 = os.environ.get("O2_TARRASQUE_V2", "1") not in ("", "0")   # standard (Dan, Dec 11)
TARRASQUE_BUFF = {"dmg": 0.25, "vs_structure": 0.65, "dr": 0.20, "execute": 0.20}   # vs_structure 0.65 (Dan, Dec 11: tighten closing a tiny bit; was 0.50)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


RESPAWN_LATE = os.environ.get("O2_RESPAWN_LATE", "1") != "0"   # Dan, Dec 21: standard (O2_RESPAWN_LATE=0: old curve)


# Kill-streak structure damage (Dan, Dec 22, default since the Dec 23 batches; 0 = before): a Hero's damage to structures by its current
# kill streak (kills since its last death): 3 -> +15%, 4 -> +30%, 5+ -> +50% (placeholders; Dan sets the numbers)
# Dan, Dec 23 (fewer kills; defaults since batch nosoft). O2_SOFT_HITS=x (off: it cut no kills): Hero hits on Heroes, and Heroes' heals and
# barriers, are x weaker (0.156 = 15.6%). O2_MAN_UP=x: a Hero's hits on buildings do x more for each extra Hero its team
# has alive (default 0.156; Dan sets it)
SOFT_HITS = float(os.environ.get("O2_SOFT_HITS", "0") or 0)
MAN_UP = float(os.environ.get("O2_MAN_UP", "0.156") or 0)
STREAK_STRUCT = os.environ.get("O2_STREAK_STRUCT", "0") not in ("", "0")
STREAK_BONUS = ((5, 0.50), (4, 0.30), (3, 0.15))


def streak_struct_mult(u):
    k = getattr(u, "streak", 0)
    return 1.0 + next((b for n, b in STREAK_BONUS if k >= n), 0.0)


SKILL_EXEC = float(os.environ.get("O2_SKILL_EXEC", "0.31") or 0)   # Dan, Dec 21: standard 0.31 (O2_SKILL_EXEC=0: off)


def exec_mult(u):
    """Execution (Dan, Dec 21, 0.31): in 100 games a 75-rated team beat a 65-rated team 77% (63% without it). A Hero's damage to enemy Heroes scales with its Fighting and Aim (average): x1 at 75,
    plus or minus SKILL_EXEC per 53 points (the 45-98 span). At 0.31 a 65 deals 5.8% less than a 75; at 0.53, 10% less.
    The Dec 21 tests found player rating worth too little (a 10-point better team won 63-64%, Dan's target 70-80%)
    even with equal Heroes (63%), so this puts skill straight into fights."""
    sk = getattr(u, "skills", None) or {}
    s = (sk.get("fighting", 75) + sk.get("aim", 75)) / 2.0
    return max(0.5, 1.0 + SKILL_EXEC * (s - 75.0) / 53.0)


def respawn_time(t):
    """Map Spec: 8 s plus 1.5 s per minute of game time, capped at 60 s.
    O2_RESPAWN_LATE: 8 s plus 1.9 s per minute, capped at 73.6 s (55.5 s at 25 min; the cap from about 34 min), so a
    won fight buys enough time to take a Roost."""
    if RESPAWN_LATE:
        return min(73.6, 8.0 + 1.9 * t / 60.0)
    return min(60.0, 8.0 + 1.5 * t / 60.0)


def round_of(t):
    return int(t // ROUND) + 1


# Dec 11 test switches (off by default): O2_XP_SHARE = League-style XP from nearby trooper deaths (34 m, League's
# 1,600 units at 0.021 m), levels from XP; O2_SOUL_SHARE = Deadlock-style trooper souls, 40% to the last hitter and 60%
# split among allied Heroes within 18 m
XP_SHARE = bool(os.environ.get("O2_XP_SHARE"))
XP_SHARE_R = 34.0
SOUL_SHARE = bool(os.environ.get("O2_SOUL_SHARE"))
SOUL_SHARE_R = 18.0


def level_for(souls_earned):
    lv = 1
    for i, need in enumerate(LEVEL_SOULS):
        if souls_earned >= need:
            lv = i + 1
    return lv


# Squire4Hire (Dec 15; Dan: "judge this yourself"): resist bands for the tank-killer signal, on the resist that
# applied to each hit (after shreds and penetration). Launch Heroes' base resists run 6.7-16.2%; one defensive item
# (Chainmail 18%, Resilience 30%) lifts a Hero past 20%, a built tank past 35%.
RESIST_BANDS = (0.20, 0.35)           # low < 20% <= mid < 35% <= high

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
        self.xp_earned = 0.0          # test switch O2_XP_SHARE: levels come from this instead (Dec 11)
        self.last_hits = 0
        self.deaths = 0
        self.respawn_at = None
        self.hit_hero_at = -1e9       # last time this Hero damaged an enemy Hero
        self.flask_charges = 0        # Vital Tonic charges (Dan, Dec 14)
        self.hit_hero_victim = None
        # structures
        self.skind = None
        self.idx = None
        # Phase 3
        self.home = None              # monsters: where they live
        self.group = None             # monsters: camp or objective id
        self.aggro = None             # monsters: the Hero they're fighting
        self.attackers = {}           # monsters: Hero uid -> last time it hit this monster (or its camp)
        self.damaged_at = -1e9        # last time this unit took damage
        self.hero_hits = {}           # Heroes: enemy Hero uid -> last time it damaged this Hero
        self.stacks = 0               # Basilisk stacks
        self.manticore_until = -1.0
        self.revive_ready = False     # Tarrasque: one free revive
        self.burn_until, self.burn_by = -1.0, None
        self.scorched = {}            # Scorching Staff burns on this Hero: holder's uid -> next tick and end
        self.kills = 0
        self.assists = 0
        # Phase 4
        self.st = {}                  # statuses: kind -> [(value, until, source uid, extra)]
        self.barriers = []            # [amount left, until, reflect chance, caster uid or None]
        self.overhealth = []          # [extra health, until] (1.3)
        self.bleeds = []
        self.motion = None            # dash, leap, knockback or pull in progress
        self.cast = None              # an ability being cast (cast time / wind-up)
        self.channel = None           # an ability being channelled
        self.facing = (0.0, 1.0)
        self.kit, self.ab = None, []
        self.points_spent, self.manual_points = 0, False
        self.owner_uid, self.tier, self.expires, self.revealed = None, 0, 0.0, False
        # Phase 5
        self.items, self.item_cd, self.attack_count = [], {}, 0
        # Phase 6
        self.rating, self.recall, self.skills = 75, None, None
        self.heat, self.heat_at = 0, -1e9             # structures: consecutive shots on Heroes


class World(AbilityMixin, O2AbilityMixin, ItemMixin, VisionMixin):
    def __init__(self, gmap=None, nav=None, waves=True, structures=True, jungle=True, seed=0):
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
        self.heroes_data = json.load(open(os.path.join(ROOT, "data", "test_dummies.json")))
        o2 = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))         # Dan's six baseline Heroes
        self.heroes_data.update({k: v for k, v in o2.items() if not k.startswith("_")})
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
        # ---- Phase 3 state ----
        self.rng = random.Random(seed)
        self.seed = seed
        self.jungle_on = jungle
        self.camps = []
        n = {"A": 0, "B": 0}
        for c in self.map.camps:
            st = STRAY[c["kind"]]
            self.camps.append({"id": "%s-%s-%s-%d" % (c["team"], c["area"], c["kind"], n[c["team"]]),
                               "team": c["team"], "kind": c["kind"], "pos": c["pos"], "members": [],
                               "next": st["first"], "key": n[c["team"]]})
            n[c["team"]] += 1
        dens = list(self.map.objectives["basilisk_dens"]) + [self.map.objectives["centre"]]
        self.dens = [{"id": "den-%d" % i, "pos": p, "uid": None, "spawned": False} for i, p in enumerate(dens)]
        self.manticore = {"next": MANTICORE["first"], "uid": None}
        self.tithe = {"up": False, "progress": {}, "spawned": 0}
        self.tarrasque = {"uid": None, "spawned": False, "team": None}
        self.stacks_ended = False
        # ---- Phase 4 state ----
        self.projectiles, self.zones, self.auras, self.tethers, self.later = [], [], [], [], []
        self.dmg_q, self.cc_q, self.heal_q, self.carry = [], [], [], []
        self._start = {}
        self._init_vision()
        self.dodging = True               # skillshots can be dodged (Dan, Dec 9); rules tests may turn it off
        self.dmg_stats = {}           # (source uid, ability or "basic attack") -> damage dealt after resists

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

    def add_hero(self, team, name, pos=None, slot=0, rating=75, skills=None, player=None):
        """rating: overall (45-98). skills: Last hitting, Aim, Dodging, Fighting, Positioning; each defaults to
        the overall rating. player (Dan, Dec 14; o2/players.py): a player record; its ratings, comfort, affinity and
        this game's form roll set the skills instead (skills= still overrides single skills)."""
        d = self.heroes_data[name]
        base = self.map.mainframe(team)
        pos = pos or base
        u = self._new("hero", team, name, pos, d["move_speed"], role=d.get("role"), sym=("h", slot, name))
        u.base = base
        u.data = d
        u.souls = float(START_SOULS)
        u.rating = rating
        u.skills = {k: rating for k in SKILLS}
        u.player, u.game_ratings, u.form = None, None, 0.0
        if player is not None:                                 # Dan, Dec 14: players drive the skills
            from .players import skills_for, player_id         # (Dec 16: the five skills and personality)
            sk, u.game_ratings, u.form = skills_for(player, name, self.seed)
            u.skills.update(sk)
            pid = player_id(player)
            u.player = {"id": pid, "handle": player.get("handle", pid),
                        "personality": player.get("personality", "Steady")}
        u.skills.update(skills or {})
        u.stats = {"heal_ally": 0.0, "heal_self": 0.0, "shield_ally": 0.0, "cc_secs": 0.0, "slow_secs": 0.0,
                   "camp_souls": 0.0, "purse_souls": 0.0,         # 1.1: camp income, and Beggar's Purse souls (no XP)
                   "souls_10": None, "souls_14": None,          # per-game player stats (Dan, Dec 14)
                   # Squire4Hire logging (Dec 15; logging only): damage to Heroes by type, structure damage, damage
                   # taken (health lost) and mitigated (resisted + absorbed by barriers), healing received, crowd
                   # control put on enemy Heroes by kind ([count, seconds]), souls at 20:00
                   "dmg_hero_ad": 0.0, "dmg_hero_sd": 0.0, "dmg_hero_pure": 0.0, "dmg_structure": 0.0,
                   "dmg_taken": 0.0, "dmg_mitigated": 0.0, "heal_recv": 0.0, "cc_by_kind": {}, "souls_20": None,
                   # award logs (Dec 20 spec; logging only): barrier given that actually absorbed damage (credited to
                   # the ally who cast it) and Manticore / Tarrasque takes this Hero was present for
                   "barrier_absorbed": 0.0, "objectives_present": 0,
                   "heal_prevented": 0.0, "dmg_by_resist": {"low": 0.0, "mid": 0.0, "high": 0.0}}
        u.attack_speed = d.get("attack_speed", 1.0)
        u.range = d.get("attack_range", 0.0)
        u.facing = (0.0, 1.0) if team == "A" else (0.0, -1.0)
        self._apply_level(u, 1, fresh=True)
        self._init_kit(u)
        self.event("hero_spawn", uid=u.uid, team=team, name=name, pos=_r(u.pos))
        return u

    def _apply_level(self, u, lv, fresh=False):
        old_max = u.max_hp
        u.level = lv
        self._refresh_stats(u)                  # level stats plus items
        if fresh:
            u.hp = u.max_hp
        else:
            u.hp += u.max_hp - old_max          # League style: a level adds its health to current health too

    def _spawn_wave(self):
        self.wave_n += 1
        for team in ("A", "B"):
            for lane in LANES:
                path = self.map.lane_paths[team][lane]
                makeup = WAVE_MAKEUP_SIDE if SIDE_FIFTH and lane != "mid" else WAVE_MAKEUP
                for k, role in enumerate(makeup):
                    st = TROOPER[role]
                    u = self._new("trooper", team, "%s-%s-w%d-%d" % (team, lane, self.wave_n, k + 1),
                                  path[0], TROOPER_SPEED, lane=lane, role=role, sym=("t", self.wave_n, lane, k))
                    u.path, u.wp, u.progress = path, 1, -k * TROOPER_GAP
                    u.hp = u.max_hp = float(st["hp"])
                    u.damage, u.attack_speed, u.range = st["damage"], st["attack_speed"], st["range"]
        self.event("wave_spawn", wave=self.wave_n, per_lane=len(WAVE_MAKEUP))

    def _path(self, u, a, b):
        """Team B's paths are found in Team A's frame and turned back, so mirrored requests get mirrored
        routes (the path finder breaks ties between equal routes in a fixed direction)."""
        if getattr(u, "edge_on", False) and self.wall_walking(u):
            return [a, b]                           # Szaro's Scout's Edge: straight over walls (Dec 16)
        if u.team != "B":
            path = self.nav.find_path(a, b)
        else:
            W, H = self.map.W, self.map.H
            path = [(W - p[0], H - p[1]) for p in self.nav.find_path((W - a[0], H - a[1]), (W - b[0], H - b[1]))]
        return self.wall_detours(u, path) if getattr(self, "walls", None) else path

    # ---------------- orders (Heroes) ----------------
    def order_move(self, uid, goal):
        if self.taunter(self.units[uid]) is not None or self.feared(self.units[uid]):
            return False                            # taunted: forced to attack the taunter
        u = self.units[uid]
        u.mode, u.target, u.anchor = "move", None, None
        u.goal = (float(goal[0]), float(goal[1]))
        u.path = self._path(u, u.pos, u.goal)
        u.wp = 1
        self.event("order_move", uid=uid, name=u.name, to=_r(goal), waypoints=[_r(p) for p in u.path])

    def order_attack_move(self, uid, spot):
        """Walk to `spot`; attack the nearest enemy that comes within reach, never chasing further than
        HERO_LEASH from the spot. A stand-in for Phase 5 decisions."""
        if self.taunter(self.units[uid]) is not None or self.feared(self.units[uid]):
            return False                            # taunted: forced to attack the taunter
        u = self.units[uid]
        u.mode, u.target = "attack_move", None
        u.anchor = (float(spot[0]), float(spot[1]))
        u.path = self._path(u, u.pos, u.anchor)
        u.wp = 1
        self.event("order_attack_move", uid=uid, name=u.name, to=_r(spot))

    def order_attack(self, uid, target_uid):
        if self.taunter(self.units[uid]) is not None or self.feared(self.units[uid]):
            return False                            # taunted: forced to attack the taunter
        u = self.units[uid]
        u.mode, u.target, u.anchor = "attack", target_uid, None
        self.event("order_attack", uid=uid, name=u.name, target=self.units[target_uid].name)

    def order_clear_camp(self, uid, camp_id):
        """Attack the camp's Strays one by one until it is cleared (a stand-in for Phase 5 decisions)."""
        if self.taunter(self.units[uid]) is not None or self.feared(self.units[uid]):
            return False                            # taunted: forced to attack the taunter
        u = self.units[uid]
        u.mode, u.target, u.anchor, u.path = "camp", None, None, []
        u.goal = camp_id
        self.event("order_clear_camp", uid=uid, name=u.name, camp=camp_id)

    def order_hold(self, uid):
        if self.taunter(self.units[uid]) is not None or self.feared(self.units[uid]):
            return False                            # taunted: forced to attack the taunter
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
        return self.eff_range(a) + (STRUCT_RADIUS if b.kind == "structure" else 0.0)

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
                if getattr(u, "mount", None):
                    self.mount_respawn(u)               # Flynn: always back on Marcy (Dan, Dec 16)
                u.mode, u.target, u.path, u.anchor = "idle", None, [], None
                u.cd = 0.0
                self.event("respawn", uid=u.uid, name=u.name, team=u.team)
        self.snap = {u.uid: (u.souls_earned, u.level) for u in self.units.values() if u.kind == "hero"}
        if self.jungle_on:
            self._objectives_tick()

        for u in self.units.values():          # troopers waiting their turn to leave the spawn point
            if u.kind == "trooper" and u.progress < 0:
                u.progress = min(0.0, u.progress + u.speed * DT)
        live = [u for u in self.units.values() if u.alive and (u.kind != "trooper" or u.progress >= 0)]
        idx = {u.uid: i for i, u in enumerate(live)}
        P = np.array([u.pos for u in live]) if live else np.zeros((0, 2))
        D = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(-1))
        hit_ok = {u.uid: self.hittable(u) for u in live if u.kind == "structure"}
        self._start = {u.uid: u.pos for u in live}
        self.dmg_q, self.carry = self.carry, []
        for u in live:
            if u.st:
                self.cleanup_status(u)
        self.update_vision()                      # fog of war, every 0.5 s on start-of-tick positions

        # ---- 1. decide targets (state at tick start) ----
        for u in live:                            # taunt: forced to basic-attack the taunter, walking to it
            if u.kind == "hero" and u.st.get("taunt"):
                tt = self.taunter(u)
                if tt is not None and tt.uid in idx:
                    u.mode, u.target, u.anchor, u.path = "attack", tt.uid, None, []
            if u.kind == "hero" and u.st.get("fear") and self.feared(u):    # fear (Dec 16): walk the set way
                d = self.fear_dir(u)
                goal, _ = self._clip(u.pos, (u.pos[0] + d[0] * 12.0, u.pos[1] + d[1] * 12.0))
                u.mode, u.target, u.anchor, u.goal = "move", None, None, goal
                u.path, u.wp = [u.pos, goal], 1
        prev = {u.uid: u.target for u in live}
        for u in live:
            if u.kind == "trooper":
                u.target = self._pick_trooper_target(u, live, idx, D, hit_ok, prev)
            elif u.kind == "structure":
                u.target = self._pick_structure_target(u, live, idx, D)
            elif u.kind == "hero":
                self._hero_target(u, live, idx, D, hit_ok)
            elif u.kind == "neutral":
                u.target = self._pick_neutral_target(u, idx)

        # ---- 2. abilities: casts, channels, auras, projectiles, blasts, traps, tethers ----
        self._ability_tick()

        # ---- 3. basic attacks (decided now, land together) ----
        moving = []
        for u in live:
            if not u.alive:
                continue
            u.cd = u.cd - DT if u.cd > 0 else 0.0    # only time that ran out mid-tick carries over
            tgt = self.units.get(u.target) if u.target is not None else None
            if tgt is not None and (not tgt.alive or tgt.uid not in idx or (tgt.kind == "trap" and not tgt.revealed)
                                    or (tgt.team != u.team and tgt.kind == "hero" and self.invisible(tgt))):
                tgt, u.target = None, None
            in_range = tgt is not None and D[idx[u.uid], idx[tgt.uid]] <= self._reach(u, tgt) + 1e-9
            if in_range and self.can_attack(u):
                if u.kind == "trooper" and not u.engaged:
                    u.engaged = True
                    self.event("trooper_engage", uid=u.uid, name=u.name, pos=_r(u.pos), target=tgt.name)
                if u.cd <= 1e-9:
                    e = {"src": u, "tgt": tgt, "amt": u.damage, "type": "ad", "basic": True, "ability": None,
                         "heal_frac": 0.0}
                    if u.kind == "hero":
                        self._on_basic_hit(u, tgt, e)
                        ech = self._st(u, "echo") if u.st.get("echo") else None
                        if ech:                                   # Echo Strike: a second strike, a basic attack too
                            e2 = {"src": u, "tgt": tgt, "amt": ech[0][0] * u.damage, "type": "ad", "basic": True,
                                  "ability": None, "heal_frac": 0.0}
                            self._on_basic_hit(u, tgt, e2)
                            self.dmg_q.append(e2)
                    elif u.kind == "structure" and tgt.kind == "hero":
                        e["amt"] = u.damage * self._heat_up(u)
                    elif u.kind == "structure" and tgt.kind == "trooper" and TOWER_FARM:
                        # Dan, Dec 11: farming under a tower should cost something; a shot takes a share of the
                        # trooper's max health (TOWER_TROOPER_SHARE), so troopers die faster there
                        e["amt"] = max(u.damage, TOWER_TROOPER_SHARE.get(tgt.role, 0.0) * tgt.max_hp)
                    self.dmg_q.append(e)
                    u.cd += 1.0 / self.eff_attack_speed(u)   # leftover time carries over
            else:
                u.cd = max(0.0, u.cd)                 # not attacking: ready, but no stored-up attacks
                if not in_range and u.kind != "structure":
                    moving.append((u, tgt))

        # ---- 4. all damage lands together; then crowd control and heals ----
        self._resolve(hit_ok)
        self._apply_cc()
        self._recall_tick()
        for q in self.heal_q:
            v, amt, src = q if len(q) == 3 else (q[0], q[1], None)
            if v.alive:
                before = v.hp
                v.hp = min(v.max_hp, v.hp + amt * self.heal_mult(v))     # Wound Fester cuts healing
                if getattr(v, "mount", None):
                    self.mount_overflow(v, before + amt * self.heal_mult(v) - v.hp)   # Flynn (Dec 16)
                self._count_heal(src, v, v.hp - before)
                if v.kind == "hero" and self.heal_mult(v) < 1.0:        # Squire4Hire (Dec 15): healing the
                    cut = max(self._st(v, "heal_cut"), key=lambda s_: s_[0])   # biggest cut stopped, credited
                    lost_ = max(0.0, min(amt, v.max_hp - before) - (v.hp - before))   # to whoever applied it
                    who = self.units.get(cut[2])
                    if who is not None and who.kind == "hero" and lost_ > 0:
                        who.stats["heal_prevented"] = who.stats.get("heal_prevented", 0.0) + lost_
        self.heal_q = []

        # ---- 5. movement (everyone aims at where things were at the start of the tick) ----
        start = self._start
        for u in list(self.units.values()):
            if u.alive and u.motion is not None:
                self._advance_motion(u)
        for u, tgt in moving:
            if not u.alive or not self.can_move(u):
                continue
            aim = start.get(tgt.uid, tgt.pos) if tgt is not None else None
            before = u.pos
            if u.kind == "trooper":
                self._move_trooper(u, tgt, aim)
            elif u.kind == "neutral":
                self._move_neutral(u, tgt, aim)
            else:
                self._move_hero(u, tgt, aim)
            if u.pos != before:
                u.facing = (lambda d: (d[0] / d[2], d[1] / d[2]))((u.pos[0] - before[0], u.pos[1] - before[1],
                                                                  dist(u.pos, before)))
        for u in live:                                   # monsters with nothing to fight walk home and reset
            if u.kind == "neutral" and u.alive and u.target is None and u.aggro is None and self.can_move(u):
                self._neutral_home(u)                   # (a monster hit this tick already has aggro: no reset)
        if getattr(self, "dominions", None):
            self._leash_clamp()                         # Draconic Dominion: the target can't get far from him
        if getattr(self, "walls", None):
            self._walls_block(start)                    # Emberwall: no walking through it

        # ---- 5. burn, regen and base healing ----
        for u in list(self.units.values()):
            if u.kind == "hero" and u.alive and self.t <= u.burn_until + 1e-9:
                u.hp -= TARRASQUE["burn"] * u.max_hp * DT
                u.damaged_at = self.t
                self.floor_hp(u)
                if u.hp <= 1e-9:
                    self._die(u, self.units.get(u.burn_by))
        for u in list(self.units.values()):          # bleeds (Fig Leaf Trap)
            if u.alive and u.bleeds:
                for bl in list(u.bleeds):
                    if self.t + 1e-9 >= bl["next"] and self.t <= bl["until"] + 1e-9:
                        bl["next"] = round(bl["next"] + bl["every"], 6)
                        u.hp -= bl["pct"] * u.max_hp * (1 - self.resist(u, bl["type"]))
                        u.damaged_at = self.t
                        self.floor_hp(u)
                        if u.hp <= 1e-9:
                            self._die(u, self.units.get(bl["src"]))
                            break
                u.bleeds = [bl for bl in u.bleeds if bl["until"] > self.t + 1e-9]
        self.scorch_tick()                          # Scorching Staff
        self.item_upkeep_tick()                     # Beggar's Purse souls, Field Rations' ally regen
        self.stats_snapshots()                      # souls at 10:00 and 14:00 (Dan, Dec 14)
        for u in self.units.values():
            if u.kind == "hero" and u.alive:
                heal = (u.data.get("health_regen", 0.0) + self.item_total(u, "regen")) * DT
                from_ally = {}                                  # regen statuses from allies (Field Rations etc.)
                for s_ in self._st(u, "regen"):
                    if s_[2] is not None and s_[2] != u.uid:
                        from_ally[s_[2]] = from_ally.get(s_[2], 0.0) + s_[0] * DT
                heal += sum(s_[0] for s_ in self._st(u, "regen")) * DT
                heal += sum(s_[0] for s_ in self._st(u, "pct_regen")) * u.max_hp * DT      # Overcharge
                heal *= self.heal_mult(u)
                if dist(u.pos, u.base) <= BASE_HEAL_RADIUS:
                    heal += BASE_HEAL_PCT * u.max_hp * DT
                before = u.hp
                u.hp = min(u.max_hp, u.hp + heal)
                if getattr(u, "mount", None):
                    self.mount_overflow(u, before + heal - u.hp)            # Flynn (Dec 16)
                if from_ally and heal > 0:                      # credit allies their share of what landed
                    got, mult = u.hp - before, self.heal_mult(u)
                    for suid, amt in from_ally.items():
                        self._count_heal(self.units.get(suid), u, got * amt * mult / heal)

        for uid in [k for k, u in self.units.items() if u.kind in ("trooper", "neutral", "trap") and not u.alive]:
            del self.units[uid]

    def _heat_up(self, s):
        """Dan, Dec 9 (League's rule): each consecutive shot a structure lands on a Hero does +40% of its base
        damage more, up to +120%; the count resets 3 s after its last shot on a Hero (switching targets
        doesn't reset it). Returns the damage multiplier for this shot."""
        if self.t - s.heat_at > HEAT["reset"] + 1e-9:
            s.heat = 0
        mult = 1.0 + min(HEAT["max"], HEAT["step"] * s.heat)
        s.heat += 1
        s.heat_at = self.t
        return mult

    # ---------------- chance ----------------
    def roll(self, *key):
        """A chance roll in [0, 1) fixed by what happened (who, to whom, when) and the game's seed, not by the
        order units are processed in, so mirrored situations roll the same."""
        if hasattr(self.rng, "random") and not isinstance(self.rng, random.Random):
            return self.rng.random()                     # a test's forced roll
        h = hashlib.md5(repr((self.seed,) + key).encode()).hexdigest()
        return int(h[:12], 16) / float(16 ** 12)

    def men_up(self, team):
        """How many more Heroes `team` has alive than the enemy (negative: fewer)."""
        hs = [h for h in self.units.values() if h.kind == "hero" and h.alive]
        return sum(1 if h.team == team else -1 for h in hs)

    # ---------------- damage ----------------
    def _resolve(self, hit_ok):
        """Every hit queued this tick lands together: multipliers, resists, barriers, then health."""
        by_v = {}
        ambushed, furied = set(), set()     # Backstabber's Blade, Focused Fury: one bonus hit per holder per opening
        for e in self.dmg_q:
            v, a = e["tgt"], e["src"]
            if not v.alive:
                continue
            if v.kind == "structure" and (not hit_ok.get(v.uid, True) or (not e["basic"] and not e.get("siege"))):
                continue                    # gated structures take nothing; abilities never hit structures
            if self.untouchable(v) or (v.st.get("immune") and self._has(v, "immune")):
                continue                    # Last Stand; empowered Starlit Chalice
            if e["basic"] and a is not None and v.st.get("parry") and self._has(v, "parry") and a.team != v.team and (
                    a.kind in ("hero", "trooper") or (a.kind == "neutral" and a.role in STRAY)):
                continue                    # Deflection: basic attacks from Heroes, minions and camp monsters
            amb = self._ambush_hit(a, v, e, ambushed)
            if amb:
                self.dmg_q.append(amb)      # lands this tick, after the hit that set it off
            fury = self._fury_hit(a, v, e, furied)
            if fury:
                self.dmg_q.append(fury)
            x = e["amt"]
            if a is not None:
                x *= self._dealt_mult(a, v)
                if e["ability"]:
                    x *= 1 + sum(s_[0] for s_ in self._st(v, "amp") if s_[2] == a.uid)   # Frost Foam
                if STREAK_STRUCT and a.kind == "hero" and v.kind == "structure":
                    x *= streak_struct_mult(a)                                  # kill-streak tower damage (Dec 22)
                if MAN_UP and a.kind == "hero" and v.kind == "structure":
                    x *= 1.0 + MAN_UP * max(0, self.men_up(a.team))             # more of us alive (Dec 23)
                if a.kind == "hero" and v.kind == "hero":
                    x *= 1.0 - SOFT_HITS
                    x *= self.resist_bonus_mult(a, v, e["type"])             # Hildy's resist bonus (Dec 16)
                    if SKILL_EXEC:
                        x *= exec_mult(a)
            if v.kind == "hero" and not e.get("shared") and getattr(self, "wardings", None):
                w_ = self.warder_for(v)                                 # Warding Bond: he takes a share of the hit
                if w_ is not None:
                    part = e["amt"] * w_[1]
                    e = dict(e, amt=e["amt"] - part)
                    x *= 1 - w_[1]
                    self.dmg_q.append(dict(e, tgt=w_[0], amt=part, basic=False, shared=True, heal_frac=0.0,
                                           ability=e["ability"] or "basic attack (shared)"))
            e["pre"] = x
            x *= 1 - self.resist(v, e["type"], src_team=a.team if a is not None else None, src=a)
            e["final"] = x
            by_v.setdefault(v.uid, []).append(e)
        self.dmg_q = []
        deaths = []                         # deaths are processed after every hit this tick has landed, so a kill's
        for vid, lst in by_v.items():       # reward (souls, a level's health) can't save its killer from this tick's hits
            v = self.units[vid]
            total = sum(e["final"] for e in lst)
            live_b = sorted((b for b in v.barriers if b[1] > self.t + 1e-9 and b[0] > 1e-9), key=lambda b: b[1])
            for e in lst:                   # Diplomatic Immunity: a basic attack may be sent back
                if e["basic"] and e["src"] is not None and any(b[2] > 0 for b in live_b) and \
                        self.roll("reflect", v.sym, e["src"].sym, round(self.t, 1)) < max(b[2] for b in live_b):
                    self.carry.append({"src": v, "tgt": e["src"], "amt": e["amt"], "type": "ad", "basic": False,
                                       "ability": "Diplomatic Immunity", "heal_frac": 0.0})
                    self.event("reflect", name=v.name, at=e["src"].name, amt=round(e["amt"], 1))
            for e in lst:                   # Barbed Gauntlet: thorns on Heroes that basic-attack the holder
                self.item_thorns(v, e)
                self.scales_thorns(v, e)    # Iron Scales
            self.thick_hide_hits(v, lst)    # Uma's Thick Hide stacks (Dec 14)
            self.stoke_contact(v, lst)      # Crucible's Stoking Blaze: who is in combat (Dec 16)
            v.fought_at = self.t            # Vyx's Tailwind momentum: dealt or took damage (Dec 16)
            for e in lst:
                if e["src"] is not None:
                    e["src"].fought_at = self.t
            self.mount_refunds(v, lst)      # Flynn on foot: landed hits shorten Here Marcy! (Dec 16)
            self.flight_hits(v, lst)        # Nia's Night Flight: an enemy Hero or tower knocks her down (Dec 15)
            if getattr(v, "warding", None) and self.t <= v.warding["until"] + 1e-9:
                v.warding["stored"] += total                            # Warding Bond: everything he takes
            left = total
            for b in live_b:
                take = min(b[0], left)
                b[0] -= take
                left -= take
                if take > 0 and len(b) > 3 and b[3] in self.units:             # award log: absorbed, to its caster
                    self.units[b[3]].stats["barrier_absorbed"] += take
            v.barriers = [b for b in v.barriers if b[0] > 1e-9 and b[1] > self.t + 1e-9]
            v.hp -= left
            v.damaged_at = self.t
            if v.kind == "hero":                                     # Squire4Hire logging (Dec 15)
                v.stats["dmg_taken"] += left
                v.stats["dmg_mitigated"] += sum(e.get("pre", e["final"]) - e["final"] for e in lst) + (total - left)
            if v.kind == "hero" and left > 0:                       # damage taken lately (Change of Scenery)
                v.taken = [x for x in getattr(v, "taken", []) if self.t - x[0] <= 5.0] + [(self.t, left)]
            if getattr(v, "heat", None) is not None:              # Ghasha's Heat: 1 per 15 taken from enemy Heroes
                got = sum(e["final"] for e in lst if e["src"] is not None and e["src"].kind == "hero"
                          and e["src"].team != v.team)
                self.add_heat(v, got / 15.0)
            for e in lst:
                a = e["src"]
                if a is None or a.kind != "hero":
                    continue
                key = (a.uid, e["ability"] or "basic attack", v.kind)
                self.dmg_stats[key] = self.dmg_stats.get(key, 0.0) + e["final"]
                if v.team != a.team:                                 # Squire4Hire logging (Dec 15)
                    if v.kind == "hero":
                        k_ = "dmg_hero_" + (e["type"] if e["type"] in ("ad", "sd") else "pure")
                        a.stats[k_] += e["final"]
                        if e["type"] in ("ad", "sd"):                    # the resist that applied to the hit
                            r_ = 1.0 - e["final"] / e["pre"] if e.get("pre", 0) > 1e-9 else 0.0
                        else:                                            # pure ignores resist: the target's higher
                            r_ = max(self.resist(v, "ad"), self.resist(v, "sd"))   # one, to place the target
                        band = "low" if r_ < RESIST_BANDS[0] else "mid" if r_ < RESIST_BANDS[1] else "high"
                        a.stats["dmg_by_resist"][band] += e["final"]
                    elif v.kind == "structure":
                        a.stats["dmg_structure"] += e["final"]
                if v.kind == "hero":
                    a.hit_hero_at, a.hit_hero_victim = self.t, v.uid
                    v.hero_hits[a.uid] = self.t
                if v.kind == "neutral":
                    for m in self._group(v.group):
                        m.attackers[a.uid] = self.t
                        if not self._aggro_ok(m, self.units.get(m.aggro)):
                            m.aggro = a.uid                      # the whole camp turns on its attacker
                ls = e["heal_frac"] + (sum(s_[0] for s_ in self._st(a, "sd_lifesteal")) if e["type"] == "sd" else 0.0)
                if e["type"] == "ad" and a.st.get("ad_lifesteal"):
                    ls += sum(s_[0] for s_ in self._st(a, "ad_lifesteal"))          # Perra's Talon Strike (Dec 16)
                if e["type"] in ("ad", "sd"):
                    ls += self.item_total(a, e["type"] + "_lifesteal")
                if v.kind in ("trooper", "neutral") and a.kind == "hero":
                    ls += self.item_total(a, "npc_heal")              # Hunter's Knife (grows, Dan Dec 14)
                if a.kind == "hero" and self.ability_stat(a, "rage_heal"):       # Torvar's Rage: heals from all damage
                    wp = self._st(a, "warpath")
                    ls += self.rage(a) * self.ability_stat(a, "rage_heal") * (wp[0][3].get("heal_mult", 1.0) if wp else 1.0)
                if ls > 0 and not e.get("item"):
                    self.heal(a, ls * e["final"], a, power=False)      # lifesteal: no healing power
                self._item_after_damage(a, v, e)
            heroes = [(e["final"], e["src"].sym, e["src"]) for e in lst if e["src"] is not None and e["src"].kind == "hero"]
            top = max(heroes, key=lambda p: (p[0], p[1]))[2] if heroes else None
            if v.kind == "hero" and v.hp > 1e-9:
                holder = next((e["src"] for e in lst if e["src"] is not None and e["src"].kind == "hero"
                               and self.tarrasque["team"] == e["src"].team), None)
                if holder is not None:
                    v.burn_until, v.burn_by = self.t + TARRASQUE["burn_time"], holder.uid
                    if v.hp < (TARRASQUE_BUFF["execute"] if TARRASQUE_V2 else TARRASQUE["execute"]) * v.max_hp \
                            and not self.cant_die(v):
                        self.event("execute", name=v.name, team=v.team, by=holder.name)
                        v.hp, top = 0.0, holder
            if v.hp <= 1e-9 and self.floor_hp(v):
                pass                                # can't die (phase 1 status)
            if v.hp <= 1e-9:
                deaths.append((v, top if top else lst[0]["src"]))
            else:
                self._item_low_health(v)
        for v, killer in deaths:
            if v.alive:
                self._die(v, killer)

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
        if u.mode == "camp":
            members = [m for m in self.units.values() if m.kind == "neutral" and m.group == u.goal and m.alive]
            if not members:
                self.event("camp_done", uid=u.uid, name=u.name, camp=u.goal)
                u.mode, u.target = "idle", None
                return
            cur = self.units.get(u.target)
            if cur is None or not cur.alive:
                u.target = min(members, key=lambda m: (round(dist(u.pos, m.pos), 6), m.sym)).uid
            return
        if u.mode not in ("attack_move", "hold"):
            u.target = None
            return
        row = D[idx[u.uid]]
        reach = u.range if u.mode == "hold" else max(u.range, ACQUIRE)
        if self.nearsighted(u):
            reach = self.eff_range(u)               # nearsight: nothing beyond its own attack range
        cur = self.units.get(u.target) if u.target is not None else None
        if cur is not None and cur.alive and cur.uid in idx and hit_ok.get(cur.uid, True) \
                and row[idx[cur.uid]] <= reach + (STRUCT_RADIUS if cur.kind == "structure" else 0) \
                and (u.anchor is None or dist(cur.pos, u.anchor) <= HERO_LEASH + u.range):
            return
        if u.mode == "attack_move" and dist(u.pos, u.anchor) > HERO_LEASH:
            u.target = None                       # still walking to the spot
            return
        v = self._nearest(u, live, idx, D, reach,
                          lambda v: v.kind not in ("neutral", "trap") and hit_ok.get(v.uid, True) and self.sees(u.team, v) and self._los(u.pos, v.pos)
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
        go = min(self.eff_speed(u) * DT, max(0.0, d - stop_at))
        if go > 0:
            f = go / d
            u.pos = (u.pos[0] + (p[0] - u.pos[0]) * f, u.pos[1] + (p[1] - u.pos[1]) * f)

    def _move_trooper(self, u, tgt, aim):
        if tgt is not None:
            self._step_toward(u, aim, self._reach(u, tgt))
            return
        for a in self.units.values():         # walking the lane: queue behind an engaged ally just ahead
            if a.kind == "trooper" and a.team == u.team and a.lane == u.lane and a.alive and a is not u \
                    and (a.engaged or a.halted) and 1e-6 < a.progress - u.progress <= TROOPER_GAP + 1e-6:
                u.halted = True
                return
        u.halted = False
        u.engaged = False
        before = u.pos
        self._walk(u, self.eff_speed(u) * DT)
        u.progress += dist(before, u.pos)

    def _move_hero(self, u, tgt, aim):
        if tgt is not None:
            stop = self._reach(u, tgt)
            if (getattr(u, "edge_on", False) and self.wall_walking(u)) or \
                    (self.nav.walkable_line(u.pos, aim) and not (getattr(self, "walls", None) and self.wall_between(u, u.pos, aim))):
                self._step_toward(u, aim, stop)
            else:
                if self.t >= u.next_repath or not u.path:
                    u.path, u.wp = self._path(u, u.pos, aim), 1
                    u.next_repath = self.t + REPATH
                self._walk(u, self.eff_speed(u) * DT)
            return
        if u.mode == "attack_move" and u.anchor is not None and (not u.path or u.wp >= len(u.path)) \
                and dist(u.pos, u.anchor) > 0.5:
            u.path, u.wp = self._path(u, u.pos, u.anchor), 1      # walk back to the spot after a chase
        if u.path and u.wp < len(u.path):
            self._walk(u, self.eff_speed(u) * DT)
            if u.wp >= len(u.path):
                self.event("arrive", uid=u.uid, name=u.name, pos=_r(u.pos))

    # ---------------- deaths and souls ----------------
    def _die(self, v, killer):
        if v.kind == "hero" and v.revive_ready:
            v.revive_ready = False                               # Tarrasque: one free revive per Hero
            v.hp = TARRASQUE["revive_hp"] * v.max_hp
            v.burn_until = -1.0
            self.event("revive", uid=v.uid, name=v.name, team=v.team, pos=_r(v.pos))
            return
        v.alive, v.hp = False, 0.0
        if v.kind == "trooper":
            value = 0
            worth = TROOPER[v.role]["souls"] * (1 + TROOPER_SOUL_GROWTH) ** int(self.t // 120)
            worth *= getattr(v, "soul_mult", 1.0)              # Elowen's nymph spirits: half (Big: full), Dan Dec 15
            if killer is not None and killer.kind == "hero":
                value = worth
                killer.last_hits += 1
                if SOUL_SHARE:
                    # test (Deadlock-style): 40% to the last hitter, 60% split among allied Heroes within 18 m
                    near = [h for h in self.units.values() if h.kind == "hero" and h.alive and h.team == killer.team
                            and (h is killer or dist(h.pos, v.pos) <= SOUL_SHARE_R)]
                    self._give(killer, 0.4 * value, xp=not XP_SHARE)
                    for h in near:
                        self._give(h, 0.6 * value / len(near), xp=not XP_SHARE)
                else:
                    self._give(killer, value, xp=not XP_SHARE)
            if XP_SHARE:
                # test (League-style): every enemy trooper death gives XP to the Heroes near it, split evenly,
                # last hit or not; souls stay with the last hit
                near = [h for h in self.units.values() if h.kind == "hero" and h.alive and h.team != v.team
                        and dist(h.pos, v.pos) <= XP_SHARE_R]
                for h in near:
                    self._give_xp(h, worth / len(near))
            self.event("trooper_death", uid=v.uid, name=v.name, by=killer.name if killer else None,
                       last_hit=bool(value), souls=round(value, 1))
        elif v.kind == "hero":
            v.deaths += 1
            v.streak = 0                                    # kill streak ends on death (Dec 22)
            v.respawn_at = round(self.t + respawn_time(self.t), 6)
            v.target, v.path, v.mode = None, [], "dead"
            lost = []
            if v.stacks:
                lost.append("%d Basilisk stack%s" % (v.stacks, "s" if v.stacks > 1 else ""))
            if self.t < v.manticore_until:
                lost.append("Manticore buff")
            v.stacks, v.manticore_until, v.burn_until = 0, -1.0, -1.0
            v.st, v.barriers, v.bleeds, v.motion, v.cast, v.channel = {}, [], [], None, None, None
            v.dots, v.invis, v.banner_run = [], None, None
            if v.overhealth:
                v.overhealth = []
                self._refresh_stats(v)
            credit = self._kill_credit(v, killer)
            v.death_run = getattr(v, "death_run", 0) + 1
            if self.t - getattr(v, "ret_at", -1e9) <= 4.0:
                v.ret_deaths = getattr(v, "ret_deaths", 0) + 1   # died while retreating (Dec 23, batch output)
            self.event("hero_death", uid=v.uid, name=v.name, team=v.team, by=killer.name if killer else None,
                       respawn_at=round(v.respawn_at, 1), lost=lost, **credit)
            v.hero_hits = {}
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
        elif v.kind == "neutral":
            self._monster_down(v, killer if killer is not None and killer.kind == "hero" else None)
        elif v.kind == "trap":
            self.event("trap_destroyed", name=v.name, by=killer.name if killer else None)

    def _kill_credit(self, v, killer):
        """Dan, Dec 8: 300 + 125 per victim level above 1; a victim above the average souls earned of all
        Heroes carries an extra 25% of that lead (max 1,500); killer and assisters split it by OVERDRIVE's
        table. If a structure, trooper or monster lands the kill, the enemy Hero who hit the victim most
        recently (within 12 s) gets the killer's share, as in League."""
        recent = {uid: t for uid, t in v.hero_hits.items() if self.t - t <= ASSIST_WINDOW + 1e-9}
        k = killer if killer is not None and killer.kind == "hero" and killer.team != v.team else None
        if k is None and recent:
            k = self.units[max(recent, key=lambda uid: (recent[uid], self.units[uid].sym))]
        if k is None:
            return {"souls": 0}
        helpers = sorted((self.units[uid] for uid in recent if uid != k.uid), key=lambda h: h.sym)
        snap = getattr(self, "snap", {})         # souls and levels as they stood at the start of the tick,
        heroes = [h for h in self.units.values() if h.kind == "hero"]      # so same-tick kills can't shift prices
        earned = {h.uid: snap.get(h.uid, (h.souls_earned, h.level))[0] for h in heroes}
        avg = sum(earned.values()) / len(heroes)
        level = snap.get(v.uid, (v.souls_earned, v.level))[1]
        base = KILL_BASE + KILL_PER_LEVEL * (level - 1)
        bounty = min(BOUNTY_CAP, BOUNTY_SHARE * (earned[v.uid] - avg)) if earned[v.uid] > avg else 0.0
        if KILL_SHARE:
            base *= max(FEED_FLOOR, 1.0 - FEED_CUT * getattr(v, "death_run", 0))
        total = base + bounty
        ks, as_ = (SHARE_EVEN if KILL_SHARE else ASSIST)[min(6, 1 + len(helpers))]
        k.kills += 1
        for h in [k] + helpers:
            h.death_run = 0                                 # deaths in a row without a kill or assist (Dec 23)
        k.streak = getattr(k, "streak", 0) + 1              # kill streak: kills since the last death (Dec 22)
        k.max_streak = max(getattr(k, "max_streak", 0), k.streak)
        for h in [k] + helpers:                     # Hailfire's refund on kills and assists; takedown resets
            self.on_takedown(h, v)
            self.item_takedown(h)                   # Reaper's Scythe
        paid = {k.uid: total * ks}
        self._give(k, total * ks)
        for h in helpers:
            h.assists += 1
            paid[h.uid] = total * as_
            self._give(h, total * as_)
        return {"killer": k.name, "assists": [h.name for h in helpers], "souls": round(total, 1),
                "bounty": round(bounty, 1), "paid": paid}

    # ---------------- jungle and objectives ----------------
    def _group(self, gid):
        return [m for m in self.units.values() if m.kind == "neutral" and m.group == gid and m.alive]

    def _spawn_monster(self, name, role, pos, hp, dps, group, home_key, sym):
        u = self._new("neutral", "N", name, pos, NEUTRAL_SPEED, role=role, sym=sym)
        u.home, u.group = (float(pos[0]), float(pos[1])), group
        u.hp = u.max_hp = float(hp)
        u.damage, u.attack_speed, u.range = float(dps), 1.0, NEUTRAL_REACH
        return u

    def _objectives_tick(self):
        t = self.t + 1e-9
        for c in self.camps:                                   # Stray camps: first spawn, then cleared + timer
            if c["next"] is not None and t >= c["next"]:
                st = STRAY[c["kind"]]
                for k, off in enumerate(STRAY_OFFSETS[st["n"]]):
                    if c["team"] == "B":
                        off = (-off[0], -off[1])
                    p = (c["pos"][0] + off[0], c["pos"][1] + off[1])
                    self._spawn_monster("%s-%d" % (c["id"], k + 1), c["kind"], p, st["hp"], st["dps"], c["id"],
                                        k, ("n", "camp", c["kind"], c["key"], k))
                c["next"] = None
                self.event("camp_spawn", camp=c["id"], kind=c["kind"])
        for d in self.dens:                                    # Basilisks: once, 4:00 to 22:00
            if not d["spawned"] and t >= BASILISK["spawn"]:
                d["spawned"] = True
                i = int(d["id"].split("-")[1])
                u = self._spawn_monster("Basilisk-%d" % i, "basilisk", d["pos"], BASILISK["hp"], BASILISK["dps"],
                                        d["id"], 0, ("n", "den", i))
                d["uid"] = u.uid
                self.event("basilisk_spawn", den=d["id"], pos=_r(d["pos"]))
        if t >= BASILISK["end"] and not self.stacks_ended:
            self.stacks_ended = True
            for d in self.dens:
                u = self.units.get(d["uid"]) if d["uid"] else None
                if u is not None and u.alive:
                    u.alive = False
                    self.event("basilisk_gone", den=d["id"])
            for h in self.units.values():
                if h.kind == "hero" and h.stacks:
                    self.event("stacks_end", name=h.name, team=h.team, stacks=h.stacks)
                    h.stacks = 0
        b = self.manticore                                       # Manticore: 14:00, back 6-10 min after taken
        if b["uid"] is None and b["next"] is not None and t >= b["next"]:
            u = self._spawn_monster("Manticore", "manticore", self.map.objectives["manticore"], MANTICORE["hp"],
                                    MANTICORE["dps"], "manticore", 0, ("n", "manticore"))
            b["uid"], b["next"] = u.uid, None
            self.event("manticore_spawn")
        for h in self.units.values():
            if h.kind == "hero" and h.manticore_until > 0 and t >= h.manticore_until:
                h.manticore_until = -1.0
                self.event("manticore_buff_end", name=h.name, team=h.team)
        if self.tithe["spawned"] < len(TITHE["times"]) and t >= TITHE["times"][self.tithe["spawned"]]:
            self.tithe["spawned"] += 1
            self.tithe["up"], self.tithe["progress"] = True, {}
            self.event("tithe_spawn", n=self.tithe["spawned"])
        if self.tithe["up"]:
            self._cache_tick()
        a = self.tarrasque                                        # Tarrasque: from 22:00, once
        if not a["spawned"] and t >= TARRASQUE["spawn"]:
            a["spawned"] = True
            u = self._spawn_monster("Tarrasque", "tarrasque", self.map.objectives["centre"], TARRASQUE["hp"],
                                    TARRASQUE["dps"], "tarrasque", 0, ("n", "tarrasque"))
            a["uid"] = u.uid
            self.event("tarrasque_spawn")

    def _cache_tick(self):
        """Dan: stand on it for 5 s (Dec 9) with no enemy Hero within 10 m; any damage interrupts."""
        p = self.map.objectives["tithe"]
        heroes = [h for h in self.units.values() if h.kind == "hero" and h.alive]
        prog = self.tithe["progress"]
        for h in heroes:
            on = dist(h.pos, p) <= TITHE["radius"] + 1e-9
            contested = any(e.team != h.team and dist(e.pos, p) <= TITHE["contest"] + 1e-9 for e in heroes)
            hurt = self.t - h.damaged_at <= DT + 1e-9          # hit in the last tick: the channel restarts
            if on and not contested and not hurt:
                prog[h.uid] = prog.get(h.uid, 0.0) + DT
            else:
                prog.pop(h.uid, None)
        done = [h for h in heroes if prog.get(h.uid, 0.0) >= TITHE["channel"] - 1e-9]
        if done:
            h = min(done, key=lambda x: x.sym)
            mine = sum(x.souls_earned for x in self.units.values() if x.kind == "hero" and x.team == h.team)
            theirs = sum(x.souls_earned for x in self.units.values() if x.kind == "hero" and x.team != h.team)
            behind = mine < theirs
            mult = TITHE["behind"] if behind else 1.0
            value = 0.0
            for x in self.units.values():
                if x.kind == "hero" and x.team == h.team:
                    pay = (TITHE["taker"] if x is h else TITHE["each"]) * mult
                    value += pay
                    self._give(x, pay)
            self.tithe["up"], self.tithe["progress"] = False, {}
            self.event("tithe_taken", by=h.name, team=h.team, souls=round(value, 1), behind=behind)

    def _monster_down(self, v, killer):
        team = killer.team if killer is not None else None
        if killer is not None:
            self.item_monster_kill(killer)          # Beastbane Harness
        if v.role in STRAY:
            value = 0.0
            if killer is not None:
                st = STRAY[v.role]
                value = (st["souls"] + st["grow"] * self.t / 60.0) * (1 + self.item_total(killer, "camp_souls"))
                killer.stats["camp_souls"] += value     # 1.1 (Dan, Dec 27): Hunter's Knife +25%
                self._give(killer, value)
            self.event("stray_death", name=v.name, by=killer.name if killer else None,
                       team=killer.team if killer else None, camp=v.group, souls=round(value, 1))
            if not self._group(v.group):
                c = next(c for c in self.camps if c["id"] == v.group)
                c["next"] = round(self.t + STRAY[c["kind"]]["every"], 6)
                self.event("camp_cleared", camp=c["id"], back_at=round(c["next"], 1))
        elif v.role == "basilisk":
            got = []
            if team is not None:
                for h in self.units.values():
                    if h.kind == "hero" and h.team == team and h.alive and dist(h.pos, v.home) <= BASILISK["radius"] + 1e-9:
                        if h.stacks < BASILISK["max"]:
                            h.stacks += 1
                        got.append("%s (%d)" % (h.name, h.stacks))
            self.event("basilisk_down", name=v.name, by=killer.name if killer else None, team=team, stacks=got)
        elif v.role == "manticore":
            b = self.manticore
            b["uid"] = None
            b["next"] = round(self.t + self.rng.choice(MANTICORE["back"]), 6)
            value = MANTICORE["souls"] + MANTICORE["grow"] * round_of(self.t)
            buffed = []
            if team is not None:
                for h in self.units.values():
                    if h.kind == "hero" and h.team == team:
                        self._give(h, value / TEAM_SIZE)
                        if h.alive:
                            h.manticore_until = round(self.t + MANTICORE["buff"], 6)
                            buffed.append(h.name)
            present = self._objective_present(team, "manticore")
            self.event("manticore_down", by=killer.name if killer else None, team=team, souls=value,
                       buffed=buffed, back_at=round(b["next"], 1), present=present)
        elif v.role == "tarrasque":
            self.tarrasque["team"] = team
            if team is not None:
                for h in self.units.values():
                    if h.kind == "hero" and h.team == team:
                        h.revive_ready = True
            present = self._objective_present(team, "centre")
            self.event("tarrasque_down", by=killer.name if killer else None, team=team, present=present)

    def _objective_present(self, team, where):
        """Award log (Dec 20): the taking team's living Heroes within OBJECTIVE_AREA of the objective when it falls."""
        from .geometry import dist
        p = self.map.objectives[where]
        out = []
        for h in self.units.values():
            if h.kind == "hero" and h.team == team and h.alive and dist(h.pos, p) <= OBJECTIVE_AREA:
                h.stats["objectives_present"] += 1
                out.append(h.name)
        return out

    def _aggro_ok(self, m, h):
        """A monster keeps fighting a Hero it can reach without leaving its 12 m leash (Dan: a monster pulled
        12 m from home walks back and heals). It may stand anywhere within 12 m of home and still hit a Hero
        up to its own reach beyond that."""
        return h is not None and h.alive and h.kind == "hero" and \
            dist(h.pos, m.home) <= LEASH + m.range + 1e-9

    def _pick_neutral_target(self, u, idx):
        h = self.units.get(u.aggro)
        if self._aggro_ok(u, h) and h.uid in idx:
            return h.uid
        # target dead or out of reach: turn on the nearest Hero that hit us recently and that we can reach
        recent = [self.units.get(uid) for uid, t in u.attackers.items() if self.t - t <= SWITCH_MEMORY + 1e-9]
        ok = [x for x in recent if self._aggro_ok(u, x) and x.uid in idx]
        if ok:
            u.aggro = min(ok, key=lambda x: (round(dist(u.pos, x.pos), 6), x.sym)).uid
            return u.aggro
        if h is not None and h.alive and u.aggro is not None:
            self.event("monster_leash", name=u.name)            # pulled out of its leash: walk home and heal
        u.aggro, u.attackers = None, {}
        return None

    def _move_neutral(self, u, tgt, aim):
        if tgt is not None:
            self._step_toward(u, aim, self._reach(u, tgt))
            d = dist(u.pos, u.home)
            if d > LEASH:                                       # never past the leash
                f = LEASH / d
                u.pos = (u.home[0] + (u.pos[0] - u.home[0]) * f, u.home[1] + (u.pos[1] - u.home[1]) * f)

    def _neutral_home(self, u):
        d = dist(u.pos, u.home)
        if d > 1e-6:
            self._step_toward(u, u.home, 0.0)
            u.hp = min(u.max_hp, u.hp + RESET_HEAL * u.max_hp * DT)
        elif u.hp < u.max_hp:
            u.hp = u.max_hp
            self.event("monster_reset", name=u.name)

    def _dealt_mult(self, a, v):
        m = self.weaken_mult(a)                     # Heckle
        if a.st.get("dmg_out"):
            m *= 1 + sum(s_[0] for s_ in self._st(a, "dmg_out"))        # Gloaming's coming-out bonus
        if a.kind == "hero":
            m *= 1 + BASILISK["dmg"] * a.stacks
            if self.t < a.manticore_until:
                if v.kind == "structure":
                    m *= 1 + MANTICORE["vs_structure"]
                elif v.kind == "trooper":
                    m *= 1 + MANTICORE["vs_trooper"]
            if v.kind in ("trooper", "neutral"):
                m *= 1 + self.item_total(a, "npc_damage")      # Hunter's Knife (grows, Dan Dec 14)
            if a.items:
                m *= self.item_dealt_mult(a, v)          # items 16-25 (Finisher's Edge, Kobold Cleaver, ...)
            if TARRASQUE_V2 and self.tarrasque["team"] == a.team:
                m *= 1 + TARRASQUE_BUFF["dmg"]
                if v.kind == "structure":
                    m *= 1 + TARRASQUE_BUFF["vs_structure"]
        if TARRASQUE_V2 and v.kind == "hero" and self.tarrasque["team"] == v.team:
            m *= 1 - TARRASQUE_BUFF["dr"]
        return m

    def _taken_mult(self, v):
        return 1 - BASILISK["taken"] * v.stacks if v.kind == "hero" else 1.0

    def _count_heal(self, src, v, gained):
        """Per-game stats (Dan, Dec 14): healing a Hero gave an ally, or itself."""
        if gained > 0 and v.kind == "hero":
            v.stats["heal_recv"] += gained                           # Squire4Hire logging (Dec 15): any source
            v.healed_at = self.t                                     # Searing Lava's AI: "being healed" (Dec 16)
        if gained <= 0 or src is None or src.kind != "hero" or v.kind != "hero" or src.team != v.team:
            return
        src.stats["heal_self" if src is v else "heal_ally"] += gained

    def stats_snapshots(self):
        """Souls earned at 10:00 and 14:00 (farm against the lane opponent; Dan, Dec 14)."""
        due = getattr(self, "_snaps_due", None)
        if due is None:
            due = self._snaps_due = [("souls_10", 600.0), ("souls_14", 840.0), ("souls_20", 1200.0)]
        if self.t + 1e-9 >= getattr(self, "_lead_next", 0.0):       # Squire4Hire (Dec 15): team souls every 30 s
            self._lead_next = round(self.t + 30.0, 6)
            tot = {"A": 0.0, "B": 0.0}
            for u in self.units.values():
                if u.kind == "hero":
                    tot[u.team] += u.souls_earned
            if not hasattr(self, "lead_log"):
                self.lead_log = []
            self.lead_log.append((round(self.t, 1), round(tot["A"]), round(tot["B"])))
        while due and self.t + 1e-9 >= due[0][1]:                # one check a tick; each snapshot taken once
            key = due.pop(0)[0]
            for u in self.units.values():
                if u.kind == "hero" and u.stats[key] is None:
                    u.stats[key] = round(u.souls_earned, 1)

    def _give(self, h, value, xp=True):
        h.souls += value
        h.souls_earned += value
        if xp:
            h.xp_earned += value
        lv = level_for(h.xp_earned if XP_SHARE else h.souls_earned)
        if lv != h.level:
            self._apply_level(h, lv)
            self.event("level_up", uid=h.uid, name=h.name, level=lv)
            self._spend_points(h)

    # ---------------- running ----------------
    def _give_xp(self, h, value):
        h.xp_earned += value
        lv = level_for(h.xp_earned)
        if lv != h.level:
            self._apply_level(h, lv)
            self.event("level_up", uid=h.uid, name=h.name, level=lv)
            self._spend_points(h)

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


def seeded_skills(overall, seed, team, slot):
    """Dan, Dec 9: in demo and full games each skill is the player's overall rating +/- a seeded random 0-5."""
    import hashlib
    out = {}
    for k in SKILLS:
        h = int(hashlib.md5(repr((seed, team, slot, k)).encode()).hexdigest()[:8], 16)
        out[k] = max(45, min(98, overall + (h % 11) - 5))
    return out
