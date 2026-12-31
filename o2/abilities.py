"""Phase 4: abilities. A mixin used by World.

Shared machinery: damage types (AD / SD / pure), percentage resists that multiply together and shreds that
subtract (Dan, Dec 9), crowd control (stun, root, disarm, slow, knock-up, knockback, pull, unstoppable),
barriers, buffs, bleeds, lifesteal, cones, projectiles, delayed blasts, dashes and leaps, tethers, traps,
auras, channels, charges, and League-style ability points (one per level; basic abilities at levels 1-3,
the ultimate at 6, every other point buys the next tier).

Each of the 24 test-Hero abilities is one handler below, built only from that machinery.
"""
import math

from .geometry import dist
from .kits import KITS, stat, PROJECTILE_HIT_RADIUS, SPIRIT_PER_LEVEL, SKILL_ORDER

DT = 0.1
HARD_CC = ("stun", "root", "disarm", "knockup", "displace", "silence", "taunt", "ground", "fear")   # stats (Dec 14)
CC = ("stun", "root", "disarm", "slow", "knockup", "displace", "shred", "amp", "bleed",
      "silence", "taunt", "ground", "nearsight", "as_slow", "fear")           # phase 1 statuses (Dec 13); fear Dec 15
# Debuffs a full dispel removes when an enemy put them on and they didn't come from an ultimate (Hero Roster conventions:
# "Full dispel removes all non-ultimate debuffs (crowd control, slows, damage over time, resist shreds)").
DEBUFFS = ("stun", "root", "disarm", "slow", "knockup", "tethered", "leash", "shred", "amp", "weaken", "heal_cut",
           "silence", "taunt", "ground", "nearsight", "as_slow", "fear")     # fear: groundwork (Dec 15)
MOVEMENT_KINDS = ("leap_slam", "launch", "kick", "ink", "roll", "vanish", "strike", "shelter", "headlong", "vault",
                  "soulrend", "draw", "kickback", "flicker", "swing", "phase_shot", "door", "carve", "flight",
                  "wingbeat", "sky_dive")        # abilities a root or tether blocks
ULT_LEVEL = 6
ULT_STEPS = (6, 9, 12, 15)          # ultimate: unlock, T1, T2, T3 (Dan, Dec 9)
TIER_GATE = {1: 1, 2: 4, 3: 7}      # a basic ability's tier needs at least this level (Dan, Dec 9)
NOT_TARGETS = ("structure", "trap")                            # abilities don't hit structures or traps

# ---- dodging and skills (Dan, Dec 9) ----
SKILLS = ("last_hit", "aim", "dodge", "fighting", "positioning")
BODY = 0.5                    # m: a Hero's half-width, added to how far it must move to leave a hit area
DODGE_EVEN = 0.6              # PLACEHOLDER: skill factor when Dodging equals the caster's Aim
DODGE_SLOPE = 0.6             # PLACEHOLDER: skill factor change across the whole 45-98 range
SKILL_GAP = __import__("os").environ.get("O2_SKILL_GAP", "") not in ("", "0")   # Dec 21 test switch (Claude's picks):
if SKILL_GAP:                                                                     # Dodging vs Aim counts for more
    DODGE_SLOPE = 0.93
KICK_DODGE_NEED = 2.0         # PLACEHOLDER: m to step out of Harsh Discipline during its wind-up
ABILITY_NAME = {"net": "Detain", "bolt": "Anchor Bolt", "orb": "Broadside Blast"}


def skill(u, name):
    """A Hero's skill (45-98 scale); 75 for anything without skills."""
    sk = getattr(u, "skills", None)
    return sk.get(name, 75) if sk else 75


def _norm(v):
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n) if n > 1e-9 else (0.0, 1.0)


def _add(p, v, s=1.0):
    return (p[0] + v[0] * s, p[1] + v[1] * s)


def in_cone(o, d, p, length, half_angle=None, far_width=None):
    """Is p inside a cone from o pointing along unit vector d? Either an angle cone or a cone that is
    `far_width` wide at its far end."""
    v = (p[0] - o[0], p[1] - o[1])
    along = v[0] * d[0] + v[1] * d[1]
    if along < -1e-9 or along > length + 1e-9:
        return False
    lat = abs(v[0] * d[1] - v[1] * d[0])
    if half_angle is not None:
        return lat <= max(0.0, along) * math.tan(math.radians(half_angle)) + 1e-9 or math.hypot(*v) < 0.5
    return lat <= (far_width / 2.0) * (along / length) + 1e-9 or math.hypot(*v) < 0.5


def _soft():
    """O2_SOFT_HITS: heals and barriers shrink with Hero damage, so sustain gains nothing (Dan, Dec 23)."""
    from . import world
    return world.SOFT_HITS


class AbilityMixin:
    # =============== set-up ===============
    def _init_kit(self, u):
        kit = KITS.get(u.name)
        u.kit = kit
        u.ab = []
        if not kit:
            return
        for i, a in enumerate(kit):
            maxc = stat(a, "charges", 0) if "charges" in a else 1
            u.ab.append({"unlocked": False, "tier": 0, "cd_until": 0.0, "charges": maxc, "recharge_at": None})
        u.points_spent = 0
        u.manual_points = False
        from .kits_o2 import FOOT_KITS_O2
        if u.name in FOOT_KITS_O2:
            self.mount_init(u)                                          # Flynn's mount (Dec 16)
        if any(a["kind"] == "kindle" for a in kit):
            u.heat, u.heat_at = 0.0, -1e9                           # Ghasha's Heat meter
        self._spend_points(u)

    def spirit(self, u):
        if u.kind != "hero":
            return 0.0
        return (SPIRIT_PER_LEVEL * (u.level - 1) + self.item_total(u, "spirit")) * (1 + self.perm_bonus(u, "spell")
                                                                                + sum(s[0] for s in self._st(u, "sd_pct")))

    def set_kit(self, u, tiers):
        """Tests and scripts: set every ability directly. tiers: list of 4 values, None = locked, 0-3 = tier."""
        u.manual_points = True
        for i, t in enumerate(tiers):
            ab = u.ab[i]
            ab["unlocked"] = t is not None
            ab["tier"] = t or 0
            a = u.kit[i]
            if "charges" in a:
                ab["charges"] = stat(a, "charges", ab["tier"])

    def _spend_points(self, u):
        """Dan, Dec 9 (replaces lowest-tier-first): one point per level. Levels 1-3 unlock the three basic
        abilities in skill-order order; the ultimate unlocks at 6 and always takes T1/T2/T3 at 9/12/15; every
        other point raises the first basic ability in the character's skill order that may go up (T2 needs
        level 4, T3 level 7). Everything is maxed at 16."""
        if not u.ab or u.manual_points:
            return
        order = getattr(u, "skill_order", None) or SKILL_ORDER.get(u.name, [0, 1, 2])   # a second position's order
        while u.points_spent < u.level:
            u.points_spent += 1
            lv = u.points_spent
            if lv in ULT_STEPS:
                if lv == ULT_STEPS[0]:
                    self._unlock(u, 3)
                else:
                    self._raise(u, 3)
                continue
            locked = [i for i in order if not u.ab[i]["unlocked"]]
            if locked:
                self._unlock(u, locked[0])
                continue
            for i in order:
                nxt = u.ab[i]["tier"] + 1
                if nxt <= 3 and lv >= TIER_GATE[nxt]:
                    self._raise(u, i)
                    break

    def _raise(self, u, i):
        u.ab[i]["tier"] += 1
        a = u.kit[i]
        if "charges" in a:
            new = stat(a, "charges", u.ab[i]["tier"])
            u.ab[i]["charges"] += new - stat(a, "charges", u.ab[i]["tier"] - 1)
        self.event("ability_tier", name=u.name, team=u.team, ability=u.kit[i]["name"], tier=u.ab[i]["tier"])

    def _unlock(self, u, i):
        u.ab[i]["unlocked"] = True
        self.event("ability_unlock", name=u.name, team=u.team, ability=u.kit[i]["name"])

    # =============== statuses ===============
    def _st(self, u, kind):
        return [s for s in u.st.get(kind, ()) if s[1] > self.t + 1e-9]

    def _has(self, u, kind):
        return bool(self._st(u, kind))

    def add_status(self, u, kind, value, dur, src=None, extra=None):
        u.st.setdefault(kind, []).append((value, round(self.t + dur, 6), src.uid if src else None, extra or {}))

    def cleanup_status(self, u):
        for k in list(u.st):
            u.st[k] = [s for s in u.st[k] if s[1] > self.t + 1e-9]

    def unstoppable(self, u):
        return self._has(u, "unstoppable")

    # ---- phase 1 shared statuses (Dan, Dec 13; Ability Build Plan) ----
    def passive(self, u, key):
        """A Hero passive's number (kits_o2.PASSIVES_O2), 0 when it has none."""
        from .kits_o2 import PASSIVES_O2
        return PASSIVES_O2.get(getattr(u, "name", None), {}).get(key, 0.0)

    def ability_stat(self, u, key):
        """A number from the first ability in the kit that has `key`, at its tier; 0 while that ability is locked or for
        a Hero without it. Dan, Dec 18: no Hero has a passive of its own, so former passives live in an ability -
        Torvar's Rage (rage_as / rage_heal) in Whirling Axe, Hildy's resist bonus (resist_bonus) in Shatter."""
        kit, ab = getattr(u, "kit", None), getattr(u, "ab", None)
        if not kit or not ab:
            return 0.0
        for i, a in enumerate(kit):
            if key in a and i < len(ab) and ab[i].get("unlocked"):
                return stat(a, key, ab[i]["tier"])
        return 0.0

    def rage(self, u):
        """Torvar's Rage (Roster): the percent of max health he has lost, plus Frenzy, up to 100; Warpath's floor 50.
        Only while the ability Rage is part of (Whirling Axe) is learned."""
        if not self.ability_stat(u, "rage_as") or not u.max_hp:
            return 0.0
        r = 100.0 * (1 - u.hp / u.max_hp) + sum(s[0] for s in self._st(u, "frenzy"))
        wp = self._st(u, "warpath")
        if wp:
            r = max(r, wp[0][3].get("floor", 0.0))
        return max(0.0, min(100.0, r))

    def silenced(self, u):
        """Silence: can't cast abilities; can still walk, attack and use items."""
        return self._has(u, "silence")

    def grounded(self, u):
        """Grounding: can walk and cast, but no dashes, blinks or leaps (movement abilities and Blink)."""
        return self._has(u, "ground")

    def nearsighted(self, u):
        """Nearsight: sees and targets nothing beyond its own basic attack range."""
        return self._has(u, "nearsight")

    def feared(self, u):
        """Fear (Flynn's Corral Herd, Dec 16): can't attack or cast; walks the way the fear sends it."""
        return self._has(u, "fear")

    def fear_dir(self, u):
        live = [s for s in self._st(u, "fear")]
        return live[-1][3].get("dir", u.facing) if live else u.facing

    def taunter(self, u):
        """Taunt: forced to basic-attack the taunter (walking to it) and can't cast. The newest taunt wins."""
        live = [s for s in self._st(u, "taunt") if s[2] in self.units and self.units[s[2]].alive]
        return self.units[max(live, key=lambda s: s[1])[2]] if live else None

    def cant_die(self, u):
        return self._has(u, "no_die")

    def floor_hp(self, u):
        """Can't die: health can't drop below 1 while the status lasts. Returns True if it saved the unit."""
        if u.hp < 1.0 and getattr(u, "mount", None) and u.mount["on"]:
            self.dismount(u)                                           # Flynn: Marcy breaks, he lands on foot
            return True
        if u.hp < 1.0 and self.cant_die(u):
            u.hp = 1.0
            return True
        if u.hp < 1.0 and u.kind == "hero" and self.flamewake(u):
            return True                                                # Ghasha's Flamewake
        return False

    def full_dispel(self, u):
        """Removes every non-ultimate debuff an enemy put on u: crowd control, slows, weakens, shreds, healing cuts,
        damage over time and bleeds (Hero Roster conventions). Debuffs from ultimates stay."""
        def keep(s):
            src = self.units.get(s[2])
            return (src is not None and src.team == u.team) or s[3].get("ult")
        for k in DEBUFFS:
            u.st[k] = [s_ for s_ in u.st.get(k, []) if keep(s_)]
        u.bleeds = [b for b in u.bleeds if b.get("ult")]
        u.dots = [d for d in getattr(u, "dots", []) if d.get("ult")]
        if u.motion and u.motion.get("forced"):
            u.motion = None
        self.event("dispel", name=u.name, team=u.team)

    def stunned(self, u):
        return self._has(u, "stun") or self._has(u, "knockup") or (u.motion and u.motion.get("forced"))

    def can_move(self, u):
        if self.untouchable(u):
            return False
        if self.stunned(u) or self._has(u, "root") or u.motion is not None or getattr(u, "door", None) \
                or getattr(u, "flight", None):
            return False                                   # Dimension Door: she stands still; Night Flight moves her
        c = getattr(u, "cast", None)
        return not (c and c.get("roots"))

    def can_attack(self, u):
        if self.untouchable(u) or self._has(u, "typhoon") or getattr(u, "door", None) or getattr(u, "flight", None):
            return False
        if self.stunned(u) or self._has(u, "disarm"):
            return False
        if u.motion is not None and not u.motion.get("can_act"):
            return False
        c = getattr(u, "cast", None)
        if c and c.get("roots"):
            return False
        if getattr(u, "storm", None):
            return False                                       # Vyx: no basic attacks while Perfect Storm fires
        ch = getattr(u, "channel", None)
        return not (ch and ch.get("no_attack"))

    def eff_speed(self, u):
        base = u.speed
        flat = sum(s[0] for s in self._st(u, "move_flat")) + self.item_total(u, "move")
        pct = 0.0
        for v, until, _, ex in self._st(u, "move_pct"):
            if ex.get("decay"):
                t0, t1 = ex["decay"]
                v = v * max(0.0, (t1 - self.t) / (t1 - t0))
            pct += v
        slow = max([s[0] for s in self._st(u, "slow")] or [0.0])        # strongest slow only (League)
        if self._has(u, "no_slow") or self._has(u, "warpath"):
            slow = 0.0                                                 # Rally's planted banner
        pct += self.perm_bonus(u, "move")                              # Ascendant Form's permanent bonus
        if getattr(u, "tune", None):
            pct += self.tune_bonus(u)                                  # Elowen's Traveling Tune (Dec 15)
        if getattr(u, "side_hg", False):
            from .brain import SIDE_HG
            pct += SIDE_HG                                             # side-lane walk back from base (Dec 11 test)
        return max(0.0, (base + flat) * (1 + pct) * (1 - slow))

    def eff_attack_speed(self, u):
        slow = max([s[0] for s in self._st(u, "as_slow")] or [0.0])          # strongest only, like move slows
        stacks_rage = self.rage(u) * self.ability_stat(u, "rage_as") if getattr(u, "kind", None) == "hero" else 0.0
        tb = getattr(u, "trail", None)                                     # Thalia's Trailblazer stacks
        stacks = tb["n"] * tb["per"] if tb and tb["until"] > self.t + 1e-9 else 0.0
        alone = self.talon_as(u) if getattr(u, "kind", None) == "hero" and getattr(u, "ab", None) else 0.0
        return u.attack_speed * (1 + sum(s[0] for s in self._st(u, "attack_speed")) + self.item_total(u, "attack_speed")
                                 + stacks + stacks_rage + alone) * (1 - slow)

    def eff_range(self, u):
        return u.range * (1 + sum(s[0] for s in self._st(u, "range_pct")) + self.item_total(u, "range")) + \
            sum(s[0] for s in self._st(u, "range_flat"))              # Vow Bind, Hailfire

    def tarrasque_resist(self, team):
        """Dan, Dec 9: the Tarrasque's resist depends on how many living Heroes of the attacking team are within
        20 m of it: 6 -> 0%, 5 -> 20%, 4 -> 40%, 3 or fewer -> 60%. Dead Heroes don't count."""
        from .world import TARRASQUE
        a = self.units.get(self.tarrasque["uid"]) if self.tarrasque["uid"] is not None else None
        if a is None:
            return TARRASQUE["resist_else"]
        n = sum(1 for h in self.units.values() if h.kind == "hero" and h.team == team and h.alive
                and dist(h.pos, a.pos) <= TARRASQUE["headcount_radius"] + 1e-9)
        return TARRASQUE["resist"].get(n, TARRASQUE["resist_else"])

    def resist(self, u, dtype, src_team=None, src=None):
        """Dan, Dec 9: percentage resists; different sources multiply together; shreds subtract after that
        and can take a target below 0%. src_team: the attacker's team (the Tarrasque's resist depends on it).
        src: the attacking unit; its penetration items (Stiletto etc.) ignore a share of the resist before shreds."""
        if dtype == "pure":
            return 0.0
        keep = 1.0
        if u.kind == "neutral" and u.role == "tarrasque" and src_team is not None:
            keep *= 1 - self.tarrasque_resist(src_team)
        if u.kind == "hero":                                           # O2 Heroes' base resists (a source)
            keep *= 1 - u.data.get(dtype + "_resist", 0.0)
            keep *= 1 - self.perm_bonus(u, dtype + "_resist")           # Ascendant Form's permanent bonus
        for _ in range(u.stacks if u.kind == "hero" else 0):          # Basilisk stack: +3% AD and SD each
            keep *= 1 - 0.03
        if u.kind == "hero" and getattr(u, "hide", None):            # Uma's Thick Hide (Dec 14)
            keep *= 1 - self.hide_resist(u)
        if u.kind == "hero" and getattr(u, "stoke", None):           # Crucible's Stoking Blaze (Dec 16)
            keep *= 1 - self.stoke_resist(u)
        for v, _, _, ex in self._st(u, "resist"):
            if ex.get("type") in (dtype, "both"):
                keep *= 1 - v
        for n in getattr(u, "items", ()):                              # each item is its own source
            from .items import ITEMS
            r = ITEMS[n].get(dtype + "_resist", 0.0)
            if r:
                keep *= 1 - r
        shred = sum(v for v, _, _, ex in self._st(u, "shred") if ex.get("type") in (dtype, "both"))
        pen = self.penetration(src, dtype) if src is not None else 0.0
        return (1 - keep) * (1 - pen) - shred

    # =============== damage, heals, cc queues ===============
    # ---------- dodging (Dan, Dec 9) ----------
    def dodge_chance(self, src, v, window, need):
        """Chance Hero v dodges a skillshot from src.
        room: could it get out? It moves eff_speed x window (0 when rooted, stunned, tethered or knocked about);
        it must move `need` m to leave the hit area. room = moved / (moved + need).
        skill: its Dodging against the caster's Aim, 0.6 when equal (PLACEHOLDER calibration)."""
        if not getattr(self, "dodging", True) or v is None or v.kind != "hero" or src is None or src.kind != "hero":
            return 0.0
        if not self.can_move(v) or self._has(v, "root") or self._has(v, "tethered") or v.motion is not None \
                or getattr(v, "cast", None) and v.cast.get("roots"):
            return 0.0
        moved = self.eff_speed(v) * max(0.0, window)
        need = max(0.2, need)
        room = moved / (moved + need) if moved > 0 else 0.0
        sk = max(0.05, min(0.95, DODGE_EVEN + (skill(v, "dodge") - skill(src, "aim")) / 53.0 * DODGE_SLOPE))
        if hasattr(self, "sight_factor"):
            sk *= self.sight_factor(v.team, src, window)     # seen coming x1.25, out of fog x0.75 (6c-2)
        return min(0.95, room * sk)

    def dodged(self, src, v, window, need, ability):
        p = self.dodge_chance(src, v, window, need)
        if p <= 0:
            return False
        if self.roll("dodge", src.name, v.name, ability, round(self.t, 1)) < p:
            self.event("dodge", name=v.name, team=v.team, ability=ability, by=src.name, chance=round(p, 3))
            return True
        return False

    def deal(self, src, tgt, amount, dtype, ability=None, heal_frac=0.0):
        if tgt is None or not tgt.alive or amount <= 0:
            return
        self.dmg_q.append({"src": src, "tgt": tgt, "amt": float(amount), "type": dtype, "basic": False,
                           "ability": ability, "heal_frac": heal_frac})

    def heal(self, tgt, amount, src=None, power=True):
        """power: the healer's healing power (Healer's Charm, Saint's Reliquary) applies; False for lifesteal."""
        if tgt is not None and tgt.alive and amount > 0:
            if power and src is not None:
                amount *= 1 + self.heal_power(src)
            if power:                                             # lifesteal already shrank with the hit
                amount *= 1 - _soft()
            self.heal_q.append((tgt, float(amount), src))

    def grant_barrier(self, v, amount, until, src=None, reflect=0.0, power=True):
        """A barrier on v; its granter's healing and barrier power raises it (power=False for passive items)."""
        if power and src is not None:
            amount *= 1 + self.heal_power(src)
        amount *= 1 - _soft()
        ally = src is not None and src is not v and getattr(src, "kind", None) == "hero" and v.kind == "hero" \
            and src.team == v.team
        v.barriers.append([amount, until, reflect, src.uid if ally else None])   # 4th: credited caster's uid
        if ally:
            src.stats["shield_ally"] += amount                    # per-game stats (Dan, Dec 14): shields granted

    def grant_overhealth(self, v, amount, until, src=None):
        """Overhealth (Dan, Dec 30): not a barrier, more health for a while. Max and current health both go up; at the
        end the extra max health goes and v keeps what it has left, up to its own max."""
        if src is not None:
            amount *= 1 + self.heal_power(src)
        amount *= 1 - _soft()
        v.overhealth.append([amount, until])
        v.max_hp += amount
        v.hp += amount
        if src is not None and src is not v and getattr(src, "kind", None) == "hero" and v.kind == "hero" \
                and src.team == v.team:
            src.stats["shield_ally"] += amount

    def _overhealth_tick(self):
        for v in self.units.values():
            if getattr(v, "overhealth", None) and any(o[1] <= self.t + 1e-9 for o in v.overhealth):
                v.overhealth = [o for o in v.overhealth if o[1] > self.t + 1e-9]
                self._refresh_stats(v)
                v.hp = min(v.hp, v.max_hp)

    def cc(self, tgt, kind, value, dur, src=None, extra=None):
        if tgt is not None and tgt.alive:
            if getattr(self, "_ult_ctx", False):
                extra = dict(extra or {}, ult=True)                    # from an ultimate: a full dispel leaves it
            dur = self.cc_duration(src, tgt, kind, dur)                # Ascendant Form
            dur = self.tenacity_duration(tgt, kind, dur)               # Iron Will
            self.cc_q.append((tgt, kind, value, dur, src, extra or {}))

    def _apply_cc(self):
        for tgt, kind, value, dur, src, extra in self.cc_q:
            if not tgt.alive:
                continue
            if self.untouchable(tgt):
                continue                                               # Last Stand: nothing lands
            if self.unstoppable(tgt) and kind in CC:
                self.event("cc_blocked", name=tgt.name, kind=kind)
                continue
            if src is not None and getattr(src, "kind", None) == "hero" and tgt.kind == "hero" \
                    and src.team != tgt.team:                    # per-game stats (Dan, Dec 14): CC on enemy Heroes
                secs = extra["time"] if kind == "displace" else dur
                if kind == "slow":
                    src.stats["slow_secs"] += dur
                elif kind in HARD_CC:
                    src.stats["cc_secs"] += secs
                if kind in HARD_CC or kind in ("slow", "nearsight", "leash", "tethered", "as_slow"):
                    c_ = src.stats["cc_by_kind"].setdefault(kind, [0, 0.0])     # Squire4Hire (Dec 15)
                    c_[0] += 1
                    c_[1] += secs
            if kind == "displace":
                self._start_motion(tgt, extra["to"], extra["time"], forced=True, src=src,
                                   wall_stun=extra.get("wall_stun", 0.0), kind=extra.get("kind", "knockback"))
                continue
            if kind == "bleed":
                tgt.bleeds.append({"src": src.uid if src else None, "pct": value, "every": extra["every"],
                                   "next": self.t + extra["every"], "until": self.t + dur, "type": extra.get("type", "ad"),
                                   "ult": bool(extra.get("ult"))})
                continue
            self.add_status(tgt, kind, value, dur, src, extra)
            if kind == "shred" and extra.get("from") == "cracker":
                self._cap_cracker(tgt)
            if kind in ("stun", "root", "disarm", "knockup"):
                self.event(kind, name=tgt.name, team=tgt.team, by=src.name if src else None, time=round(dur, 2))
            if kind in ("silence", "taunt", "ground", "nearsight"):
                self.event(kind, name=tgt.name, team=tgt.team, by=src.name if src else None, time=round(dur, 2))
            if kind in ("stun", "knockup", "silence", "taunt", "fear") and getattr(tgt, "cast", None) and not tgt.cast.get("unint"):
                self.event("cast_interrupted", name=tgt.name, ability=tgt.cast["name"])
                tgt.cast = None                               # silence and taunt stop casting too (PICK, like League)
            if kind in ("stun", "knockup", "silence", "taunt", "fear") and getattr(tgt, "channel", None):
                self._end_channel(tgt, interrupted=True)
        self.cc_q = []

    # =============== targets ===============
    def enemies_near(self, u, center, radius, heroes_only=False, pos=None):
        """pos=None: start-of-tick positions; pos={}: current positions."""
        if pos is None:
            pos = self._start
        out = []
        for v in self.units.values():
            if not v.alive or v.team == u.team or v.kind in NOT_TARGETS:
                continue
            if v.kind == "trooper" and v.progress < 0:
                continue
            if heroes_only and v.kind != "hero":
                continue
            if dist(pos.get(v.uid, v.pos), center) <= radius + 1e-9:
                out.append(v)
        return sorted(out, key=lambda v: (round(dist(pos.get(v.uid, v.pos), center), 6), v.sym))

    def allies_near(self, u, center, radius):
        return [v for v in self.units.values() if v.alive and v.kind == "hero" and v.team == u.team
                and dist(self._start.get(v.uid, v.pos), center) <= radius + 1e-9]

    def in_cone_units(self, u, o, d, length, half_angle=None, far_width=None, heroes_only=False, los=False):
        out = []
        for v in self.enemies_near(u, o, length, heroes_only):
            p = self._start.get(v.uid, v.pos)
            if in_cone(o, d, p, length, half_angle, far_width) and (not los or self._los(o, p)):
                out.append(v)
        return out

    def _dir(self, u, v, fallback=None):
        """Unit vector along v; if v has no length, the unit's facing (mirrored between teams), so a
        zero-length aim can't break the mirror."""
        if math.hypot(v[0], v[1]) > 1e-9:
            return _norm(v)
        return fallback or u.facing

    def _aim_dir(self, u, c):
        if c.get("target") is not None and c["target"] in self.units:
            tp = self._start.get(c["target"], self.units[c["target"]].pos)
            return self._dir(u, (tp[0] - u.pos[0], tp[1] - u.pos[1]))
        if c.get("point") is not None:
            return self._dir(u, (c["point"][0] - u.pos[0], c["point"][1] - u.pos[1]))
        return u.facing

    # =============== motion ===============
    def _clip(self, a, b):
        """Furthest point along a->b that doesn't cross or touch a wall. Returns (point, hit_wall)."""
        d = dist(a, b)
        if d < 1e-9 or self.nav.walkable_line(a, b):
            return b, False
        steps = max(1, int(d / 0.25))
        last = a
        for k in range(1, steps + 1):
            p = (a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps)
            if not self.nav.walkable_line(a, p):
                return last, True
            last = p
        return b, False

    def _start_motion(self, u, to, time, forced=False, src=None, can_act=False, airborne=False, on_end=None,
                      wall_stun=0.0, kind="dash"):
        end, hit_wall = self._clip(u.pos, to)
        full = dist(u.pos, to)
        part = dist(u.pos, end)
        dur = max(DT, time * (part / full if full > 1e-9 else 1.0))
        u.motion = {"from": u.pos, "to": end, "t0": self.t, "t1": round(self.t + dur, 6), "forced": forced,
                    "can_act": can_act, "airborne": airborne, "on_end": on_end, "src": src,
                    "wall_stun": wall_stun if hit_wall else 0.0, "kind": kind}
        u.path, u.wp = [], 0
        if getattr(u, "cast", None) and forced and not u.cast.get("unint"):
            u.cast = None

    def _advance_motion(self, u):
        m = u.motion
        f = min(1.0, (self.t - m["t0"]) / max(1e-9, m["t1"] - m["t0"]))
        u.pos = (m["from"][0] + (m["to"][0] - m["from"][0]) * f, m["from"][1] + (m["to"][1] - m["from"][1]) * f)
        if f >= 1.0 - 1e-9:
            u.motion = None
            u.motion_done_at = self.t                                  # Emberwall lets a dash that just ended stand
            if m["wall_stun"]:
                self.cc(u, "stun", 1, m["wall_stun"], m["src"])
                self.event("wall_slam", name=u.name, team=u.team)
            if m["on_end"]:
                self.later.append(m["on_end"])

    # =============== orders ===============
    def order_cast(self, uid, slot, point=None, target=None, recast=False, direction=None):
        """Cast ability `slot` (0-3) at a point, a unit, or with no aim. Returns True if the cast started."""
        u = self.units[uid]
        if not u.alive or not u.ab:
            return self._fail(u, slot, "dead or no kit")
        if u.mode == "recall":
            u.mode = "idle"                                   # casting cancels a recall
        ab, a = u.ab[slot], u.kit[slot]
        if recast:
            return self._recast(u, slot, point)
        if not ab["unlocked"]:
            return self._fail(u, slot, "locked")
        if a.get("passive"):
            return self._fail(u, slot, "passive")                        # Flamewake needs no button
        if self.untouchable(u):
            return self._fail(u, slot, "untouchable")
        shed = a["kind"] == "shed" and u.motion is None and not self._has(u, "knockup")   # Szaro: castable stunned
        if not shed and (self.stunned(u) or (u.motion is not None and not u.motion.get("can_act"))):
            return self._fail(u, slot, "stunned or moving")
        if self.silenced(u):
            return self._fail(u, slot, "silenced")
        ch = getattr(u, "channel", None)
        if ch and ch.get("no_cast") and not recast:
            return self._fail(u, slot, "channelling")                  # Stillness: no casting while he meditates
        if self._has(u, "typhoon"):
            return self._fail(u, slot, "spinning")                       # Typhoon: no other moves
        if self.taunter(u) is not None and not shed:
            return self._fail(u, slot, "taunted")
        if self.feared(u) and not shed:
            return self._fail(u, slot, "feared")
        if getattr(u, "storm", None) and a["kind"] != "tailwind":
            return self._fail(u, slot, "firing Perfect Storm")      # Vyx: only Tailwind's dash while firing
        if getattr(u, "electro", None) and not recast:
            return self._fail(u, slot, "channelling Electrocution")
        if getattr(u, "cast", None):
            return self._fail(u, slot, "already casting")
        if getattr(u, "door", None):
            return self._fail(u, slot, "waiting at the door")              # Seira: no casting during the wait
        if getattr(u, "flight", None):
            return self._fail(u, slot, "flying")                           # Nia: no other moves while she flies
        if getattr(u, "crescent", None) and a["kind"] == "crescent":
            return self._recast(u, slot, point)                             # Waning Crescent: the next strike
        if a["kind"] in MOVEMENT_KINDS and (self._has(u, "root") or self._has(u, "tethered")):
            return self._fail(u, slot, "rooted")
        if a["kind"] in MOVEMENT_KINDS and self.grounded(u):
            return self._fail(u, slot, "grounded")
        if target is not None and self.nearsighted(u) and target in self.units:
            tv = self.units[target]
            if tv.team != u.team and dist(u.pos, tv.pos) > self.eff_range(u) + 1e-9:
                return self._fail(u, slot, "nearsighted")
        if ("charges" in a and ab["charges"] <= 0) or ("charges" not in a and self.t + 1e-9 < ab["cd_until"]):
            return self._fail(u, slot, "on cooldown")
        if "gap" in a and self.t + 1e-9 < ab.get("gap_until", 0.0):
            return self._fail(u, slot, "too soon after the last charge")     # Puffball: 1 s between placements
        tier = ab["tier"]
        from .abilities_o2 import TARGET_KINDS, ALLY_KINDS, ANY_HERO_KINDS
        if a["kind"] in TARGET_KINDS + ALLY_KINDS:
            why = self.o2_check_target(u, a, tier, target)
            if why:
                return self._fail(u, slot, why)
        if a["kind"] == "kinship":                                       # Puck's bond: another allied Hero in range
            tu = self.units.get(target) if target is not None else None
            if tu is None or not tu.alive or tu.kind != "hero" or tu is u or tu.team != u.team or \
                    dist(u.pos, tu.pos) > stat(a, "range", tier) + 1e-9:
                return self._fail(u, slot, "needs another allied Hero in range")
        if a["kind"] in ANY_HERO_KINDS:
            tu = self.units.get(target) if target is not None else None
            if tu is None or not tu.alive or tu.kind != "hero" or tu is u:
                return self._fail(u, slot, "needs another Hero")
            if tu.team != u.team and self.invisible(tu):
                return self._fail(u, slot, "invisible")
            if dist(u.pos, tu.pos) > stat(a, "range", tier) + 1e-9:
                return self._fail(u, slot, "out of range")
        if a["kind"] == "kick":
            tu = self.units.get(target)
            if tu is None or not tu.alive or tu.kind != "hero" or tu.team == u.team or \
                    dist(u.pos, tu.pos) > stat(a, "range", tier) + 1e-9:
                return self._fail(u, slot, "no enemy Hero in range")
        # pay: a charge or the cooldown (cooldowns start on cast)
        cd = stat(a, "cd", tier) * (1 - self.cdr(u))                 # cooldown reduction from items
        if "gap" in a:
            ab["gap_until"] = round(self.t + stat(a, "gap", tier), 6)
        if "charges" in a:
            ab["charges"] -= 1
            if ab["recharge_at"] is None:
                ab["recharge_at"] = round(self.t + cd, 6)
        else:
            ab["cd_until"] = round(self.t + cd, 6)
        delay = stat(a, "delay", tier) if a["kind"] in ("spin", "chill_cone") else \
            stat(a, "windup", tier) if a["kind"] == "kick" else stat(a, "cast", tier) if "cast" in a else 0.0
        if getattr(u, "invis", None) and not a.get("keeps_hidden"):
            self.reveal(u, "cast")                                       # casting ends Vanish and Gloaming
        moves = "cast_move" in a                                         # a charge-up she can walk through, slowed
        if moves:
            self.add_status(u, "slow", stat(a, "cast_move", tier), delay, u, {"from": a["name"]})
        u.cast = {"slot": slot, "name": a["name"], "fire_at": round(self.t + delay, 6), "point": point,
                  "target": target, "tier": tier, "direction": direction,
                  "roots": delay > 0 and a["kind"] != "strike" and not moves,
                  "unint": a["kind"] in ("kick", "strike") or bool("unstop_cast" in a and stat(a, "unstop_cast", tier))}
        if u.cast["unint"] and "unstop_cast" in a and delay > 0:
            self.add_status(u, "unstoppable", 1, delay, u, {"from": a["name"]})     # Sky Dive T1: unstoppable on cast
        if point is not None:
            u.facing = self._dir(u, (point[0] - u.pos[0], point[1] - u.pos[1]))
        elif target is not None and target in self.units:
            tp = self.units[target].pos
            u.facing = self._dir(u, (tp[0] - u.pos[0], tp[1] - u.pos[1]))
        self.event("cast", name=u.name, team=u.team, ability=a["name"], tier=tier,
                   point=None if point is None else (round(point[0], 2), round(point[1], 2)),
                   target=self.units[target].name if target in self.units else None)
        if a["kind"] == "strike":                                 # Lilith dashes in during the cast
            tu = self.units[target]
            d = self._dir(u, (tu.pos[0] - u.pos[0], tu.pos[1] - u.pos[1]))
            self._start_motion(u, _add(tu.pos, d, -1.0), max(0.1, delay), kind="strike_dash")
        if a["kind"] == "kick":                                   # Peace closes on the target during the wind-up
            tu = self.units[target]
            d = self._dir(u, (tu.pos[0] - u.pos[0], tu.pos[1] - u.pos[1]))
            self._start_motion(u, _add(tu.pos, d, -1.5), delay, kind="kick_dash")
        return True

    def _fail(self, u, slot, why):
        self.event("cast_fail", name=u.name, team=u.team, slot=slot, why=why)
        return False

    def _recast(self, u, slot, point=None):
        a = u.kit[slot]
        if a["kind"] == "soulrend" and self.soulrend_recast(u, slot, point):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "outrun" and self.outrun_recast(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "hexfall" and self.hexfall_release(u, slot, point):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "stillness" and self.stillness_cancel(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "draw" and self.draw_release(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "breath" and self.breath_recast(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "vault" and self.vault_recast(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "electro" and self.electro_release(u, slot, point):   # Vyx (Dec 16)
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "mason" and self.mason_recast(u, slot):          # Hildy (Dec 16)
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "flight" and self.flight_recast(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "crescent" and self.crescent_recast(u, slot, point):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "swing" and self.swing_recast(u, slot, point):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "longhaul" and self.longhaul_recast(u, slot):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "shared_round" and self.end_shared_round(u):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "vessel" and self.end_vessel(u):
            self.event("recast", name=u.name, ability=a["name"])
            return True
        if a["kind"] == "banner":
            if self.o2_recast(u, slot):
                self.event("recast", name=u.name, ability=a["name"])
                return True
        if a["kind"] == "aura":
            for z in self.auras:
                if z["owner"] == u.uid and z["slot"] == slot:
                    z["until"] = self.t
                    self.event("recast", name=u.name, ability=a["name"])
                    return True
        if a["kind"] == "orb":
            for p in self.projectiles:
                if p["owner"] == u.uid and p["kind"] == "orb" and not p.get("done"):
                    p["detonate"] = True
                    self.event("recast", name=u.name, ability=a["name"])
                    return True
        return self._fail(u, slot, "nothing to recast")

    # =============== per-tick ===============
    def _ability_tick(self):
        """Runs once per tick before basic attacks, on start-of-tick positions."""
        for fn in self.later:                    # effects queued last tick (landings, pulls)
            fn()
        self.later = []
        for u in [x for x in self.units.values() if x.kind == "hero"]:
            for i, ab in enumerate(u.ab):         # charges come back one at a time
                if ab["recharge_at"] is not None and self.t + 1e-9 >= ab["recharge_at"]:
                    a = u.kit[i]
                    maxc = stat(a, "charges", ab["tier"]) if "charges" in a else 1
                    ab["charges"] = min(maxc, ab["charges"] + 1)
                    ab["recharge_at"] = round(self.t + stat(a, "cd", ab["tier"]) * (1 - self.cdr(u)), 6) \
                        if ab["charges"] < maxc else None
            if not u.alive:
                continue
            c = getattr(u, "cast", None)
            if c and self.t + 1e-9 >= c["fire_at"]:
                u.cast = None
                handler = getattr(self, "_fire_" + u.kit[c["slot"]]["kind"])
                self._ult_ctx = c["slot"] == 3                # debuffs an ultimate puts on now are tagged "ult"
                n_proj = len(self.projectiles)
                try:
                    handler(u, u.kit[c["slot"]], c)
                finally:
                    if self._ult_ctx:
                        for p in self.projectiles[n_proj:]:
                            p["ult"] = True                   # its hits later are the ultimate's too
                    self._ult_ctx = False
            if getattr(u, "channel", None):
                self._channel_tick(u)
        self._auras_tick()
        self.o2_tick()
        self._projectiles_tick()
        self._zones_tick()
        self._traps_tick()
        self._tethers_tick()

    # ---------- channels (Smoke Eater, Pressure Relief) ----------
    def _channel_tick(self, u):
        ch = u.channel
        if self.t + 1e-9 >= ch["until"]:          # a 4 s channel ticking every 0.25 s ticks 16 times
            self._end_channel(u)
            return
        if self.t + 1e-9 >= ch["next"]:
            ch["next"] = round(ch["next"] + ch["tick"], 6)
            d = self._aim_dir(u, ch) if ch.get("target") else ch["dir"]
            ch["dir"] = d
            ch["fn"](u, d)

    def _end_channel(self, u, interrupted=False):
        ch = u.channel
        u.channel = None
        if ch.get("cleanup"):
            ch["cleanup"](u)
        if interrupted:
            self.event("channel_interrupted", name=u.name, ability=ch["name"])
        elif ch.get("end"):
            ch["end"](u)

    # ---------- auras (Aura Farm) ----------
    def _auras_tick(self):
        for z in list(self.auras):
            u = self.units.get(z["owner"])
            if u is None or not u.alive or self.t > z["until"] + 1e-9:
                self.auras.remove(z)
                continue
            a, tier = u.kit[z["slot"]], z["tier"]
            f = min(1.0, (self.t - z["t0"]) / stat(a, "ramp", tier))
            dps = stat(a, "min_dps", tier) + (stat(a, "max_dps", tier) - stat(a, "min_dps", tier)) * f
            sd = stat(a, "sd_min", tier) + (stat(a, "sd_max", tier) - stat(a, "sd_min", tier)) * f
            for v in self.enemies_near(u, self._start[u.uid], stat(a, "radius", tier)):
                self.deal(u, v, (dps + sd * self.spirit(u)) * DT, "sd", a["name"])
                self.cc(v, "slow", stat(a, "slow", tier), 0.2, u)

    # ---------- projectiles (Detain, Anchor Bolt, Broadside Blast) ----------
    def _projectiles_tick(self):
        for p in list(self.projectiles):
            u = self.units.get(p["owner"])
            if p.get("detonate"):
                self._ult_ctx = bool(p.get("ult"))
                p["on_end"](p, p["pos"])
                self._ult_ctx = False
                self.projectiles.remove(p)
                continue
            step = min(p["speed"] * DT, p["left"])
            a, b = p["pos"], _add(p["pos"], p["dir"], step)
            hit = None
            if p.get("hits"):
                best = None
                for v in self.units.values():
                    if not v.alive or v.team == p["team"] or v.kind in NOT_TARGETS:
                        continue
                    if v.kind == "trooper" and v.progress < 0:
                        continue
                    if p["hits"] == "heroes" and v.kind != "hero":
                        continue
                    if v.uid in p.get("dodged", ()):
                        continue
                    q = self._start.get(v.uid, v.pos)
                    ab = (b[0] - a[0], b[1] - a[1])
                    L2 = ab[0] ** 2 + ab[1] ** 2
                    s = max(0.0, min(1.0, ((q[0] - a[0]) * ab[0] + (q[1] - a[1]) * ab[1]) / L2)) if L2 > 0 else 0.0
                    c = (a[0] + ab[0] * s, a[1] + ab[1] * s)
                    if dist(c, q) <= PROJECTILE_HIT_RADIUS + 1e-9:
                        key = (round(s, 6), v.sym)
                        if best is None or key < best[0]:
                            best = (key, v, c)
                if best:
                    hit = best
                    v = best[1]
                    if v.kind == "hero" and u is not None and self.dodged(
                            u, v, self.t - p["t0"], PROJECTILE_HIT_RADIUS + BODY - dist(best[2], self._start.get(v.uid, v.pos)),
                            ABILITY_NAME.get(p["kind"], p["kind"])):
                        p.setdefault("dodged", set()).add(v.uid)
                        hit = None
            if hit:
                self._ult_ctx = bool(p.get("ult"))
                p["on_hit"](p, hit[1], hit[2])
                self._ult_ctx = False
                self.projectiles.remove(p)
                continue
            p["pos"], p["left"] = b, p["left"] - step
            if p["left"] <= 1e-9:
                if p.get("on_end"):
                    self._ult_ctx = bool(p.get("ult"))
                    p["on_end"](p, b)
                    self._ult_ctx = False
                self.projectiles.remove(p)

    def _area_dodge(self, u, v, centre, radius, window, ability):
        """An area that lands after `window` s: a Hero may step out of it."""
        if v.kind != "hero":
            return False
        return self.dodged(u, v, window, radius + BODY - dist(self._start.get(v.uid, v.pos), centre), ability)

    # ---------- delayed blasts (Dread Tide, Flashover, Freight Drop landing) ----------
    def _zones_tick(self):
        for z in list(self.zones):
            if self.t + 1e-9 >= z["fire_at"]:
                self.zones.remove(z)
                u = self.units.get(z["owner"])
                if u is not None:
                    z["fn"](u, z)

    # ---------- traps (Fig Leaf Trap) ----------
    def _traps_tick(self):
        for tr in [x for x in self.units.values() if x.kind == "trap" and x.alive and not getattr(x, "turret", None)]:
            u = self.units.get(tr.owner_uid)
            if self.t > tr.expires + 1e-9 or u is None:
                tr.alive = False
                self.event("trap_expired", owner=tr.name)
                continue
            a, tier = u.kit[3], tr.tier
            near = [v for v in self.units.values() if v.alive and v.kind == "hero" and v.team != tr.team]
            tr.revealed = any(dist(self._start.get(v.uid, v.pos), tr.pos) <= stat(a, "trigger", tier) +
                              stat(a, "reveal", tier) + 1e-9 for v in near)
            if any(dist(self._start.get(v.uid, v.pos), tr.pos) <= stat(a, "trigger", tier) + 1e-9 for v in near):
                tr.alive = False
                self.event("trap_sprung", owner=u.name, team=u.team, pos=(round(tr.pos[0], 2), round(tr.pos[1], 2)))
                dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
                for v in self.enemies_near(u, tr.pos, stat(a, "radius", tier)):
                    self.deal(u, v, dmg, "ad", a["name"])
                    self.cc(v, "bleed", stat(a, "bleed_pct", tier), stat(a, "bleed_time", tier), u,
                            {"every": stat(a, "bleed_every", tier), "type": "ad"})
                    self.cc(v, "disarm", 1, stat(a, "disarm", tier), u)
                    if stat(a, "root", tier) and v.kind == "hero":
                        self.cc(v, "root", 1, stat(a, "root", tier), u)
                cdr = stat(a, "cdr_trigger", tier)
                ab = u.ab[3]
                if cdr and ab["recharge_at"] is not None:
                    ab["recharge_at"] = round(ab["recharge_at"] - cdr, 6)

    # ---------- tethers (Tether Shackles) ----------
    def _tethers_tick(self):
        for th in list(self.tethers):
            u = self.units.get(th["owner"])
            if u is None or not u.alive:
                self.tethers.remove(th)
                self.event("tether_broken", owner=th["name"])
                continue
            if self.t + 1e-9 >= th["until"]:
                self.tethers.remove(th)
                a, tier = u.kit[3], th["tier"]
                for vid in th["targets"]:
                    v = self.units.get(vid)
                    if v is None or not v.alive:
                        continue
                    d = self._dir(u, (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1]), fallback=(-v.facing[0], -v.facing[1]))
                    self.cc(v, "displace", 1, 0, u, {"to": _add(u.pos, d, stat(a, "pull_to", tier)),
                                                    "time": stat(a, "pull_time", tier), "kind": "pull"})
                    self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
                self.event("tether_pull", name=u.name, team=u.team, targets=len(th["targets"]))

    # =================================================================
    #                         the 24 abilities
    # =================================================================
    # ---- Warden ----
    def _fire_self_barrier(self, u, a, c):                               # Discipline
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.grant_barrier(u, stat(a, "barrier", tier) + stat(a, "sd", tier) * self.spirit(u), self.t + dur, u)
        self.add_status(u, "move_pct", stat(a, "move_pct", tier), dur, u)
        if stat(a, "attack_speed", tier):
            self.add_status(u, "attack_speed", stat(a, "attack_speed", tier), dur, u)

    def _fire_aura(self, u, a, c):                                       # Aura Farm
        self.auras.append({"owner": u.uid, "slot": c["slot"], "tier": c["tier"], "t0": self.t,
                           "until": self.t + stat(a, "duration", c["tier"])})

    def _fire_leap_slam(self, u, a, c):                                  # Freight Drop
        tier = c["tier"]
        d = self._aim_dir(u, c)
        dist_ = stat(a, "distance", tier)
        if c.get("point") is not None:
            dist_ = min(dist_, dist(u.pos, c["point"]))

        def land(u=u, a=a, tier=tier):
            if not u.alive:
                return
            dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
            for v in self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={}):
                if self._area_dodge(u, v, u.pos, stat(a, "radius", tier), stat(a, "leap_time", tier), a["name"]):
                    continue
                self.deal(u, v, dmg, "ad", a["name"])
                self.cc(v, "stun", 1, stat(a, "stun", tier), u)
            self.event("land", name=u.name, ability=a["name"], pos=(round(u.pos[0], 2), round(u.pos[1], 2)))
        self._start_motion(u, _add(u.pos, d, dist_), stat(a, "leap_time", tier), airborne=True, on_end=land,
                           kind="leap")

    def _fire_tether(self, u, a, c):                                     # Tether Shackles
        tier = c["tier"]
        targets = self.enemies_near(u, u.pos, stat(a, "radius", tier), heroes_only=True)
        dur = stat(a, "tether", tier)
        for v in targets:
            self.cc(v, "slow", stat(a, "slow", tier), dur, u)
            self.cc(v, "tethered", 1, dur, u)
        if stat(a, "unstoppable", tier):
            self.add_status(u, "unstoppable", 1, dur, u)
        self.tethers.append({"owner": u.uid, "name": u.name, "targets": [v.uid for v in targets],
                             "until": self.t + dur, "tier": tier})
        self.event("tether", name=u.name, team=u.team, targets=[v.name for v in targets])

    # ---- Firefighter ----
    def _fire_spin(self, u, a, c):                                       # Splinter Spin
        tier = c["tier"]
        for v in self.enemies_near(u, u.pos, stat(a, "radius", tier)):
            if self._area_dodge(u, v, u.pos, stat(a, "radius", tier), stat(a, "delay", tier), a["name"]):
                continue
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            if v.kind == "hero":
                self.cc(v, "disarm", 1, stat(a, "disarm", tier), u)
        if stat(a, "move_decay", tier):
            t1 = self.t + stat(a, "decay_time", tier)
            self.add_status(u, "move_pct", stat(a, "move_decay", tier), stat(a, "decay_time", tier), u,
                            {"decay": (self.t, t1)})

    def _fire_chill_cone(self, u, a, c):                                 # Frost Foam
        tier = c["tier"]
        d = self._aim_dir(u, c)
        dur = stat(a, "duration", tier)
        for v in self.in_cone_units(u, u.pos, d, stat(a, "range", tier), far_width=stat(a, "width", tier),
                                    heroes_only=True):
            if self.dodged(u, v, stat(a, "delay", tier), stat(a, "width", tier) / 2 + BODY, a["name"]):
                continue
            self.cc(v, "slow", stat(a, "slow", tier), dur, u)
            self.cc(v, "amp", stat(a, "amp", tier), dur, u)
        if stat(a, "lifesteal", tier):
            self.add_status(u, "sd_lifesteal", stat(a, "lifesteal", tier), dur, u)

    def _fire_drain_cone(self, u, a, c):                                 # Smoke Eater
        tier = c["tier"]

        def tick(u, d, a=a, tier=tier):
            per = (stat(a, "dps", tier) + stat(a, "sd", tier) * self.spirit(u)) * stat(a, "tick", tier)
            for v in self.in_cone_units(u, u.pos, d, stat(a, "range", tier), far_width=stat(a, "width", tier)):
                self.deal(u, v, per, "sd", a["name"],
                          heal_frac=stat(a, "heal_hero", tier) if v.kind == "hero" else stat(a, "heal_npc", tier))
        u.channel = {"name": a["name"], "until": self.t + stat(a, "duration", tier), "next": self.t,
                     "tick": stat(a, "tick", tier), "dir": self._aim_dir(u, c), "target": c.get("target"),
                     "fn": tick, "no_attack": True}
        self._channel_tick(u)

    def _fire_self_bomb(self, u, a, c):                                  # Flashover
        tier = c["tier"]

        def boom(u, z, a=a, tier=tier):
            if not u.alive:
                return
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            hit = [v for v in self.enemies_near(u, u.pos, stat(a, "radius", tier), heroes_only=True, pos={})
                   if not self._area_dodge(u, v, u.pos, stat(a, "radius", tier), stat(a, "delay", tier), a["name"])]
            for v in hit:
                self.deal(u, v, dmg, "sd", a["name"], heal_frac=stat(a, "lifesteal", tier))
                self.cc(v, "stun", 1, stat(a, "stun", tier), u)
            self.event("explode", name=u.name, ability=a["name"], hit=[v.name for v in hit])
        self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "delay", tier), "fn": boom})
        self.add_status(u, "unstoppable", 1, stat(a, "delay", tier), u)    # "the cast cannot be interrupted"

    # ---- Diplomat ----
    def _fire_self_buff(self, u, a, c):                                  # Forward March
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.add_status(u, "range_pct", stat(a, "range_pct", tier), dur, u)
        self.add_status(u, "attack_speed", stat(a, "attack_speed", tier), dur, u)
        self.add_status(u, "move_flat", stat(a, "move_flat", tier), dur, u)
        if stat(a, "bonus_hit", tier):
            self.add_status(u, "bonus_hit", stat(a, "bonus_hit", tier), dur, u, {"ad": stat(a, "bonus_ad", tier)})

    def _fire_reflect_barrier(self, u, a, c):                            # Diplomatic Immunity
        tier = c["tier"]
        self.grant_barrier(u, stat(a, "barrier_pct", tier) * u.max_hp, self.t + stat(a, "duration", tier), u,
                           stat(a, "return", tier))
        if stat(a, "move_decay", tier):
            self.add_status(u, "move_pct", stat(a, "move_decay", tier), stat(a, "decay_time", tier), u,
                            {"decay": (self.t, self.t + stat(a, "decay_time", tier))})

    def _fire_net(self, u, a, c):                                        # Detain
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def on_hit(p, v, where, u=u, a=a, tier=tier):
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
            self.event("projectile_hit", name=u.name, ability=a["name"], target=v.name)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "net", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "all",
                                 "on_hit": on_hit})
        self._start_motion(u, _add(u.pos, d, -stat(a, "recoil", tier)), stat(a, "recoil_time", tier),
                           kind="recoil", can_act=True)

    def _fire_trap(self, u, a, c):                                       # Fig Leaf Trap
        tier = c["tier"]
        tr = self._new("trap", u.team, "%s's Fig Leaf Trap" % u.name, u.pos, 0.0, sym=("trap", u.sym, self.t))
        tr.hp = tr.max_hp = float(stat(a, "hp", tier))
        tr.owner_uid, tr.tier, tr.expires, tr.revealed = u.uid, tier, self.t + stat(a, "life", tier), False
        self.event("trap_laid", name=u.name, team=u.team, pos=(round(u.pos[0], 2), round(u.pos[1], 2)))

    # ---- Peace ----
    def _fire_cone_strike(self, u, a, c):                                # Reprimand
        tier = c["tier"]
        d = self._aim_dir(u, c)
        hit = self.in_cone_units(u, u.pos, d, stat(a, "range", tier), half_angle=stat(a, "angle", tier) / 2, los=True)
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        bonus = stat(a, "close_bonus", tier) + stat(a, "sd_bonus", tier) * self.spirit(u)
        for v in hit:
            self.deal(u, v, dmg, "ad", a["name"])
            if dist(self._start.get(v.uid, v.pos), u.pos) <= stat(a, "close", tier) + 1e-9:
                self.deal(u, v, bonus, "sd", a["name"])
        if hit and stat(a, "attack_speed_after", tier) and not any(
                s[3].get("from") == a["name"] for s in self._st(u, "attack_speed")):
            self.add_status(u, "attack_speed", stat(a, "attack_speed_after", tier), stat(a, "after_time", tier), u,
                            {"from": a["name"]})
        self.event("strike", name=u.name, ability=a["name"], hit=[v.name for v in hit])

    def _fire_launch(self, u, a, c):                                     # Rising Palm
        tier = c["tier"]
        d = self._aim_dir(u, c)
        if stat(a, "blast", tier):
            dmg = stat(a, "blast", tier) + stat(a, "ad", tier) * u.damage
            for v in self.enemies_near(u, u.pos, stat(a, "blast_radius", tier)):
                self.deal(u, v, dmg, "ad", a["name"])
        self._start_motion(u, _add(u.pos, d, stat(a, "distance", tier)), stat(a, "travel", tier), can_act=True,
                           airborne=True, kind="launch")

    def _fire_stance(self, u, a, c):                                     # Staggering Blow
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.add_status(u, "range_pct", stat(a, "range_pct", tier), dur, u, {"from": "stance"})
        self.add_status(u, "move_pct", stat(a, "move_pct", tier), dur, u, {"from": "stance"})
        self.add_status(u, "stance", 1, dur, u, {"stun": stat(a, "stun", tier), "max_hp": stat(a, "max_hp", tier),
                                                 "shred": stat(a, "shred", tier), "shred_time": stat(a, "shred_time", tier)})

    def _on_basic_hit(self, a, v, entry):
        """Hooks on a Hero's basic attack: Forward March's bonus damage, Staggering Blow's stun, items."""
        self._item_basic_hit(a, v, entry)
        self.o2_basic_hit(a, v, entry)
        for val, until, src, ex in self._st(a, "bonus_hit"):
            entry["amt"] += val + ex.get("ad", 0.0) * a.damage
        if v.kind == "hero":
            st = self._st(a, "stance")
            if st:
                ex = st[0][3]
                a.st["stance"] = []
                a.st["range_pct"] = [s for s in a.st.get("range_pct", []) if s[3].get("from") != "stance"]
                a.st["move_pct"] = [s for s in a.st.get("move_pct", []) if s[3].get("from") != "stance"]
                self.cc(v, "stun", 1, ex["stun"], a)
                self.deal(a, v, ex["max_hp"] * v.max_hp, "ad", "Staggering Blow")
                if ex["shred"]:
                    self.cc(v, "shred", ex["shred"], ex["shred_time"], a, {"type": "ad"})

    def _fire_kick(self, u, a, c):                                       # Harsh Discipline
        tier = c["tier"]
        tu = self.units.get(c["target"])
        if tu is None or not tu.alive:
            return self.event("kick_missed", name=u.name)
        if self.dodged(u, tu, stat(a, "windup", tier), KICK_DODGE_NEED, a["name"]):
            return self.event("kick_missed", name=u.name)
        d = self._dir(u, (tu.pos[0] - u.pos[0], tu.pos[1] - u.pos[1]))
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        self.deal(u, tu, dmg + stat(a, "max_hp", tier) * tu.max_hp, "ad", a["name"])
        kb = stat(a, "knockback", tier)
        self.cc(tu, "displace", 1, 0, u, {"to": _add(tu.pos, d, kb), "time": stat(a, "kb_time", tier),
                                         "wall_stun": stat(a, "wall_stun", tier)})
        line = []
        for v in self.enemies_near(u, tu.pos, kb):
            if v is tu:
                continue
            p = self._start.get(v.uid, v.pos)
            w = (p[0] - tu.pos[0], p[1] - tu.pos[1])
            along = w[0] * d[0] + w[1] * d[1]
            if 0 <= along <= kb and abs(w[0] * d[1] - w[1] * d[0]) <= stat(a, "line_width", tier) / 2:
                line.append(v)
                self.deal(u, v, stat(a, "line", tier) * dmg, "ad", a["name"])
                self.cc(v, "knockup", 1, stat(a, "kb_time", tier), u)
        self.event("kick", name=u.name, target=tu.name, line=[v.name for v in line])

    # ---- Captain ----
    def _fire_bolt(self, u, a, c):                                       # Anchor Bolt
        tier = c["tier"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        length = min(stat(a, "range", tier), dist(u.pos, pt))

        def erupt(p, where, u=u, a=a, tier=tier):
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            for v in self.enemies_near(u, where, stat(a, "radius", tier)):
                if self._area_dodge(u, v, where, stat(a, "radius", tier), self.t - p["t0"], a["name"]):
                    continue
                self.deal(u, v, dmg, "sd", a["name"])
                if v.kind == "hero":
                    self.cc(v, "root", 1, stat(a, "root", tier), u)
            self.event("erupt", name=u.name, ability=a["name"], pos=(round(where[0], 2), round(where[1], 2)))
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "bolt", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": length, "hits": None, "on_end": erupt})

    def _fire_ink(self, u, a, c):                                        # Skarn Inkjet
        tier = c["tier"]
        d = self._aim_dir(u, c)
        for v in self.in_cone_units(u, u.pos, d, stat(a, "range", tier), half_angle=stat(a, "angle", tier) / 2):
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
        self.add_status(u, "regen", stat(a, "regen", tier), stat(a, "regen_time", tier), u)
        self._start_motion(u, _add(u.pos, d, -stat(a, "jet", tier)), stat(a, "jet_time", tier), kind="jet")

    def _fire_orb(self, u, a, c):                                        # Broadside Blast
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def blast(p, where, direct=None, u=u, a=a, tier=tier):
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            hit = [v for v in self.enemies_near(u, where, stat(a, "radius", tier))
                   if v is direct or not self._area_dodge(u, v, where, stat(a, "radius", tier), self.t - p["t0"],
                                                          a["name"])]
            for v in hit:
                self.deal(u, v, dmg, "sd", a["name"])
            self.event("blast", name=u.name, ability=a["name"], pos=(round(where[0], 2), round(where[1], 2)),
                       hit=[v.name for v in hit])
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "orb", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "heroes",
                                 "on_hit": lambda p, v, where: blast(p, where, v), "on_end": blast})

    def _fire_global_pulse(self, u, a, c):                               # Dread Tide
        tier = c["tier"]
        pt = c.get("point") or u.pos

        def pulse(u, z, a=a, tier=tier, pt=pt):
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            hit = [v for v in self.enemies_near(u, pt, stat(a, "radius", tier))
                   if not self._area_dodge(u, v, pt, stat(a, "radius", tier), stat(a, "delay", tier), a["name"])]
            for v in hit:
                self.deal(u, v, dmg, "sd", a["name"])
                if v.kind == "hero":
                    self.cc(v, "disarm", 1, stat(a, "disarm", tier), u)
            self.event("pulse", name=u.name, ability=a["name"], pos=(round(pt[0], 2), round(pt[1], 2)),
                       hit=[v.name for v in hit])
        self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "delay", tier), "fn": pulse})

    # ---- Sunshine ----
    def _fire_spray(self, u, a, c):                                      # Pressure Relief
        tier = c["tier"]

        def tick(u, d, a=a, tier=tier):
            per = (stat(a, "dps", tier) + stat(a, "sd", tier) * self.spirit(u)) * stat(a, "tick", tier)
            for v in self.in_cone_units(u, u.pos, d, stat(a, "range", tier), far_width=stat(a, "width", tier)):
                self.deal(u, v, per, "sd", a["name"])
                if stat(a, "shred", tier):
                    self.cc(v, "shred", stat(a, "shred", tier), stat(a, "tick", tier) + DT, u, {"type": "ad"})

        def backblast(u, a=a, tier=tier):
            dmg = stat(a, "backblast", tier) + stat(a, "bb_sd", tier) * self.spirit(u)
            for v in self.enemies_near(u, u.pos, stat(a, "bb_radius", tier)):
                self.deal(u, v, dmg, "sd", a["name"])
            self._start_motion(u, _add(u.pos, u.facing, -stat(a, "shove", tier)), 0.25, kind="shove")
            self.event("backblast", name=u.name)
        u.channel = {"name": a["name"], "until": self.t + stat(a, "duration", tier), "next": self.t,
                     "tick": stat(a, "tick", tier), "dir": self._aim_dir(u, c), "target": c.get("target"),
                     "fn": tick, "end": backblast, "no_attack": True}
        self._channel_tick(u)

    def _fire_pulse(self, u, a, c):                                      # Radiation Throb
        tier = c["tier"]
        r = stat(a, "radius", tier)
        for v in self.enemies_near(u, u.pos, r):
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            if stat(a, "slow", tier):
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
        h = stat(a, "heal", tier) + stat(a, "heal_sd", tier) * self.spirit(u)
        for v in self.allies_near(u, u.pos, r):
            self.heal(v, h * (stat(a, "self_heal", tier) if v is u else 1.0), u)

    def _fire_rally(self, u, a, c):                                      # Revel
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        amt = stat(a, "temp_hp", tier) + stat(a, "sd", tier) * self.spirit(u)
        for v in self.allies_near(u, u.pos, stat(a, "radius", tier)):
            self.grant_barrier(v, amt, self.t + dur, u)
            self.add_status(v, "move_pct", stat(a, "move_pct", tier), dur, u)

    def _fire_slam(self, u, a, c):                                       # Solar Flare
        tier = c["tier"]
        hit = self.enemies_near(u, u.pos, stat(a, "radius", tier))
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        for v in hit:
            self.deal(u, v, dmg, "sd", a["name"])
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
            if stat(a, "disarm", tier):
                self.cc(v, "disarm", 1, stat(a, "disarm", tier), u)
        heroes = sum(1 for v in hit if v.kind == "hero")
        ab = u.ab[c["slot"]]
        ab["cd_until"] = round(ab["cd_until"] - stat(a, "cdr_per_hero", tier) * heroes, 6)
        self.event("slam", name=u.name, ability=a["name"], hit=[v.name for v in hit], heroes=heroes)
