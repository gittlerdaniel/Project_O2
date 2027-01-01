"""Phase 6c-3: abilities used for their job (Dan, Dec 10).

Every ability carries one primary job tag and any number of secondary ones (kits.JOBS; words from the
Project O2: Glossary). In a fight the brain asks, for each ready ability, whether its primary job is called for
right now, then whether a secondary one is - but an ability whose primary is a held job (Escape, Peel,
Self-defence, Finisher) is spent on a secondary only when that held job isn't likely to be needed soon.

The Fighting skill sets how well a Hero follows this: each 10 s window it rolls, per ability, whether it plays
that ability right (98 -> about 95%, 45 -> about 55%; placeholder). A Hero that gets it wrong uses the ability the
old way: the moment it is ready and something is in reach (e.g. opening a fight with Skarn Inkjet).
"""
import math
import os as _os
from .abilities import stat, skill, MOVEMENT_KINDS
from .kits import JOBS
from .items import ITEMS
from .item_fit import BLINK_ENGAGE, CLOAK_ENGAGE

JOB_MODE = "light"     # Dan, Dec 10: "light" until the engine rewards holding (only escapes held, ultimates wait
                       # for 2+ enemies or a kill, everything else fires when ready); "full" = every job rule
RIGHT_AT_45, RIGHT_AT_98 = 0.55, 0.95       # chance to use an ability for its job (Dan, Dec 10; placeholder)
JOB_WINDOW = 10.0                          # s: how long one "plays it right / wrong" roll lasts
DEFEND_LOSS = 0.20                         # Self-defence: lost this share of max health in the last 2 s...
DEFEND_LOW = 0.40                          # ...or under this share with an enemy Hero within 6 m
AREA_MIN = 2                               # an ultimate (or Area use of one) must hit this many, or kill (Dan)
REACH_JOBS = ("Engage", "Lock-down", "Poke", "Burst")   # if the focus is out of reach, the nearest enemy in reach
PEEL_NEAR = 8.0                            # Peel: an enemy this close to a back-line ally (or to itself)
HELD = ("Escape", "Peel", "Self-defence", "Finisher")
KEEP_RATIO = 1.3           # Dan, Dec 17 (engine step 1): an Engage that is also an Escape is spent engaging only in
STEP2 = _os.environ.get("O2_STEP2", "1") not in ("", "0")   # Dan, Dec 17 (engine step 2); O2_STEP2=0 turns it off
STEP4 = _os.environ.get("O2_STEP4", "1") not in ("", "0")   # Dan, Dec 18 (engine step 4): lead aim; O2_STEP4=0 off
LEAD_STILL = ("stun", "root", "knockup", "tethered")   # a Hero held in place is aimed at where it stands
LEAD_AT_45, LEAD_AT_98 = 0.50, 1.00   # Dan, Dec 18 (placeholder): share of the full lead a Hero aims with, by Aim


def lead_frac(u):
    """Step 4: how much of the full lead this Hero aims with - 50% at Aim 45, 100% at 98, the line continuing down to
    the skill floor (about 31% at 25) like the other skill curves. Before this every Hero led perfectly, which erased
    the skill gap (tools/skill_gap.py: the 80 team's last-hit edge over 70 fell from +94 to -1 over 16 games)."""
    from .brain import SKILL_FLOOR
    f = skill(u, "aim")
    x = min(1.0, max((SKILL_FLOOR - 45.0) / 53.0, (f - 45.0) / 53.0))
    return LEAD_AT_45 + (LEAD_AT_98 - LEAD_AT_45) * x
FOLLOW_REACH = 3.0         # m: a teammate counts as follow-up within his attack range + this of the target
KEEP_HP = 0.50             # a called fight at this strength ratio or more, with the Hero above this share of health
BLINK_FOLLOW = 15.0        # PICK (Dec 28): m from the landing spot a teammate must be to follow a Blink engage
EXIT_DEFENCE = __import__("os").environ.get("O2_EXIT_DEFENCE", "1") != "0"   # Dan, Dec 16: exit_defence (off: 0)
LAVA_LOW = 0.35            # PICK (Dec 16): Searing Lava's "low" line, for the target and for Crucible himself
LAVA_HEALED = 1.5
LAVA_STACKS = 0.5          # PICK (Dec 31, 1.3): share of the stack cap to build before Searing Lava is used freely
MASON_LOW = 0.30           # Dan, Dec 16: Mason's Mark escape line
ELECTRO_EDGE = 13.5        # PICK (Dec 16): release Electrocution when the target is past this (of 15 m)...
OVERCAST_LEAD = 0.45       # s ahead of a walking Hero that Vyx puts the middle of her cloud (PICK, 1.3)
TAIL_SAFE = 8.0            # Vyx doesn't dash at a wave if it would leave her this close to an enemy Hero (PICK, 1.3)
ELECTRO_CLOSE = 4.0        # ...or an enemy Hero is this close to Vyx          # PICK (Dec 16): s since a heal that counts as "being healed"
GAP_LOW = 0.40             # Dan, Dec 16: Wingbeat gap-close only on a target under 40% health...
GAP_MIN = 4.0              # ...4 m to her reach + the recoil away (Dan's 4-6.6 m) and walking away
REJOIN_OUT = 12.0          # PICK (Dec 16): Sky Dive rejoin only when no enemy Hero is this close to Perra
REJOIN_FOUGHT = 2.0        # PICK: an ally Hero who hit or was hit by an enemy Hero this recently is fighting...
DIVE_FOLLOW = 10.0         # PICK (1.3, Dan, Dec 31): Sky Dive needs a teammate this close to the target, or a kill
DIVE_LOW = 0.40            # PICK: under this health Perra only dives for a kill
SHED_NEAR = 15.0           # PICK (Dec 16): Shed Skin only with an enemy Hero this close
EDGE_LOW = 0.50            # Scout's Edge escape under this health (1.3, Dan, Dec 31: earlier; was 35%)...
EDGE_NEAR = 10.0           # ...with an enemy Hero within 10 m...
EDGE_WALL = 12.0           # ...over a wall this far away, if there is one (PICK)
WALL_AT_45, WALL_AT_98 = 0.20, 0.95     # Szaro: chance he uses the walls during a Scout's Edge, by Positioning (PICK)
WALL_STEP = 2.0            # m between the wall spots he weighs
WALL_REACH = 16.0          # m: walls further than this from him don't count (PICK)
WALL_HURT = 0.60           # he presses Scout's Edge to chase a fleeing target under this health (PICK)
EDGE_DETOUR = 1.5          # a wall worth crossing: walking around it takes this many times as long (PICK)
VESSEL_DODGE_OUT = 0.5      # s after the dodged ability goes off before Bluffstone comes out (PICK, Dec 13)
NO_DMG_KINDS_J = ("self_barrier", "self_buff", "reflect_barrier", "stance", "rally", "empower", "ward", "chug", "gallop",
                  "vessel", "gloaming", "trap", "ascend", "hailfire", "fan", "roll", "vanish", "inspire", "ally_heal",
                  "mark", "trailblazer", "tonic", "whet", "shell", "kinship", "shelter", "nailstorm", "banner",
                  "scales", "warding", "roar", "overcharge", "chalice", "blessing", "sporecoat", "puffball",
                  "echo", "stillness", "kitsune", "flamewake", "thick_hide", "stoking", "outrun", "talon", "fang", "shed", "edge")
OUTRUN_HURT, OUTRUN_RUN = 0.35, 10.0     # Flynn runs Marcy to an ally missing this share of health, this near (PICK)
OUTRUN_SAVE, OUTRUN_SAVE_NEAR = 0.20, 20.0   # he keeps Outrun while an ally this near misses this share (PICK)
SKILLSHOTS = ("bolt", "orb", "net", "chill_cone", "drain_cone", "spray", "cone_strike", "hook", "fireball", "sweep")   # can be dodged
SHELTER_HURT = 0.95        # Puck shields an ally an enemy Hero is hitting, under this health (1.3, Dan, Dec 30; was 0.60)
PORTRAIT_HURT = 0.80       # Kairon paints an ally an enemy Hero is hitting, under this health (1.3, Dan, Dec 31)
PHASE_GAP = 8.0            # Seira attacking with Phase Shot never lands this close to an enemy Hero (PICK, Dec 31)
COMBO_WAIT = 1.5           # s a skillshot waits for a teammate's lock-down to land on its target (6c-3 (a))
LOCK_KINDS = ("leap_slam", "tether", "bolt", "stance", "kick", "slam", "self_bomb", "launch", "hook", "empower",
              "chain", "hogtie")
BACK_ROLES = ("Caster", "Marksman", "Support")
DIVERS = ("Assassin", "Bruiser", "Frontline")

SELF_CENTRED = ("self_barrier", "self_buff", "reflect_barrier", "stance", "rally", "aura", "spin", "self_bomb",
                "pulse", "slam", "global_pulse", "trap", "empower", "ward", "ascend", "hailfire", "fan", "banner",
                "chug", "shared_round", "gallop", "vessel", "gloaming", "nailstorm", "ripple", "whirl", "warpath",
                "still_point", "deflect", "typhoon", "sentinels", "shove", "scales", "warding", "roar",
                "overcharge", "thunderclap", "breath", "echo", "kitsune", "hoofquake")


def _d(a, b):
    return round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5, 4)


def right_chance(u):
    f = skill(u, "fighting")
    from .brain import SKILL_FLOOR                          # Dan, Dec 16: the line continues down to 25
    return RIGHT_AT_45 + (RIGHT_AT_98 - RIGHT_AT_45) * min(1.0, max((SKILL_FLOOR - 45.0) / 53.0, (f - 45.0) / 53.0))


import os as _os
# Dec 13: item actives. Before this only Blink was ever used by the AI (Guardian Banner, Duelist's Sash, Last Stand and
# Blessed Boots were bought and never pressed). These rules are Claude's picks; O2_ITEM_ACTIVES=0 turns them off.
ITEM_ACTIVES = _os.environ.get("O2_ITEM_ACTIVES", "1") not in ("", "0")      # standard (Dan, Dec 13)
HARD_CC = ("stun", "root", "knockup", "tethered")
NIA_HOP = 40.0            # m: Nia flies to her next camp when it is further than this (Dan, Dec 15; "for now")
NIA_HOPS = _os.environ.get("O2_NIA_HOPS", "0") not in ("", "0")   # Dan, Dec 15: camp hops OFF (O2_NIA_HOPS=1 turns
                                                                   # them back on, for tests)
SWING_MIN_SHOTS = 2       # Zhari: the AI swings only if the planned arc gives this many shots (Dan, Dec 15: 2, was 3)


class JobsMixin:
    # ---------------- bookkeeping ----------------
    def track_hp(self):
        """Every decision pass: remember each Hero's health for the last 2 s (Self-defence reads it)."""
        w = self.w
        for uid in self.lanes:
            h = self.state[uid].setdefault("hp_hist", [])
            h.append((w.t, w.units[uid].hp))
            while h and h[0][0] < w.t - 2.0 - 1e-6:
                h.pop(0)

    def _lost_recently(self, u):
        h = self.state[u.uid].get("hp_hist") or []
        return max((hp - u.hp for t, hp in h), default=0.0)

    def job_tags(self, u, a):
        return JOBS.get(u.name, {}).get(a["name"], (None, ()))

    def _est_damage(self, u, a, t):
        dmg = 0.0
        for k, m in (("damage", 1.0), ("dps", 2.0), ("backblast", 1.0), ("blast", 1.0)):
            if k in a:
                dmg += stat(a, k, t) * m
        if "ad" in a:
            dmg += stat(a, "ad", t) * u.damage
        if "sd" in a:
            dmg += stat(a, "sd", t) * self.w.spirit(u)
        return dmg * 2 if a["kind"] == "overcast" else dmg     # about 2 bolts of the storm on a walking Hero

    def _reach(self, u, a, t, v):
        """Can this ability reach v from where u stands, and with what order arguments? Engine step 4 (Dan, Dec 18):
        an ability aimed straight at a moving enemy Hero's spot leads it (_lead_aim)."""
        ok, kw = self._reach0(u, a, t, v)
        if STEP4 and ok and kw.get("point") is not None and kw.get("target") is None and kw["point"] == v.pos \
                and self.job_tags(u, a)[0] != "Escape":     # Dec 18: an Escape's point is where the caster goes

            kw = dict(kw, point=self._lead_aim(u, a, t, v))
        return ok, kw

    def _gap_soon(self, u, v, secs):
        """How far v will be from u in `secs` if it keeps going the way it just moved (u stands still to throw)."""
        from .world import DT
        p0 = getattr(self.w, "_start", {}).get(v.uid)
        if p0 is None or v.motion is not None or not self.w.can_move(v):
            return _d(u.pos, v.pos)
        dx, dy = v.pos[0] - p0[0], v.pos[1] - p0[1]
        if (dx * dx + dy * dy) ** 0.5 > 1.5 * self.w.eff_speed(v) * DT:
            return _d(u.pos, v.pos)                        # a blink or a respawn, not a walk
        n = secs / DT
        return _d(u.pos, (v.pos[0] + dx * n, v.pos[1] + dy * n))

    def _lead_aim(self, u, a, t, v):
        """Step 4: where Hero v will be when the ability lands - after its cast time, plus the projectile's travel
        time when it has a speed - going on the way v actually moved over the last tick (what a player sees; Dec 18
        fix: the walking route is stale while a Hero chases or attacks, so it is not used). A Hero closing on its own
        attack target is led only to where it comes into reach of it. Abilities whose main job is Escape aren't led. No lead for a Hero standing
        still or held in place, or one that just moved faster than it can walk (a blink or a respawn). Not past the
        ability's reach (range / length / max_dist / distance), unless v itself already is."""
        w = self.w
        if getattr(v, "kind", None) != "hero" or v.team == u.team or v.motion is not None or not w.can_move(v) \
                or any(w._has(v, k) for k in LEAD_STILL):
            return v.pos
        from .world import DT
        p0 = getattr(w, "_start", {}).get(v.uid)
        if p0 is None:
            return v.pos
        vx, vy = (v.pos[0] - p0[0]) / DT, (v.pos[1] - p0[1]) / DT
        sp = (vx * vx + vy * vy) ** 0.5
        if sp < 0.05 or sp > 1.5 * w.eff_speed(v):
            return v.pos
        d = _d(u.pos, v.pos)
        eta = (stat(a, "cast", t) if "cast" in a else 0.0) + (d / stat(a, "speed", t) if "speed" in a else 0.0)
        if a["kind"] == "overcast":                 # the cloud goes where he'll be as the storm gets going (PICK)
            eta = OVERCAST_LEAD
        if a["kind"] == "sky_dive":                 # 1.3 (Dan, Dec 31): where he'll be when she smashes down
            eta = stat(a, "smash", t) + (0.0 if u.motion else stat(a, "cast", t))
        if eta <= 0:
            return v.pos
        go = sp * eta
        tt = w.units.get(v.target) if getattr(v, "target", None) is not None else None
        if tt is not None and tt.alive:              # Dec 18: closing on its own target, it stops once in reach
            to = (tt.pos[0] - v.pos[0], tt.pos[1] - v.pos[1])
            if to[0] * vx + to[1] * vy > 0:
                go = min(go, max(0.0, _d(v.pos, tt.pos) - w._reach(v, tt)))
        go *= lead_frac(u)                           # Dec 18: better aimers lead closer to the full lead
        aim = (v.pos[0] + vx / sp * go, v.pos[1] + vy / sp * go)
        key = next((k for k in ("range", "length", "max_dist", "distance") if k in a), None)
        if key is not None:
            lim = max(d, stat(a, key, t))
            da = _d(u.pos, aim)
            if da > lim > 0:
                aim = (u.pos[0] + (aim[0] - u.pos[0]) * lim / da, u.pos[1] + (aim[1] - u.pos[1]) * lim / da)
        return aim

    def _reach0(self, u, a, t, v):
        """Can this ability reach v from where u stands, and with what order arguments?"""
        k, d = a["kind"], _d(u.pos, v.pos)
        from .abilities_o2 import TARGET_KINDS, ALLY_KINDS
        if k == "roll" and self.job_tags(u, a)[0] == "Engage":   # Yago's Stumble Sway (1.3, Dan, Dec 31): lurch at a Hero
            me = self.w.eff_range(u)                             # he can't hit yet and could after the dash
            L = stat(a, "distance", t)
            return me + 0.5 < d <= L + me and d >= L - 1.0, {"point": v.pos}
        if k in ALLY_KINDS or k in ("roll", "vanish", "trailblazer", "portrait", "wish", "shelter", "kinship", "respite",
                                    "vessel", "swap", "tune", "nymphs", "phase_shot", "door", "carve", "flight"):
            return False, {}                               # allies: o2_upkeep; dashes: escapes only; scouting: scout()
        if k in ("self_barrier", "self_buff", "reflect_barrier", "stance", "rally", "trap", "empower", "ward",
                 "ascend", "hailfire", "fan", "banner", "chug", "gallop", "gloaming", "nailstorm", "warpath",
                 "still_point", "deflect", "typhoon", "sentinels", "scales", "overcharge", "echo", "kitsune"):
            return True, {}
        if k == "pact":                                    # Seira: the steroid once the Hero is in dart range (PICK)
            return d <= self.w.eff_range(u) + 1.0, {}
        if k == "breath":                                  # Qadir: breathe on a Hero within the cone's reach
            return d <= stat(a, "length", t), {"point": v.pos}
        if k == "draw":                                    # Miyabi: charge just long enough to reach the Hero
            return d <= stat(a, "max_dist", t), {"point": v.pos, "target": v.uid}
        if k == "stillness":
            return False, {}                               # o2_upkeep decides it (PICK)
        if k == "emberwall":                               # Ghasha (PICK): the wall 2 m behind the Hero, cutting off its retreat
            L = d or 1.0
            pt = (v.pos[0] + (v.pos[0] - u.pos[0]) / L * 2.0, v.pos[1] + (v.pos[1] - u.pos[1]) / L * 2.0)
            return _d(u.pos, pt) <= stat(a, "range", t), {"point": pt}
        if k == "flicker":                                 # Ghasha: dash at the Hero, blast on arrival (PICK)
            return d <= stat(a, "distance", t) + stat(a, "radius", t), {"point": v.pos}
        if k in ("flamewake", "thick_hide", "stoking"):
            return False, {}                               # passives
        if k in ("forge_drop", "molten_pour"):             # Crucible: aimed straight at the Hero
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "searing_lava":
            return False, {}                               # o2_upkeep decides it (Dan, Dec 16: big moments)
        if k == "mason":
            return False, {}                               # Hildy: o2_upkeep (Dan, Dec 16: engage and escape)
        if k == "lasso":                                   # 1.3 (Dan, Jan 1): not at a Hero who'll walk out of range first
            return d <= stat(a, "range", t) and self._gap_soon(u, v, stat(a, "cast", t)) <= stat(a, "range", t) - 0.2, \
                {"point": v.pos}
        if k == "corral":                                  # Flynn: aimed straight at the Hero
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "outrun":
            return False, {}                               # Flynn: _outrun_upkeep decides it, a heal first (1.2.1)
        if k in ("scramble", "here_marcy"):
            return False, {}                               # escape only / o2_upkeep (Dan, Dec 16)
        if k == "overcast":                                # Vyx: the cloud over the Hero, led by _lead_aim (1.3)
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "electro":                                 # Vyx: start channelling at a Hero in line reach
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "tailwind":
            return False, {}                               # Vyx: o2_upkeep (Dan, Dec 16: waveclear and trades)
        if k == "talon":                                   # Perra: claws out once the target is in reach (PICK)
            return d <= self.w.eff_range(u) + 1.0, {}
        if k == "chi_guardian":                            # Perra: the spirit once something is in its reach
            return d <= stat(a, "range", t), {}
        if k == "wingbeat":                                # Perra: blast the Hero, recoil away (escape and peel)
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "sky_dive":                                # Perra: land on the Hero (ult_worth gates it)
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "fang":                                    # Szaro: pierce once the target is in his reach
            return d <= self.w.eff_range(u) + 1.0, {}
        if k == "pinpoint":                                # Szaro: harpoon the Hero in line reach
            return d <= stat(a, "range", t), {"point": v.pos}
        if k in ("shed", "edge"):
            return False, {}                               # Szaro: escapes and o2_upkeep (Dan, Dec 16)
        if k == "storm":                                   # Vyx: the stream follows her aim
            return d <= stat(a, "range", t), {"point": v.pos}
        if k == "swing":
            return False, {}                               # Zhari: o2_upkeep decides it (PICK)
        if k == "cannonade":                               # Zhari: the lane starts just short of the Hero (PICK)
            return self.w.cannonade_aim(u, a, t, v)
        if k == "stampede":                                # Uma: run at the Hero and steer onto it (Dec 14, PICK range)
            return d <= stat(a, "range", t), {"point": v.pos, "target": v.uid}
        if k == "bull_rush":                               # Uma: charge through the Hero
            return d <= stat(a, "distance", t), {"point": v.pos}
        if k == "kickback":                                # Wickward: blast a Hero in the cone, recoil away
            return d <= stat(a, "length", t), {"point": v.pos}
        if k == "cannon":                                  # global: o2_upkeep aims it (PICK)
            return False, {}
        if k in ("chalice", "blessing", "infestation"):
            return False, {}                               # o2_upkeep decides these (PICK)
        if k == "warding":                                 # Nadaar: only with an allied Hero inside the bond (PICK)
            w = self.w
            r = stat(a, "radius", t)
            return any(m.kind == "hero" and m.alive and m.team == u.team and m is not u and _d(m.pos, u.pos) <= r
                       and _d(m.pos, v.pos) <= 12.0 for m in w.units.values()), {}
        if k == "soulrend":                                # Syrelle: the first lunge toward the target (3 in all)
            return d <= stat(a, "distance", t) * stat(a, "lunges", t), {"point": v.pos}
        if k == "hexfall":                                 # Syrelle: start charging at a Hero within full reach
            return d <= stat(a, "range_max", t), {"point": v.pos}
        if k in TARGET_KINDS:
            if k in ("appraise", "mark", "heckle", "strike", "dominion", "magnet", "spirit_break") and v.kind != "hero":
                return False, {}
            return d <= stat(a, "range", t), {"target": v.uid}
        if k in ("aura", "spin", "self_bomb", "pulse", "slam", "global_pulse", "tether", "shared_round", "ripple", "whirl",
                 "shove", "roar", "thunderclap", "hoofquake"):
            return d <= stat(a, "radius", t), {}
        if k == "paint_wall":                              # Wet Paint goes 2 m behind the target (PICK)
            L = d or 1.0
            p = (v.pos[0] + (v.pos[0] - u.pos[0]) / L * 2.0, v.pos[1] + (v.pos[1] - u.pos[1]) / L * 2.0)
            return d + 2.0 <= stat(a, "range", t), {"point": p}
        if k == "breach":                                  # Maelyn chooses the spout's direction (Dec 13)
            return d <= stat(a, "range", t), {"point": v.pos, "direction": self.breach_direction(u, v)}
        if k in ("leap_slam", "launch"):
            return d <= stat(a, "distance", t), {"point": v.pos}
        if k == "kick":
            return d <= stat(a, "range", t), {"target": v.uid}
        if "range" in a:
            return d <= stat(a, "range", t), {"point": v.pos}
        return False, {}

    def _hits(self, u, a, t, at, foes):
        """Enemy Heroes an area use would catch, aimed at `at` (a unit) or around itself."""
        k = a["kind"]
        if k == "hailfire":
            r, c = self.w.eff_range(u) + 3.0, u.pos               # her reach, made longer
        elif k == "nailstorm":
            r, c = self.w.eff_range(u) + stat(a, "range_flat", t), u.pos
        elif k == "warpath":
            r, c = self.w.eff_range(u) + stat(a, "cleave_radius", t), u.pos
        elif k == "ascend":
            r, c = stat(a, "cc_radius", t), u.pos
        elif k in SELF_CENTRED:
            r, c = (stat(a, "radius", t) if "radius" in a else 6.0), u.pos
        else:
            r, c = (stat(a, "radius", t) if "radius" in a else 5.0), at.pos
        return [f for f in foes if _d(f.pos, c) <= r]

    # ---------------- is the job called for now? ----------------
    def _job_target(self, u, job, a, t, tgt, foes, mates, fight):
        """The unit to aim at if `job` is called for right now, else None."""
        w = self.w
        if job == "Engage":
            return tgt if fight.get("call") == "fight" else None
        if job == "Lock-down":
            busy = a["kind"] != "stance" and (w.stunned(tgt) or w._has(tgt, "root"))   # don't stack lock-downs
            return tgt if not busy else None
        if job == "Peel":
            backs = [m for m in mates if getattr(m, "role", None) in BACK_ROLES] + [u]
            divers = sorted((f for f in foes if any(_d(f.pos, m.pos) <= PEEL_NEAR for m in backs)),
                            key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym))
            return divers[0] if divers else None
        if job == "Self-defence":
            # 6c-3 (a): burst lands at the start of a fight, so a shield goes up when the enemy's focus or engage
            # lands on this Hero, not after it has already lost health
            close = any(_d(f.pos, u.pos) <= 6.0 for f in foes)
            focused = sum(1 for f in foes if f.target == u.uid and _d(f.pos, u.pos) <= 12.0)
            locked = w.stunned(u) or w._has(u, "root")
            if focused >= 2 or (focused and locked) or self._lost_recently(u) >= DEFEND_LOSS * u.max_hp or \
                    (u.hp < DEFEND_LOW * u.max_hp and close):
                return tgt
            return None
        if job == "Team buff":
            if a["kind"] == "pulse":                       # a heal: someone near is hurt
                r = stat(a, "radius", t)
                hurt = [m for m in mates + [u] if _d(m.pos, u.pos) <= r and m.hp < 0.75 * m.max_hp]
                return tgt if hurt else None
            # as the fight starts: a fight is called and the enemy is close to someone this buff reaches
            r = stat(a, "radius", t) if "radius" in a else 0.0
            near = [m for m in mates + [u] if _d(m.pos, u.pos) <= r] or [u]
            return tgt if fight.get("call") == "fight" and any(_d(f.pos, m.pos) <= 20.0 for f in foes
                                                               for m in near) else None
        if job in ("Poke", "Burst"):
            return tgt
        if job == "Area":
            if a.get("ult"):                                 # Dan, Dec 13: a guide to efficient use, not a hard gate
                return tgt if self.ult_worth(u, a, t, tgt, foes, mates, fight) else None
            if len(self._hits(u, a, t, tgt, foes)) >= 1 or self._est_damage(u, a, t) >= tgt.hp:
                return tgt
            return None
        if job == "Finisher":
            low = sorted((f for f in foes if self._est_damage(u, a, t) >= f.hp and self._reach(u, a, t, f)[0]),
                         key=lambda f: (round(f.hp, 3), f.sym))
            return low[0] if low else None
        if job == "Zone":
            near = [f for f in foes if _d(f.pos, u.pos) <= 6.0]
            return near[0] if near else None
        return None                                        # Escape and Waveclear are not fight uses

    def ult_worth(self, u, a, t, v, foes, mates, fight):
        """Dan, Dec 13: 'try to use your ultimate in as efficient a way as you can' - 2+ enemies or a kill is what
        to look for, not a hard gate. Claude's rules (PICK): (1) 2+ enemy Heroes caught, or a kill; (2) in a called
        fight, aimed at the team's focus or an enemy carry (Marksman or Caster); a self-buff ultimate when he is
        committing with an enemy Hero within his reach + 3 m; (3) don't waste it: in a fight under way (an enemy
        Hero within 12 m) when he is under 40%, or when his group has called the retreat, on any enemy Hero in reach.
        Never on minions or monsters alone."""
        w = self.w
        if v is None or v.kind != "hero" or a["kind"] == "sky_dive":    # Sky Dive: _dive decides (1.3)
            return False
        hits = self._hits(u, a, t, v, foes)
        if len(hits) >= AREA_MIN or self._est_damage(u, a, t) * (1 - w.resist(v, "sd" if "sd" in a else "ad", src=u)) >= v.hp:
            return True
        call = fight.get("call") if fight else None
        close = any(_d(f.pos, u.pos) <= 12.0 for f in foes)
        if call == "fight":
            from .brain import O2_SELF_ULTS
            if a["kind"] in SELF_CENTRED or a["kind"] in O2_SELF_ULTS:
                if any(_d(f.pos, u.pos) <= w.eff_range(u) + 3.0 for f in foes):
                    return True
            elif v.uid == fight.get("target") or getattr(v, "role", None) in ("Marksman", "Caster"):
                return True
        if close and (u.hp < 0.40 * u.max_hp or call == "retreat"):
            return True
        return False

    @staticmethod
    def _follow_up_near(u, v, mates):
        """Engine step 2 (Dan, Dec 17): a non-ultimate whose primary job is Lock-down (Hogtie, Vow Bind, Thunderclap,
        Binding Curse, Still Point) is used on his own initiative only when another living teammate Hero is within
        his attack range + FOLLOW_REACH of the target, so the lock-down is followed up."""
        return any(m is not u and m.alive and _d(m.pos, v.pos) <= m.range + FOLLOW_REACH for m in mates)

    def _engage_worth_escape(self, u, fight):
        """Engine step 1 (Dan, Dec 17): an ability whose primary job is Engage and which is also tagged Escape
        (Soulrend, Gloaming, Flash Draw, Change of Scenery, Stumble Sway, Rising Palm) is spent engaging only when
        clearly winning - his group has called a fight at a strength ratio of KEEP_RATIO or more and he is above
        KEEP_HP of his health. Otherwise it is kept, and escape_ability uses it when he is in trouble."""
        return bool(fight) and fight.get("call") == "fight" and (fight.get("ratio") or 0.0) >= KEEP_RATIO \
            and u.hp > KEEP_HP * u.max_hp

    def _held_needed(self, u, job, foes, mates):
        """Is a held job (Escape, Peel, Self-defence, Finisher) likely to be needed soon, so the ability is kept?"""
        if job == "Escape":
            return True                                    # a great player keeps an escape for escaping
        if job == "Peel":
            backs = [m for m in mates if getattr(m, "role", None) in BACK_ROLES] + [u]
            return any(getattr(f, "role", None) in DIVERS and any(_d(f.pos, m.pos) <= 20.0 for m in backs)
                       for f in foes)
        if job == "Self-defence":
            return any(_d(f.pos, u.pos) <= 12.0 for f in foes)
        if job == "Finisher":
            return True
        return False

    # ---------------- the fight use ----------------
    def use_abilities(self, u, tgt, foes, mates, fight):
        """Use ready abilities for their jobs. Returns how many were started."""
        w = self.w
        if w.stunned(u) or (u.motion is not None and not u.motion.get("can_act")) or getattr(u, "cast", None):
            return 0
        rooted = w._has(u, "root") or w._has(u, "tethered")
        p = right_chance(u)
        n = 0
        for i in range(len(u.ab or [])):
            if getattr(u, "cast", None):
                break
            a = u.kit[i]
            if not self._ready(u, i) or (rooted and a["kind"] in MOVEMENT_KINDS):
                continue
            t = u.ab[i]["tier"]
            prim, secs = self.job_tags(u, a)
            if prim is None:
                continue
            right = w.roll("job", u.name, i, int(w.t // JOB_WINDOW)) < p
            if not right:
                ok, kw = self._reach(u, a, t, tgt)         # the old way: use it as soon as something is in reach
                if ok and w.order_cast(u.uid, i, **kw):
                    self._job_note(u, a, "misused")
                    n += 1
                continue
            if a["kind"] == "sky_dive":                    # 1.3 (Dan, Dec 31): its own target, aim and worth
                if self._dive(u, i, fight=fight):
                    self._job_note(u, a, "ultimate")
                    n += 1
                continue
            if JOB_MODE == "light":
                if prim == "Escape":
                    continue                               # kept for escaping
                if prim == "Peel":                         # held until a diver commits on the back line (Dan)
                    v = self._job_target(u, "Peel", a, t, tgt, foes, mates, fight)
                    if v is None:
                        continue
                    ok, kw = self._reach(u, a, t, v)
                    if ok and w.order_cast(u.uid, i, **kw):
                        self._job_note(u, a, "Peel")
                        n += 1
                    continue
                if prim == "Engage" and "Escape" in secs and not self._engage_worth_escape(u, fight):
                    continue                               # kept for escaping unless clearly winning (Dan, Dec 17)
                v = tgt
                ok, kw = self._reach(u, a, t, v)
                if not ok:
                    alt = sorted((f for f in foes if self._reach(u, a, t, f)[0]),
                                 key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym))
                    if not alt:
                        continue
                    v = alt[0]
                    ok, kw = self._reach(u, a, t, v)
                if a.get("ult") and not self.ult_worth(u, a, t, v, foes, mates, fight):
                    continue                               # an ultimate is used where it's worth the most (Dan, Dec 13)
                if STEP2 and prim == "Lock-down" and not a.get("ult") and not self._follow_up_near(u, v, mates):
                    continue                               # waits for a teammate who can follow up (Dan, Dec 17)
                if w.order_cast(u.uid, i, **kw):
                    self._job_note(u, a, "ready" if not a.get("ult") else "ultimate")
                    n += 1
                continue
            choice = None
            v = self._job_target(u, prim, a, t, tgt, foes, mates, fight)
            if v is not None:
                choice = (prim, v)
            elif not (prim in HELD and self._held_needed(u, prim, foes, mates)):
                for s in secs:
                    v = self._job_target(u, s, a, t, tgt, foes, mates, fight)
                    if v is not None:
                        choice = (s, v)
                        break
            if choice is None:
                continue
            job, v = choice
            if self._combo_wait(u, i, a, v, mates):
                continue
            ok, kw = self._reach(u, a, t, v)
            if not ok and job in REACH_JOBS:
                alt = sorted((f for f in foes if self._reach(u, a, t, f)[0]),
                             key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym))
                if alt:
                    v = alt[0]
                    ok, kw = self._reach(u, a, t, v)
            if ok and a.get("ult") and job not in ("Finisher", "Zone", "Escape", "Self-defence") and \
                    not self.ult_worth(u, a, t, v, foes, mates, fight):
                continue                                   # an ultimate is used where it's worth the most (Dan, Dec 13)
            if ok and w.order_cast(u.uid, i, **kw):
                self._job_note(u, a, job)
                n += 1
        return n

    def _combo_wait(self, u, i, a, v, mates):
        """6c-3 (a): a skillshot waits up to COMBO_WAIT s when a teammate's ready lock-down can reach the same
        target, so it lands on a locked (undodgeable) target. Returns True while waiting."""
        w = self.w
        if a["kind"] not in SKILLSHOTS or w.stunned(v) or w._has(v, "root"):
            return False
        if JOBS.get(u.name, {}).get(a["name"], ("",))[0] in ("Lock-down", "Peel"):
            return False                                   # it is the lock-down itself
        waits = self.state[u.uid].setdefault("combo", {})
        key = (i, v.uid)
        start = waits.get(key)
        if start is not None and w.t - start > COMBO_WAIT:
            waits.pop(key, None)
            return False                                   # waited long enough: throw it
        helper = False
        for m in mates:
            for j in range(len(m.ab or [])):
                b = m.kit[j]
                tags = JOBS.get(m.name, {}).get(b["name"], (None, ()))
                if (tags[0] in ("Lock-down", "Engage") or "Lock-down" in tags[1]) and b["kind"] in LOCK_KINDS \
                        and self._ready(m, j) and self._reach(m, b, m.ab[j]["tier"], v)[0]:
                    helper = True
                    break
            if helper:
                break
        if not helper:
            waits.pop(key, None)
            return False
        waits.setdefault(key, w.t)
        return True

    def _job_note(self, u, a, job):
        js = self.stats[u.uid].setdefault("jobs", {})
        key = (a["name"], job)
        js[key] = js.get(key, 0) + 1
        self.w.event("job", name=u.name, team=u.team, ability=a["name"], job=job)

    def escape_ability(self, u, foe, away):
        """Escape with an ability tagged Escape (primary or secondary). Returns its name or None."""
        w = self.w
        d = _d(u.pos, away) or 1.0
        rooted = w._has(u, "root") or w._has(u, "tethered")
        for i in range(len(u.ab or [])):
            a = u.kit[i]
            prim, secs = self.job_tags(u, a)
            if "Escape" not in (prim,) + tuple(secs) or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            if rooted and a["kind"] in MOVEMENT_KINDS:
                continue
            t, k, kw = u.ab[i]["tier"], a["kind"], {}
            if k == "draw":                                # Flash Draw as an escape: a tap, no charge (PICK)
                L = stat(a, "min_dist", t)
                kw = {"point": (u.pos[0] + (away[0] - u.pos[0]) * (L - 1.0) / d, u.pos[1] + (away[1] - u.pos[1]) * (L - 1.0) / d)}
            elif k in ("leap_slam", "launch", "roll", "vanish", "shelter", "soulrend", "flicker", "phase_shot",
                       "scramble"):                        # Flynn's Scramble: tumble away (Dec 16)
                L = stat(a, "distance", t)
                kw = {"point": (u.pos[0] + (away[0] - u.pos[0]) * L / d, u.pos[1] + (away[1] - u.pos[1]) * L / d)}
            elif k == "tailwind":                          # 1.3 (Dan, Dec 31): Vyx dashes away too
                L = stat(a, "distance", t)
                kw = {"point": (u.pos[0] + (away[0] - u.pos[0]) * L / d, u.pos[1] + (away[1] - u.pos[1]) * L / d)}
            elif k == "current":                           # Dec 18: Maelyn lays Rushing Current the way she runs
                L = stat(a, "range", t)
                kw = {"point": (u.pos[0] + (away[0] - u.pos[0]) * L / d, u.pos[1] + (away[1] - u.pos[1]) * L / d)}
            elif k in ("ink", "net", "kickback", "wingbeat"):   # Captain's jet, Diplomat's net, Wickward's and Perra's recoil
                if foe is None:
                    continue
                kw = {"point": foe.pos}
            elif k not in ("self_buff", "gallop", "gloaming", "tune", "shed"):     # Szaro's Shed Skin: speed
                continue
            if w.order_cast(u.uid, i, **kw):
                self._job_note(u, a, "Escape")
                return a["name"]
        return None

    def exit_defence(self, u):
        """Dan, Dec 16: a Hero getting out of a fight (retreat, caught out, bailing, escaping a gank) also uses a ready
        Self-defence or Peel ability on the nearest enemy Hero it reaches, before running (Rhomir's Shove Off was
        ready at 94% of his deaths, because only Escape-tagged abilities were allowed on the way out). Abilities
        tagged Escape stay with escape_ability; ones _reach leaves to other code (passives, Stillness, Inner Vessel,
        dashes) are skipped there. An ultimate goes only where ult_worth allows it. Skill rolls as in a fight.
        Returns the ability's name or None."""
        w = self.w
        if not EXIT_DEFENCE or w.stunned(u) or getattr(u, "cast", None) or \
                (u.motion is not None and not u.motion.get("can_act")):
            return None
        foes = sorted((f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive
                       and (w.sees(u.team, f) or _d(f.pos, u.pos) <= 8.0) and _d(f.pos, u.pos) <= 15.0),
                      key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym))
        if not foes:
            return None
        rooted = w._has(u, "root") or w._has(u, "tethered")
        for i in range(len(u.ab or [])):
            a = u.kit[i]
            prim, secs = self.job_tags(u, a)
            tags = (prim,) + tuple(secs)
            if "Escape" in tags or not ("Self-defence" in tags or "Peel" in tags) or not self._ready(u, i):
                continue
            if rooted and a["kind"] in MOVEMENT_KINDS:
                continue
            if w.roll("exit_def", u.name, i, int(w.t // JOB_WINDOW)) >= right_chance(u):
                continue                                   # a worse player forgets it on the way out
            t = u.ab[i]["tier"]
            for v in foes:
                ok, kw = self._reach(u, a, t, v)
                if not ok:
                    continue
                if a.get("ult") and not self.ult_worth(u, a, t, v, foes, [], {"call": "retreat"}):
                    break
                if w.order_cast(u.uid, i, **kw):
                    self._job_note(u, a, "Exit defence")
                    return a["name"]
                break
        return None

    # ---------------- O2 upkeep (every decision pass) ----------------
    def _hard_cc_left(self, u):
        """Longest time left on hard crowd control an enemy put on u (0 if none)."""
        w = self.w
        left = [s_[1] - w.t for k in HARD_CC for s_ in w._st(u, k) if s_[2] != u.uid]
        if u.motion and u.motion.get("forced"):
            left.append(0.5)
        return max(left or [0.0])

    def scout(self, u):
        """Thalia's Trailblazer (PICK, Dec 13): when her team is heading to the Manticore or the Tarrasque and no enemy
        Hero is in sight within 30 m of it, she fires the arrow at it to see who is there."""
        w = self.w
        if not u.alive or getattr(u, "cast", None):
            return
        t = self.state.get(u.uid, {}).get("task")
        if not t or t.get("kind") not in ("manticore", "tarrasque"):
            return
        for i, a in enumerate(u.kit or []):
            if a["kind"] != "trailblazer" or not self._ready(u, i):
                continue
            seen = any(f.kind == "hero" and f.team != u.team and f.alive and w.sees(u.team, f)
                       and _d(f.pos, t["pos"]) <= 30.0 for f in w.units.values())
            if not seen and w.order_cast(u.uid, i, point=t["pos"]):
                self._job_note(u, a, "Vision")
            return

    def breach_direction(self, u, v):
        """Maelyn's Breach (PICK, Dec 13): push the enemy away from her when it is within 6 m of her or of an allied
        back-liner (peel); otherwise pull it toward her (engage)."""
        w = self.w
        backs = [m for m in w.units.values() if m.kind == "hero" and m.team == u.team and m.alive and m is not u
                 and w.heroes_data.get(m.name, {}).get("role") in BACK_ROLES]
        if _d(v.pos, u.pos) <= 6.0 or any(_d(v.pos, m.pos) <= 6.0 for m in backs):
            return "away"
        return "toward"

    def item_engage(self, u, tgt, foes, mates):
        """Items used to go IN on a called fight (Dan, Dec 28, patch 1.2); they still escape through _escape.
        Blink: the Heroes in BLINK_ENGAGE, when their set-up move is ready, the target is out of its reach and
        blinking puts it in reach. They land where the move catches the most enemy Heroes, never inside enemy tower
        range, never while under KEEP_HP health (then it is kept for getting out), and only with a teammate close
        enough to follow. The move goes out at once.
        Shadow Cloak: Syrelle sneaks up on a target she can't reach yet. Warhorn: 3+ of ours walk in together.
        Returns the item's name or None."""
        w = self.w
        if not ITEM_ACTIVES or u.hp < KEEP_HP * u.max_hp or w.stunned(u) or getattr(u, "cast", None) or \
                getattr(u, "channel", None) or w._has(u, "root") or w._has(u, "tethered") or \
                (u.motion is not None and not u.motion.get("can_act")):
            return None

        def ready(n):
            return n in u.items and w.t + 1e-9 >= u.item_cd.get(n, 0.0)

        d = _d(tgt.pos, u.pos)
        if ready("Blink") and u.name in BLINK_ENGAGE and not w.grounded(u) and \
                w.roll("blink_in", u.name, int(w.t // JOB_WINDOW)) < right_chance(u):
            i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == BLINK_ENGAGE[u.name]), None)
            if i is not None and self._ready(u, i):
                a, t = u.kit[i], u.ab[i]["tier"]
                r = stat(a, "radius", t) if "radius" in a else w.eff_range(u)
                far, best = ITEMS["Blink"]["distance"], None
                if d > r:
                    for f in foes:
                        L = _d(f.pos, u.pos)
                        if L <= r or L > far + 0.75 * r:
                            continue
                        go = min(far, L - min(1.5, 0.5 * r))
                        pt = (u.pos[0] + (f.pos[0] - u.pos[0]) / L * go, u.pos[1] + (f.pos[1] - u.pos[1]) / L * go)
                        pt, _ = w._clip(u.pos, pt)
                        caught = [x for x in foes if _d(x.pos, pt) <= 0.9 * r]
                        if f not in caught or self._protected(u.team, pt):
                            continue
                        if not any(m.alive and m is not u and _d(m.pos, pt) <= BLINK_FOLLOW for m in mates):
                            continue
                        key = (len(caught), f is tgt, -round(L, 4), f.sym)
                        if best is None or key > best[0]:
                            best = (key, pt, f)
                if best and w.order_item(u.uid, "Blink", best[1]):
                    ok, kw = self._reach(u, a, t, best[2])
                    if ok and w.order_cast(u.uid, i, **kw):
                        self._job_note(u, a, "Blink engage")
                    w.event("blink_engage", name=u.name, team=u.team, ability=a["name"], caught=best[0][0])
                    return "Blink"
        gap = d - w.eff_range(u)
        if ready("Shadow Cloak") and u.name in CLOAK_ENGAGE and 4.0 <= gap <= 14.0:
            if w.order_item(u.uid, "Shadow Cloak"):
                return "Shadow Cloak"
        if ready("Warhorn of Marching") and 4.0 <= gap <= 20.0:
            R = ITEMS["Warhorn of Marching"]["radius"]
            if sum(1 for m in mates if m.alive and m is not u and _d(m.pos, u.pos) <= R) >= 2 and \
                    w.order_item(u.uid, "Warhorn of Marching"):
                return "Warhorn of Marching"
        return None

    def item_actives(self, u):
        """Item actives (PICK, Dec 13):
        Duelist's Sash: under 0.5 s+ of hard crowd control with an enemy Hero within 15 m.
        Last Stand: under 25% health and hit by an enemy Hero in the last second.
        Guardian Banner: 2+ allied Heroes (self included) within 10 m and one of them hit by a Hero in the last second.
        Saint's Reliquary: allies within 10 m (self included): 2+ under 70% health, or one under 40%.
        Shepherd's Crook: an ally within 12 m under 0.5 s+ of hard crowd control.
        Blessed Boots, Shadow Cloak and Warhorn of Marching are used to escape (_escape), and to go in (item_engage)."""
        if not ITEM_ACTIVES or not u.alive or not u.items:
            return
        w = self.w

        def ready(n):
            return n in u.items and w.t + 1e-9 >= u.item_cd.get(n, 0.0)

        def hit_recently(h):
            return w.t - max(h.hero_hits.values(), default=-1e9) <= 1.0

        foes = [f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive]
        if ready("Duelist's Sash") and self._hard_cc_left(u) >= 0.5 and \
                any(_d(f.pos, u.pos) <= 15.0 for f in foes):
            w.order_item(u.uid, "Duelist's Sash")
        if ready("Last Stand") and u.hp < 0.25 * u.max_hp and hit_recently(u):
            w.order_item(u.uid, "Last Stand")
            return
        mates = [m for m in w.units.values() if m.kind == "hero" and m.team == u.team and m.alive]
        if ready("Guardian Banner"):
            r = ITEMS["Guardian Banner"]["radius"]
            near = [m for m in mates if _d(m.pos, u.pos) <= r]
            if len(near) >= 2 and any(hit_recently(m) for m in near):
                w.order_item(u.uid, "Guardian Banner")
        if ready("Saint's Reliquary"):
            r = ITEMS["Saint's Reliquary"]["radius"]
            near = [m for m in mates if _d(m.pos, u.pos) <= r]
            if sum(1 for m in near if m.hp < 0.70 * m.max_hp) >= 2 or any(m.hp < 0.40 * m.max_hp for m in near):
                w.order_item(u.uid, "Saint's Reliquary")
        if ready("Shepherd's Crook"):
            r = ITEMS["Shepherd's Crook"]["reach"]
            held = [m for m in mates if m is not u and _d(m.pos, u.pos) <= r and self._hard_cc_left(m) >= 0.5]
            if held:
                m = max(held, key=lambda x: (round(self._hard_cc_left(x), 3), x.sym))
                w.order_item(u.uid, "Shepherd's Crook", target=m.uid)

    def _outrun_ally(self, u):
        """The hurt ally Hero worth running Marcy to while Outrun's heal is up (1.2.1), or None."""
        near = [m for m in self.w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and m is not u
                and m.hp <= (1 - OUTRUN_HURT) * m.max_hp and _d(m.pos, u.pos) <= OUTRUN_RUN]
        return max(near, key=lambda m: (round(m.max_hp - m.hp, 1), m.sym)) if near else None

    def _outrun_upkeep(self, u):
        """When Flynn uses Outrun (Dan, Dec 28: it's a heal now). In order (thresholds are PICKs):
        1. a teammate missing OUTRUN_HURT of its health is close: sprint to them (fight_act runs Marcy over);
        2. he is hurt himself, an enemy Hero is near and no hurt teammate is: sprint out and heal himself;
        3. he is going in and nobody near needs a heal soon (all within OUTRUN_SAVE_NEAR miss under OUTRUN_SAVE):
           the sprint opens the fight. Otherwise he keeps it for the heal.
        While the 5 s run: he heals himself if only he is hurt, or if they are nearly over."""
        w, m = self.w, getattr(u, "mount", None)
        if not m or not m["on"] or not u.alive or getattr(u, "cast", None):
            return
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "outrun"), None)
        if i is None:
            return
        o, ally = getattr(u, "outrun", None), self._outrun_ally(u)
        hurt = u.hp + m["flynn_hp"] < (1 - OUTRUN_HURT) * (u.max_hp + m["flynn_max"])
        if o:
            if (ally is None and hurt) or o["until"] - w.t <= 0.3:
                w.order_cast(u.uid, i, recast=True)
            return
        if not self._ready(u, i):
            return
        foes = [_d(f.pos, u.pos) for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                and w.sees(u.team, f) and _d(f.pos, u.pos) <= 16.0]
        go = ally is not None and (bool(foes) or _d(ally.pos, u.pos) <= 4.0)
        go = go or (ally is None and hurt and bool(foes))
        f = (self.state.get(u.uid) or {}).get("fight") or {}
        if not go and f and f.get("call") != "retreat":
            t = w.units.get(f.get("target"))
            saving = any(x.kind == "hero" and x.alive and x.team == u.team and x is not u
                         and _d(x.pos, u.pos) <= OUTRUN_SAVE_NEAR and x.hp <= (1 - OUTRUN_SAVE) * x.max_hp
                         for x in w.units.values())
            go = t is not None and t.alive and w.sees(u.team, t) and 8.0 <= _d(t.pos, u.pos) <= 16.0 and not saving
        if go:
            w.order_cast(u.uid, i)

    def _searing_lava_upkeep(self, u):
        """Searing Lava keeps the Stoking Blaze stacks (1.3, Dan, Dec 31), so it is used freely: an enemy Hero in
        the cone's reach and one of: Crucible has LAVA_STACKS of the cap (PICK, so the first one of a fight isn't
        empty); that Hero is under LAVA_LOW of its health; it was healed in the last LAVA_HEALED s; or the fight is
        ending (the group called the retreat, or Crucible is under LAVA_LOW)."""
        w = self.w
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "searing_lava"), None)
        if i is None or not u.alive or getattr(u, "cast", None) or not self._ready(u, i):
            return
        a, t = u.kit[i], u.ab[i]["tier"]
        foes = sorted((f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                       and w.sees(u.team, f) and _d(f.pos, u.pos) <= stat(a, "range", t)),
                      key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym))
        if not foes:
            return
        s = next((k for k, x in enumerate(u.kit) if x["kind"] == "stoking"), None)
        full = s is not None and w.stoke_stacks(u) >= LAVA_STACKS * stat(u.kit[s], "cap", u.ab[s]["tier"])
        call = (self.state.get(u.uid, {}).get("fight") or {}).get("call")
        ending = call == "retreat" or u.hp < LAVA_LOW * u.max_hp
        pick = None
        for f in foes:
            if full or ending or f.hp < LAVA_LOW * f.max_hp or w.t - getattr(f, "healed_at", -1e9) <= LAVA_HEALED:
                pick = f
                break
        if pick is not None and w.order_cast(u.uid, i, point=pick.pos):
            self._job_note(u, a, "Anti-heal")

    def _vyx_upkeep(self, u):
        """Electrocution (Dan, Dec 16): channel to full, but release early when the target is about to leave the
        15 m line (past ELECTRO_EDGE m) or an enemy Hero gets within ELECTRO_CLOSE m. Tailwind (1.3, Dan, Dec 31: she
        kept dashing into Heroes and dying): sideways out of an ability aimed at her; at 3+ enemy troopers when that
        doesn't end near an enemy Hero; at a Hero only when clearly winning the fight or the cone kills. Overcast (1.3):
        on the structure her team is hitting."""
        w = self.w
        ec = getattr(u, "electro", None)
        if ec:
            a, t = ec["a"], ec["tier"]
            foes = sorted((f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                           and w.sees(u.team, f) and _d(f.pos, u.pos) <= stat(a, "range", t) + 2.0),
                          key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym))
            if foes and (_d(foes[0].pos, u.pos) > ELECTRO_EDGE or _d(foes[0].pos, u.pos) <= ELECTRO_CLOSE):
                w.order_cast(u.uid, ec["slot"], recast=True, point=foes[0].pos)
            return
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "overcast"), None)
        if i is not None and u.alive and self._ready(u, i) and not getattr(u, "cast", None):
            a, t = u.kit[i], u.ab[i]["tier"]
            sg = self.state.get(u.uid, {}).get("siege")
            s = w.units.get(sg["sid"]) if sg else None
            if s is None and u.mode == "attack":
                s = w.units.get(u.target)
            if s is not None and s.kind == "structure" and s.alive and _d(s.pos, u.pos) <= stat(a, "range", t) and \
                    (u.target == s.uid or any(m.target == s.uid and m.mode == "attack" and m.alive for m in w.units.values()
                                              if m.kind == "hero" and m.team == u.team)):
                if w.order_cast(u.uid, i, point=s.pos):
                    self._job_note(u, a, "Siege")
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "tailwind"), None)
        if i is None or not u.alive or not self._ready(u, i) or getattr(u, "cast", None):
            return
        a, t = u.kit[i], u.ab[i]["tier"]
        L = stat(a, "distance", t)
        heroes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        for f in heroes:                                   # dodge: sideways, to the side further from their Heroes
            c = getattr(f, "cast", None)
            if not c or _d(f.pos, u.pos) > 20.0 or f.kit[c["slot"]]["kind"] in NO_DMG_KINDS_J or \
                    not (c.get("point") is not None and _d(c["point"], u.pos) <= 3.0):
                continue
            if not 0.15 <= c["fire_at"] - w.t <= 0.6 or w.roll("tail_dodge", u.name, int(w.t // JOB_WINDOW)) >= right_chance(u):
                continue
            gap = _d(f.pos, u.pos) or 1.0
            nx, ny = -(f.pos[1] - u.pos[1]) / gap, (f.pos[0] - u.pos[0]) / gap
            sides = [(u.pos[0] + s_ * nx * L, u.pos[1] + s_ * ny * L) for s_ in (1, -1)]
            pt = max(sides, key=lambda p: (round(min(_d(h.pos, p) for h in heroes), 3), p))
            if w.order_cast(u.uid, i, point=pt):
                self._job_note(u, a, "Mobility")
                return
        fight = self.state.get(u.uid, {}).get("fight")
        winning = self._engage_worth_escape(u, fight)
        cone_dmg = stat(a, "damage", t) + stat(a, "sd", t) * w.spirit(u)
        from .abilities import in_cone
        reach = stat(a, "distance", t) + stat(a, "length", t)
        cands = sorted((f for f in w.units.values() if f.alive and f.team != u.team and f.kind in ("hero", "trooper")
                        and (f.kind != "trooper" or f.progress >= 0) and w.sees(u.team, f)
                        and _d(f.pos, u.pos) <= reach),
                       key=lambda f: (f.kind != "hero", round(_d(f.pos, u.pos), 4), f.sym))
        for f in cands:
            L = _d(f.pos, u.pos) or 1.0
            dd = ((f.pos[0] - u.pos[0]) / L, (f.pos[1] - u.pos[1]) / L)
            end = (u.pos[0] + dd[0] * stat(a, "distance", t), u.pos[1] + dd[1] * stat(a, "distance", t))
            inside = [g for g in cands if in_cone(end, dd, g.pos, stat(a, "length", t), stat(a, "angle", t) / 2)]
            hit = [g for g in inside if g.kind == "hero"]
            kill = any(cone_dmg * (1 - w.resist(g, "sd", src=u)) >= g.hp for g in hit)
            wave = sum(g.kind == "trooper" for g in inside) >= 3 and all(_d(h.pos, end) > TAIL_SAFE for h in heroes)
            if kill or (hit and winning) or wave:
                if w.order_cast(u.uid, i, point=f.pos):
                    self._job_note(u, a, "Finisher" if kill else "Engage" if hit and winning else "Waveclear")
                return

    def _mason_upkeep(self, u):
        """Mason's Mark (Dan, Dec 16): Engage - in a called fight, throw onto her target when it is out of melee
        reach but within throw range, then teleport at once. Escape - under MASON_LOW health with an enemy Hero
        within 6 m, throw toward her own side at full range (away from the nearest enemies), then teleport at once.
        Otherwise held. The recast goes out as soon as the staff is down."""
        w = self.w
        sf = getattr(u, "staff", None)
        if sf:
            if sf["tp_at"] is None and getattr(u, "mason_go", False):
                w.order_cast(u.uid, sf["slot"], recast=True)
            return
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "mason"), None)
        if i is None or not u.alive or getattr(u, "cast", None) or not self._ready(u, i):
            return
        a, t = u.kit[i], u.ab[i]["tier"]
        R = stat(a, "range", t)
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        near = [f for f in foes if _d(f.pos, u.pos) <= 6.0]
        if near and u.hp < MASON_LOW * u.max_hp:
            cx = sum(f.pos[0] for f in near) / len(near)
            cy = sum(f.pos[1] for f in near) / len(near)
            dx, dy = u.pos[0] - cx, u.pos[1] - cy
            L = (dx * dx + dy * dy) ** 0.5 or 1.0
            pt = (u.pos[0] + dx / L * R, u.pos[1] + dy / L * R)
            if w.order_cast(u.uid, i, point=pt):
                u.mason_go = True
                self._job_note(u, a, "Escape")
            return
        fight = self.state.get(u.uid, {}).get("fight") or {}
        tgt = w.units.get(fight.get("target")) if fight.get("call") == "fight" else None
        if tgt is not None and tgt.alive and tgt.kind == "hero" and w.eff_range(u) + 1.0 < _d(tgt.pos, u.pos) <= R:
            if w.order_cast(u.uid, i, point=tgt.pos):
                u.mason_go = True
                self._job_note(u, a, "Engage")

    def _vault_for_gank(self, u, a, t):
        """Jiao keeps Crane Vault for a gank trip (1.3): this is her last camp before one is due, and the trip would be
        due before the vault is back."""
        from .teamplan import TRIP_FIRST, TRIP_UNTIL
        st, now = self.state[u.uid], self.w.t
        if "trip_camps" not in st or not TRIP_FIRST - 5.0 <= now < TRIP_UNTIL:
            return False
        return st.get("camps_done", 0) + 1 >= st["trip_camps"] and \
            now + stat(a, "cd", t) - st.get("last_trip", -1e9) >= st["trip_gap"]

    def _dive_steady(self, v):
        """How likely Hero v is to still be there when Perra lands: 2 held in place, 1 slowed, standing still or
        attacking a Hero in reach, 0 walking freely."""
        w = self.w
        if not w.can_move(v) or any(w._has(v, k) for k in LEAD_STILL):
            return 2
        tt = w.units.get(v.target) if getattr(v, "target", None) is not None else None
        busy = v.mode == "attack" and tt is not None and tt.alive and tt.kind == "hero" and \
            _d(v.pos, tt.pos) <= w._reach(v, tt) + 0.5
        p0 = getattr(w, "_start", {}).get(v.uid)
        still = p0 is not None and _d(p0, v.pos) < 0.05
        return 1 if busy or still or w._has(v, "slow") else 0

    def _dive(self, u, i, fight=None, mates=None, need=1):
        """Sky Dive (1.3, Dan, Dec 31): aimed at where the target will be at the landing; never alone - a teammate within
        DIVE_FOLLOW m of the target, or the dive itself should kill. Held Heroes first, then ones slowed, standing or
        busy fighting; a Hero walking freely only for 2+ caught or a kill. Not while his group retreats or under
        DIVE_LOW health, except for a kill. True if she went."""
        w, a, t = self.w, u.kit[i], u.ab[i]["tier"]
        R, r = stat(a, "range", t), stat(a, "radius", t)
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)
                and not w.untouchable(f)]
        if mates is None:
            mates = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and m is not u]
        aims = {f.uid: self._lead_aim(u, a, t, f) for f in foes}
        slam = stat(a, "damage", t) + stat(a, "ad", t) * u.damage
        fire = stat(a, "blast", t) + stat(a, "sd", t) * w.spirit(u)
        shy = u.hp < DIVE_LOW * u.max_hp or (fight or {}).get("call") == "retreat"
        best = None
        for f in foes:
            pt = aims[f.uid]
            if _d(pt, u.pos) > R + 1e-9:
                continue
            near = sum(1 for m in mates if _d(m.pos, f.pos) <= DIVE_FOLLOW)
            st = self._dive_steady(f)
            kill = slam * (1 - w.resist(f, "ad", src=u)) + fire * (1 - w.resist(f, "sd", src=u)) >= f.hp
            n = sum(1 for g in foes if _d(aims[g.uid], pt) <= r)
            if kill and near and f.hp < 0.15 * f.max_hp:
                continue                                   # the teammates there finish him before she lands
            if not (near or kill) or (shy and not kill) or not (n >= AREA_MIN or kill or (need < 2 and st)):
                continue
            key = (st, n, kill, -round(f.hp / f.max_hp, 4), f.sym)
            if best is None or key > best[0]:
                best = (key, pt)
        return bool(best) and bool(w.order_cast(u.uid, i, point=best[1]))

    def _steer_dive(self, u):
        """In the air (1.3, Dan, Dec 31): she keeps the spot on the best target in reach - one with a teammate near first,
        then the most enemy Heroes caught, then a Hero who is held or busy - and smashes down as soon as it catches 2+,
        kills, or the target can't easily walk off. Otherwise she waits, up to the end of the flight. With no enemy Hero
        left in reach she comes back down where she took off."""
        w, m = self.w, u.motion
        if m["locked"]:
            return
        i = next(k for k, a in enumerate(u.kit) if a["kind"] == "sky_dive")
        a, t = u.kit[i], u.ab[i]["tier"]
        r = stat(a, "radius", t)
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)
                and not w.untouchable(f)]
        mates = [x for x in w.units.values() if x.kind == "hero" and x.alive and x.team == u.team and x is not u]
        aims = {f.uid: self._lead_aim(u, a, t, f) for f in foes}
        slam = stat(a, "damage", t) + stat(a, "ad", t) * u.damage
        fire = stat(a, "blast", t) + stat(a, "sd", t) * w.spirit(u)
        best = None
        for f in foes:
            pt = aims[f.uid]
            if _d(pt, m["home"]) > m["reach"]:
                continue
            n = sum(1 for g in foes if _d(aims[g.uid], pt) <= r)
            near, st = any(_d(x.pos, f.pos) <= DIVE_FOLLOW for x in mates), self._dive_steady(f)
            kill = slam * (1 - w.resist(f, "ad", src=u)) + fire * (1 - w.resist(f, "sd", src=u)) >= f.hp
            key = (near or kill, n, st, kill, -round(_d(pt, m["to"]), 4), f.sym)
            if best is None or key > best[0]:
                best = (key, pt)
        if best is None:
            w.steer_dive(u, m["home"])
            return
        w.steer_dive(u, best[1])
        (ok, n, st, kill), hold = best[0][:4], w.t + 1e-9 >= m["smash_at"]
        if hold or (ok and (n >= AREA_MIN or st or kill)):
            w.smash_dive(u)

    def _perra_upkeep(self, u):
        """Perra (Dan, Dec 16). Wingbeat gap-close: only in a called fight, when her target is under GAP_LOW health,
        GAP_MIN m to her reach + the 4 m recoil away and walking away from her - she aims the blast away from it so
        the recoil throws her toward it; otherwise Wingbeat is kept for escaping. Sky Dive rejoin: when she isn't in
        a fight herself (no enemy Hero within REJOIN_OUT m) but her team is fighting within the dive's 25 m (an ally
        Hero who hit or was hit by an enemy Hero in the last REJOIN_FOUGHT s, within DIVE_FOLLOW m of an enemy Hero), she dives
        onto the enemy Hero whose landing would catch 2+ enemy Heroes or kill it, even from a side lane."""
        w = self.w
        if u.alive and u.motion and u.motion.get("kind") == "sky_dive":
            return self._steer_dive(u)
        if not u.alive or getattr(u, "cast", None) or w.stunned(u) or u.motion is not None:
            return
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)
                and not w.untouchable(f)]
        for i, a in enumerate(u.kit or []):
            if not self._ready(u, i):
                continue
            t = u.ab[i]["tier"]
            if a["kind"] == "wingbeat":
                fight = self.state.get(u.uid, {}).get("fight") or {}
                v = w.units.get(fight.get("target")) if fight.get("call") == "fight" else None
                if v is None or not v.alive or v.kind != "hero" or v.hp >= GAP_LOW * v.max_hp:
                    continue
                dd = _d(u.pos, v.pos)
                if not (GAP_MIN <= dd <= w.eff_range(u) + stat(a, "distance", t)):
                    continue
                to_v = ((v.pos[0] - u.pos[0]) / (dd or 1.0), (v.pos[1] - u.pos[1]) / (dd or 1.0))
                if v.facing[0] * to_v[0] + v.facing[1] * to_v[1] <= 0.0:
                    continue                               # not walking away from her
                if w.order_cast(u.uid, i, point=(u.pos[0] - to_v[0] * 3.0, u.pos[1] - to_v[1] * 3.0)):
                    self._job_note(u, a, "Engage")
                    return
            elif a["kind"] == "sky_dive":
                if any(_d(f.pos, u.pos) <= REJOIN_OUT for f in foes):
                    continue                               # in a fight herself: the fight use and ult_worth decide
                fids = {f.uid for f in w.units.values() if f.kind == "hero" and f.team != u.team}
                mates = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and m is not u
                         and (w.t - getattr(m, "hit_hero_at", -1e9) <= REJOIN_FOUGHT
                              or any(k in fids and w.t - tt <= REJOIN_FOUGHT for k, tt in m.hero_hits.items()))]
                if mates and self._dive(u, i, mates=mates, need=AREA_MIN):
                    self._job_note(u, a, "Engage")
                    return

    def _szaro_upkeep(self, u):
        """Szaro (Dan, Dec 16). Shed Skin: as soon as an enemy's regular move stuns, roots, tethers, leashes, taunts
        or fears him with an enemy Hero within SHED_NEAR m (PICK). Scout's Edge: (1) fight reset - an enemy Hero
        within his reach + 3 m and at least two of his three moves on cooldown, not while retreating; (2) escape (1.3,
        Dan, Dec 31), checked first - under EDGE_LOW health, retreating or already alone with an enemy Hero within
        EDGE_NEAR m: over a wall that makes the chaser go around (_edge_wall), or for its speed and a fresh Shed Skin
        when no wall is near and Shed Skin is on cooldown."""
        w = self.w
        if not u.alive or getattr(u, "cast", None):
            return
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        for i, a in enumerate(u.kit or []):
            if not self._ready(u, i):
                continue
            t = u.ab[i]["tier"]
            if a["kind"] == "shed":
                held = False
                for k in w.SHED:
                    for s_ in w._st(u, k):
                        src = w.units.get(s_[2])
                        if src is not None and src.team != u.team and not s_[3].get("ult"):
                            held = True
                if held and any(_d(f.pos, u.pos) <= SHED_NEAR for f in foes) and w.order_cast(u.uid, i):
                    self._job_note(u, a, "Escape")
                    return
            elif a["kind"] == "edge":
                if w.stunned(u) or u.motion is not None:
                    continue
                call = (self.state.get(u.uid, {}).get("fight") or {}).get("call")
                near = [f for f in foes if _d(f.pos, u.pos) <= EDGE_NEAR]
                if u.hp < EDGE_LOW * u.max_hp and near and call != "fight":
                    p = self._edge_wall(u, foes)
                    if p is not None or not self._ready(u, 2):
                        if w.order_cast(u.uid, i):
                            self._job_note(u, a, "Escape" if p is None else "Mobility")
                            if p is not None:
                                u.edge_run, u.edge_run_at = p, w.t
                            return
                if self._wall_chase(u, a, t) and w.order_cast(u.uid, i):
                    self._job_note(u, a, "Chase")
                    return
                down = sum(1 for j in range(3) if u.ab[j]["unlocked"] and not self._ready(u, j))
                if call != "retreat" and down >= 2 and any(_d(f.pos, u.pos) <= w.eff_range(u) + 3.0 for f in foes):
                    if w.order_cast(u.uid, i):
                        self._job_note(u, a, "Self-buff")
                        return

    def _edge_wall(self, u, foes):
        """Szaro's way out over a wall (1.3): a spot EDGE_WALL m away on the other side of a wall that takes a chaser
        EDGE_DETOUR times as long to walk around, further from every enemy Hero near; toward his base first. None if none."""
        w = self.w
        bx, by = u.base[0] - u.pos[0], u.base[1] - u.pos[1]
        L = (bx * bx + by * by) ** 0.5 or 1.0
        near = [f for f in foes if _d(f.pos, u.pos) <= SHED_NEAR]
        for deg in (0, 25, -25, 50, -50, 75, -75, 100, -100):
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            dx, dy = (bx * c - by * s) / L, (bx * s + by * c) / L
            p = (u.pos[0] + dx * EDGE_WALL, u.pos[1] + dy * EDGE_WALL)
            if not (w.map.in_bounds(p) and w.map.clear_of_walls(p, 0.5)) or w.nav.walkable_line(u.pos, p) \
                    or any(_d(p, f.pos) <= _d(u.pos, f.pos) + 2.0 for f in near):
                continue
            path = w.nav.find_path(u.pos, p)
            walk = sum(_d(path[k], path[k + 1]) for k in range(len(path) - 1)) if path and len(path) > 1 else 1e9
            if walk >= EDGE_DETOUR * EDGE_WALL:
                return p
        return None

    def uses_walls(self, u):
        """Does he think of the walls this time? Rolled once per Scout's Edge on Positioning (Dan, Dec 31: only peak
        players really use it): 20% at 45, 62% at 75, 95% at 98."""
        if getattr(u, "wall_plan", -1.0) > self.w.t:
            return True                                    # he pressed it for the wall
        x = min(1.0, max(0.0, (skill(u, "positioning") - 45.0) / 53.0))
        at = round(u.edge_at, 1) if getattr(u, "edge_on", False) else "chase%d" % (self.w.t // 10)
        return self.w.roll("walls", u.name, at) < WALL_AT_45 + (WALL_AT_98 - WALL_AT_45) * x

    def _wall_points(self):
        pts = getattr(self, "_wall_pts", None)
        if pts is None:
            pts = []
            for a, b in self.w.map.walls:
                n = max(1, int(_d(a, b) / WALL_STEP))
                pts += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
            self._wall_pts = pts
        return pts

    def _wall_spot(self, u, v, reach=None):
        """The spot on a wall to hunt Hero v from (1.3): where he gets v in range soonest, going by the way v is moving
        (so a runner is cut off, not followed), and of the spots about as quick the one furthest from the other enemies."""
        w = self.w
        from .world import DT
        R = (reach or w.eff_range(u)) - 1.0
        sp = max(0.1, w.eff_speed(u))
        p0 = getattr(w, "_start", {}).get(v.uid, v.pos)
        vel = ((v.pos[0] - p0[0]) / DT, (v.pos[1] - p0[1]) / DT)
        if (vel[0] ** 2 + vel[1] ** 2) ** 0.5 > 1.5 * w.eff_speed(v):
            vel = (0.0, 0.0)                               # it just dashed or blinked
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)
                and f is not v]
        best = None
        for p in self._wall_points():
            go = _d(p, u.pos)
            if go > WALL_REACH:
                continue
            t = go / sp
            at = (v.pos[0] + vel[0] * t, v.pos[1] + vel[1] * t)
            if _d(p, at) > R:
                continue
            safe = min([_d(p, f.pos) for f in foes] + [_d(p, at), 14.0])
            key = (round(t - 0.12 * safe, 4), p)
            if best is None or key < best[0]:
                best = (key, p)
        return best[1] if best else None

    def _wall_walk(self, u):
        """Szaro on the walls in a fight (every tick of Scout's Edge, from brain.tick): between his attacks he moves to and
        along the wall that gives him the angle, and attacks from it as soon as he can. He leaves every other decision
        (retreat, bail, falling back to his front line) alone."""
        w = self.w
        f = self.state[u.uid].get("fight") or {}
        v = w.units.get(f.get("target"))
        mine = u.mode == "move" and getattr(u, "wall_goal", None) is not None and getattr(u, "goal", None) == u.wall_goal
        if u.mode == "attack" and w.units.get(u.target) is not None and w.units[u.target].kind == "hero":
            v = w.units[u.target]
        elif not mine:
            u.wall_goal = None
            return
        if f.get("call") != "fight" or v is None or not v.alive or v.kind != "hero" or not w.sees(u.team, v) \
                or not w.can_move(u) or u.motion is not None or getattr(u, "cast", None) or not self.uses_walls(u):
            if mine and v is not None and v.alive:
                w.order_attack(u.uid, v.uid)
            u.wall_goal = None
            return
        near = _d(v.pos, u.pos) <= w.eff_range(u)
        if near and u.cd <= 0.15:                          # an attack is ready: take it
            if u.mode != "attack" or u.target != v.uid:
                w.order_attack(u.uid, v.uid)
            return
        p = self._wall_spot(u, v)
        if p is None or _d(p, u.pos) <= 0.6:
            if mine:
                w.order_attack(u.uid, v.uid)
            u.wall_goal = None
            return
        g = getattr(u, "wall_goal", None)
        if not mine or g is None or _d(g, p) > 1.5:
            u.wall_goal = (float(p[0]), float(p[1]))
            w.order_move(u.uid, u.wall_goal)

    def _wall_chase(self, u, a, t):
        """Press Scout's Edge to run someone down (1.3): his fight target is hurt, out of his reach and moving away, and a
        wall nearby would bring it back into range."""
        w = self.w
        f = self.state[u.uid].get("fight") or {}
        v = w.units.get(f.get("target"))
        if f.get("call") != "fight" or v is None or not v.alive or not w.sees(u.team, v) or v.hp > WALL_HURT * v.max_hp \
                or u.hp < EDGE_LOW * u.max_hp:
            return False
        d, p0 = _d(v.pos, u.pos), getattr(w, "_start", {}).get(v.uid, v.pos)
        if not (w.eff_range(u) < d <= w.eff_range(u) + WALL_REACH) or _d(v.pos, u.pos) <= _d(p0, u.pos) + 0.05:
            return False
        if not self.uses_walls(u) or self._wall_spot(u, v, w.eff_range(u) + stat(a, "range_flat", t)) is None:
            return False
        u.wall_plan = round(w.t + stat(a, "duration", t) + 0.5, 6)
        return True

    def _edge_run(self, u):
        """Keep him going over that wall until he is across, whatever else he decides (every tick, from brain.tick)."""
        p, w = getattr(u, "edge_run", None), self.w
        if p is None:
            return
        on = getattr(u, "edge_on", False)
        if not on and u.alive and w.t <= u.edge_run_at + 0.3:
            return                                         # the cast is still on its way
        if not u.alive or not on or _d(u.pos, p) <= 1.0:
            u.edge_run = None
        elif getattr(u, "cast", None) is None and u.motion is None and (u.mode != "move" or getattr(u, "goal", None) != p):
            w.order_move(u.uid, p)

    def o2_upkeep(self, u):
        """Rally's recast (slam when 2+ enemies are inside the banner radius, or before it runs out), and Allegro's
        ally casts: Fanfare on the ally hitting an enemy Hero hardest, Lullaby on the most hurt ally (under 70%)."""
        w = self.w
        br = getattr(u, "banner_run", None)
        if br:
            a = u.kit[br["slot"]]
            r = stat(a, "radius", br["tier"])
            near = [f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive and
                    w.sees(u.team, f) and _d(f.pos, u.pos) <= r]
            if len(near) >= AREA_MIN or br["until"] - w.t <= 0.6:
                w.order_cast(u.uid, br["slot"], recast=True)
        rs = getattr(u, "soulrend", None)                  # Syrelle's Soulrend (PICK): keep lunging at the Hero she hit
        if rs and rs["left"] > 0 and w.t + 1e-9 < rs["until"] and u.motion is None:
            tgt = None
            if rs["hits"]:
                tgt = w.units.get(max(rs["hits"], key=lambda k: (rs["hits"][k], k)))
            if tgt is None or not tgt.alive:
                near = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                        and w.sees(u.team, f) and _d(f.pos, u.pos) <= 8.0]
                tgt = min(near, key=lambda f: (round(_d(f.pos, u.pos), 3), f.sym)) if near else None
            if tgt is not None:
                w.order_cast(u.uid, rs["slot"], recast=True, point=tgt.pos)
        hf = getattr(u, "hexfall", None)                   # Hexfall (PICK): release early to finish a low Hero in reach
        if hf:
            a, t = hf["a"], hf["tier"]
            f = max(0.0, min(1.0, (w.t - hf["t0"]) / stat(a, "charge", t)))
            reach = stat(a, "range_min", t) + (stat(a, "range_max", t) - stat(a, "range_min", t)) * f
            dmg = stat(a, "dmg_min", t) + (stat(a, "dmg_max", t) - stat(a, "dmg_min", t)) * f
            for fo in w.units.values():
                if fo.kind == "hero" and fo.alive and fo.team != u.team and w.sees(u.team, fo) and \
                        _d(fo.pos, u.pos) <= reach and fo.hp - dmg * (1 - w.resist(fo, "sd")) < stat(a, "execute", t) * fo.max_hp:
                    w.order_cast(u.uid, hf["slot"], recast=True, point=fo.pos)
                    break
        self._searing_lava_upkeep(u)                       # Crucible (Dan, Dec 16)
        self._mason_upkeep(u)                              # Hildy (Dan, Dec 16)
        self._vyx_upkeep(u)                                # Vyx (Dan, Dec 16)
        if any(a["kind"] in ("shed", "edge") for a in (u.kit or [])):
            self._szaro_upkeep(u)                          # Szaro (Dan, Dec 16)
        if any(a["kind"] in ("wingbeat", "sky_dive") for a in (u.kit or [])):
            self._perra_upkeep(u)                          # Perra (Dan, Dec 16)
        self._outrun_upkeep(u)                             # Flynn's Outrun heal (1.2.1)
        m = getattr(u, "mount", None)                      # Flynn: call Marcy as soon as it's ready (Dan, Dec 16)
        if m and not m["on"] and m["calling"] is None and u.alive and u.ab[3]["unlocked"] and self._ready(u, 3) \
                and not w.stunned(u):
            w.order_cast(u.uid, 3)
        vt = getattr(u, "vault", None)                     # Jiao's Crane Vault (PICK): dash in as soon as the recast opens
        if vt and w.t + 1e-9 < vt["until"]:
            w.order_cast(u.uid, vt["slot"], recast=True)
        if u.mode == "camp" and not getattr(u, "cast", None):    # Jiao's Deflection: her clearing tool (Roster)
            for i, a in enumerate(u.kit or []):
                if a["kind"] == "deflect" and self._ready(u, i):
                    w.order_cast(u.uid, i)
                elif a["kind"] == "still_point" and self._ready(u, i) and u.target in w.units and \
                        w.units[u.target].kind == "neutral" and w.units[u.target].hp > 0.25 * w.units[u.target].max_hp:
                    w.order_cast(u.uid, i)                 # Jiao's Still Point on a camp (1.3, Dec 31: she never used it)
                elif a["kind"] == "vault" and self._ready(u, i) and u.target in w.units and \
                        w.units[u.target].kind == "neutral" and not self._vault_for_gank(u, a, u.ab[i]["tier"]):
                    m, r = w.units[u.target], stat(a, "radius", u.ab[i]["tier"])
                    near = [x for x in w._group(m.group) if _d(x.pos, m.pos) <= r]
                    hit = stat(a, "land", u.ab[i]["tier"]) + stat(a, "land_ad", u.ab[i]["tier"]) * u.damage
                    if _d(m.pos, u.pos) <= stat(a, "range", u.ab[i]["tier"]) and sum(x.hp for x in near) >= hit:
                        w.order_cast(u.uid, i, point=m.pos)    # Jiao's Crane Vault on a camp (1.3, Dan, Dec 31)
                elif a["kind"] == "echo" and self._ready(u, i) and u.target in w.units and \
                        w.units[u.target].kind == "neutral" and w.units[u.target].hp > 0.5 * w.units[u.target].max_hp:
                    w.order_cast(u.uid, i)                 # Miyabi's Echo Strike on a camp (Roster's jungle note, PICK)
                elif a["kind"] == "ritual" and self._ready(u, i) and u.target in w.units and \
                        w.units[u.target].kind == "neutral":       # Hildy's Runic Ritual: her camp clear (Roster)
                    if _d(w.units[u.target].pos, u.pos) <= stat(a, "range", u.ab[i]["tier"]):
                        w.order_cast(u.uid, i, point=w.units[u.target].pos)
                elif a["kind"] == "sentinels" and self._ready(u, i) and u.target in w.units and \
                        w.units[u.target].kind == "neutral" and w.units[u.target].hp > 0.5 * w.units[u.target].max_hp:
                    w.order_cast(u.uid, i)                 # 1.0.11: Syrelle's Soul Sentinels on a camp (Waveclear)
                    self._job_note(u, a, "Waveclear")
                elif a["kind"] == "kindle" and self._ready(u, i) and u.target in w.units and \
                        w.units[u.target].kind == "neutral":       # Ghasha's Kindle: her clear and Heat builder (PICK)
                    if _d(w.units[u.target].pos, u.pos) <= stat(a, "range", u.ab[i]["tier"]):
                        w.order_cast(u.uid, i, point=w.units[u.target].pos)
        for z in getattr(w, "chains", []):                 # Torvar's Longhaul (PICK): launch at once onto a chained Hero
            if z["owner"] == u.uid and w.units.get(z["on"]) is not None and w.units[z["on"]].kind == "hero":
                w.order_cast(u.uid, z["slot"], recast=True)
                break
        sr = getattr(u, "shared", None)                    # Yago's Shared Round: end it early only if he is under 30%
        if sr and w.t + 1e-9 < sr["until"]:                # or no ally is within 12 m to follow up (Dan, Dec 13)
            v = w.units.get(sr["on"])
            mates = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and m is not u]
            if u.hp < 0.30 * u.max_hp or (v is not None and not any(_d(m.pos, v.pos) <= 12.0 for m in mates)):
                w.order_cast(u.uid, sr["slot"], recast=True)
        if getattr(u, "cast", None) or w.stunned(u):
            return
        from .abilities_o2 import ALLY_KINDS
        for i, a in enumerate(u.kit or []):
            if a["kind"] not in ALLY_KINDS or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            from .abilities_o2 import SELF_OK_KINDS
            mates = [m for m in w.units.values() if m.kind == "hero" and m.team == u.team and m.alive
                     and (m is not u or a["kind"] in SELF_OK_KINDS) and _d(m.pos, u.pos) <= stat(a, "range", t)]
            pick = None
            if a["kind"] == "shell":                         # Maelstrom Shell (PICK): the ally (or herself) with the
                r = stat(a, "radius", t)                     # most enemy Heroes within the burst, 2 at least
                foes = [f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive]
                scored = [(sum(1 for f in foes if _d(f.pos, m.pos) <= r), m) for m in mates]
                scored = [x for x in scored if x[0] >= AREA_MIN]
                if scored:
                    pick = max(scored, key=lambda x: (x[0], -round(x[1].hp / x[1].max_hp, 4), x[1].sym))[1]
            elif a["kind"] == "sporecoat":                  # Sporecoat (PICK): the ally (or herself) an enemy Hero
                foes = [f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive]   # is
                hit = [m for m in mates if any(f.target == m.uid and _d(f.pos, m.pos) <= 12.0 for f in foes)  # hitting,
                       or (m.hp < 0.5 * m.max_hp and any(_d(f.pos, m.pos) <= 8.0 for f in foes))]   # or hurt + close
                if hit:
                    pick = min(hit, key=lambda m: (round(m.hp / m.max_hp, 4), m.sym))
            elif a["kind"] in ("ally_heal", "tonic"):
                hurt = [m for m in mates if m.hp < 0.70 * m.max_hp]
                if hurt:
                    pick = min(hurt, key=lambda m: (round(m.hp / m.max_hp, 4), m.sym))
            else:
                hitting = [m for m in mates if m.mode == "attack" and m.target in w.units and
                           w.units[m.target].kind == "hero"]
                if hitting:
                    pick = max(hitting, key=lambda m: (round(m.damage * w.eff_attack_speed(m), 3), m.sym))
            if pick is not None and w.order_cast(u.uid, i, target=pick.uid):
                self._job_note(u, a, "Team buff")
        self._powder_upkeep(u)
        self._qadir_upkeep(u)
        self._dorla_upkeep(u)
        self._wickward_upkeep(u)
        self._elowen_upkeep(u)
        self._zhari_upkeep(u)
        self._seira_upkeep(u)
        self._nia_upkeep(u)
        self._miyabi_upkeep(u)
        for i, a in enumerate(u.kit or []):                 # Rhomir's Change of Scenery (PICK, Dec 13)
            if a["kind"] != "swap" or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t, r = u.ab[i]["tier"], stat(a, "range", u.ab[i]["tier"])
            foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)
                    and _d(f.pos, u.pos) <= r]
            mates = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and m is not u]
            pick = None
            if u.hp < 0.30 * u.max_hp and w.t - max(u.hero_hits.values(), default=-1e9) <= 1.0:
                far = [f for f in foes if _d(f.pos, u.pos) >= 10.0]     # escape: trade places with an enemy far away
                if far:
                    pick = max(far, key=lambda f: (round(_d(f.pos, u.pos), 3), f.sym))
            elif sum(1 for m in mates if _d(m.pos, u.pos) <= 8.0) >= 2:  # engage: drop an enemy back-liner in his team
                backs = [f for f in foes if w.heroes_data.get(f.name, {}).get("role") in BACK_ROLES
                         and _d(f.pos, u.pos) >= 8.0]
                if backs:
                    pick = min(backs, key=lambda f: (round(f.hp / f.max_hp, 4), f.sym))
            if pick is not None and w.order_cast(u.uid, i, target=pick.uid):
                self._job_note(u, a, "Engage")
        for i, a in enumerate(u.kit or []):                 # Puck (PICK, Dec 13)
            if a["kind"] not in ("shelter", "kinship", "respite") or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            foes_all = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team]
            mates = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team]
            if a["kind"] == "shelter":                       # dash to an ally Hero under attack and shield you both
                hurt = [m for m in mates if m is not u and _d(m.pos, u.pos) <= stat(a, "range", t)
                        and w.t - max(m.hero_hits.values(), default=-1e9) <= 1.0 and m.hp < SHELTER_HURT * m.max_hp
                        and not w.grounded(u)]
                if hurt:
                    m = min(hurt, key=lambda x: (round(x.hp / x.max_hp, 4), x.sym))
                    if w.order_cast(u.uid, i, target=m.uid):
                        self._job_note(u, a, "Peel")
            elif a["kind"] == "kinship":                     # keep a bond on the carry: Marksman, then Caster, nearest
                bonded = {b["on"] for b in getattr(w, "bonds", []) if b["owner"] == u.uid and w.t < b["until"]}
                if len(bonded) >= int(stat(a, "bonds", t)):
                    continue
                order = {"Marksman": 0, "Caster": 1}
                cands = [m for m in mates if m is not u and m.uid not in bonded and _d(m.pos, u.pos) <= stat(a, "range", t)]
                if cands:
                    m = min(cands, key=lambda x: (order.get(w.heroes_data.get(x.name, {}).get("role"), 2),
                                                  round(_d(x.pos, u.pos), 3), x.sym))
                    if w.order_cast(u.uid, i, target=m.uid):
                        self._job_note(u, a, "Team buff")
            else:                                            # Respite: 2+ allies held, or 1 held and 2+ enemies in range
                r = stat(a, "radius", t)
                near = [m for m in mates if _d(m.pos, u.pos) <= r]
                held = [m for m in near if self._hard_cc_left(m) > 0 or any(
                    s_[2] in w.units and w.units[s_[2]].team != u.team for s_ in w._st(m, "slow"))]
                foes = [f for f in foes_all if _d(f.pos, u.pos) <= r]
                fs = self.state.get(u.uid, {}).get("fight")
                called = bool(fs) and fs.get("call") == "fight"
                # Dan, Dec 13: use it efficiently, not only on the ideal case (PICK): in a called fight, one held ally
                # or 2+ enemy Heroes in range is enough; and don't waste it when Puck is under 40% with a foe in range
                if len(held) >= 2 or (held and len(foes) >= AREA_MIN) or \
                        (called and (held or len(foes) >= AREA_MIN)) or (foes and u.hp < 0.40 * u.max_hp):
                    if w.order_cast(u.uid, i):
                        self._job_note(u, a, "Area")
        vs = getattr(u, "vessel", None)                      # Inner Vessel used as a dodge: come out once it has passed
        if vs and not vs["done"] and vs.get("out_at") is not None and w.t + 1e-9 >= vs["out_at"]:
            w.order_cast(u.uid, vs["slot"], recast=True)
        for i, a in enumerate(u.kit or []):                 # Bluffstone's Inner Vessel (Dan, Dec 13)
            if a["kind"] != "vessel" or not self._ready(u, i) or getattr(u, "cast", None) or w.untouchable(u):
                continue
            foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team]
            close = [f for f in foes if _d(f.pos, u.pos) <= 6.0]
            hit_now = w.t - max(u.hero_hits.values(), default=-1e9) <= 1.0
            if u.hp < 0.40 * u.max_hp and (len(close) >= 2 or (hit_now and close)):
                if w.order_cast(u.uid, i):                   # dived on: stay in for the full time
                    self._job_note(u, a, "Self-defence")
                continue
            for f in foes:                                   # dodge one ability aimed at him: in, then straight out
                c = getattr(f, "cast", None)
                if not c or _d(f.pos, u.pos) > 20.0 or f.kit[c["slot"]]["kind"] in NO_DMG_KINDS_J:
                    continue
                aimed = c.get("target") == u.uid or (c.get("point") is not None and _d(c["point"], u.pos) <= 3.0)
                lead = c["fire_at"] - w.t
                if aimed and 0.25 - 1e-9 <= lead <= 0.6 and w.order_cast(u.uid, i):
                    u.vessel_dodge = {"out_at": round(c["fire_at"] + VESSEL_DODGE_OUT, 6)}
                    self._job_note(u, a, "Self-defence")
                    break
        for i, a in enumerate(u.kit or []):                 # Bluffstone's Deep Wish (PICK, Dec 13)
            if a["kind"] != "wish" or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            foes_all = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team]
            low = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team
                   and _d(m.pos, u.pos) <= stat(a, "range", t) and m.hp < 0.35 * m.max_hp
                   and any(_d(f.pos, m.pos) <= 8.0 for f in foes_all)]          # an ally (or himself) about to die
            if low:
                m = min(low, key=lambda x: (round(x.hp / x.max_hp, 4), x.sym))
                if w.order_cast(u.uid, i, point=m.pos):
                    self._job_note(u, a, "Team buff")
        self._ally_wall(u, w)                                # Kairon's Wet Paint for his team (1.3, Dan, Dec 31)
        for i, a in enumerate(u.kit or []):                 # Kairon's Portrait Paint (PICK, Dec 13)
            if a["kind"] != "portrait" or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t, r = u.ab[i]["tier"], stat(a, "range", u.ab[i]["tier"])
            heroes = [h for h in w.units.values() if h.kind == "hero" and h.alive and h is not u and _d(h.pos, u.pos) <= r]
            foes_all = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team]
            save = [m for m in heroes if m.team == u.team and m.hp < 0.40 * m.max_hp
                    and any(_d(f.pos, m.pos) <= 8.0 for f in foes_all)]          # save: a low ally under attack
            save = save or [m for m in heroes if m.team == u.team and m.hp < PORTRAIT_HURT * m.max_hp
                            and w.t - max(m.hero_hits.values(), default=-1e9) <= 1.5]  # 1.3: or one being hit now
            busy = any(m.kind == "hero" and m.alive and m.team == u.team and m is not u and _d(m.pos, u.pos) <= r + 4.0
                       and w.t - max(m.hero_hits.values(), default=-1e9) <= 2.0 for m in w.units.values())
            if busy and not save:
                continue                                   # 1.3 (Dan): a teammate is in a fight, so it's kept for them
            seen = [f for f in heroes if f.team != u.team and w.sees(u.team, f)]
            prey = [f for f in seen if f.hp < 0.50 * f.max_hp]
            # 1.3 (Dan, Dec 31): no more painting an isolated enemy at any health; it's for teammates first
            pick, job = None, None
            if save:
                pick, job = min(save, key=lambda m: (round(m.hp / m.max_hp, 4), m.sym)), "Team buff"
            elif prey:
                pick, job = min(prey, key=lambda f: (round(f.hp / f.max_hp, 4), f.sym)), "Lock-down"
            if pick is not None and w.order_cast(u.uid, i, target=pick.uid):
                self._job_note(u, a, job)

    def _qadir_upkeep(self, u):
        """Qadir (PICKs, Dec 13). Starlit Chalice: when a hard crowd control or 2+ debuffs are on him, or he is under
        35% with an enemy Hero within 12 m. Celestial Blessing: Chalice-empowered when the Chalice is ready and he
        is under 30% with an enemy Hero close; Stars-empowered when Shooting Stars is ready and an enemy Hero within
        its range is under 40% or 2+ enemy Heroes stand within 6 m of each other in range."""
        w = self.w
        kinds = [a["kind"] for a in (u.kit or [])]
        if "chalice" not in kinds or getattr(u, "cast", None):
            return
        ic, ib, i_s = kinds.index("chalice"), kinds.index("blessing"), kinds.index("stars")
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        close = any(_d(f.pos, u.pos) <= 12.0 for f in foes)
        hard = any(w._st(u, k) and any(s_[2] != u.uid for s_ in w._st(u, k)) for k in HARD_CC + ("silence", "taunt"))
        debuffs = sum(1 for k in ("slow", "weaken", "shred", "heal_cut", "disarm", "as_slow") if w._st(u, k))
        if self._ready(u, ib) and u.ab[ib]["unlocked"] and getattr(u, "blessing", None) is None:
            if self._ready(u, ic) and u.hp < 0.30 * u.max_hp and close:
                w.order_cast(u.uid, ib)
            elif self._ready(u, i_s) and u.ab[i_s]["unlocked"]:
                r = stat(u.kit[i_s], "range", u.ab[i_s]["tier"])
                inr = [f for f in foes if _d(f.pos, u.pos) <= r]
                if any(f.hp < 0.40 * f.max_hp for f in inr) or \
                        any(sum(1 for g in inr if _d(g.pos, f.pos) <= 6.0) >= 2 for f in inr):
                    w.order_cast(u.uid, ib)
        ib2 = kinds.index("breath")                        # Starfire Breath as waveclear (Dan, Dec 13; PICK numbers):
        if u.ab[ib2]["unlocked"] and self._ready(u, ib2) and not getattr(u, "channel", None) and \
                not getattr(u, "cast", None) and not any(_d(f.pos, u.pos) <= 15.0 for f in foes) and \
                self.lanes.get(u.uid) != "jungle":   # 3+ enemy minions within 14 m, no Hero within 15 m
            mins = [m for m in w.units.values() if m.kind == "trooper" and m.alive and m.team != u.team
                    and m.progress >= 0 and _d(m.pos, u.pos) <= 14.0]
            if len(mins) >= 3:
                cx = (sum(m.pos[0] for m in mins) / len(mins), sum(m.pos[1] for m in mins) / len(mins))
                u.breath_wave = True
                if w.order_cast(u.uid, ib2, point=cx):
                    self._job_note(u, u.kit[ib2], "Waveclear")
                else:
                    u.breath_wave = False
        if self._ready(u, ic) and u.ab[ic]["unlocked"] and (hard or debuffs >= 2 or (u.hp < 0.35 * u.max_hp and close)):
            if w.order_cast(u.uid, ic):
                self._job_note(u, u.kit[ic], "Self-defence")

    def _dorla_upkeep(self, u):
        """Infestation (PICK, Dec 13): burst when 2+ Infested enemy Heroes are within reach, or one would die to it,
        or 1+ Infested enemy and 2+ Infested allies under 60% are within reach."""
        w = self.w
        for i, a in enumerate(u.kit or []):
            if a["kind"] != "infestation" or not self._ready(u, i) or not u.ab[i]["unlocked"] or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            R = stat(a, "reach", t)
            inf = [h for h in w.units.values() if h.kind == "hero" and h.alive and _d(h.pos, u.pos) <= R
                   and w.infested_by(h, u)]
            foes = [h for h in inf if h.team != u.team]
            hurt = [h for h in inf if h.team == u.team and h.hp < 0.6 * h.max_hp]
            dmg = stat(a, "damage", t) + stat(a, "sd", t) * w.spirit(u)
            kill = any(dmg * (1 - w.resist(f, "sd", src=u)) >= f.hp for f in foes)
            st = self.state.get(u.uid, {}).get("fight")
            called = bool(st) and st.get("call") == "fight"
            if len(foes) >= 2 or kill or (foes and len(hurt) >= 2) or (foes and called) or \
                    (foes and u.hp < 0.40 * u.max_hp):            # Dan, Dec 13: use it efficiently, not only on 2+
                if w.order_cast(u.uid, i):
                    self._job_note(u, a, "Burst")

    def _wickward_upkeep(self, u):
        """Eldritch Cannon (PICK, Dec 13): at any seen enemy Hero within its range (Dan, Dec 17: 30 m) it would kill (the shot's damage after
        resists beats its health), aiming where it will be when the shot arrives (straight-line lead on its path);
        nearest first. Pepperbox: dropped between her and an enemy Hero diving within 6 m."""
        w = self.w
        for i, a in enumerate(u.kit or []):
            if not u.ab[i]["unlocked"] or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            if a["kind"] == "cannon":
                dmg = stat(a, "damage", t) + stat(a, "ad", t) * u.damage
                foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                        and w.sees(u.team, f) and dmg * (1 - w.resist(f, "ad", src=u)) >= f.hp
                        and _d(f.pos, u.pos) <= stat(a, "range", t)]   # Dan, Dec 17: within its 30 m range
                if foes:
                    f = min(foes, key=lambda f: (round(_d(f.pos, u.pos), 3), f.sym))
                    eta = stat(a, "cast", t) + _d(f.pos, u.pos) / stat(a, "speed", t)
                    aim = f.pos
                    if f.path and f.wp < len(f.path):
                        nxt = f.path[f.wp]
                        L = _d(nxt, f.pos) or 1.0
                        go = min(L, w.eff_speed(f) * eta)
                        aim = (f.pos[0] + (nxt[0] - f.pos[0]) * go / L, f.pos[1] + (nxt[1] - f.pos[1]) * go / L)
                    if w.order_cast(u.uid, i, point=aim):
                        self._job_note(u, a, "Finisher")
            elif a["kind"] == "turret":
                divers = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                          and w.sees(u.team, f) and _d(f.pos, u.pos) <= 6.0]
                if divers:
                    f = min(divers, key=lambda f: (round(_d(f.pos, u.pos), 3), f.sym))
                    mid = ((u.pos[0] + f.pos[0]) / 2, (u.pos[1] + f.pos[1]) / 2)
                    if w.order_cast(u.uid, i, point=mid):
                        self._job_note(u, a, "Self-defence")

    def _elowen_upkeep(self, u):
        """Elowen (PICKs, Dec 15). Backing Choir on a minion: with 2+ charges and no allied Hero fighting near her,
        the friendly trooper furthest up a wave in combat within range (fights take the ally-Hero rule above).
        Traveling Tune: out of combat walking somewhere more than 40 m away (back to lane, a roam).
        Magical Friends: 4+ enemy minions within 16 m and no seen enemy Hero within 12 m, or an allied structure
        within 20 m with enemy minions at it; summoned where she stands."""
        w = self.w
        if not u.alive or getattr(u, "cast", None) or w.stunned(u) or u.mode == "recall":
            return
        foes_h = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        for i, a in enumerate(u.kit or []):
            if not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t, k = u.ab[i]["tier"], a["kind"]
            if k == "choir" and u.ab[i]["charges"] >= 2:
                fighting = [m for m in w.units.values() if m.kind == "hero" and m.alive and m.team == u.team and
                            m.mode == "attack" and m.target in w.units and w.units[m.target].kind == "hero" and
                            _d(m.pos, u.pos) <= 30.0]
                if fighting:
                    continue
                mins = [m for m in w.units.values() if m.kind == "trooper" and m.alive and m.team == u.team and
                        (m.engaged or m.target is not None) and _d(m.pos, u.pos) <= stat(a, "range", t) and
                        not any(s_[3].get("from") == a["name"] for s_ in m.st.get("dmg_out", []))]
                if mins:
                    pick = max(mins, key=lambda m: (round(m.progress, 3), m.sym))
                    if w.order_cast(u.uid, i, target=pick.uid):
                        self._job_note(u, a, "Team buff")
            elif k == "tune" and u.mode in ("move", "attack_move", "lane_walk", "walk", "return") and u.path and \
                    _d(u.pos, u.path[-1]) > 40.0 and w.t - max([u.hit_hero_at] + list(u.hero_hits.values())) >= 3.0:
                if w.order_cast(u.uid, i):
                    self._job_note(u, a, "Escape")
            elif k == "nymphs":
                if any(_d(f.pos, u.pos) <= 12.0 for f in foes_h):
                    continue
                enemy_min = [m for m in w.units.values() if m.kind == "trooper" and m.alive and m.team != u.team]
                near = sum(1 for m in enemy_min if _d(m.pos, u.pos) <= 16.0)
                sieged = any(s_.kind == "structure" and s_.alive and s_.team == u.team and _d(s_.pos, u.pos) <= 20.0 and
                             any(_d(m.pos, s_.pos) <= 12.0 for m in enemy_min) for s_ in w.units.values())
                if near >= 4 or sieged:
                    if w.order_cast(u.uid, i, point=u.pos):
                        self._job_note(u, a, "Waveclear")

    def _zhari_upkeep(self, u):
        """Boarding Swing (PICKs, Dec 15). She hooks when a seen enemy Hero is within 16 m, she is above 40% health
        and the move is ready: of 32 hook directions, the swing (either way round) whose path keeps that Hero inside
        her 11.5 m shot range for the most shot times, needing at least SWING_MIN_SHOTS (2; Dan, Dec 15: was 3), and that doesn't end inside an enemy
        tower's reach. She starts the swing at once, the way she planned it. She dismounts (after 0.5 s) once the
        swing starts carrying her away from the Hero, jumping toward it but stopping at 8 m from it."""
        w = self.w
        if not u.alive:
            return
        sw = getattr(u, "swing", None)
        if sw:
            plan = getattr(u, "swing_ai", None) or {}
            tgt = w.units.get(plan.get("target"))
            if sw["stage"] == "prep":
                if tgt is not None and plan.get("point"):
                    w.order_cast(u.uid, sw["slot"], recast=True, point=plan["point"])
            elif sw["stage"] == "swing" and tgt is not None and tgt.alive:
                d = _d(u.pos, tgt.pos)
                last = sw.get("ai_last")
                sw["ai_last"] = d
                if last is not None and d > last + 1e-6 and w.t + 1e-9 >= sw["t0"] + stat(sw["a"], "dismount_after", sw["tier"]):
                    L = max(0.0, min(stat(sw["a"], "dismount", sw["tier"]), d - 8.0))
                    pt = (u.pos[0] + (tgt.pos[0] - u.pos[0]) / (d or 1.0) * L,
                          u.pos[1] + (tgt.pos[1] - u.pos[1]) / (d or 1.0) * L)
                    w.order_cast(u.uid, sw["slot"], recast=True, point=pt)
            return
        if getattr(u, "cast", None) or w.stunned(u) or u.mode == "recall" or u.hp < 0.40 * u.max_hp:
            return
        for i, a in enumerate(u.kit or []):
            if a["kind"] != "swing" or not self._ready(u, i):
                continue
            t = u.ab[i]["tier"]
            foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)
                    and _d(f.pos, u.pos) <= 16.0]
            if not foes:
                return
            tgt = min(foes, key=lambda f: (_d(f.pos, u.pos), f.sym))
            why = {}
            plan = self._swing_plan(u, a, t, tgt, why)
            tally = w.__dict__.setdefault("swing_why", {})               # measures only (hero check tool)
            k = "planned" if plan else "no hook point" if not why.get("anchor") else \
                "enough shots but ends at enemy tower" if why.get("tower") else "too few shots"
            tally[k] = tally.get(k, 0) + 1
            if plan and w.order_cast(u.uid, i, point=plan["aim"]):
                self._job_note(u, a, "Engage")
                u.swing_ai = {"target": tgt.uid, "point": plan["point"]}     # read once the hook lands
            return

    def _swing_plan(self, u, a, t, tgt, why=None):
        import math
        w = self.w
        R, speed, T = stat(a, "hook_range", t), stat(a, "speed", t), stat(a, "swing_time", t)
        shot_R, every = stat(a, "shot_range", t), stat(a, "shot_every", t)
        towers = [s for s in w.units.values() if s.kind == "structure" and s.alive and s.team != u.team]
        best = None
        for k in range(32):
            ang = 2 * math.pi * k / 32
            d = (math.cos(ang), math.sin(ang))
            pivot, _ = w.swing_anchor(u, d, R)
            if pivot is None:
                continue
            if why is not None:
                why["anchor"] = True
            rel = (u.pos[0] - pivot[0], u.pos[1] - pivot[1])
            r = max(3.0, math.hypot(*rel))
            a0 = math.atan2(rel[1], rel[0])
            for sense in (1, -1):
                pos, shots, n, nxt_shot = u.pos, 0, int(round(T / 0.1)), every
                for j in range(1, n + 1):
                    th = a0 + sense * speed * 0.1 * j / r
                    nxt = (pivot[0] + math.cos(th) * r, pivot[1] + math.sin(th) * r)
                    to, wall = w._clip(pos, nxt)
                    if wall:
                        break
                    pos = nxt
                    if j * 0.1 + 1e-9 >= nxt_shot:                 # shots as the engine fires them
                        nxt_shot += every
                        if _d(pos, tgt.pos) <= shot_R and w._los(pos, tgt.pos):
                            shots += 1
                    if _d(pos, tgt.pos) <= 1.0:
                        break
                from .world import STRUCT_RANGE, STRUCT_RADIUS
                if any(_d(pos, s.pos) <= STRUCT_RANGE + STRUCT_RADIUS for s in towers):
                    if why is not None and shots >= SWING_MIN_SHOTS:
                        why["tower"] = True
                    continue
                if why is not None and shots < 3:
                    why["short"] = True
                if shots >= SWING_MIN_SHOTS and (best is None or shots > best[0]):
                    tang = (-rel[1] * sense, rel[0] * sense)
                    best = (shots, {"aim": (u.pos[0] + d[0] * R, u.pos[1] + d[1] * R),
                                    "point": (u.pos[0] + tang[0], u.pos[1] + tang[1])})
        return best[1] if best else None

    def _powder_upkeep(self, u):
        """Hester's Hardening Powder (1.3, Dan, Dec 30: it had no rule and was only ever thrown at enemies): the spot
        that covers the most allies an enemy Hero is hitting, then the most enemy Heroes caught in the cloud."""
        w = self.w
        for i, a in enumerate(u.kit or []):
            if a["kind"] != "powder" or not self._ready(u, i) or getattr(u, "cast", None):
                continue
            t = u.ab[i]["tier"]
            r, reach = stat(a, "radius", t), stat(a, "range", t)
            heroes = [h for h in w.units.values() if h.kind == "hero" and h.alive]
            foes = [f for f in heroes if f.team != u.team and w.sees(u.team, f)]
            hit = [m for m in heroes if m.team == u.team and _d(m.pos, u.pos) <= reach and m.hp < SHELTER_HURT * m.max_hp
                   and w.t - max(m.hero_hits.values(), default=-1e9) <= 1.0]
            if not hit:
                continue
            m = max(hit, key=lambda m: (sum(_d(x.pos, m.pos) <= r for x in hit), sum(_d(f.pos, m.pos) <= r for f in foes),
                                        -round(m.hp / m.max_hp, 4), m.sym))
            if w.order_cast(u.uid, i, point=m.pos):
                self._job_note(u, a, "Team buff")

    def _ally_wall(self, u, w):
        """Wet Paint for his own team (1.3, Dan, Dec 31): allied Heroes who walk through get resists and regen. Painted
        across the way teammates are walking when 2+ of them, or one an enemy Hero is hitting, will cross it in the
        next 1.5 s, with an enemy Hero within 20 m; the spot most of them cross, enemies as the tie-break (PICKs)."""
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "paint_wall"), None)
        if i is None or not self._ready(u, i) or getattr(u, "cast", None) or not u.alive or w.stunned(u):
            return
        from .geometry import segs_intersect
        from .world import DT
        a, t = u.kit[i], u.ab[i]["tier"]
        R, half, cast = stat(a, "range", t), stat(a, "length", t) / 2.0, stat(a, "cast", t)
        start, runs = getattr(w, "_start", {}), []
        for m in w.units.values():
            if m.kind != "hero" or not m.alive or _d(m.pos, u.pos) > R + 10.0 or m.uid not in start or \
                    (m.team != u.team and not w.sees(u.team, m)):
                continue
            v = ((m.pos[0] - start[m.uid][0]) / DT, (m.pos[1] - start[m.uid][1]) / DT)
            sp = (v[0] ** 2 + v[1] ** 2) ** 0.5
            if 1.0 <= sp <= 1.5 * w.eff_speed(m):
                runs.append((m, v, sp))
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        best = None
        for m, v, sp in runs:
            if m.team != u.team or m is u or not any(_d(f.pos, m.pos) <= 20.0 for f in foes):
                continue
            ahead = cast + 0.4
            pt = (m.pos[0] + v[0] * ahead, m.pos[1] + v[1] * ahead)
            L = _d(pt, u.pos)
            if L > R or L < 1.0:
                continue
            px, py = -(pt[1] - u.pos[1]) / L * half, (pt[0] - u.pos[0]) / L * half
            p0, p1 = (pt[0] - px, pt[1] - py), (pt[0] + px, pt[1] + py)
            cross = [x for x, xv, _ in runs if segs_intersect(
                (x.pos[0] + xv[0] * cast, x.pos[1] + xv[1] * cast), (x.pos[0] + xv[0] * 1.5, x.pos[1] + xv[1] * 1.5), p0, p1)]
            ours = [x for x in cross if x.team == u.team]
            hit = [x for x in ours if w.t - max(x.hero_hits.values(), default=-1e9) <= 1.5]
            if len(ours) >= 2 or hit:
                key = (len(ours), len(hit), len(cross))
                if best is None or key > best[0]:
                    best = (key, pt)
        if best and w.order_cast(u.uid, i, point=best[1]):
            self._job_note(u, a, "Team buff")

    def phase_attack(self, u, foes, fight):
        """Seira's Phase Shot as an attack (1.3, Dan, Dec 31: before, she only ever ran away with it). In a fight she
        blinks to the spot, of 16 directions, that is furthest from the enemy Heroes and from which the dart still
        hits one (it goes to the nearest enemy, minions included). When it would kill, always; otherwise only when
        clearly winning, like the other escapes used to engage. Never within PHASE_GAP of an enemy Hero (PICK)."""
        w = self.w
        i = next((k for k, a in enumerate(u.kit or []) if a["kind"] == "phase_shot"), None)
        if i is None or not self._ready(u, i) or getattr(u, "cast", None) or w.stunned(u) or w.grounded(u) or \
                w._has(u, "root") or w._has(u, "tethered") or (u.motion is not None and not u.motion.get("can_act")):
            return False
        if w.roll("phase_attack", u.name, int(w.t // JOB_WINDOW)) >= right_chance(u):
            return False
        a, t = u.kit[i], u.ab[i]["tier"]
        L, R, half = stat(a, "distance", t), stat(a, "strike", t), stat(a, "damage", t) / 2
        foes = [f for f in foes if f.alive and w.sees(u.team, f)]
        others = [v for v in w.units.values() if v.kind in ("trooper", "neutral") and v.alive and v.team != u.team
                  and _d(v.pos, u.pos) <= L + R]
        good, best = self._engage_worth_escape(u, fight), None
        for n in range(16):
            ang = n * math.pi / 8
            pt = (u.pos[0] + math.cos(ang) * L, u.pos[1] + math.sin(ang) * L)
            land, _ = w._clip(u.pos, pt)
            reach = [v for v in foes + others if _d(v.pos, land) <= R and not w.untouchable(v) and w._los(land, v.pos)]
            if not reach:
                continue
            v = min(reach, key=lambda x: (_d(x.pos, land), x.sym))
            gap = min(_d(f.pos, land) for f in foes)
            if v.kind != "hero" or gap < PHASE_GAP:
                continue
            dmg = (half + stat(a, "ad", t) * u.damage) * (1 - w.resist(v, "ad", src=u)) + \
                (half + stat(a, "sd", t) * w.spirit(u)) * (1 - w.resist(v, "sd", src=u))
            kill = dmg >= v.hp
            if (kill or good) and (best is None or (kill, round(gap, 3)) > best[0]):
                best = ((kill, round(gap, 3)), pt)
        if best and w.order_cast(u.uid, i, point=best[1]):
            self._job_note(u, a, "Finisher" if best[0][0] else "Poke")
            return True
        return False

    def _seira_upkeep(self, u):
        """Dimension Door (Dan, Dec 15: option C). Join a fight: an allied Hero's group has a fight call over 60 m
        from her, she has no enemy Hero seen within 25 m and is above 50% health (PICK) - she goes 6 m behind the
        middle of that group, on the side away from its target (PICK). Escape, only once damage can't interrupt
        the wait (T2+): under 30% health with a seen enemy Hero within 15 m, she goes to her base (PICK)."""
        w = self.w
        if not u.alive or getattr(u, "cast", None) or getattr(u, "door", None) or w.stunned(u) or u.mode == "recall":
            return
        for i, a in enumerate(u.kit or []):
            if a["kind"] != "door" or not self._ready(u, i):
                continue
            t = u.ab[i]["tier"]
            foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
            near = min((_d(f.pos, u.pos) for f in foes), default=1e9)
            if stat(a, "dmg_ok", t) and u.hp < 0.30 * u.max_hp and near <= 15.0:
                if w.order_cast(u.uid, i, point=u.base):
                    self._job_note(u, a, "Escape")
                return
            if near <= 25.0 or u.hp < 0.50 * u.max_hp:
                return
            groups = {}
            for m in w.units.values():
                if m.kind != "hero" or not m.alive or m.team != u.team or m is u:
                    continue
                fc = self.state.get(m.uid, {}).get("fight")
                if fc and fc.get("call") == "fight" and fc.get("target") in w.units:
                    groups.setdefault(fc["target"], []).append(m)
            best = None
            for tid, g in groups.items():
                c = (sum(m.pos[0] for m in g) / len(g), sum(m.pos[1] for m in g) / len(g))
                if _d(c, u.pos) <= 60.0:
                    continue
                if best is None or len(g) > len(best[1]):
                    best = (tid, g, c)
            if best is None:
                return
            tgt, c = w.units[best[0]], best[2]
            dx, dy = c[0] - tgt.pos[0], c[1] - tgt.pos[1]
            L = (dx * dx + dy * dy) ** 0.5 or 1.0
            pt = (c[0] + dx / L * 6.0, c[1] + dy / L * 6.0)
            if w.order_cast(u.uid, i, point=pt):
                self._job_note(u, a, "Engage")
            return

    def _nia_upkeep(self, u):
        """Nia (PICKs, Dec 15). Feathercarve: when the recall would hit a seen enemy Hero with 2+ feathers (leaping
        straight away from it), when she is under 35% with an enemy Hero within 10 m (an escape, feathers or not), or
        on a jungle camp when 3+ monsters would be hit. Night Flight (Dan, Dec 15: option B): toward her gank target
        when it is over 20 m away (she lands 8 m from it), and to her next camp when it is
        over 40 m away (her own, up; Dan, Dec 15: camp hops) - both in decide_jungle, via jungle_fly; here only the
        escape toward her base when under 30% with a seen enemy Hero within 12 m. Waning Crescent: after the first strike, the next one as soon as it is ready at
        the nearest seen enemy Hero in reach."""
        w = self.w
        if not u.alive or w.stunned(u) or u.mode == "recall" or getattr(u, "flight", None) or getattr(u, "cast", None):
            return
        foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        near = min(foes, key=lambda f: (_d(f.pos, u.pos), f.sym)) if foes else None
        for i, a in enumerate(u.kit or []):
            k, t = a["kind"], u.ab[i]["tier"]
            if k == "crescent" and getattr(u, "crescent", None):
                reach = [f for f in foes if _d(f.pos, u.pos) <= stat(a, "range", t)]
                if reach and w.t + 1e-9 >= u.crescent["next"]:
                    f = min(reach, key=lambda f: (f.hp, f.sym))
                    w.order_cast(u.uid, i, recast=True, point=f.pos)
                continue
            if not self._ready(u, i):
                continue
            if k == "carve":
                fs = [f for f in getattr(u, "feathers", []) if f["until"] > w.t + 1e-9]
                if near is not None and u.hp < 0.35 * u.max_hp and _d(near.pos, u.pos) <= 10.0:
                    if w.order_cast(u.uid, i, point=near.pos):
                        self._job_note(u, a, "Escape")
                    return
                if not fs:
                    continue
                best = None
                for f in foes + [m for m in w.units.values() if m.kind == "neutral" and m.alive and _d(m.pos, u.pos) <= 15.0]:
                    if _d(f.pos, u.pos) > 15.0:
                        continue
                    dv = (u.pos[0] - f.pos[0], u.pos[1] - f.pos[1])
                    L = (dv[0] ** 2 + dv[1] ** 2) ** 0.5 or 1.0
                    land = (u.pos[0] + dv[0] / L * stat(a, "leap", t), u.pos[1] + dv[1] / L * stat(a, "leap", t))
                    from .geometry import point_seg_dist
                    hero_hits = sum(1 for q in fs if f.kind == "hero" and point_seg_dist(f.pos, q["pos"], land) <= 1.0)
                    mons = sum(1 for m in w.units.values() if m.kind == "neutral" and m.alive and
                               any(point_seg_dist(m.pos, q["pos"], land) <= 1.0 for q in fs))
                    if hero_hits >= 2 or (f.kind == "neutral" and mons >= 3):
                        score = hero_hits * 10 + mons
                        if best is None or score > best[0]:
                            best = (score, f)
                if best and w.order_cast(u.uid, i, point=best[1].pos):
                    self._job_note(u, a, "Burst" if best[1].kind == "hero" else "Waveclear")
                    return
            elif k == "flight":                        # escape only here; ganks and camp hops: jungle_fly
                if near is not None and u.hp < 0.30 * u.max_hp and _d(near.pos, u.pos) <= 12.0:
                    if w.order_cast(u.uid, i, point=u.base):
                        self._job_note(u, a, "Escape")
                    return

    def jungle_fly(self, u, point, target=None, why="Engage"):
        """Night Flight in place of a walk the jungle AI has already decided on (Dec 15: the flights used to run as a
        rule of their own before the jungle AI, and jumped ahead of its low-health retreat and its shop recall).
        Called from decide_jungle at its two walks: to a gank target over 20 m away, and to its next camp (its own,
        up) over NIA_HOP m away. True if she took off."""
        w = self.w
        if getattr(u, "flight", None) or getattr(u, "cast", None):
            return False
        for i, a in enumerate(u.kit or []):
            if a["kind"] == "flight" and self._ready(u, i):
                if w.order_cast(u.uid, i, point=point, target=target):
                    self._job_note(u, a, why)
                    if why == "Hop":
                        w.event("camp_hop", name=u.name, team=u.team)
                    return True
        return False

    def _miyabi_upkeep(self, u):
        """Stillness (PICK, Dec 13): kneel when under 60% with no seen enemy Hero within 15 m; stand up early
        (forfeiting the refund) if an enemy Hero comes within 8 m."""
        w = self.w
        for i, a in enumerate(u.kit or []):
            if a["kind"] != "stillness" or not u.ab[i]["unlocked"]:
                continue
            foes = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
            ch = getattr(u, "channel", None)
            if ch and ch["name"] == a["name"]:
                if any(_d(f.pos, u.pos) <= 8.0 for f in foes):
                    w.order_cast(u.uid, i, recast=True)
                continue
            if self._ready(u, i) and not getattr(u, "cast", None) and u.hp < 0.60 * u.max_hp and \
                    not any(_d(f.pos, u.pos) <= 15.0 for f in foes) and u.mode != "recall":
                if w.order_cast(u.uid, i):
                    self._job_note(u, a, "Sustain")

