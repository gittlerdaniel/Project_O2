"""The six baseline O2 Heroes' abilities (Dan's Hero Roster, Dec 10). A mixin used by World, beside AbilityMixin.

New shared machinery: targeted casts (enemy or ally), cast times, dash-in strikes, line hooks, wide cones,
lingering ground zones, chained hits, marks and on-hit bonuses, weaken, damage over time, invisibility,
a two-phase recast banner with a speed trail, following auras, a transformation with permanent per-tier bonuses,
and cooldown refunds on takedowns. Numbers come from kits_o2.KITS_O2; anything not in the Roster is marked PICK there
or here.
"""
import math
import os as _os_st
_STARS_ON_TARGET = _os_st.environ.get("O2_STARS_ON_TARGET", "2")   # Dec 15 (Dan): at most 2 stars hit the arrow's target (all | skip | N)

from .geometry import dist, point_seg_dist
from .kits import stat

DT = 0.1
OUTRUN_TOUCH = 2.0         # m: Marcy touches an ally from here, centre to centre (1.2.1, PICK)
WALL_BODY = 0.4            # m: a unit's half-width against Emberwall (PICK)


def _seg_seg_dist(a, b, c, d):
    """Shortest distance between segments a-b and c-d."""
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cross(c, d, a), cross(c, d, b), cross(a, b, c), cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 != 0 and d3 * d4 != 0:
        return 0.0
    return min(point_seg_dist(a, c, d), point_seg_dist(b, c, d), point_seg_dist(c, a, b), point_seg_dist(d, a, b))
CONE_DODGE_NEED = 2.5          # PICK: m to step out of a wide cone during its cast
ZONE_WALK_OUT = 1.0            # PICK: a Hero who reads a lingering zone walks out after about this long
ASCEND_CC = ("stun", "root", "slow", "disarm", "knockup")
DISPEL = ("stun", "root", "slow", "disarm", "knockup", "shred", "amp", "tethered", "weaken", "leash")
TARGET_KINDS = ("appraise", "chain", "mark", "heckle", "dot", "strike", "swap", "dominion", "magnet", "rot",
                "shatter", "spirit_break")   # aimed at one enemy
ANY_HERO_KINDS = ("portrait",)                                                  # one ally or one enemy Hero
ALLY_KINDS = ("inspire", "ally_heal", "tonic", "whet", "shell", "sporecoat", "choir")       # aimed at one ally
SELF_OK_KINDS = ("tonic", "whet", "shell", "sporecoat")                                       # ...or the caster himself
HERO_ONLY = ("appraise", "mark", "heckle", "strike", "swap", "dominion", "magnet", "spirit_break")


def _norm(v):
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n) if n > 1e-9 else (0.0, 1.0)


def _add(p, v, s=1.0):
    return (p[0] + v[0] * s, p[1] + v[1] * s)


HIDE_TICK = 0.5          # s: an ability adds at most one Thick Hide stack per this, so DoT ticks don't stack (Dec 14)
DT_O2 = 0.1              # the engine's tick (o2/world.py DT)


class O2AbilityMixin:
    # =============== helpers ===============
    def _o2_lists(self):
        for k in ("gzones", "banners", "wards", "currents", "shells", "paint_walls", "portraits", "pits", "wishes",
                  "timers", "murks", "bonds", "chains", "typhoons", "cages", "wardings", "dominions", "balls", "magnets", "star_bits", "puffs", "cannons", "draws", "embers", "walls",
                  "pours", "runes", "ropes", "chis"):
            if not hasattr(self, k):
                setattr(self, k, [])

    def refresh_status(self, u, kind, value, dur, src, key):
        """One status per source key: replaces the old one instead of stacking (auras re-applied each tick)."""
        u.st[kind] = [s for s in u.st.get(kind, []) if s[3].get("from") != key]
        self.add_status(u, kind, value, dur, src, {"from": key})

    def perm_bonus(self, u, what):
        """Ascendant Form's permanent bonuses: once a tier is bought they stay (Dan's Roster)."""
        if u.kind != "hero" or not getattr(u, "ab", None) or len(u.ab) < 4 or not u.ab[3]["unlocked"]:
            return 0.0
        a, t = u.kit[3], u.ab[3]["tier"]
        k = {"ad_resist": None, "sd_resist": "perm_sd_resist", "move": "perm_move", "spell": "perm_spell"}.get(what)
        return stat(a, k, t) if k and k in a else 0.0

    def invisible(self, u):
        inv = getattr(u, "invis", None)
        if not inv or inv["until"] <= self.t + 1e-9 or self.t + 1e-9 < inv.get("from", -1.0):
            return False                                  # Gloaming fades in after 1 s
        r = inv.get("seen_within")
        if r:                                             # Gloaming: enemies within a few metres still see him
            for x in self.units.values():
                if x.alive and x.team != u.team and x.kind in ("hero", "trooper", "structure") and \
                        dist(x.pos, u.pos) <= r + 1e-9:
                    return False
        return True

    def reveal(self, u, why):
        inv = getattr(u, "invis", None)
        if not inv:
            return
        u.invis = None
        self.event("reveal", name=u.name, team=u.team, why=why)
        if inv.get("as"):
            self.refresh_status(u, "attack_speed", inv["as"], inv["as_time"], u, "Vanish")
        if inv.get("bonus") and why != "expired":         # Gloaming: coming out swinging
            self.refresh_status(u, "dmg_out", inv["bonus"], inv["bonus_time"], u, "Gloaming")
        if inv.get("name"):
            u.st["move_pct"] = [s for s in u.st.get("move_pct", []) if s[3].get("from") != inv["name"]]

    def weaken_mult(self, u):
        return 1 - max([s[0] for s in self._st(u, "weaken")] or [0.0]) if getattr(u, "st", None) else 1.0

    def cc_duration(self, src, tgt, kind, dur):
        """Ascendant Form: Rev's crowd control lasts longer on enemies near her (PICK: hers only)."""
        if src is None or src.kind != "hero" or kind not in ASCEND_CC or not self._has(src, "ascend"):
            return dur
        a, t = src.kit[3], src.ab[3]["tier"]
        if dist(src.pos, tgt.pos) <= stat(a, "cc_radius", t) + 1e-9:
            return dur * (1 + stat(a, "cc_ext", t))
        return dur

    def on_takedown(self, h, victim=None):
        """A kill or assist by Hero h: Hailfire's T3 cooldown refund, and cooldown resets on takedowns (phase 1, Dec 13):
        an ability with "takedown_reset" resets when h takes part in a kill. Its value is a window in seconds - h must
        have damaged the victim within it (Ivar's Gloaming: 5 s) - or 0 for any kill or assist (Thalia's Wild Gallop)."""
        for i, a in enumerate(getattr(h, "kit", None) or []):
            if "takedown_reset" not in a or not h.ab[i]["unlocked"]:
                continue
            win = stat(a, "takedown_reset", h.ab[i]["tier"])
            hit_at = victim.hero_hits.get(h.uid) if victim is not None else None
            if win and (hit_at is None or self.t - hit_at > win + 1e-9):
                continue
            if h.ab[i]["cd_until"] > self.t:
                h.ab[i]["cd_until"] = round(self.t, 6)
                self.event("cd_reset", name=h.name, ability=a["name"])
        for i, a in enumerate(getattr(h, "kit", None) or []):
            if a["kind"] == "hailfire" and h.ab[i]["unlocked"]:
                r = stat(a, "refund", h.ab[i]["tier"])
                if r and h.ab[i]["cd_until"] > self.t:
                    h.ab[i]["cd_until"] = round(max(self.t, h.ab[i]["cd_until"] - r), 6)
                    self.event("cd_refund", name=h.name, ability=a["name"], secs=r)

    def o2_basic_hit(self, a, v, entry):
        """On-hit hooks: Vow Bind, Quarry, Fanfare; attacking reveals an invisible Hero."""
        if getattr(a, "invis", None):
            self.reveal(a, "attack")                            # even while fading in or seen up close
        ks = self._st(a, "kitsune")                             # Kitsunebi: a stack of burn on each basic attack hit
        if ks:
            ex = ks[0][3]
            dots = getattr(v, "dots", [])
            old = next((d for d in dots if d["src"] == a.uid and d["name"] == "Kitsunebi"), None)
            n = min(ex["max"], (old["stacks"] if old else 0) + 1)
            v.dots = [d for d in dots if d is not old] + [{"src": a.uid, "name": "Kitsunebi", "dps": ex["burn"] * n,
                                                           "ad": ex["burn_ad"] * n, "type": "ad", "stacks": n,
                                                           "until": self.t + ex["time"], "ult": True}]
        if getattr(a, "kit", None) and any(ab["kind"] == "pact" for ab in a.kit):
            self.pact_hit(a, v)                                 # Seira's Pact's Power
        if getattr(v, "kind", None) == "neutral" and self._st(a, "sentinels"):
            self.sentinels_strike(a, v)                         # 1.0.11: Syrelle's sentinels strike camps on her attacks
        oc = self._st(a, "overcharge")                          # Overcharge: bonus Spell Damage on each basic attack
        if oc:
            self.deal(a, v, oc[0][0] + oc[0][3]["sd"] * self.spirit(a), "sd", "Overcharge")
        vow = self._st(a, "vow")
        if vow:
            ex = vow[0][3]
            a.st["vow"] = []
            a.st["range_flat"] = [s for s in a.st.get("range_flat", []) if s[3].get("from") != "Vow Bind"]
            self.deal(a, v, ex["damage"] + ex["sd"] * self.spirit(a), "sd", "Vow Bind")
            if v.kind == "hero":
                self.cc(v, "root", 1, ex["root"], a)
            self.event("vow_bind", name=a.name, target=v.name)
        for val, until, src, ex in self._st(v, "quarry"):
            if src == a.uid:
                entry["amt"] += ex["bonus"] + ex["ad"] * a.damage
        for val, until, src, ex in self._st(a, "bonus_hit_sd"):
            self.deal(a, v, val, "sd", "Fanfare")
        for i, ab in enumerate(getattr(a, "kit", None) or []):    # Trailblazer's passive: stacks on every landed attack
            if ab["kind"] == "trailblazer" and a.ab[i]["unlocked"]:
                t = a.ab[i]["tier"]
                tb = getattr(a, "trail", None)
                n = tb["n"] if tb and tb["until"] > self.t + 1e-9 else 0
                a.trail = {"n": min(int(stat(ab, "max_stacks", t)), n + 1), "per": stat(ab, "as_per", t),
                           "until": round(self.t + stat(ab, "stack_time", t), 6)}
        pin = self._st(a, "pin")                                # Still Point: the next attack is a pinning blow
        if pin:
            ex = pin[0][3]
            a.st["pin"] = []
            a.st["range_flat"] = [s for s in a.st.get("range_flat", []) if s[3].get("from") != "Still Point"]
            entry["amt"] += ex["bonus"] + ex["ad"] * a.damage + ex["missing"] * (v.max_hp - v.hp)
            self.cc(v, "root", 1, ex["root"], a)
            self.event("still_point", name=a.name, target=v.name)
        if a.kind == "hero" and getattr(a, "edge_on", False) and v.kind == "hero":     # for the test report
            k = "wall" if self.on_wall(a) else "ground"
            a.edge_shots = dict(getattr(a, "edge_shots", {}), **{k: getattr(a, "edge_shots", {}).get(k, 0) + 1})
        if a.kind == "hero" and a.st.get("fang"):                # Szaro's Fang Bullets: pierce and barbs (Dec 16)
            self.fang_hit(a, v, entry)
        if a.kind == "hero" and a.st.get("talon_cleave"):        # Perra's Talon Strike: cleave (Dec 16)
            self.talon_cleave_hit(a, v, entry["amt"])
        wp = self._st(a, "warpath")                             # Warpath: every swing also hits around the target
        if wp:
            ex = wp[0][3]
            for x in self.enemies_near(a, v.pos, ex["cleave_r"]):
                if x is not v:
                    self.deal(a, x, ex["cleave_ad"] * a.damage, "ad", "Warpath")
        ns = self._st(a, "nailstorm")                           # Nailstorm: harder bolts that pierce a line
        if ns:
            pierce, ex = ns[0][0], ns[0][3]
            entry["amt"] += ex["bonus"]
            dv = (v.pos[0] - a.pos[0], v.pos[1] - a.pos[1])
            L = math.hypot(*dv) or 1.0
            end = (a.pos[0] + dv[0] / L * self.eff_range(a), a.pos[1] + dv[1] / L * self.eff_range(a))
            for x in self.enemies_near(a, a.pos, self.eff_range(a) + ex["width"]):
                if x is not v and point_seg_dist(self._start.get(x.uid, x.pos), a.pos, end) <= ex["width"] / 2 + 1e-9:
                    self.deal(a, x, entry["amt"] * pierce, "ad", "Nailstorm")       # later targets take reduced damage
        ch = self._st(a, "charged")                             # Liquid Courage: every auto attack for 5 s (Dec 16, 2nd round)
        if ch and ch[0][3]["left"] > 0:
            ex = ch[0][3]
            entry["amt"] += ch[0][0] + ex["ad"] * a.damage
            ex["left"] -= 1
            if ex["left"] <= 0:
                a.st["charged"] = []

    # =============== per tick ===============
    def o2_tick(self):
        self._o2_lists()
        for u in [x for x in self.units.values() if x.kind == "hero"]:
            if hasattr(u, "base_damage"):                       # Fan Favorite's bonus AD comes and goes
                u.damage = (u.base_damage + self.ad_flat(u)) * (1 + self.ad_pct(u))
            if not u.alive:
                continue
            inv = getattr(u, "invis", None)
            if inv and inv["until"] <= self.t + 1e-9:
                self.reveal(u, "expired")
            asc = self._st(u, "ascend")
            if asc:
                a, t = u.kit[3], u.ab[3]["tier"]
                for i, ab in enumerate(u.ab):                   # her other abilities recover 50% faster
                    if i != 3 and ab["cd_until"] > self.t:
                        ab["cd_until"] = round(ab["cd_until"] - stat(a, "recover", t) * DT, 6)
                self.heal(u, (stat(a, "regen", t) + stat(a, "sd", t) * self.spirit(u)) * DT, u)
            self._dots_tick(u)
        for u in [x for x in self.units.values() if x.kind in ("trooper", "neutral") and x.alive]:
            self._dots_tick(u)
        self._gzones_tick()
        self._stoke_tick()                                       # Crucible's Stoking Blaze (Dec 16)
        self._pours_tick()                                       # Crucible's Molten Pour ground
        self._staff_tick()                                       # Hildy's Mason's Mark staff
        self._runes_tick()                                       # Hildy's Spirit Break
        self._ropes_tick()                                       # Flynn's Short Rope tethers
        self._vyx_tick()                                         # Vyx: Tailwind, Electrocution, Perfect Storm
        self._chi_tick()                                         # Perra's Chi Guardian
        self._dive_tick()                                        # Perra's Sky Dive
        self._edge_tick()                                        # Szaro's Scout's Edge ending
        self._currents_tick()
        self._overhealth_tick()
        self._shells_tick()
        self._paint_walls_tick()
        self._portraits_tick()
        self._pits_tick()
        self._wishes_tick()
        self._murks_tick()
        self._bonds_tick()
        self._chains_tick()
        self._typhoons_tick()
        self._hexfall_tick()
        self._outrun_tick()                                      # Flynn's Outrun heal (1.2.1)
        self._cages_tick()
        self._wardings_tick()
        self._dominions_tick()
        self._balls_tick()
        self._magnets_tick()
        self._stars_tick()
        self._stampede_tick()                       # Uma (Dec 14)
        self._swing_tick()                          # Zhari (Dec 15)
        self._door_tick()                           # Seira (Dec 15)
        self._flight_tick()                         # Nia (Dec 15)
        self._crescent_tick()
        self._qadir_tick()
        self._puffs_tick()
        self._turrets_tick()
        self._cannons_tick()
        self._draws_tick()
        self._heat_tick()
        self.walls = [z for z in self.walls if self.t + 1e-9 < z["until"]]
        self._timers_tick()
        self._banner_tick()
        self._wards_tick()

    def _dots_tick(self, v):
        dots = getattr(v, "dots", None)
        if not dots:
            return
        keep = []
        for d in dots:
            if self.t + 1e-9 >= d["until"]:
                continue
            src = self.units.get(d["src"])
            if src is not None:
                self.deal(src, v, (d["dps"] + d["ad"] * src.damage + d.get("sd", 0.0) * self.spirit(src)) * DT,
                          d["type"], d["name"], heal_frac=d.get("lifesteal", 0.0))
            keep.append(d)
        v.dots = keep

    def _gzones_tick(self):
        for z in list(self.gzones):
            u = self.units.get(z["owner"])
            if u is None or self.t + 1e-9 >= z["until"]:
                self.gzones.remove(z)
                continue
            if self.t + 1e-9 < z["start"]:
                continue
            a, tier = z["a"], z["tier"]
            if "nearsight_all" in a:                             # Quarry Haze: every Hero inside, his own team too
                for h in self.units.values():
                    if h.kind == "hero" and h.alive and dist(self._start.get(h.uid, h.pos), z["pos"]) <= stat(a, "radius", tier) + 1e-9:
                        self.refresh_status(h, "nearsight", 1, 0.25, u, a["name"])
                        h.st["nearsight"][-1][3]["ult"] = bool(a.get("ult"))
            if "self_resist" in a and u.alive and dist(self._start.get(u.uid, u.pos), z["pos"]) <= stat(a, "radius", tier) + 1e-9:
                self.refresh_status(u, "resist", stat(a, "self_resist", tier), 0.25, u, a["name"])   # Deluge: her only
                u.st["resist"][-1][3]["type"] = "both"
            per = (stat(a, "dps", tier) + stat(a, "sd", tier) * self.spirit(u)) * DT
            for v in self.enemies_near(u, z["pos"], stat(a, "radius", tier)):
                if v.kind == "hero":
                    out = z["walk"].get(v.uid)
                    if out is None:                              # first time inside: does it read it and leave?
                        left = self._area_dodge(u, v, z["pos"], stat(a, "radius", tier), z["window"], a["name"])
                        out = z["walk"][v.uid] = (self.t + ZONE_WALK_OUT) if left else -1.0
                    if out > 0 and self.t > out:
                        continue
                amt = per
                if v.kind == "trooper" and "trooper_bonus" in a:
                    amt *= 1 + stat(a, "trooper_bonus", tier)
                if v.kind == "hero" and "max_hp" in a and stat(a, "max_hp", tier):
                    amt += stat(a, "max_hp", tier) * v.max_hp * DT
                self.deal(u, v, amt, "sd", a["name"])
                if "slow" in a and stat(a, "slow", tier):           # Deluge's rain slows while inside
                    self.cc(v, "slow", stat(a, "slow", tier), 0.25, u)

    def _banner_tick(self):
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "banner_run", None)]:
            br = u.banner_run
            a, tier = u.kit[br["slot"]], br["tier"]
            if not u.alive or self.t + 1e-9 >= br["until"]:
                u.banner_run = None                              # never recast: it expires with no slam
                self.event("banner_expired", name=u.name)
                continue
            if self.t + 1e-9 >= br["next_drop"]:
                br["trail"].append((u.pos, self.t + stat(a, "trail_life", tier)))
                br["next_drop"] = round(self.t + 0.5, 6)
        for u in [x for x in self.units.values() if x.kind == "hero"]:   # trails outlive the run (4 s each)
            br = getattr(u, "banner_run", None)
            pts = (br["trail"] if br else []) + getattr(u, "old_trail", [])
            pts = [p for p in pts if p[1] > self.t]
            if br:
                br["trail"] = [p for p in br["trail"] if p[1] > self.t]
            u.old_trail = [p for p in getattr(u, "old_trail", []) if p[1] > self.t]
            if not pts:
                continue
            slot = next(i for i, k in enumerate(u.kit) if k["kind"] == "banner")
            a, tier = u.kit[slot], (br["tier"] if br else u.ab[slot]["tier"])
            half = stat(a, "trail_width", tier) / 2.0
            for m in self.allies_near(u, u.pos, 60.0):
                if m is u:
                    continue                                    # the trail is for his allies; he has his own +25%
                if any(dist(m.pos, p[0]) <= half + 1e-9 for p in pts):
                    self.refresh_status(m, "move_pct", stat(a, "ally_move", tier), stat(a, "keep", tier), u,
                                        "Rally trail")
                    if stat(a, "dmg_resist", tier):
                        self.refresh_status(m, "resist", stat(a, "dmg_resist", tier), 0.25, u, "Rally")
                        m.st["resist"][-1][3]["type"] = "both"
        for b in list(self.banners):
            u = self.units.get(b["owner"])
            if u is None or self.t > b["until"] + 1e-9:
                self.banners.remove(b)
                continue
            for m in self.allies_near(u, b["pos"], b["radius"]):
                self.refresh_status(m, "no_slow", 1, 0.25, u, "Rally banner")
                if b["resist"]:
                    self.refresh_status(m, "resist", b["resist"], 0.25, u, "Rally")
                    m.st["resist"][-1][3]["type"] = "both"

    def _wards_tick(self):
        for z in list(self.wards):
            u = self.units.get(z["owner"])
            if u is None or not u.alive or self.t > z["until"] + 1e-9:
                self.wards.remove(z)
                continue
            for m in self.allies_near(u, u.pos, z["radius"]):
                self.refresh_status(m, "resist", z["val"], 0.25, u, "Warden's Veil")
                m.st["resist"][-1][3]["type"] = "sd"

    # =============== casting ===============
    def o2_check_target(self, u, a, tier, target):
        """Targeted casts: the target must be valid and in range. Returns an error or None."""
        k = a["kind"]
        tu = self.units.get(target) if target is not None else None
        if tu is None or not tu.alive:
            return "no target"
        if k == "choir":                                    # Elowen: a friendly minion or another allied Hero
            if tu.team != u.team or tu is u or tu.kind not in ("hero", "trooper"):
                return "needs a friendly minion or another allied Hero"
        elif k in ALLY_KINDS:
            if tu.team != u.team or (tu is u and k not in SELF_OK_KINDS) or tu.kind != "hero":
                return "needs another allied Hero"
        else:
            if tu.team == u.team or tu.kind in ("structure", "trap"):
                return "needs an enemy"
            if k in HERO_ONLY and tu.kind != "hero":
                return "needs an enemy Hero"
            if tu.kind == "hero" and self.invisible(tu):
                return "invisible"                      # Vanish (fog is the brain's job: it aims only at what it sees)
        if dist(u.pos, tu.pos) > stat(a, "range", tier) + 1e-9:
            return "out of range"
        return None

    def o2_recast(self, u, slot):
        a = u.kit[slot]
        br = getattr(u, "banner_run", None)
        if a["kind"] != "banner" or not br:
            return False
        tier = br["tier"]
        u.st["move_pct"] = [s for s in u.st.get("move_pct", []) if s[3].get("from") != "Rally run"]
        u.old_trail = getattr(u, "old_trail", []) + br["trail"]
        u.banner_run = None

        def slam(u=u, a=a, tier=tier):                     # lands on the next tick, like every effect
            if not u.alive:
                return
            r = stat(a, "radius", tier)
            dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
            hit = self.enemies_near(u, u.pos, r)
            for v in hit:
                self.deal(u, v, dmg, "ad", a["name"])
            self._o2_lists()
            self.banners.append({"owner": u.uid, "pos": u.pos, "radius": r,
                                 "until": self.t + stat(a, "banner_time", tier), "resist": stat(a, "dmg_resist", tier)})
            self.event("banner_slam", name=u.name, team=u.team, hit=[v.name for v in hit if v.kind == "hero"])
        self.later.append(slam)
        return True

    # =============== the 24 abilities ===============
    # ---- Grimstag ----
    def _fire_appraise(self, u, a, c):                                   # Rough Estimate
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
        val = stat(a, "shred", tier) + (stat(a, "shred_rich", tier) if u.souls_earned > v.souls_earned else 0.0)
        dur = stat(a, "shred_time", tier)
        v.st["shred"] = [s for s in v.st.get("shred", []) if s[3].get("from") != a["name"]]   # doesn't stack
        self.cc(v, "shred", val, dur, u, {"type": "ad", "from": a["name"]})
        self.refresh_status(u, "resist", val, dur, u, a["name"])
        u.st["resist"][-1][3]["type"] = "ad"
        if stat(a, "slow", tier):
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "move_time", tier), u)
            self.refresh_status(u, "move_pct", stat(a, "self_move", tier), stat(a, "move_time", tier), u, a["name"])
        self.event("appraise", name=u.name, target=v.name, shred=round(val, 3))

    def _fire_hook(self, u, a, c):                                       # Hook Drag
        from .abilities import BODY
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L, half = stat(a, "range", tier), stat(a, "width", tier) / 2.0
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        hit = []
        for v in self.enemies_near(u, u.pos, L + half):
            p = self._start.get(v.uid, v.pos)
            w = (p[0] - u.pos[0], p[1] - u.pos[1])
            along = w[0] * d[0] + w[1] * d[1]
            lat = abs(w[0] * d[1] - w[1] * d[0])
            if along < 0 or along > L + 1e-9 or lat > half + 1e-9:
                continue
            if v.kind == "hero" and self.dodged(u, v, stat(a, "cast", tier), half + BODY - lat, a["name"]):
                continue
            hit.append(v)
            self.deal(u, v, dmg, "ad", a["name"])
            self.cc(v, "displace", 1, 0, u, {"to": _add(u.pos, d, stat(a, "pull_to", tier)),
                                             "time": stat(a, "pull_time", tier), "kind": "pull"})
        self.event("hook", name=u.name, team=u.team, hit=[v.name for v in hit if v.kind == "hero"], n=len(hit))

    def _fire_sweep(self, u, a, c):                                      # Spiked Sweep, Cold Cone, Splitshot
        tier = c["tier"]
        d = self._aim_dir(u, c)
        dtype = "ad" if "ad" in a else "sd"
        dmg = stat(a, "damage", tier) + (stat(a, "ad", tier) * u.damage if dtype == "ad"
                                         else stat(a, "sd", tier) * self.spirit(u))
        hit = []
        for v in self.in_cone_units(u, u.pos, d, stat(a, "range", tier), half_angle=stat(a, "angle", tier) / 2):
            if v.kind == "hero" and self.dodged(u, v, stat(a, "cast", tier), CONE_DODGE_NEED, a["name"]):
                continue
            hit.append(v)
            amt = dmg * (1 + stat(a, "trooper_bonus", tier)) if v.kind == "trooper" and "trooper_bonus" in a else dmg
            self.deal(u, v, amt, dtype, a["name"])
            if "slow" in a and stat(a, "slow", tier):
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
        self.event("sweep", name=u.name, ability=a["name"], hit=[v.name for v in hit if v.kind == "hero"], n=len(hit))

    def _fire_banner(self, u, a, c):                                     # Rally, phase 1
        tier = c["tier"]
        u.banner_run = {"until": self.t + stat(a, "run", tier), "tier": tier, "slot": c["slot"], "trail": [],
                        "next_drop": self.t}
        self.refresh_status(u, "move_pct", stat(a, "self_move", tier), stat(a, "run", tier), u, "Rally run")
        self.event("banner_run", name=u.name, team=u.team)

    # ---- Rev ----
    def _fire_empower(self, u, a, c):                                    # Vow Bind
        tier = c["tier"]
        win = stat(a, "window", tier)
        u.st["vow"] = []
        self.add_status(u, "vow", 1, win, u, {"damage": stat(a, "damage", tier), "sd": stat(a, "sd", tier),
                                              "root": stat(a, "root", tier)})
        extra = max(0.0, stat(a, "reach", tier) - u.range)
        if extra:
            self.refresh_status(u, "range_flat", extra, win, u, "Vow Bind")

    def _fire_ground_zone(self, u, a, c):                                # Argent Pillar, Skyfall
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
            pt = _add(u.pos, d, R)
        start = self.t + stat(a, "land", tier)
        self._o2_lists()
        self.gzones.append({"owner": u.uid, "a": a, "tier": tier, "pos": pt, "start": start,
                            "until": start + stat(a, "duration", tier), "walk": {},
                            "window": stat(a, "cast", tier) + stat(a, "land", tier) + ZONE_WALK_OUT})
        self.event("zone", name=u.name, ability=a["name"], pos=(round(pt[0], 2), round(pt[1], 2)))

    def _fire_ward(self, u, a, c):                                       # Warden's Veil
        tier = c["tier"]
        self._o2_lists()
        self.wards.append({"owner": u.uid, "until": self.t + stat(a, "duration", tier), "radius": stat(a, "radius", tier),
                           "val": stat(a, "sd_resist", tier)})
        if stat(a, "move_pct", tier):
            for m in self.allies_near(u, u.pos, stat(a, "radius", tier)):
                self.refresh_status(m, "move_pct", stat(a, "move_pct", tier), stat(a, "move_time", tier), u, a["name"])

    def _fire_ascend(self, u, a, c):                                     # Ascendant Form
        tier = c["tier"]
        self.add_status(u, "ascend", 1, stat(a, "duration", tier), u)
        if stat(a, "dispel", tier):
            self.full_dispel(u)                           # Roster: full dispel on cast (non-ultimate debuffs)
        self.event("ascend", name=u.name, team=u.team, tier=tier)

    # ---- Vaelos ----
    def _fire_fireball(self, u, a, c):                                   # Cinder Burst
        tier = c["tier"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        r = stat(a, "radius", tier)
        base = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)

        def burst(u, z, share=1.0, window=stat(a, "cast", tier) + stat(a, "land", tier)):
            hit = [v for v in self.enemies_near(u, pt, r, pos={}) if not self._area_dodge(u, v, pt, r, window, a["name"])]
            for v in hit:
                self.deal(u, v, base * share, "sd", a["name"])
            self.event("burst", name=u.name, ability=a["name"], hit=[v.name for v in hit if v.kind == "hero"],
                       second=share < 1.0)
        self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "land", tier), "fn": burst})
        if stat(a, "second", tier):
            sh = stat(a, "second", tier)
            self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "land", tier) + stat(a, "second_delay", tier),
                               "fn": lambda u, z, sh=sh: burst(u, z, sh, stat(a, "second_delay", tier))})

    def _fire_chain(self, u, a, c):                                      # Chain Lightning
        tier, first = c["tier"], self.units.get(c.get("target"))
        if first is None or not first.alive:
            return
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hops = {"left": stat(a, "jumps", tier), "hit": set()}

        def zap(v):
            hops["hit"].add(v.uid)
            more = stat(a, "minion_more", tier) if v.kind == "trooper" and "minion_more" in a else 0.0   # 1.1
            self.deal(u, v, dmg * (1 + more), "sd", a["name"])
            if v.kind == "hero" and stat(a, "stun", tier):
                self.cc(v, "stun", 1, stat(a, "stun", tier), u)
            if hops["left"] <= 0:
                return
            nxt = [x for x in self.enemies_near(u, v.pos, stat(a, "jump", tier), pos={}) if x.uid not in hops["hit"]]
            if not nxt:
                return
            hops["left"] -= 1
            n = nxt[0]
            self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "hop", tier),
                               "fn": lambda uu, z, n=n: zap(n) if n.alive else None})
        zap(first)

    # ---- Mara ----
    def _fire_mark(self, u, a, c):                                       # Quarry
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        v.st["quarry"] = [s for s in v.st.get("quarry", []) if s[2] != u.uid]
        self.add_status(v, "quarry", 1, stat(a, "duration", tier), u,
                        {"bonus": stat(a, "bonus", tier), "ad": stat(a, "ad", tier)})
        if stat(a, "slow", tier):                                        # T3 slows on the mark (1.2.2)
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
        self.event("mark", name=u.name, target=v.name)

    def _fire_roll(self, u, a, c):                                       # Slip Roll
        tier = c["tier"]
        d = self._aim_dir(u, c)
        as_ = stat(a, "attack_speed", tier)

        def done(u=u):
            if as_:
                self.refresh_status(u, "attack_speed", as_, stat(a, "as_time", tier), u, a["name"])
        self._start_motion(u, _add(u.pos, d, stat(a, "distance", tier)), stat(a, "dash_time", tier), on_end=done,
                           kind="roll")

    def _fire_hailfire(self, u, a, c):                                   # Hailfire
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "attack_speed", stat(a, "attack_speed", tier), dur, u, a["name"])
        self.refresh_status(u, "range_flat", stat(a, "range_flat", tier), dur, u, a["name"])
        self.event("hailfire", name=u.name, team=u.team)

    # ---- Allegro ----
    def _fire_heckle(self, u, a, c):                                     # Heckle
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        v.st["weaken"] = [s for s in v.st.get("weaken", []) if s[3].get("from") != a["name"]]
        self.cc(v, "weaken", stat(a, "weaken", tier), stat(a, "weaken_time", tier), u, {"from": a["name"]})
        if stat(a, "slow", tier):
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)

    def _fire_inspire(self, u, a, c):                                    # Fanfare
        tier, m = c["tier"], self.units.get(c.get("target"))
        if m is None or not m.alive:
            return
        val = stat(a, "bonus", tier) + stat(a, "sd", tier) * self.spirit(u)
        self.refresh_status(m, "bonus_hit_sd", val, stat(a, "duration", tier), u, a["name"])
        if stat(a, "move_pct", tier):
            self.refresh_status(m, "move_pct", stat(a, "move_pct", tier), stat(a, "move_time", tier), u, a["name"])
        self.event("inspire", name=u.name, target=m.name)

    def _fire_ally_heal(self, u, a, c):                                  # Lullaby
        tier, m = c["tier"], self.units.get(c.get("target"))
        if m is None or not m.alive:
            return
        amt = stat(a, "heal", tier) + stat(a, "sd", tier) * self.spirit(u)
        self.heal(m, amt, u)
        if stat(a, "self_share", tier):
            self.heal(u, amt * stat(a, "self_share", tier), u)
        self.event("ally_heal", name=u.name, target=m.name, amount=round(amt, 1))

    def _fire_fan(self, u, a, c):                                        # Fan Favorite
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        amt = stat(a, "heal", tier) + stat(a, "sd", tier) * self.spirit(u)
        mates = self.allies_near(u, u.pos, stat(a, "radius", tier))
        for m in mates:
            self.heal(m, amt, u)
            self.refresh_status(m, "ad_pct", stat(a, "ad_pct", tier), dur, u, a["name"])
            self.refresh_status(m, "move_pct", stat(a, "move_pct", tier), dur, u, a["name"])
        self.event("fan_favorite", name=u.name, team=u.team, allies=[m.name for m in mates])

    # ---- Lilith ----
    def _fire_strike(self, u, a, c):                                     # Ambush, Assassinate
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive or dist(u.pos, v.pos) > u.range + 3.0:
            return self.event("strike_missed", name=u.name, ability=a["name"])
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        if "isolated" in a:
            alone = not any(x.kind == "hero" and x.alive and x.team == v.team and x is not v and
                            dist(x.pos, v.pos) <= stat(a, "iso_radius", tier) for x in self.units.values())
            if alone:
                dmg *= 1 + stat(a, "isolated", tier)
        if "missing" in a:
            dmg += stat(a, "missing", tier) * (v.max_hp - v.hp)
        self.deal(u, v, dmg, "ad", a["name"])
        self.event("strike", name=u.name, ability=a["name"], target=v.name)

    # ---- Yago (phase 1, Dec 13) ----
    def _fire_chug(self, u, a, c):                                       # Liquid Courage
        tier = c["tier"]
        self.refresh_status(u, "resist", stat(a, "dr", tier), stat(a, "dr_time", tier), u, a["name"])
        u.st["resist"][-1][3]["type"] = "both"                # damage reduction: both damage types
        u.st["charged"] = [(stat(a, "bonus", tier), round(self.t + stat(a, "window", tier), 6), u.uid,
                            {"left": float("inf"), "ad": stat(a, "ad", tier), "from": a["name"],   # every auto, 5 s (Dec 16)
                             "type": "both"})]
        self.event("chug", name=u.name, team=u.team)

    def _fire_cask(self, u, a, c):                                       # Cask Bomb
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def burst(p, where, direct=None, u=u, a=a, tier=tier):
            dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
            hit = self.enemies_near(u, where, stat(a, "radius", tier))
            for v in hit:
                self.deal(u, v, dmg, "ad", a["name"])
                if v.kind == "hero":
                    self.cc(v, "silence", 1, stat(a, "silence", tier), u)
            self.event("cask_burst", name=u.name, pos=(round(where[0], 2), round(where[1], 2)), hit=[v.name for v in hit])
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "cask", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "all",
                                 "on_hit": lambda p, v, where: burst(p, where, v), "on_end": burst})
        # PICK: a cask that reaches its range without hitting anyone bursts there (as Broadside Blast does)

    def _fire_shared_round(self, u, a, c):                               # Shared Round
        tier = c["tier"]
        foes = [v for v in self.enemies_near(u, u.pos, stat(a, "radius", tier), heroes_only=True, pos={})]
        if not foes:
            return self.event("shared_round_missed", name=u.name)
        v = foes[0]
        dur = stat(a, "stun", tier)
        self.cc(v, "stun", 1, dur, u, {"from": a["name"]})
        self.add_status(u, "stun", 1, dur, u, {"self": True, "from": a["name"]})   # Yago too (not crowd control on him)
        if stat(a, "self_resist", tier):                   # Dec 16 (Dan): 6% AD and SD Resist on cast for 3 s
            self.refresh_status(u, "resist", stat(a, "self_resist", tier), stat(a, "self_resist_time", tier), u,
                                a["name"])
            u.st["resist"][-1][3]["type"] = "both"
        u.shared = {"on": v.uid, "until": round(self.t + dur, 6), "slot": c["slot"]}
        dots = [d for d in getattr(v, "dots", []) if not (d["src"] == u.uid and d["name"] == a["name"])]
        dots.append({"src": u.uid, "name": a["name"], "dps": stat(a, "dps", tier), "ad": stat(a, "ad_ps", tier),
                     "type": "ad", "until": self.t + dur, "ult": True,
                     "lifesteal": stat(a, "lifesteal", tier)})     # Dan, Dec 17 (1.0.E): Yago heals 100% of the brew's damage
        v.dots = dots
        if stat(a, "regen", tier):
            self.later.append(lambda u=u, a=a, tier=tier, dur=dur: self.add_status(
                u, "regen", stat(a, "regen", tier), stat(a, "regen_time", tier) + dur, u, {"from": a["name"]}))
        self.event("shared_round", name=u.name, target=v.name)

    # ---- Hester (phase 1, Dec 13) ----
    def _fire_tonic(self, u, a, c):                                      # Bright Tonic
        tier, m = c["tier"], self.units.get(c.get("target"), u)
        if m is None or not m.alive:
            return
        hps = (stat(a, "hps", tier) + stat(a, "sd", tier) * self.spirit(u)) * (1 + self.heal_power(u))
        self.refresh_status(m, "regen", hps, stat(a, "duration", tier), u, a["name"])
        self.event("tonic", name=u.name, target=m.name)

    def _fire_whet(self, u, a, c):                                       # Whetstone Dust
        tier, m = c["tier"], self.units.get(c.get("target"), u)
        if m is None or not m.alive:
            return
        dur = stat(a, "duration", tier)
        self.refresh_status(m, "attack_speed", stat(a, "attack_speed", tier), dur, u, a["name"])
        self.refresh_status(m, "ad_pct", stat(a, "ad_pct", tier), dur, u, a["name"])
        self.event("whet", name=u.name, target=m.name)

    def _fire_powder(self, u, a, c):                                     # Hardening Powder
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        r = stat(a, "radius", tier)
        shield = stat(a, "barrier", tier) + stat(a, "barrier_sd", tier) * self.spirit(u)
        for m in self.allies_near(u, pt, r):
            self.grant_barrier(m, shield, self.t + stat(a, "barrier_time", tier), u)
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hit = self.enemies_near(u, pt, r)
        for v in hit:
            self.deal(u, v, dmg, "sd", a["name"])
        self.event("powder", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)), hit=[v.name for v in hit])

    # ---- Maelyn (phase 1, Dec 13) ----
    def _fire_breach(self, u, a, c):                                     # Breach
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        mode = c.get("direction") or "away"                  # "away" from her or "toward" her, or a unit vector
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hit = self.enemies_near(u, pt, stat(a, "radius", tier))
        for v in hit:
            self.deal(u, v, dmg, "sd", a["name"])
            if mode in ("away", "toward"):
                dv = (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1])
                d = self._dir(u, dv if mode == "away" else (-dv[0], -dv[1]))
            else:
                d = mode
            L = stat(a, "knockback", tier)
            if mode == "toward":
                L = min(L, max(0.0, dist(u.pos, v.pos) - 1.5))   # a pull stops at her feet (PICK)
            self.cc(v, "displace", 1, stat(a, "knock_time", tier), u,
                    {"to": _add(v.pos, d, L), "time": stat(a, "knock_time", tier), "kind": "knockback"})
        self.event("breach", name=u.name, mode=mode if isinstance(mode, str) else "aimed", hit=[v.name for v in hit])

    def _fire_current(self, u, a, c):                                    # Rushing Current
        tier = c["tier"]
        d = self._aim_dir(u, c)
        b = _add(u.pos, d, stat(a, "range", tier))
        half = stat(a, "width", tier) / 2
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hit = [v for v in self.enemies_near(u, u.pos, stat(a, "range", tier) + half)
               if point_seg_dist(self._start.get(v.uid, v.pos), u.pos, b) <= half + 1e-9]
        for v in hit:
            self.deal(u, v, dmg, "sd", a["name"])
        self._o2_lists()
        self.currents.append({"owner": u.uid, "team": u.team, "a": a, "tier": tier, "from": u.pos, "to": b,
                              "half": half, "until": self.t + stat(a, "life", tier)})
        self.event("current", name=u.name, hit=[v.name for v in hit])

    def _currents_tick(self):
        for z in list(self.currents):
            if self.t + 1e-9 >= z["until"]:
                self.currents.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            for m in self.units.values():
                if m.kind == "hero" and m.alive and m.team == z["team"] and \
                        point_seg_dist(m.pos, z["from"], z["to"]) <= z["half"] + 1e-9:
                    self.refresh_status(m, "move_pct", stat(a, "move_pct", tier), DT + stat(a, "linger", tier),
                                        self.units.get(z["owner"]), a["name"])

    def _fire_shell(self, u, a, c):                                      # Maelstrom Shell
        tier, m = c["tier"], self.units.get(c.get("target"), u)
        if m is None or not m.alive:
            return
        wrap = stat(a, "wrap", tier)
        self.grant_overhealth(m, stat(a, "overhealth", tier), self.t + wrap, u)
        self.refresh_status(m, "move_pct", stat(a, "move_pct", tier), wrap, u, a["name"])
        self._o2_lists()
        self.shells.append({"owner": u.uid, "on": m.uid, "a": a, "tier": tier, "at": round(self.t + wrap, 6)})
        self.event("shell", name=u.name, on=m.name)

    def _shells_tick(self):
        for z in list(self.shells):
            if self.t + 1e-9 < z["at"]:
                continue
            self.shells.remove(z)
            u, m, a, tier = self.units.get(z["owner"]), self.units.get(z["on"]), z["a"], z["tier"]
            if u is None or m is None or not m.alive:
                continue
            self._ult_ctx = True                                # the burst is the ultimate's
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            hit = self.enemies_near(u, m.pos, stat(a, "radius", tier), pos={})
            for v in hit:
                self.deal(u, v, dmg, "sd", a["name"])
                if v.kind == "hero":
                    self.cc(v, "stun", 1, stat(a, "stun", tier), u)
            self._ult_ctx = False
            self.heal(m, stat(a, "heal", tier) + stat(a, "heal_sd", tier) * self.spirit(u), u)
            self.event("shell_burst", name=u.name, on=m.name, hit=[v.name for v in hit])

    # ---- Thalia (phase 1, Dec 13) ----
    def _fire_pierce_line(self, u, a, c):                                # Rune Shot
        tier = c["tier"]
        d = self._aim_dir(u, c)
        b = _add(u.pos, d, stat(a, "range", tier))
        half = stat(a, "width", tier) / 2
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        hit = [v for v in self.enemies_near(u, u.pos, stat(a, "range", tier) + half)
               if point_seg_dist(self._start.get(v.uid, v.pos), u.pos, b) <= half + 1e-9]
        for v in hit:
            self.deal(u, v, dmg, "ad", a["name"])
        self.event("pierce_line", name=u.name, ability=a["name"], hit=[v.name for v in hit])

    def _fire_trailblazer(self, u, a, c):                                # Trailblazer (the active)
        tier = c["tier"]
        d = self._aim_dir(u, c)
        far = _add(u.pos, d, 400.0)                                      # across the whole map
        if not hasattr(self, "strips"):
            self.strips = []
        self.strips.append({"team": u.team, "a": u.pos, "b": far, "half": stat(a, "strip", tier) / 2,
                            "until": self.t + stat(a, "reveal_time", tier)})
        self.update_vision(force=True)
        self.event("trailblazer", name=u.name, team=u.team)

    def _fire_gallop(self, u, a, c):                                     # Wild Gallop
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), dur, u, a["name"])
        self.refresh_status(u, "ad_flat", stat(a, "ad_flat", tier), dur, u, a["name"])
        u.damage = (u.base_damage + self.ad_flat(u)) * (1 + self.ad_pct(u))
        self.event("gallop", name=u.name, team=u.team)

    def _fire_root_fan(self, u, a, c):                                   # Rootbreaker
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L, half, n = stat(a, "range", tier), stat(a, "width", tier) / 2, int(stat(a, "lines", tier))
        fan = math.radians(stat(a, "fan", tier))
        base = math.atan2(d[1], d[0])
        hit = {}
        for k in range(n):
            ang = base - fan / 2 + fan * k / max(1, n - 1)
            b = (u.pos[0] + math.cos(ang) * L, u.pos[1] + math.sin(ang) * L)
            for v in self.enemies_near(u, u.pos, L + half):
                if point_seg_dist(self._start.get(v.uid, v.pos), u.pos, b) <= half + 1e-9:
                    hit[v.uid] = v                                       # once each, however many lines touch it
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        for v in hit.values():
            self.deal(u, v, dmg, "ad", a["name"])
            if v.kind == "hero":
                self.cc(v, "root", 1, stat(a, "root", tier), u)
        self.event("root_fan", name=u.name, hit=[v.name for v in hit.values()])

    # ---- Kairon (phase 1, Dec 13) ----
    def _fire_band(self, u, a, c):                                       # Broad Stroke
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L, half = stat(a, "range", tier), stat(a, "band", tier) / 2
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hit = []
        for v in self.enemies_near(u, u.pos, L + half):
            p = self._start.get(v.uid, v.pos)
            along = (p[0] - u.pos[0]) * d[0] + (p[1] - u.pos[1]) * d[1]
            side = abs(-(p[0] - u.pos[0]) * d[1] + (p[1] - u.pos[1]) * d[0])
            if 0.0 <= along <= L + stat(a, "depth", tier) / 2 and side <= half + 1e-9:
                hit.append(v)
                self.deal(u, v, dmg, "sd", a["name"])
        self.event("band", name=u.name, hit=[v.name for v in hit])

    def _fire_ink_blot(self, u, a, c):                                   # Inkblot
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def burst(p, where, direct=None, u=u, a=a, tier=tier):
            full = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            hit = self.enemies_near(u, where, stat(a, "radius", tier))
            if direct is not None and direct not in hit:
                hit = [direct] + hit
            for v in hit:
                self.deal(u, v, full if v is direct else full * stat(a, "splash", tier), "sd", a["name"])
                self.cc(v, "disarm", 1, stat(a, "disarm", tier), u)
            self.event("ink_blot", name=u.name, direct=direct.name if direct else None, hit=[v.name for v in hit])
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "ink_blot", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "all",
                                 "on_hit": lambda p, v, where: burst(p, where, v), "on_end": burst})

    def _fire_paint_wall(self, u, a, c):                                 # Wet Paint
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        perp, half = (-d[1], d[0]), stat(a, "length", tier) / 2
        p0, p1 = _add(pt, perp, -half), _add(pt, perp, half)
        self._o2_lists()
        side = {v.uid: self._wall_side(v.pos, p0, p1) for v in self.units.values() if v.alive
                and v.kind in (("hero", "trooper", "neutral") if v.team != u.team else ("hero",))}
        self.paint_walls.append({"owner": u.uid, "a": a, "tier": tier, "p0": p0, "p1": p1, "side": side, "crossed": set(),
                                 "until": self.t + stat(a, "life", tier)})
        self.event("paint_wall", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    @staticmethod
    def _wall_side(p, p0, p1):
        return 1 if (p1[0] - p0[0]) * (p[1] - p0[1]) - (p1[1] - p0[1]) * (p[0] - p0[0]) >= 0 else -1

    def _paint_walls_tick(self):
        """Lines you cross (shared rule): an enemy whose side of the wall changes while within its length crossed it."""
        for z in list(self.paint_walls):
            u = self.units.get(z["owner"])
            if u is None or self.t + 1e-9 >= z["until"]:
                self.paint_walls.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            for v in self.units.values():
                ally = v.team == u.team                         # 1.3 (Dan, Dec 31): allied Heroes, Kairon too (PICK)
                if not v.alive or v.kind not in (("hero",) if ally else ("hero", "trooper", "neutral")):
                    continue
                s = self._wall_side(v.pos, z["p0"], z["p1"])
                old = z["side"].get(v.uid)
                z["side"][v.uid] = s
                if old is None or old == s or v.uid in z["crossed"]:
                    continue
                if point_seg_dist(v.pos, z["p0"], z["p1"]) > 1.5:      # went round the end, not through
                    continue
                z["crossed"].add(v.uid)
                if ally:                                        # +6% AD and SD Resist and 6 health a second for 4 s
                    dur = stat(a, "ally_time", tier)
                    self.refresh_status(v, "resist", stat(a, "ally_resist", tier), dur, u, a["name"])
                    v.st["resist"][-1][3]["type"] = "both"
                    self.refresh_status(v, "regen", stat(a, "ally_regen", tier), dur, u, a["name"])
                    self.event("wall_crossed_ally", name=v.name, wall=a["name"])
                    continue
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
                self.cc(v, "shred", stat(a, "shred", tier), stat(a, "shred_time", tier), u, {"type": "sd"})
                self.event("wall_crossed", name=v.name, wall=a["name"])

    def _fire_portrait(self, u, a, c):                                   # Portrait Paint
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        self._o2_lists()
        self.portraits = [p for p in self.portraits if p["owner"] != u.uid]
        self.portraits.append({"owner": u.uid, "on": v.uid, "a": a, "tier": tier, "ally": v.team == u.team,
                               "until": self.t + stat(a, "duration", tier)})
        self.event("portrait", name=u.name, on=v.name, ally=v.team == u.team)

    def _portraits_tick(self):
        for z in list(self.portraits):
            u, v, a, tier = self.units.get(z["owner"]), self.units.get(z["on"]), z["a"], z["tier"]
            why = None
            if self.t + 1e-9 >= z["until"]:
                why = "done"
            elif u is None or not u.alive or v is None or not v.alive:
                why = "gone"
            elif self.stunned(u) or self.silenced(u) or (u.motion and u.motion.get("forced")):
                why = "interrupted"                               # stun, silence, knock-back or pull on Kairon
            elif dist(u.pos, v.pos) > stat(a, "leash", tier) + 1e-9:
                why = "too far"
            if why:
                self.portraits.remove(z)
                self.event("portrait_end", name=u.name if u else None, why=why)
                continue
            if z["ally"]:
                self.heal(v, (stat(a, "heal", tier) + stat(a, "heal_sd", tier) * self.spirit(u)) * DT, u)
                self.refresh_status(v, "move_pct", stat(a, "move_pct", tier), 0.25, u, a["name"])
            else:
                self._ult_ctx = True
                self.deal(u, v, (stat(a, "dps", tier) + stat(a, "sd", tier) * self.spirit(u)) * DT, "sd", a["name"])
                self.cc(v, "slow", stat(a, "slow", tier), 0.25, u)
                self._ult_ctx = False

    # ---- timed effects ----
    def after(self, delay, fn, ult=False):
        """Run fn once, delay seconds from now (Faultline's second hit, Inner Vessel's exit)."""
        self._o2_lists()
        self.timers.append((round(self.t + delay, 6), fn, ult))

    def _timers_tick(self):
        due = [x for x in self.timers if self.t + 1e-9 >= x[0]]
        if not due:
            return
        self.timers = [x for x in self.timers if self.t + 1e-9 < x[0]]
        for _, fn, ult in due:
            self._ult_ctx = ult
            fn()
            self._ult_ctx = False

    # ---- Bluffstone (phase 1, Dec 13) ----
    def _fire_faultline(self, u, a, c):                                  # Faultline
        tier = c["tier"]
        d = self._aim_dir(u, c)
        p0, p1 = u.pos, _add(u.pos, d, stat(a, "range", tier))
        half = stat(a, "width", tier) / 2

        def hit(dmg, n, u=u, a=a, p0=p0, p1=p1, half=half):
            got = [v for v in self.enemies_near(u, p0, stat(a, "range", tier) + half, pos={})
                   if point_seg_dist(v.pos, p0, p1) <= half + 1e-9]
            for v in got:
                self.deal(u, v, dmg, "sd", a["name"])
            self.event("faultline", name=u.name, hit_n=n, hit=[v.name for v in got])
        hit(stat(a, "first", tier) + stat(a, "first_sd", tier) * self.spirit(u), 1)
        second = stat(a, "second", tier) + stat(a, "second_sd", tier) * self.spirit(u)
        self.after(stat(a, "delay", tier), lambda: hit(second, 2))        # erupts again a beat later

    def _fire_pit(self, u, a, c):                                        # Quicksand Pit
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        self._o2_lists()
        self.pits.append({"owner": u.uid, "a": a, "tier": tier, "pos": pt, "until": self.t + stat(a, "duration", tier),
                          "inside": {}, "rooted": set()})
        self.event("pit", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _pits_tick(self):
        for z in list(self.pits):
            u = self.units.get(z["owner"])
            if u is None or self.t + 1e-9 >= z["until"]:
                self.pits.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            r = stat(a, "radius", tier)
            now = set()
            for v in self.enemies_near(u, z["pos"], r):
                now.add(v.uid)
                self.cc(v, "slow", stat(a, "slow", tier), 0.25, u)
                since = z["inside"].setdefault(v.uid, self.t)
                if v.kind == "hero" and v.uid not in z["rooted"] and self.t - since >= stat(a, "root_after", tier) - 1e-9:
                    z["rooted"].add(v.uid)                       # once per enemy per pit
                    self.cc(v, "root", 1, stat(a, "root", tier), u)
            for uid in list(z["inside"]):
                if uid not in now:
                    del z["inside"][uid]                         # leaving resets the timer

    def _fire_vessel(self, u, a, c):                                     # Inner Vessel
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.add_status(u, "untouchable", 1, dur, u, {"from": a["name"]})
        u.path, u.target = [], None
        spot = u.pos

        def burst(u=u, a=a, tier=tier, spot=spot):
            if not u.alive:
                return
            u.pos = spot                                         # he reappears where he went in
            got = self.enemies_near(u, spot, stat(a, "radius", tier), pos={})
            for v in got:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            if stat(a, "move_pct", tier):
                self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), stat(a, "move_time", tier), u, a["name"])
            self.event("vessel_burst", name=u.name, hit=[v.name for v in got])
        dodge = getattr(u, "vessel_dodge", None) or {}
        u.vessel = {"burst": burst, "done": False, "slot": c["slot"], "out_at": dodge.get("out_at")}
        u.vessel_dodge = None

        def end(u=u):
            if u.vessel and not u.vessel["done"]:
                u.vessel["done"] = True
                u.vessel["burst"]()
        self.after(dur, end)
        self.event("vessel", name=u.name, team=u.team)

    def end_shared_round(self, u):
        """Dan, Dec 13: Yago can recast Shared Round to end it early - both stuns and the burn stop."""
        sr = getattr(u, "shared", None)
        if not sr or self.t + 1e-9 >= sr["until"]:
            return False
        u.shared = None
        u.st["stun"] = [s for s in u.st.get("stun", []) if s[3].get("from") != "Shared Round"]
        v = self.units.get(sr["on"])
        if v is not None:
            v.st["stun"] = [s for s in v.st.get("stun", []) if not (s[2] == u.uid and s[3].get("from") == "Shared Round")]
            v.dots = [d for d in getattr(v, "dots", []) if not (d["src"] == u.uid and d["name"] == "Shared Round")]
        self.event("shared_round_end", name=u.name)
        return True

    def end_vessel(self, u):
        """Any action ends Inner Vessel early (Roster): he comes out and the burst goes off now."""
        vs = getattr(u, "vessel", None)
        if not vs or vs["done"]:
            return False
        vs["done"] = True
        u.st["untouchable"] = [s for s in u.st.get("untouchable", []) if s[3].get("from") != "Inner Vessel"]
        self.later.append(vs["burst"])                    # lands on the next tick, like every ordered effect
        return True

    def _fire_wish(self, u, a, c):                                       # Deep Wish
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        self._o2_lists()
        self.wishes.append({"owner": u.uid, "team": u.team, "a": a, "tier": tier, "pos": pt,
                            "until": self.t + stat(a, "duration", tier)})
        self._wishes_tick()                                      # protects from this very tick
        self.event("wish", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _wishes_tick(self):
        for z in list(self.wishes):
            u = self.units.get(z["owner"])
            if self.t + 1e-9 >= z["until"]:
                self.wishes.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            for m in self.units.values():
                if m.kind == "hero" and m.alive and m.team == z["team"] and dist(m.pos, z["pos"]) <= stat(a, "radius", tier) + 1e-9:
                    self.refresh_status(m, "no_die", 1, 0.25, u, a["name"])
                    if stat(a, "heal_pct", tier):
                        self.heal(m, stat(a, "heal_pct", tier) * m.max_hp * DT, u)

    # ---- Ivar (phase 1, Dec 13) ----
    def _fire_gloaming(self, u, a, c):                                   # Gloaming
        tier = c["tier"]
        start = self.t + stat(a, "fade", tier)
        u.invis = {"from": start, "until": start + stat(a, "duration", tier), "seen_within": stat(a, "seen_within", tier),
                   "bonus": stat(a, "bonus", tier), "bonus_time": stat(a, "bonus_time", tier), "name": a["name"]}
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), stat(a, "fade", tier) + stat(a, "duration", tier),
                            u, a["name"])
        self.event("gloaming", name=u.name, team=u.team)

    def _fire_barbed_bolt(self, u, a, c):                                # Barbed Bolt
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def hit(p, v, where, u=u, a=a, tier=tier):
            dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
            if stat(a, "low_bonus", tier) and v.hp < stat(a, "low_at", tier) * v.max_hp:
                dmg *= 1 + stat(a, "low_bonus", tier)
            self.deal(u, v, dmg, "ad", a["name"])
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
            self.event("barbed_bolt", name=u.name, target=v.name)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "barbed_bolt", "pos": u.pos, "dir": d,
                                 "t0": self.t, "speed": stat(a, "speed", tier), "left": stat(a, "range", tier),
                                 "hits": "heroes", "on_hit": hit})

    def _fire_murk(self, u, a, c):                                       # Murk Flask
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        self._o2_lists()
        if stat(a, "damage", tier) or stat(a, "ad", tier):         # Dec 16 (2nd round): 30 + 15% AD once, on landing,
            for v in self.enemies_near(u, pt, stat(a, "radius", tier)):    # to every enemy in the cloud (not per second)
                mult = (stat(a, "npc_mult", tier) or 1.0) if v.kind not in ("hero", "structure") else 1.0
                self.deal(u, v, (stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage) * mult, "ad", a["name"])
                # Dan, Dec 17 (1.0.E): 170% to every NPC (troopers, camps, Basilisks, Manticore, Tarrasque)
        self.murks.append({"owner": u.uid, "a": a, "tier": tier, "pos": pt, "until": self.t + stat(a, "duration", tier)})
        self.event("murk", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _murks_tick(self):
        for z in list(self.murks):
            u = self.units.get(z["owner"])
            if u is None or self.t + 1e-9 >= z["until"]:
                self.murks.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            r = stat(a, "radius", tier)
            for v in self.enemies_near(u, z["pos"], r, heroes_only=True):
                self.cc(v, "nearsight", 1, 0.25, u)
            if u.alive and dist(u.pos, z["pos"]) <= r + 1e-9:
                self.refresh_status(u, "move_pct", stat(a, "self_move", tier), 0.25, u, a["name"])

    def _fire_nailstorm(self, u, a, c):                                  # Nailstorm
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "nailstorm", stat(a, "pierce", tier), dur, u, a["name"])
        u.st["nailstorm"][-1][3].update(bonus=stat(a, "bonus", tier), width=stat(a, "pierce_width", tier))
        self.refresh_status(u, "range_flat", stat(a, "range_flat", tier), dur, u, a["name"])
        self.event("nailstorm", name=u.name, team=u.team)

    # ---- Puck (phase 1, Dec 13) ----
    def _fire_ripple(self, u, a, c):                                     # Ripple Slam
        tier = c["tier"]
        got = self.enemies_near(u, u.pos, stat(a, "radius", tier))
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.cc(v, "knockup", 1, stat(a, "knockup", tier), u)
        self.event("ripple", name=u.name, hit=[v.name for v in got])

    def _fire_shelter(self, u, a, c):                                    # Shelter Step
        tier = c["tier"]
        m = self.units.get(c.get("target")) if c.get("target") is not None else None
        shield = stat(a, "barrier", tier) + stat(a, "sd", tier) * self.spirit(u)
        until = self.t + stat(a, "dash_time", tier) + stat(a, "barrier_time", tier)
        if m is not None and m.alive and m.team == u.team and m.kind in ("hero", "trooper") and m is not u:
            d = self._dir(u, (m.pos[0] - u.pos[0], m.pos[1] - u.pos[1]))
            L = max(0.0, min(stat(a, "range", tier), dist(u.pos, m.pos) - 1.0))      # stops beside them (PICK)
            self._start_motion(u, _add(u.pos, d, L), stat(a, "dash_time", tier), kind="shelter")
            if m.kind == "hero":
                self.grant_barrier(m, shield, until, u)
            self.grant_barrier(u, shield, until, u)
            self.event("shelter", name=u.name, to=m.name)
        else:
            d = self._aim_dir(u, c)
            self._start_motion(u, _add(u.pos, d, stat(a, "distance", tier)), stat(a, "dash_time", tier), kind="shelter")
            self.grant_barrier(u, shield, until, u)
            self.event("shelter", name=u.name, to=None)

    def _fire_kinship(self, u, a, c):                                    # Kinship
        tier, m = c["tier"], self.units.get(c.get("target"))
        if m is None or not m.alive:
            return
        self._o2_lists()
        mine = [b for b in self.bonds if b["owner"] == u.uid and b["on"] != m.uid and self.t < b["until"]]
        keep = int(stat(a, "bonds", tier)) - 1                   # bonding someone new ends the oldest bond
        mine = sorted(mine, key=lambda b: b["until"])[-keep:] if keep > 0 else []
        self.bonds = [b for b in self.bonds if b["owner"] != u.uid] + mine + \
            [{"owner": u.uid, "on": m.uid, "a": a, "tier": tier, "until": self.t + stat(a, "duration", tier)}]
        self.event("kinship", name=u.name, on=m.name)

    def _bonds_tick(self):
        self.bonds = [b for b in self.bonds if self.t + 1e-9 < b["until"]]
        per_owner = {}
        for b in self.bonds:
            per_owner.setdefault(b["owner"], []).append(b)
        for oid, bs in per_owner.items():
            u = self.units.get(oid)
            if u is None or not u.alive:
                continue
            a, tier = bs[-1]["a"], bs[-1]["tier"]
            scale = stat(a, "per50", tier) * self.spirit(u) / 50.0
            close_any = False
            for b in bs:
                m = self.units.get(b["on"])
                if m is None or not m.alive:
                    continue
                close = dist(m.pos, u.pos) <= stat(a, "close", tier) + 1e-9
                close_any = close_any or close
                val = stat(a, "resist", tier) * (2 if close else 1) + scale
                self.refresh_status(m, "resist", val, 0.25, u, a["name"])
                m.st["resist"][-1][3]["type"] = "both"
            val = stat(a, "resist", tier) * (2 if close_any else 1) + scale
            self.refresh_status(u, "resist", val, 0.25, u, a["name"])            # Puck himself, once
            u.st["resist"][-1][3]["type"] = "both"

    def _fire_respite(self, u, a, c):                                    # Respite
        tier = c["tier"]
        r = stat(a, "radius", tier)
        mates = self.allies_near(u, u.pos, r)
        for m in mates:
            self.full_dispel(m)
        weak = stat(a, "weaken", tier) + 0.01 * u.damage / stat(a, "ad_per", tier)
        foes = self.enemies_near(u, u.pos, r, heroes_only=True)
        for v in foes:
            v.st["weaken"] = [s for s in v.st.get("weaken", []) if s[3].get("from") != a["name"]]
            self.cc(v, "weaken", weak, stat(a, "weaken_time", tier), u, {"from": a["name"]})
        self.event("respite", name=u.name, dispelled=[m.name for m in mates], weakened=[v.name for v in foes])

    # ---- Torvar (phase 2, Dec 13) ----
    def frenzy(self, u, amount, dur, key):
        self.refresh_status(u, "frenzy", amount, dur, u, key)

    def _fire_headlong(self, u, a, c):                                   # Headlong
        tier = c["tier"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)

        def land(u=u, a=a, tier=tier):
            got = self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={})
            for v in got:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            if any(v.kind == "hero" for v in got):
                self.frenzy(u, stat(a, "frenzy_hero", tier), stat(a, "frenzy_time", tier), a["name"])
            elif got:
                self.frenzy(u, stat(a, "frenzy_minion", tier), stat(a, "frenzy_time", tier), a["name"])
            self.event("headlong", name=u.name, hit=[v.name for v in got])
        self._start_motion(u, pt, stat(a, "leap_time", tier), airborne=True, on_end=land, kind="leap")

    def _fire_whirl(self, u, a, c):                                      # Whirling Axe
        tier = c["tier"]
        got = self.enemies_near(u, u.pos, stat(a, "radius", tier))
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        for v in got:
            self.deal(u, v, dmg * (1 + stat(a, "trooper_bonus", tier) if v.kind == "trooper" else 1.0), "ad", a["name"])
        if got:
            self.heal(u, len(got) * (stat(a, "heal", tier) + stat(a, "heal_rage", tier) * self.rage(u)), u)
        self.event("whirl", name=u.name, hit=[v.name for v in got])

    def _fire_longhaul(self, u, a, c):                                   # Longhaul
        tier, slot = c["tier"], c["slot"]
        d = self._aim_dir(u, c)
        u.ab[slot]["cd_until"] = float("inf")                # the cooldown starts when the chain ends (Roster)
        cd = stat(a, "cd", tier) * (1 - self.cdr(u))

        def hit(p, v, where, u=u, a=a, tier=tier, slot=slot, cd=cd):
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self._o2_lists()
            brk = max(stat(a, "break", tier), dist(u.pos, v.pos) + stat(a, "break_min", tier))
            self.chains.append({"owner": u.uid, "on": v.uid, "a": a, "tier": tier, "slot": slot, "cd": cd,
                                "until": self.t + stat(a, "chain", tier), "break": brk})
            self.event("longhaul", name=u.name, on=v.name)

        def miss(p, where, u=u, slot=slot, cd=cd):
            u.ab[slot]["cd_until"] = round(self.t + cd / 2, 6)  # a hook that hits nothing costs half
            self.event("longhaul_miss", name=u.name)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "longhaul", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "all",
                                 "on_hit": hit, "on_end": miss})

    def _end_chain(self, z, why):
        u = self.units.get(z["owner"])
        if z in self.chains:
            self.chains.remove(z)
        if u is not None:
            u.ab[z["slot"]]["cd_until"] = round(self.t + z["cd"], 6)
        self.event("chain_end", name=u.name if u else None, why=why)

    def _chains_tick(self):
        for z in list(self.chains):
            u, v = self.units.get(z["owner"]), self.units.get(z["on"])
            if self.t + 1e-9 >= z["until"]:
                self._end_chain(z, "timeout")
            elif u is None or not u.alive or v is None or not v.alive:
                self._end_chain(z, "gone")
            elif dist(u.pos, v.pos) > z["break"] + 1e-9:
                self._end_chain(z, "broken")

    def longhaul_recast(self, u, slot):
        """Launch along the chain and land beside the target (Roster)."""
        z = next((z for z in getattr(self, "chains", []) if z["owner"] == u.uid and z["slot"] == slot), None)
        if z is None or self.stunned(u) or self._has(u, "root") or self.grounded(u) or u.motion is not None:
            return False
        v, a, tier = self.units.get(z["on"]), z["a"], z["tier"]
        self._end_chain(z, "recast")
        if "launch_shield" in a:                     # 1.0.9 (Dan, Dec 18): a shield on recast, 30 + 80% AD for 4 s
            self.grant_barrier(u, stat(a, "launch_shield", tier) + stat(a, "launch_shield_ad", tier) * u.damage,
                               self.t + stat(a, "launch_shield_time", tier), u)
        d = self._dir(u, (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1]))
        to = _add(u.pos, d, max(0.0, dist(u.pos, v.pos) - 1.5))      # lands beside the target (1.5 m short, PICK)

        def land(u=u, v=v, a=a, tier=tier):
            if v.alive:
                self.deal(u, v, stat(a, "launch_damage", tier) + stat(a, "launch_ad", tier) * u.damage, "ad", a["name"])
            self.frenzy(u, stat(a, "frenzy", tier), stat(a, "frenzy_time", tier), a["name"] + " launch")
            self.event("longhaul_launch", name=u.name, on=v.name)
        self._start_motion(u, to, stat(a, "launch_time", tier), on_end=land, kind="launch")
        return True

    def _fire_warpath(self, u, a, c):                                    # Warpath
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "warpath", 1, dur, u, a["name"])
        u.st["warpath"][-1][3].update(floor=stat(a, "rage_floor", tier), heal_mult=stat(a, "heal_mult", tier),
                                       cleave_r=stat(a, "cleave_radius", tier), cleave_ad=stat(a, "cleave_ad", tier))
        self.refresh_status(u, "attack_speed", stat(a, "attack_speed", tier), dur, u, a["name"])
        if stat(a, "range_flat", tier):
            self.refresh_status(u, "range_flat", stat(a, "range_flat", tier), dur, u, a["name"])
        self.event("warpath", name=u.name, team=u.team)

    # ---- Jiao (phase 2, Dec 13) ----
    def _fire_still_point(self, u, a, c):                                # Still Point
        tier = c["tier"]
        win = stat(a, "window", tier)
        u.st["pin"] = [(1, round(self.t + win, 6), u.uid, {"bonus": stat(a, "bonus", tier), "ad": stat(a, "ad", tier),
                                                            "missing": stat(a, "missing", tier), "root": stat(a, "root", tier)})]
        self.refresh_status(u, "range_flat", max(0.0, stat(a, "reach", tier) - u.range), win, u, a["name"])
        self.event("still_point_ready", name=u.name)

    def _fire_vault(self, u, a, c):                                      # Crane Vault
        tier, slot = c["tier"], c["slot"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)

        def land(u=u, a=a, tier=tier, slot=slot):
            got = self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={})
            for v in got:
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
                if v.kind in ("trooper", "neutral"):              # 1.3 (Dan, Dec 31): her wave and camp clear
                    self.deal(u, v, stat(a, "land", tier) + stat(a, "land_ad", tier) * u.damage, "ad", a["name"])
            if any(v.kind == "hero" for v in got):                # the recast opens only if a Hero was caught
                u.vault = {"until": round(self.t + stat(a, "window", tier), 6), "slot": slot, "a": a, "tier": tier}
            self.event("vault", name=u.name, hit=[v.name for v in got])
        self._start_motion(u, pt, stat(a, "vault_time", tier), airborne=True, on_end=land, kind="leap")

    def vault_recast(self, u, slot):
        """Crane Vault's recast: a quick dash onto an enemy Hero within 6 m - only toward an enemy Hero (Roster)."""
        vt = getattr(u, "vault", None)
        if not vt or vt["slot"] != slot or self.t + 1e-9 >= vt["until"] or self.stunned(u) or self._has(u, "root") \
                or self.grounded(u) or u.motion is not None:
            return False
        a, tier = vt["a"], vt["tier"]
        foes = [v for v in self.enemies_near(u, u.pos, stat(a, "dash_range", tier), heroes_only=True, pos={})
                if not self.invisible(v)]
        if not foes:
            return False
        v = foes[0]
        u.vault = None
        d = self._dir(u, (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1]))
        to = _add(u.pos, d, max(0.0, dist(u.pos, v.pos) - 1.0))

        def land(u=u, v=v, a=a, tier=tier):
            if v.alive:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.event("vault_dash", name=u.name, on=v.name)
        self._start_motion(u, to, stat(a, "dash_time", tier), on_end=land, kind="dash")
        return True

    def _fire_deflect(self, u, a, c):                                    # Deflection
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "parry", 1, dur, u, a["name"])
        self.after(dur, lambda u=u, a=a, tier=tier: self.refresh_status(
            u, "attack_speed", stat(a, "attack_speed", tier), stat(a, "as_time", tier), u, a["name"]) if u.alive else None)
        self.event("deflect", name=u.name)

    def _fire_typhoon(self, u, a, c):                                    # Typhoon
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "typhoon", 1, dur, u, a["name"])
        self.refresh_status(u, "resist", stat(a, "dr", tier), dur, u, a["name"] + " guard")
        u.st["resist"][-1][3]["type"] = "both"
        if stat(a, "move_pct", tier):
            self.add_status(u, "move_pct", stat(a, "move_pct", tier), dur, u, {"decay": (self.t, self.t + dur)})
        u.cast, u.channel = None, None
        self._o2_lists()
        self.typhoons.append({"owner": u.uid, "a": a, "tier": tier, "until": self.t + dur, "hit": set()})
        self.event("typhoon", name=u.name, team=u.team)

    def _typhoons_tick(self):
        for z in list(self.typhoons):
            u = self.units.get(z["owner"])
            if u is None or not u.alive or self.t + 1e-9 >= z["until"]:
                self.typhoons.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            self._ult_ctx = True
            for v in self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={}):
                if v.uid not in z["hit"]:
                    z["hit"].add(v.uid)
                    self.cc(v, "knockup", 1, stat(a, "knockup", tier), u)      # the first time it touches each enemy
                self.deal(u, v, (stat(a, "dps", tier) + stat(a, "ad_ps", tier) * u.damage) * DT, "ad", a["name"])
            self._ult_ctx = False

    # ---- Syrelle (phase 2, Dec 13) ----
    def sentinels_strike(self, u, v):
        """Soul Sentinels: each sentinel strikes an enemy her ability just hit, and (1.0.11) a camp monster her basic
        attack just hit, with the monster bonus on camp monsters."""
        sn = self._st(u, "sentinels")
        if not sn or v is None or not v.alive:
            return
        n, ex = int(sn[0][0]), sn[0][3]
        k = 1.0 + ex.get("monster_bonus", 0.0) if v.kind == "neutral" else 1.0   # 1.0.11: +150% to camp monsters
        for _ in range(n):
            self.deal(u, v, (ex["damage"] + ex["sd"] * self.spirit(u)) * k, "sd", "Soul Sentinels")

    def _fire_curse(self, u, a, c):                                      # Binding Curse
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def hit(p, v, where, u=u, a=a, tier=tier):
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            if v.kind == "hero":
                self.cc(v, "silence", 1, stat(a, "silence", tier), u)
            self.sentinels_strike(u, v)
            self.event("curse", name=u.name, target=v.name)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "curse", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "all",
                                 "on_hit": hit})

    def _lunge(self, u, a, tier, d):
        """One Soulrend lunge: dash up to its distance, stopping at the first enemy in the way and striking it."""
        L = stat(a, "distance", tier)
        end = _add(u.pos, d, L)
        first = None
        for v in self.enemies_near(u, u.pos, L + 1.0, pos={}):
            if point_seg_dist(v.pos, u.pos, end) <= 1.0 + 1e-9:
                along = (v.pos[0] - u.pos[0]) * d[0] + (v.pos[1] - u.pos[1]) * d[1]
                if along >= -0.5 and (first is None or along < first[0]):
                    first = (along, v)
        rs = u.soulrend
        if first:
            along, v = first
            to = _add(u.pos, d, max(0.0, along - 1.0))

            def strike(u=u, v=v, a=a, tier=tier, rs=rs):
                if not v.alive:
                    return
                n = rs["hits"].get(v.uid, 0)
                self.deal(u, v, (stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)) *
                          (1 + stat(a, "same", tier) * n), "sd", a["name"])
                rs["hits"][v.uid] = n + 1
                self.sentinels_strike(u, v)
                self.event("soulrend_hit", name=u.name, target=v.name, n=n + 1)
            self._start_motion(u, to, stat(a, "dash_time", tier), on_end=strike, kind="dash")
        else:
            self._start_motion(u, end, stat(a, "dash_time", tier), kind="dash")

    def _fire_soulrend(self, u, a, c):                                   # Soulrend (first lunge)
        tier, slot = c["tier"], c["slot"]
        cd = stat(a, "cd", tier) * (1 - self.cdr(u))
        u.ab[slot]["cd_until"] = round(self.t + cd, 6)       # 1.2.1 (Dan, Dec 28): it starts with the first lunge
        u.soulrend = {"slot": slot, "a": a, "tier": tier, "left": int(stat(a, "lunges", tier)) - 1, "hits": {},
                      "until": round(self.t + stat(a, "window", tier), 6)}
        self._lunge(u, a, tier, self._aim_dir(u, c))
        if u.soulrend["left"] <= 0:
            self._end_soulrend(u)

    def _end_soulrend(self, u):
        rs = getattr(u, "soulrend", None)
        if rs:
            u.soulrend = None

    def soulrend_recast(self, u, slot, point=None):
        rs = getattr(u, "soulrend", None)
        if not rs or rs["slot"] != slot or self.t + 1e-9 >= rs["until"] or rs["left"] <= 0 or self.stunned(u) \
                or self._has(u, "root") or self.grounded(u) or u.motion is not None or self.silenced(u):
            return False
        pt = point or _add(u.pos, u.facing, 1.0)
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        u.facing = d
        rs["left"] -= 1
        rs["until"] = round(self.t + stat(rs["a"], "window", rs["tier"]), 6)
        self._lunge(u, rs["a"], rs["tier"], d)
        if rs["left"] <= 0:
            self._end_soulrend(u)
        return True

    def _fire_sentinels(self, u, a, c):                                  # Soul Sentinels
        tier = c["tier"]
        self.refresh_status(u, "sentinels", stat(a, "count", tier), stat(a, "duration", tier), u, a["name"])
        u.st["sentinels"][-1][3].update(damage=stat(a, "damage", tier), sd=stat(a, "sd", tier),
                                        monster_bonus=stat(a, "monster_bonus", tier) if "monster_bonus" in a else 0.0)
        self.event("sentinels", name=u.name, n=int(stat(a, "count", tier)))

    def _fire_hexfall(self, u, a, c):                                    # Hexfall: start charging
        tier, slot = c["tier"], c["slot"]
        full = stat(a, "charge", tier)
        u.hexfall = {"slot": slot, "a": a, "tier": tier, "t0": self.t, "full": round(self.t + full, 6), "aim": c.get("point")}
        self.refresh_status(u, "slow", stat(a, "charge_move", tier), full, u, a["name"])
        self.event("hexfall_charge", name=u.name)

    def _hexfall_tick(self):
        for u in [x for x in self.units.values() if getattr(x, "soulrend", None)]:
            if self.t + 1e-9 >= u.soulrend["until"]:
                self._end_soulrend(u)                         # the window ran out
        for u in [x for x in self.units.values() if getattr(x, "hexfall", None)]:
            hf = u.hexfall
            if not u.alive or self.stunned(u) or self.silenced(u):
                u.hexfall = None                              # interrupted: lost (PICK)
                u.st["slow"] = [s for s in u.st.get("slow", []) if s[3].get("from") != "Hexfall"]
                continue
            if self.t + 1e-9 >= hf["full"]:                   # releases on its own at full charge, at the nearest
                a, tier = hf["a"], hf["tier"]                 # enemy Hero in reach if there is one (PICK)
                foes = [v for v in self.enemies_near(u, u.pos, stat(a, "range_max", tier), heroes_only=True, pos={})
                        if not self.invisible(v)]
                self.hexfall_release(u, hf["slot"], foes[0].pos if foes else hf.get("aim"))

    def hexfall_release(self, u, slot, point=None):
        hf = getattr(u, "hexfall", None)
        if not hf or hf["slot"] != slot:
            return False
        a, tier = hf["a"], hf["tier"]
        u.hexfall = None
        u.st["slow"] = [s for s in u.st.get("slow", []) if s[3].get("from") != "Hexfall"]
        f = max(0.0, min(1.0, (self.t - hf["t0"]) / stat(a, "charge", tier)))
        lerp = lambda k: stat(a, k + "_min", tier) + (stat(a, k + "_max", tier) - stat(a, k + "_min", tier)) * f
        L, half = lerp("range"), lerp("width") / 2
        pt = point or hf.get("aim") or _add(u.pos, u.facing, L)
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        end = _add(u.pos, d, L)
        got = sorted([v for v in self.enemies_near(u, u.pos, L + half, pos={})
                      if point_seg_dist(v.pos, u.pos, end) <= half + 1e-9],
                     key=lambda v: (round(dist(u.pos, v.pos), 6), v.sym))
        dmg = lerp("dmg") + lerp("sd") * self.spirit(u)
        thr = stat(a, "execute", tier)

        def blast(u=u, got=got, dmg=dmg, a=a):                # lands on the next tick (a recast comes between ticks)
            self._ult_ctx = True
            for v in got:
                self.deal(u, v, dmg, "sd", a["name"])
            self._ult_ctx = False
            if got:
                self.sentinels_strike(u, got[0])              # once per cast, on the first enemy hit
            self.after(DT, execute)                           # after the hit has landed

        def execute(u=u, got=got, thr=thr):
            for v in got:
                if v.alive and v.kind == "hero" and v.hp < thr * v.max_hp and not self.cant_die(v):
                    self.event("execute", name=v.name, team=v.team, by=u.name)
                    v.hp = 0.0
                    self._die(v, u)
        self.later.append(blast)
        self.event("hexfall", name=u.name, charge=round(f, 2), hit=[v.name for v in got])
        return True

    # ---- Rhomir (phase 2, Dec 13) ----
    def _fire_salvo(self, u, a, c):                                      # Grand Salvo
        tier = c["tier"]
        aim = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))

        def launch(u=u, a=a, tier=tier, aim=aim):
            if not u.alive:
                return
            d = self._dir(u, (aim[0] - u.pos[0], aim[1] - u.pos[1]))    # steered toward his aim (Roster)

            def hit(p, v, where, u=u, a=a, tier=tier):
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "salvo", "pos": u.pos, "dir": d,
                                     "t0": self.t, "speed": stat(a, "speed", tier), "left": stat(a, "range", tier),
                                     "hits": "all", "on_hit": hit})
        launch()
        for k in range(1, int(stat(a, "missiles", tier))):
            self.after(stat(a, "gap", tier) * k, launch)
        self.event("salvo", name=u.name, n=int(stat(a, "missiles", tier)))

    def _fire_cage(self, u, a, c):                                       # Forcecage
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        self._o2_lists()
        rise = self.t + stat(a, "delay", tier)
        self.cages.append({"owner": u.uid, "team": u.team, "a": a, "tier": tier, "pos": pt, "rise": rise,
                           "until": rise + stat(a, "duration", tier), "inside": None})
        self.event("cage", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _cages_tick(self):
        """Lines you cross: an enemy touching the ring's edge, going in or out, is slowed; allies pass freely."""
        for z in list(self.cages):
            u = self.units.get(z["owner"])
            if self.t + 1e-9 >= z["until"]:
                self.cages.remove(z)
                continue
            if self.t + 1e-9 < z["rise"]:
                continue
            a, tier = z["a"], z["tier"]
            r = stat(a, "radius", tier)
            now = {v.uid: dist(v.pos, z["pos"]) <= r for v in self.units.values()
                   if v.alive and v.team != z["team"] and v.kind in ("hero", "trooper", "neutral")}
            if z["inside"] is None:
                z["inside"] = now
                continue
            for uid, ins in now.items():
                if uid in z["inside"] and z["inside"][uid] != ins and u is not None:
                    self.cc(self.units[uid], "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
                    self.event("cage_crossed", name=self.units[uid].name)
            z["inside"] = now

    def _fire_shove(self, u, a, c):                                      # Shove Off
        tier = c["tier"]
        got = self.enemies_near(u, u.pos, stat(a, "radius", tier))
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            d = self._dir(u, (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1]))
            self.cc(v, "displace", 1, stat(a, "knock_time", tier), u,
                    {"to": _add(v.pos, d, stat(a, "knockback", tier)), "time": stat(a, "knock_time", tier),
                     "kind": "knockback"})
            self.cc(v, "as_slow", stat(a, "as_slow", tier), stat(a, "as_time", tier), u)
        self.event("shove", name=u.name, hit=[v.name for v in got])

    def _fire_swap(self, u, a, c):                                       # Change of Scenery
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive or dist(u.pos, v.pos) > stat(a, "range", tier) + 3.0:
            return self.event("swap_missed", name=u.name)
        u.pos, v.pos = v.pos, u.pos
        u.path, v.path = [], []
        lock = stat(a, "lock", tier)
        self.cc(v, "stun", 1, lock, u)                                   # neither can act during the swap
        self.add_status(u, "stun", 1, lock, u, {"self": True, "from": a["name"]})
        self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        taken = sum(x for t0, x in getattr(u, "taken", []) if self.t - t0 <= stat(a, "taken_window", tier) + 1e-9)
        self.heal(u, stat(a, "heal", tier) + stat(a, "heal_taken", tier) * taken, u)
        self.event("swap", name=u.name, with_=v.name, taken=round(taken, 1))

    # ---- Nadaar (phase 2, Dec 13) ----
    def _fire_scales(self, u, a, c):                                     # Iron Scales
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.grant_barrier(u, stat(a, "barrier", tier) + stat(a, "sd", tier) * self.spirit(u), self.t + dur, u)
        self.refresh_status(u, "scales", stat(a, "thorns", tier), dur, u, a["name"])
        u.st["scales"][-1][3]["ad"] = stat(a, "ad", tier)
        self.event("scales", name=u.name)

    def scales_thorns(self, v, e):
        """Every enemy Hero that basic-attacks him takes 20 + AD share back (AD damage, PICK), barrier or not."""
        a = e["src"]
        if not (e["basic"] and a is not None and a.kind == "hero" and v.kind == "hero" and a.team != v.team
                and v.st.get("scales") and self._has(v, "scales")):
            return
        s = self._st(v, "scales")[0]
        self.carry.append({"src": v, "tgt": a, "amt": s[0] + s[3]["ad"] * v.damage, "type": "ad", "basic": False,
                           "ability": "Iron Scales", "heal_frac": 0.0})

    def _fire_warding(self, u, a, c):                                    # Warding Bond
        tier = c["tier"]
        self._o2_lists()
        dur = stat(a, "duration", tier)
        u.warding = {"a": a, "tier": tier, "until": self.t + dur, "stored": 0.0}
        self.wardings = [z for z in self.wardings if z is not u.uid] + [u.uid]
        if stat(a, "resist", tier):
            self.refresh_status(u, "resist", stat(a, "resist", tier), dur, u, a["name"])
            u.st["resist"][-1][3]["type"] = "both"
        self.event("warding", name=u.name)

    def warder_for(self, v):
        """The Nadaar sharing v's hits (an allied Hero within his radius, not himself): (unit, share) or None."""
        best = None
        for uid in self.wardings:
            n = self.units.get(uid)
            if n is None or n is v or not n.alive or n.team != v.team or not getattr(n, "warding", None):
                continue
            wd = n.warding
            if self.t > wd["until"] + 1e-9 or dist(n.pos, v.pos) > stat(wd["a"], "radius", wd["tier"]) + 1e-9:
                continue
            sh = stat(wd["a"], "share", wd["tier"])
            if best is None or sh > best[1]:
                best = (n, sh)
        return best

    def _wardings_tick(self):
        for uid in list(self.wardings):
            n = self.units.get(uid)
            wd = getattr(n, "warding", None) if n is not None else None
            if wd is None or not n.alive:
                self.wardings.remove(uid)
                if n is not None:
                    n.warding = None
                continue
            if self.t + 1e-9 < wd["until"] + 0.05:                     # the burst comes once the last hit has landed
                continue
            self.wardings.remove(uid)
            n.warding = None
            a, tier = wd["a"], wd["tier"]
            amt = stat(a, "burst", tier) + stat(a, "burst_sd", tier) * self.spirit(n) + \
                stat(a, "stored", tier) * min(wd["stored"], stat(a, "stored_cap", tier))
            got = self.enemies_near(n, n.pos, stat(a, "burst_radius", tier), pos={})
            for v in got:
                self.deal(n, v, amt, "sd", a["name"])
            self.event("warding_burst", name=n.name, stored=round(wd["stored"], 1), hit=[v.name for v in got])

    def _fire_roar(self, u, a, c):                                       # Quelling Roar
        tier = c["tier"]
        got = self.enemies_near(u, u.pos, stat(a, "radius", tier), heroes_only=True, pos={})
        for v in got:
            v.st["weaken"] = [s for s in v.st.get("weaken", []) if s[3].get("from") != a["name"]]
            self.cc(v, "weaken", stat(a, "weaken", tier), stat(a, "weaken_time", tier), u, {"from": a["name"]})
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
            if stat(a, "damage", tier):                     # Dec 16 (Dan): now deals 35 (+15% SD)
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        self.event("roar", name=u.name, hit=[v.name for v in got])

    def _fire_dominion(self, u, a, c):                                   # Draconic Dominion
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive or dist(u.pos, v.pos) > stat(a, "range", tier) + 3.0:
            return self.event("dominion_missed", name=u.name)
        self._o2_lists()
        dur, key = stat(a, "duration", tier), a["name"]
        st = stat(a, "steal", tier)
        self.cc(v, "leash", 1, dur, u, {"from": key})
        self.refresh_status(v, "ad_pct", -st, dur, u, key)              # what he takes...
        self.refresh_status(v, "attack_speed", -st, dur, u, key)
        self.refresh_status(u, "ad_flat", st * v.damage, dur, u, key)   # ...he gains, as the same amounts
        self.refresh_status(u, "attack_speed", st * v.attack_speed / max(u.attack_speed, 1e-9), dur, u, key)
        for dt in ("ad", "sd"):
            take = min(stat(a, "steal_resist", tier), max(0.0, self.resist(v, dt)))   # can't go below 0%
            if take > 0:
                v.st.setdefault("shred", []).append((take, self.t + dur, u.uid, {"from": key, "type": dt}))
                u.st.setdefault("shred", []).append((-take, self.t + dur, u.uid, {"from": key, "type": dt}))
        if stat(a, "steal_move", tier):
            mv = stat(a, "steal_move", tier)
            self.refresh_status(v, "move_pct", -mv, dur, u, key)
            self.refresh_status(u, "move_flat", mv * v.speed, dur, u, key)
        self.dominions.append({"owner": u.uid, "target": v.uid, "until": self.t + dur, "leash": stat(a, "leash", tier),
                               "key": key})
        self.event("dominion", name=u.name, target=v.name)

    def _end_dominion(self, z):
        key = z["key"]
        for uid in (z["owner"], z["target"]):
            m = self.units.get(uid)
            if m is None:
                continue
            for k in ("ad_pct", "attack_speed", "ad_flat", "shred", "move_pct", "move_flat", "leash"):
                if m.st.get(k):
                    m.st[k] = [s for s in m.st[k] if s[3].get("from") != key]
        if z in self.dominions:
            self.dominions.remove(z)
        self.event("dominion_end", owner=z["owner"])

    def _dominions_tick(self):
        """Ends early if he or the target dies (Roster); a cleansed leash ends the steal too (PICK)."""
        for z in list(self.dominions):
            u, v = self.units.get(z["owner"]), self.units.get(z["target"])
            if self.t + 1e-9 >= z["until"] or u is None or v is None or not u.alive or not v.alive \
                    or (z.get("seen") is not None and not self._has(v, "leash")):
                self._end_dominion(z)
            elif self._has(v, "leash"):
                z["seen"] = self.t

    def _leash_clamp(self):
        for z in self.dominions:
            u, v = self.units.get(z["owner"]), self.units.get(z["target"])
            if u is None or v is None or not u.alive or not v.alive:
                continue
            d = dist(u.pos, v.pos)
            if d > z["leash"]:
                k = z["leash"] / d
                v.pos = (u.pos[0] + (v.pos[0] - u.pos[0]) * k, u.pos[1] + (v.pos[1] - u.pos[1]) * k)
                if v.motion is not None and not v.motion.get("forced"):
                    v.motion = None                                     # a dash that would break it stops at the edge

    # ---- Ormund (phase 2, Dec 13) ----
    def _fire_overcharge(self, u, a, c):                                 # Overcharge
        tier = c["tier"]
        dur, key = stat(a, "duration", tier), a["name"]
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), dur, u, key)
        self.refresh_status(u, "overcharge", stat(a, "bonus", tier), dur, u, key)
        u.st["overcharge"][-1][3]["sd"] = stat(a, "sd", tier)
        self.refresh_status(u, "pct_regen", stat(a, "regen_pct", tier), dur, u, key)
        self.event("overcharge", name=u.name)

    def _fire_thunderclap(self, u, a, c):                                # Thunderclap
        tier = c["tier"]
        got = self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={})
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            if v.kind == "hero":                                         # minions and monsters aren't taunted
                self.cc(v, "taunt", 1, stat(a, "taunt", tier), u)
                if stat(a, "weaken", tier):
                    v.st["weaken"] = [s for s in v.st.get("weaken", []) if s[3].get("from") != a["name"]]
                    self.cc(v, "weaken", stat(a, "weaken", tier), stat(a, "taunt", tier), u, {"from": a["name"]})
        self.event("thunderclap", name=u.name, hit=[v.name for v in got])

    def _fire_ball(self, u, a, c):                                       # Ball Lightning
        tier = c["tier"]
        d = self._aim_dir(u, c)
        self._o2_lists()
        self.balls.append({"owner": u.uid, "team": u.team, "a": a, "tier": tier, "pos": u.pos, "dir": d,
                           "left": stat(a, "range", tier), "slowed": False, "ult": False})
        self.event("ball", name=u.name)

    def _balls_tick(self):
        """Fast until it touches the first enemy, then 3 m/s for the rest of its 14 m path; slows and burns
        everyone inside it (the slow lingers 1 s after leaving)."""
        for b in list(self.balls):
            u = self.units.get(b["owner"])
            a, tier = b["a"], b["tier"]
            r = stat(a, "size", tier)
            inside = [v for v in self.units.values() if v.alive and v.team != b["team"]
                      and v.kind in ("hero", "trooper", "neutral") and dist(v.pos, b["pos"]) <= r + 1e-9
                      and not (v.kind == "trooper" and v.progress < 0)]
            if inside and not b["slowed"]:
                b["slowed"] = True
            if u is not None:
                for v in inside:
                    self.deal(u, v, (stat(a, "dps", tier) + stat(a, "sd", tier) * self.spirit(u)) * DT, "sd", a["name"])
                    self.refresh_status(v, "slow", stat(a, "slow", tier), DT + stat(a, "linger", tier), u, a["name"])
            if b["left"] <= 1e-9:
                self.balls.remove(b)
                continue
            step = min(b["left"], (stat(a, "slow_speed", tier) if b["slowed"] else stat(a, "speed", tier)) * DT)
            end, hit_wall = self._clip(b["pos"], _add(b["pos"], b["dir"], step))
            b["pos"], b["left"] = end, (0.0 if hit_wall else b["left"] - step)

    def _fire_magnet(self, u, a, c):                                     # Magnet Pull
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive or dist(u.pos, v.pos) > stat(a, "range", tier) + 3.0:
            return self.event("magnet_missed", name=u.name)
        self._o2_lists()
        self.magnets.append({"owner": u.uid, "target": v.uid, "a": a, "tier": tier,
                             "until": self.t + stat(a, "duration", tier)})
        self.event("magnet", name=u.name, target=v.name)

    def _magnets_tick(self):
        """Drags the target 3 m/s toward him; he moves freely; breaks if he is stunned or silenced or the target
        gets beyond the break range. The target can still attack and cast."""
        for z in list(self.magnets):
            u, v = self.units.get(z["owner"]), self.units.get(z["target"])
            a, tier = z["a"], z["tier"]
            if self.t + 1e-9 >= z["until"] or u is None or v is None or not u.alive or not v.alive \
                    or self.stunned(u) or self.silenced(u) or dist(u.pos, v.pos) > stat(a, "break", tier) + 1e-9:
                self.magnets.remove(z)
                self.event("magnet_end", name=u.name if u else None)
                continue
            self._ult_ctx = True
            self.deal(u, v, (stat(a, "dps", tier) + stat(a, "sd", tier) * self.spirit(u)) * DT, "sd", a["name"])
            self._ult_ctx = False
            d = dist(u.pos, v.pos)
            from .abilities import BODY
            gap = BODY * 2
            if v.motion is None or v.motion.get("kind") == "magnet":     # its own dash or a knockback takes over
                if d > gap:
                    step = min(stat(a, "pull", tier) * DT, d - gap)
                    dv = self._dir(v, (u.pos[0] - v.pos[0], u.pos[1] - v.pos[1]))
                    v.pos, _ = self._clip(v.pos, _add(v.pos, dv, step))
                v.path, v.wp = [], 0                                       # dragged: it can't walk, but can act
                v.motion = {"from": v.pos, "to": v.pos, "t0": self.t, "t1": round(self.t + 2 * DT, 6), "forced": False,
                            "can_act": True, "airborne": False, "on_end": None, "src": u, "wall_stun": 0.0,
                            "kind": "magnet"}

    # ---- Qadir (phase 2, Dec 13) ----
    def _blessed(self, u):
        """Celestial Blessing: consume the empowerment for this cast (None if not empowered)."""
        b = getattr(u, "blessing", None)
        if b and self.t <= b["until"] + 1e-9:
            u.blessing = None
            self.event("blessing_used", name=u.name)
            return b
        return None

    def _fire_blessing(self, u, a, c):                                   # Celestial Blessing
        tier = c["tier"]
        win = stat(a, "window", tier)
        u.blessing = {"a": a, "tier": tier, "until": self.t + win, "slot": c.get("slot", 3)}
        if stat(a, "sd_pct", tier):
            self.refresh_status(u, "sd_pct", stat(a, "sd_pct", tier), win, u, a["name"])
        self.event("blessing", name=u.name)

    def _qadir_tick(self):
        for u in self.units.values():
            if u.kind != "hero" or not u.alive or not u.kit:
                continue
            b = getattr(u, "blessing", None)
            if b and self.t > b["until"] + 1e-9:                         # lapsed: half the cooldown back
                u.blessing = None
                i = next(k for k, x in enumerate(u.kit) if x["kind"] == "blessing")
                ab = u.ab[i]
                left = ab["cd_until"] - self.t
                if left > 0:
                    ab["cd_until"] = round(ab["cd_until"] - stat(b["a"], "refund", b["tier"]) * stat(b["a"], "cd", b["tier"])
                                           * (1 - self.cdr(u)), 6)
                self.event("blessing_lapsed", name=u.name)
            for i, x in enumerate(u.kit):                                # Starlit Chalice passive
                if x["kind"] == "chalice" and u.ab[i]["unlocked"] and u.hp < stat(x, "passive_below", u.ab[i]["tier"]) * u.max_hp:
                    self.refresh_status(u, "pct_regen", stat(x, "passive_regen", u.ab[i]["tier"]), DT * 1.5, u, x["name"])

    def _fire_stars(self, u, a, c):                                      # Shooting Stars
        tier = c["tier"]
        b = self._blessed(u)
        d0 = self._aim_dir(u, c)
        n_stars = int(stat(a, "stars", tier))
        arrows, cap = 1, None
        if b:
            arrows = int(stat(b["a"], "arrows", b["tier"]))
            n_stars += int(stat(b["a"], "extra_stars", b["tier"]))
            cap = {"max": int(stat(b["a"], "hit_cap", b["tier"])), "n": {}}
        fan = math.radians(stat(b["a"], "fan", b["tier"])) if b else 0.0
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        base = math.atan2(d0[1], d0[0])
        for k in range(arrows):
            ang = base + (fan * (k / (arrows - 1) - 0.5) if arrows > 1 else 0.0)
            d = (math.cos(ang), math.sin(ang))

            def burst(where, hit_v, u=u, a=a, tier=tier, d=d, cap=cap):
                th = math.atan2(d[1], d[0])
                tcap = {"uid": hit_v.uid, "left": int(_STARS_ON_TARGET)} \
                    if hit_v is not None and _STARS_ON_TARGET.isdigit() else None   # shared by this burst's stars
                for j in range(n_stars):                                 # scattered evenly around the burst point
                    sa = th + 2 * math.pi * (j + 0.5) / n_stars
                    self.star_bits.append({"owner": u.uid, "team": u.team, "pos": where,
                                           "dir": (math.cos(sa), math.sin(sa)), "left": stat(a, "star_travel", tier),
                                           "bounces": int(stat(a, "bounces", tier)), "dmg": dmg, "speed": stat(a, "star_speed", tier),
                                           "skip": hit_v.uid if (hit_v is not None and _STARS_ON_TARGET == "skip") else None,
                                           "cap": cap, "tcap": tcap, "name": a["name"]})   # Dec 15 (Dan): stars can hit the arrow's target too

            def on_hit(p, v, where, burst=burst, cap=cap):
                if self._star_hit_ok(cap, v):
                    self.deal(u, v, dmg, "sd", a["name"])
                burst(where, v)

            def on_end(p, where, burst=burst):
                burst(where, None)
            self._o2_lists()
            self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "stars", "pos": u.pos, "dir": d,
                                     "t0": self.t, "speed": stat(a, "speed", tier), "left": stat(a, "range", tier),
                                     "hits": "all", "on_hit": on_hit, "on_end": on_end})
        self.event("stars", name=u.name, arrows=arrows, empowered=bool(b))

    def _star_hit_ok(self, cap, v):
        if cap is None:
            return True
        n = cap["n"].get(v.uid, 0)
        if n >= cap["max"]:
            return False
        cap["n"][v.uid] = n + 1
        return True

    def _stars_tick(self):
        """Stars travel 5 m each, bouncing off walls up to 2 times; each stops on the first enemy it touches.
        Dec 15 (Dan): a star can hit the enemy the arrow burst on too (was: only after a bounce)."""
        from .kits import PROJECTILE_HIT_RADIUS
        for s in list(self.star_bits):
            u = self.units.get(s["owner"])
            step = min(s["left"], s["speed"] * DT)
            a = s["pos"]
            b, hit_wall = self._clip(a, _add(a, s["dir"], step))
            best = None
            for v in self.units.values():
                if not v.alive or v.team == s["team"] or v.kind not in ("hero", "trooper", "neutral") or v.uid == s["skip"]:
                    continue
                if v.kind == "trooper" and v.progress < 0:
                    continue
                tc = s.get("tcap")
                if tc is not None and v.uid == tc["uid"] and tc["left"] <= 0:
                    continue                                     # this burst's stars already hit the arrow's target enough
                q = self._start.get(v.uid, v.pos)
                if point_seg_dist(q, a, b) <= PROJECTILE_HIT_RADIUS + 1e-9:
                    key = (round(dist(a, q), 6), v.sym)
                    if best is None or key < best[0]:
                        best = (key, v)
            if best is not None:
                tc = s.get("tcap")
                if tc is not None and best[1].uid == tc["uid"]:
                    tc["left"] -= 1
                if u is not None and self._star_hit_ok(s["cap"], best[1]):
                    self.deal(u, best[1], s["dmg"], "sd", s["name"])
                self.star_bits.remove(s)
                continue
            moved = dist(a, b)
            s["pos"], s["left"] = b, s["left"] - (moved if hit_wall else step)
            if hit_wall:
                if s["bounces"] <= 0:
                    self.star_bits.remove(s)
                    continue
                s["bounces"] -= 1
                s["skip"] = None
                dx, dy = s["dir"]                                        # reflect off the wall's axis
                fx = dist(b, self._clip(b, _add(b, (-dx, dy), 1.0))[0])
                fy = dist(b, self._clip(b, _add(b, (dx, -dy), 1.0))[0])
                s["dir"] = (-dx, dy) if fx >= fy else (dx, -dy)
            if s["left"] <= 1e-9:
                self.star_bits.remove(s)

    def _fire_chalice(self, u, a, c):                                    # Starlit Chalice
        tier = c["tier"]
        b = self._blessed(u)
        self.full_dispel(u)
        self.heal(u, stat(a, "heal", tier) + stat(a, "sd", tier) * self.spirit(u), u)
        if b:
            self.refresh_status(u, "immune", 1, stat(b["a"], "immune", b["tier"]), u, "Celestial Blessing")
        self.event("chalice", name=u.name, empowered=bool(b))

    def _fire_breath(self, u, a, c):                                     # Starfire Breath
        tier = c["tier"]
        b = self._blessed(u)
        dur = stat(b["a"], "breath_time", b["tier"]) if b else stat(a, "duration", tier)
        length = stat(b["a"], "breath_length", b["tier"]) if b else stat(a, "length", tier)
        half = stat(a, "angle", tier) / 2                                # degrees
        dps = stat(a, "dps", tier)
        last = {}
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), dur, u, a["name"])

        def tick(u, d, a=a, tier=tier, last=last):
            foes = [f for f in self.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                    and dist(f.pos, u.pos) <= length + 3.0 and self.sees(u.team, f)]
            if not foes and u.channel.get("wave"):                       # clearing a wave: toward the nearest minion
                foes = [f for f in self.units.values() if f.kind == "trooper" and f.alive and f.team != u.team
                        and f.progress >= 0 and dist(f.pos, u.pos) <= length + 5.0]
            if foes:                                                     # he turns freely: toward the nearest Hero
                f = min(foes, key=lambda f: (round(dist(f.pos, u.pos), 4), f.sym))
                d = self._dir(u, (f.pos[0] - u.pos[0], f.pos[1] - u.pos[1]))
                u.channel["dir"] = d
                u.facing = d
            per = (dps + stat(a, "sd", tier) * self.spirit(u)) * DT
            inside = self.in_cone_units(u, u.pos, d, length, half_angle=half)
            for v in inside:
                last[v.uid] = self.t
                self.deal(u, v, per, "sd", a["name"])
            ids = {v.uid for v in inside}
            for vid, t0 in list(last.items()):                           # the burn lingers after they step out
                v = self.units.get(vid)
                if vid in ids or v is None or not v.alive:
                    continue
                if self.t - t0 <= stat(a, "linger", tier) + 1e-9:
                    self.deal(u, v, per, "sd", a["name"])

        def end(u, a=a):
            u.st["move_pct"] = [s for s in u.st.get("move_pct", []) if s[3].get("from") != a["name"]]
        u.channel = {"name": a["name"], "until": self.t + dur, "next": self.t, "tick": DT, "dir": self._aim_dir(u, c),
                     "target": None, "fn": tick, "end": end, "no_attack": True, "lingers": last,
                     "wave": bool(c.get("wave") or getattr(u, "breath_wave", False))}
        u.breath_wave = False
        self._channel_tick(u)
        self.event("breath", name=u.name, empowered=bool(b))

    def breath_recast(self, u, slot):
        ch = getattr(u, "channel", None)
        if ch and ch["name"] == u.kit[slot]["name"]:
            self._end_channel(u)
            return True
        return False

    # ---- Dorla (phase 2, Dec 13) ----
    def infest(self, u, v):
        """Infestation's passive: a Hero hit by any of her abilities is Infested (herself included); another hit
        resets the timer. Its length follows Infestation's tier (base 22 s before she learns it, PICK)."""
        if v is None or v.kind != "hero" or not v.alive:
            return
        i = next((k for k, x in enumerate(u.kit or []) if x["kind"] == "infestation"), None)
        if i is None:
            return
        dur = stat(u.kit[i], "infested", u.ab[i]["tier"] if u.ab[i]["unlocked"] else 0)
        if not hasattr(v, "infested") or v.infested is None:
            v.infested = {}
        v.infested[u.uid] = self.t + dur

    def infested_by(self, v, u):
        return bool(getattr(v, "infested", None)) and v.infested.get(u.uid, -1.0) > self.t + 1e-9

    def _fire_rot(self, u, a, c):                                        # Rot Bloom
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        dur = stat(a, "duration", tier)
        v.dots = [d for d in getattr(v, "dots", []) if not (d["src"] == u.uid and d["name"] == a["name"])]
        v.dots.append({"src": u.uid, "name": a["name"], "dps": stat(a, "dps", tier), "ad": 0.0, "sd": stat(a, "sd", tier),
                       "type": "sd", "until": self.t + dur})
        v.st["heal_cut"] = [s for s in v.st.get("heal_cut", []) if s[3].get("from") != a["name"]]
        self.cc(v, "heal_cut", stat(a, "heal_cut", tier), dur, u, {"from": a["name"]})
        self.infest(u, v)
        self.event("rot", name=u.name, target=v.name)

    def _fire_sporecoat(self, u, a, c):                                  # Sporecoat
        tier, m = c["tier"], self.units.get(c.get("target"), u)
        if m is None or not m.alive:
            return
        dur = stat(a, "duration", tier)
        self.grant_barrier(m, stat(a, "shield", tier) + stat(a, "sd", tier) * self.spirit(u), self.t + dur, u)
        self.refresh_status(m, "regen", stat(a, "regen", tier) + stat(a, "regen_sd", tier) * self.spirit(u), dur, u,
                            a["name"])                                   # keeps running if the shield breaks
        self.infest(u, m)
        self.event("sporecoat", name=u.name, on=m.name)

    def _fire_puffball(self, u, a, c):                                   # Puffball
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        self._o2_lists()
        self.puffs.append({"owner": u.uid, "team": u.team, "a": a, "tier": tier, "pos": pt,
                           "armed": self.t + stat(a, "arm", tier), "until": self.t + stat(a, "life", tier),
                           "hp": int(stat(a, "hp", tier))})
        self.event("puffball", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _puffs_tick(self):
        for z in list(self.puffs):
            u = self.units.get(z["owner"])
            if u is None or self.t > z["until"] + 1e-9:
                self.puffs.remove(z)
                continue
            if self.t + 1e-9 < z["armed"]:
                continue
            a, tier = z["a"], z["tier"]
            near = [v for v in self.units.values() if v.alive and v.team != z["team"] and v.kind in ("hero", "trooper", "neutral")
                    and not (v.kind == "trooper" and v.progress < 0)
                    and dist(self._start.get(v.uid, v.pos), z["pos"]) <= stat(a, "trigger", tier) + 1e-9]
            if not near:
                continue
            self.puffs.remove(z)
            dur = stat(a, "duration", tier)
            got = self.enemies_near(u, z["pos"], stat(a, "radius", tier), pos={})
            for v in got:
                v.dots = [d for d in getattr(v, "dots", []) if not (d["src"] == u.uid and d["name"] == a["name"])]
                v.dots.append({"src": u.uid, "name": a["name"], "dps": stat(a, "dps", tier), "ad": 0.0,
                               "sd": stat(a, "sd", tier), "type": "sd", "until": self.t + dur})
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
                if v.kind == "hero":
                    self.infest(u, v)
                    self.refresh_status(v, "revealed", 1, stat(a, "reveal", tier), u, a["name"])
            self.event("puffball_burst", name=u.name, hit=[v.name for v in got])

    def _fire_infestation(self, u, a, c):                                # Infestation
        tier = c["tier"]
        R = stat(a, "reach", tier)
        heroes = [h for h in self.units.values() if h.kind == "hero" and h.alive and dist(h.pos, u.pos) <= R + 1e-9
                  and self.infested_by(h, u)]
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hl = stat(a, "heal", tier) + stat(a, "heal_sd", tier) * self.spirit(u)
        sp, pct = stat(a, "splash", tier), stat(a, "splash_pct", tier)
        foes = [h for h in heroes if h.team != u.team]
        mates = [h for h in heroes if h.team == u.team]
        burst_ids = {h.uid for h in heroes}
        for v in foes:
            self.deal(u, v, dmg, "sd", a["name"])
        for m in mates:
            self.heal(m, hl, u)
            self.refresh_status(m, "resist", stat(a, "ally_dr", tier), stat(a, "dr_time", tier), u, a["name"])
            m.st["resist"][-1][3]["type"] = "both"
        # splash: other Heroes within 3 m of a burst take 50%; only the largest splash counts (one burst size each side)
        for v in self.units.values():
            if v.kind != "hero" or not v.alive or v.uid in burst_ids:
                continue
            if v.team != u.team and any(dist(v.pos, f.pos) <= sp + 1e-9 for f in foes):
                self.deal(u, v, dmg * pct, "sd", a["name"])
            elif v.team == u.team and any(dist(v.pos, m.pos) <= sp + 1e-9 for m in mates):
                self.heal(v, hl * pct, u)
        for h in heroes:
            h.infested.pop(u.uid, None)                                  # consumed

        def shred(u=u, a=a, tier=tier, foes=foes):                       # applied after the damage
            for v in foes:
                if v.alive:
                    v.st.setdefault("shred", []).append((stat(a, "shred", tier), self.t + stat(a, "shred_time", tier),
                                                         u.uid, {"from": a["name"], "type": "both", "ult": True}))
        self.after(DT, shred)
        self.event("infestation", name=u.name, enemies=[v.name for v in foes], allies=[m.name for m in mates])

    # ---- Wickward (phase 2, Dec 13) ----
    # ---- Elowen (phase 3, Dan, Dec 15; Hero Roster) ----
    def _fire_skip_stone(self, u, a, c):                                 # Skipping Stone
        """A line through every enemy: Spell Damage, 30% more to minions; at T3 the first enemy Hero hit is disarmed.
        Heroes roll to dodge over the cast time, like her other line casts."""
        from .abilities import BODY
        tier = c["tier"]
        d = self._aim_dir(u, c)
        b = _add(u.pos, d, stat(a, "range", tier))
        half = stat(a, "width", tier) / 2
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        hit = []
        for v in self.enemies_near(u, u.pos, stat(a, "range", tier) + half + BODY):
            if v.kind not in ("hero", "trooper", "neutral"):
                continue
            p = self._start.get(v.uid, v.pos)
            lat = point_seg_dist(p, u.pos, b)
            if lat > half + BODY + 1e-9:
                continue
            if v.kind == "hero" and self.dodged(u, v, stat(a, "cast", tier), half + BODY - lat, a["name"]):
                continue
            along = (p[0] - u.pos[0]) * d[0] + (p[1] - u.pos[1]) * d[1]
            hit.append((round(along, 6), v.sym, v))
        hit.sort(key=lambda x: (x[0], x[1]))
        first = None
        for _, _, v in hit:
            self.deal(u, v, dmg * (1 + stat(a, "minion_more", tier)) if v.kind == "trooper" else dmg, "sd", a["name"])
            if v.kind == "hero" and first is None:
                first = v
        if first is not None and stat(a, "disarm", tier):
            self.cc(first, "disarm", 1, stat(a, "disarm", tier), u)
        self.event("skip_stone", name=u.name, team=u.team, hit=[v.name for _, _, v in hit if v.kind == "hero"],
                   minions=sum(1 for _, _, v in hit if v.kind == "trooper"))

    def _fire_tune(self, u, a, c):                                       # Traveling Tune
        tier = c["tier"]
        u.tune = {"until": round(self.t + stat(a, "duration", tier), 6), "in": stat(a, "move_in", tier),
                  "out": stat(a, "move_out", tier), "ooc": stat(a, "ooc", tier)}
        self.event("tune", name=u.name, team=u.team)

    def tune_bonus(self, u):
        """Traveling Tune's move speed right now: the bigger out-of-combat number when she has dealt and taken no
        Hero damage for 3 s, the smaller one otherwise; it switches during the song (PICK)."""
        tn = getattr(u, "tune", None)
        if not tn or self.t > tn["until"] + 1e-9:
            return 0.0
        last = max([u.hit_hero_at] + list(u.hero_hits.values()))
        return tn["out"] if self.t - last >= tn["ooc"] - 1e-9 else tn["in"]

    def _fire_choir(self, u, a, c):                                      # Backing Choir
        tier = c["tier"]
        v = self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        dur = stat(a, "duration", tier)
        if v.kind == "trooper":                            # an empowered minion: more damage dealt, less taken
            self.refresh_status(v, "dmg_out", stat(a, "minion_dmg", tier), dur, u, a["name"])
            self.refresh_status(v, "resist", stat(a, "minion_resist", tier), dur, u, a["name"])
        else:                                              # an empowered ally: resists and move speed
            self.refresh_status(v, "resist", stat(a, "hero_resist", tier), dur, u, a["name"])
            self.refresh_status(v, "move_pct", stat(a, "hero_move", tier), dur, u, a["name"])
            if a.get("hero_shield"):                       # Dec 15 (Dan): plus a small shield, 45 (+15% SD) for 3 s
                self.grant_barrier(v, stat(a, "hero_shield", tier) + stat(a, "hero_shield_sd", tier) * self.spirit(u),
                                   self.t + stat(a, "hero_shield_time", tier), u)
        v.st["resist"][-1][3]["type"] = "both"
        self.event("choir", name=u.name, team=u.team, on=v.name, kind=v.kind)

    def _fire_nymphs(self, u, a, c):                                     # Magical Friends
        """A pack of nymph spirits at a point within 12 m of her (5, 7 at T1; +2 Big ones at T3). Dan, Dec 15: each is
        a close trooper at 2x health and damage (Big ones 4x), worth half a close trooper's souls and XP (Big ones a
        full trooper's); they walk straight to the nearest lane and push toward the enemy like a wave."""
        tier = c["tier"]
        p = c.get("point") or u.pos
        if dist(p, u.pos) > stat(a, "reach", tier):
            p = _add(u.pos, self._dir(u, (p[0] - u.pos[0], p[1] - u.pos[1])), stat(a, "reach", tier))
        p, _ = self._clip(u.pos, p)
        from .world import TROOPER, TROOPER_SPEED, TROOPER_GAP
        from .gamemap import LANES
        best = None
        for lane in LANES:
            path = self.map.lane_paths[u.team][lane]
            for i, q in enumerate(path):
                dd = dist(p, q)
                if best is None or dd < best[0] - 1e-9:
                    best = (dd, lane, i)
        _, lane, i = best
        path = self.map.lane_paths[u.team][lane]
        wp = i + 1 if i + 1 < len(path) and dist(p, path[i + 1]) < dist(path[i], path[i + 1]) else i
        walked = sum(dist(path[k], path[k + 1]) for k in range(max(0, wp - 1)))
        st = TROOPER["close"]
        self.nymph_n = getattr(self, "nymph_n", 0) + 1
        pack = [("Nymph Spirit", stat(a, "strength", tier), stat(a, "souls", tier))] * int(stat(a, "count", tier)) + \
               [("Big Nymph Spirit", stat(a, "big_strength", tier), stat(a, "big_souls", tier))] * int(stat(a, "big", tier))
        made = []
        for k, (nm, mult, worth) in enumerate(pack):
            ang = 2 * math.pi * k / max(1, len(pack))
            at = (p[0] + 1.2 * math.cos(ang), p[1] + 1.2 * math.sin(ang))
            v = self._new("trooper", u.team, "%s-%s-%s-n%d-%d" % (u.team, lane, nm.replace(" ", ""), self.nymph_n, k + 1),
                          at, TROOPER_SPEED, lane=lane, role="close", sym=("nymph", self.nymph_n, k))
            v.path, v.wp, v.progress = path, wp, walked - k * TROOPER_GAP
            v.hp = v.max_hp = float(st["hp"]) * mult
            v.damage, v.attack_speed, v.range = st["damage"] * mult, st["attack_speed"], st["range"]
            v.soul_mult, v.nymph = worth, nm
            made.append(v)
        self.event("nymphs", name=u.name, team=u.team, lane=lane, count=len(made), pos=(round(p[0], 1), round(p[1], 1)))

    # ---- Crucible (Year 1 Spring drop, Dan, Dec 14-16; Hero Roster) ----
    def stoke_contact(self, v, lst):
        """In combat (Stoking Blaze): a Hero has hit, or been hit by, an enemy Hero in the last 5 s."""
        if v.kind != "hero":
            return
        for e in lst:
            src = e["src"]
            if src is None or src.kind != "hero" or src.team == v.team or e.get("amt", 0) <= 0:
                continue
            v.hero_contact = self.t
            src.hero_contact = self.t

    def _stoke_slot(self, u):
        if not getattr(u, "kit", None):
            return None
        return next((i for i, a in enumerate(u.kit) if a["kind"] == "stoking"), None)

    def _stoke_tick(self):
        """Stoking Blaze: 2 stacks a second in combat (1.3; was 1), up to the cap; 3 s after combat ends (8 s after the last hit,
        Dan, Dec 16) stacks fall off 2 a second. Stacks are whole: the count is the accumulated time rounded down."""
        for u in self.units.values():
            if u.kind != "hero":
                continue
            slot = self._stoke_slot(u)
            if slot is None or not u.ab[slot]["unlocked"]:
                continue
            a, t = u.kit[slot], u.ab[slot]["tier"]
            sb = getattr(u, "stoke", None) or {"acc": 0.0}
            since = self.t - getattr(u, "hero_contact", -1e9)
            if u.alive and since <= stat(a, "combat", t) + 1e-9:
                sb["acc"] = min(stat(a, "cap", t), sb["acc"] + stat(a, "gain", t) * DT)
            elif since > stat(a, "combat", t) + stat(a, "grace", t) + 1e-9:
                sb["acc"] = max(0.0, sb["acc"] - stat(a, "decay", t) * DT)
            sb["per_resist"], sb["per_ad"] = stat(a, "per_resist", t), stat(a, "per_ad", t)
            u.stoke = sb

    def stoke_stacks(self, u):
        sb = getattr(u, "stoke", None)
        return int(sb["acc"] + 1e-9) if sb else 0

    def stoke_resist(self, u):
        """Stoking Blaze's AD and SD Resist right now (one source, Dan's Dec 9 resist rules)."""
        sb = getattr(u, "stoke", None)
        return self.stoke_stacks(u) * sb["per_resist"] if sb else 0.0

    def stoke_ad(self, u):
        sb = getattr(u, "stoke", None)
        return self.stoke_stacks(u) * sb["per_ad"] if sb else 0.0

    def _fire_forge_drop(self, u, a, c):                                 # Forge Drop
        """A 9 m molten crack along the ground: damage and a stun on every enemy in the line, troopers included.
        A Hero can step out during the windup (a thrown line, like Hook Drag). T1 (T2 before 1.3): 1 s later it erupts again along
        the same line for 65% to Heroes and 100% to troopers and monsters, no stun (Dan, Dec 16); a Hero can step
        out of that one too."""
        from .abilities import BODY
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L, half = stat(a, "range", tier), stat(a, "width", tier) / 2.0
        p0 = u.pos

        def caught(window, pos, u=u):
            got = []
            for v in self.enemies_near(u, p0, L + half, pos=pos):
                p = pos.get(v.uid, v.pos) if pos else self._start.get(v.uid, v.pos)
                w = (p[0] - p0[0], p[1] - p0[1])
                along = w[0] * d[0] + w[1] * d[1]
                lat = abs(w[0] * d[1] - w[1] * d[0])
                if along < 0 or along > L + 1e-9 or lat > half + 1e-9:
                    continue
                if v.kind == "hero" and self.dodged(u, v, window, half + BODY - lat, a["name"]):
                    continue
                got.append(v)
            return got
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        hit = caught(stat(a, "cast", tier), None)
        for v in hit:
            self.deal(u, v, dmg, "ad", a["name"])
            self.cc(v, "stun", 1, stat(a, "stun", tier), u)
        self.event("forge_drop", name=u.name, team=u.team, hit=[v.name for v in hit if v.kind == "hero"], n=len(hit))
        if stat(a, "second", tier):
            def erupt(u=u, a=a, tier=tier, dmg=dmg):
                if not u.alive:
                    return
                got = caught(stat(a, "second_delay", tier), {})
                for v in got:
                    self.deal(u, v, dmg * (stat(a, "second_hero", tier) if v.kind == "hero" else 1.0), "ad", a["name"])
                self.event("forge_drop_2", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"],
                           n=len(got))
            self.after(stat(a, "second_delay", tier), erupt)

    def _fire_searing_lava(self, u, a, c):                               # Searing Lava
        """A 60 degree cone (Dan, Dec 16) in front: damage and a healing cut, both bigger for each Stoking Blaze
        stack. It keeps the stacks (1.3, Dan, Dec 31; it used to spend them all). Healing cuts don't stack: the
        biggest applies (Wound Fester, Rot Bloom). Heroes can step out during the 0.3 s windup like other cones."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        n = self.stoke_stacks(u)
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage + n * stat(a, "per_dmg", tier)
        cut = stat(a, "heal_cut", tier) + n * stat(a, "per_cut", tier)
        hit = []
        for v in self.in_cone_units(u, u.pos, d, stat(a, "range", tier), half_angle=stat(a, "angle", tier) / 2):
            if v.kind == "hero" and self.dodged(u, v, stat(a, "cast", tier), CONE_DODGE_NEED, a["name"]):
                continue
            hit.append(v)
            self.deal(u, v, dmg, "ad", a["name"])
            if v.kind == "hero":
                v.st["heal_cut"] = [x for x in v.st.get("heal_cut", []) if x[3].get("from") != a["name"]]
                self.cc(v, "heal_cut", cut, stat(a, "cut_time", tier), u, {"from": a["name"]})
        self.event("searing_lava", name=u.name, team=u.team, stacks=n, cut=round(cut, 3),
                   hit=[v.name for v in hit if v.kind == "hero"], n=len(hit))

    def _fire_molten_pour(self, u, a, c):                                # Molten Pour
        """A 60 degree, 8 m cone of molten metal: impact damage on everyone it lands on (Heroes can step out
        during the 0.6 s windup), then the same cone stays as molten ground (Dan, Dec 16): enemies inside are
        grounded, slowed and burned; it all ends when they step out (refreshed each tick, like the other ground
        zones). Not a wall: a Hero who reads it walks out (the ground zones' ZONE_WALK_OUT rule)."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L, half = stat(a, "range", tier), stat(a, "angle", tier) / 2
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        hit = []
        for v in self.in_cone_units(u, u.pos, d, L, half_angle=half):
            if v.kind == "hero" and self.dodged(u, v, stat(a, "cast", tier), CONE_DODGE_NEED, a["name"]):
                continue
            hit.append(v)
            self.deal(u, v, dmg, "ad", a["name"])
        self._o2_lists()
        self.pours.append({"owner": u.uid, "a": a, "tier": tier, "pos": u.pos, "dir": d,
                           "until": self.t + stat(a, "duration", tier), "walk": {}})
        self.event("molten_pour", name=u.name, team=u.team, hit=[v.name for v in hit if v.kind == "hero"], n=len(hit))

    def _pours_tick(self):
        for z in list(self.pours):
            u = self.units.get(z["owner"])
            if u is None or self.t + 1e-9 >= z["until"]:
                self.pours.remove(z)
                continue
            a, tier = z["a"], z["tier"]
            L, half = stat(a, "range", tier), stat(a, "angle", tier) / 2
            per = (stat(a, "burn", tier) + stat(a, "burn_ad", tier) * u.damage) * DT
            for v in self.in_cone_units(u, z["pos"], z["dir"], L, half_angle=half):
                if v.kind == "hero":
                    out = z["walk"].get(v.uid)
                    if out is None:                                # first time inside: does it read it and leave?
                        left = self._area_dodge(u, v, _add(z["pos"], z["dir"], L / 2), L / 2, ZONE_WALK_OUT, a["name"])
                        out = z["walk"][v.uid] = (self.t + ZONE_WALK_OUT) if left else -1.0
                    if out > 0 and self.t > out:
                        continue
                    self.cc(v, "ground", 1, 0.25, u, {"ult": True})
                    self.cc(v, "slow", stat(a, "slow", tier), 0.25, u, {"ult": True})
                self.deal(u, v, per, "ad", a["name"])

    # ---- Vyx (Year 1 Summer drop, Dan, Dec 14-16; Hero Roster) ----
    def deal_siege(self, src, tgt, amount, dtype, ability):
        """Damage that can hit a structure (Overcast, Perfect Storm): abilities never hit structures otherwise.
        A gated structure still takes nothing."""
        if tgt is None or not tgt.alive or amount <= 0:
            return
        self.dmg_q.append({"src": src, "tgt": tgt, "amt": float(amount), "type": dtype, "basic": False,
                           "ability": ability, "heal_frac": 0.0, "siege": True})

    def _enemy_structures_near(self, u, p, r):
        from .world import STRUCT_RADIUS
        return [s_ for s_ in self.units.values() if s_.kind == "structure" and s_.alive and s_.team != u.team
                and dist(s_.pos, p) <= r + STRUCT_RADIUS + 1e-9]

    OVERCAST_ORDER = (2, 1, 0, 4, 5, 3, 15, 10, 7, 12, 11, 13, 6, 14, 8, 9)

    def overcast_points(self, u, centre, tier, a):
        """Where the bolts land, in order (1.3, Dan, Dec 31): 16 spots that overlap and fill the small cloud, the same
        pattern every time, turned to face away from Vyx; past 16 it starts over."""
        d = self._dir(u, (centre[0] - u.pos[0], centre[1] - u.pos[1]))
        R = stat(a, "cloud", tier) - 0.9 * stat(a, "bolt_radius", tier)
        out = []
        for n in range(int(stat(a, "bolts", tier))):
            k = self.OVERCAST_ORDER[n % 16]
            r, g = R * math.sqrt((k + 0.5) / 16.0), k * 2.39996
            x, y = r * math.cos(g), r * math.sin(g)
            out.append((centre[0] + x * d[0] - y * d[1], centre[1] + x * d[1] + y * d[0]))
        return out

    def _fire_overcast(self, u, a, c):                                   # Overcast
        """1.3 rework (Dan, Dec 31): a small storm cloud placed over the enemy within 14 m (17 at T1). 16 light bolts
        (24 at T2, at the same pace) rain over it from 0.25 s after the cast. You aim the cloud, not a bolt: placed on
        a Hero it hits a few times even if he walks out, more if he's held in it. No dodge roll; the way out is to
        leave. The bolts hit structures for less."""
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        r = stat(a, "bolt_radius", tier)
        for k, p in enumerate(self.overcast_points(u, pt, tier, a)):
            def bolt(p=p, u=u, a=a, tier=tier, r=r):
                dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
                got = self.enemies_near(u, p, r, pos={})
                for v in got:
                    self.deal(u, v, dmg, "sd", a["name"])
                for st_ in self._enemy_structures_near(u, p, r):
                    self.deal_siege(u, st_, dmg * (1 - stat(a, "structure_penalty", tier)), "sd", a["name"])
                self.event("overcast_bolt", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"])
            self.after(stat(a, "first", tier) + k * stat(a, "gap", tier), bolt)
        self.event("overcast", name=u.name, team=u.team, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _fire_electro(self, u, a, c):                                    # Electrocution: start channelling
        tier, slot = c["tier"], c["slot"]
        full = stat(a, "charge", tier)
        u.electro = {"slot": slot, "a": a, "tier": tier, "t0": self.t, "full": round(self.t + full, 6),
                     "aim": c.get("point")}
        self.refresh_status(u, "slow", stat(a, "charge_slow", tier), full, u, a["name"])
        self.event("electro_charge", name=u.name, team=u.team)

    def electro_release(self, u, slot, point=None):
        """Fires on release (or by itself at full channel): a 15 m, 1.3 m wide bolt at the first enemy Hero in
        line (troopers don't block it); damage and stun grow with the channel. PICK: a Hero has 0.2 s to step out."""
        from .abilities import BODY
        ec = getattr(u, "electro", None)
        if not ec or ec["slot"] != slot:
            return False
        a, tier = ec["a"], ec["tier"]
        u.electro = None
        u.st["slow"] = [s_ for s_ in u.st.get("slow", []) if s_[3].get("from") != a["name"]]
        f = max(0.0, min(1.0, (self.t - ec["t0"]) / stat(a, "charge", tier)))
        lerp = lambda k: stat(a, k + "_min", tier) + (stat(a, k + "_max", tier) - stat(a, k + "_min", tier)) * f
        pt = point or ec.get("aim") or _add(u.pos, u.facing, stat(a, "range", tier))
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        L, half = stat(a, "range", tier), stat(a, "width", tier) / 2
        best = None
        for v in self.enemies_near(u, u.pos, L + half, heroes_only=True, pos={}):
            w_ = (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1])
            along = w_[0] * d[0] + w_[1] * d[1]
            lat = abs(w_[0] * d[1] - w_[1] * d[0])
            if 0 <= along <= L + 1e-9 and lat <= half + 1e-9 and (best is None or along < best[0]):
                best = (along, v, lat)
        hit = None
        if best and not self.dodged(u, best[1], 0.2, half + BODY - best[2], a["name"]):
            hit = best[1]
            dmg, stun = lerp("dmg") + stat(a, "sd", tier) * self.spirit(u), lerp("stun")

            def land(u=u, v=hit, dmg=dmg, stun=stun, a=a):     # lands on the next tick: a release by recast comes
                if v.alive:                                  # between ticks, where queued damage would be lost
                    self.deal(u, v, dmg, "sd", a["name"])
                    self.cc(v, "stun", 1, stun, u)
            self.later.append(land)
        self.event("electro", name=u.name, team=u.team, charge=round(f, 2), hit=hit.name if hit else None)
        return True

    def _fire_tailwind(self, u, a, c):                                   # Tailwind (active)
        """A short dash the way she aims (2.5 m, 4 m from T1) in 0.2 s, then a 60 degree, 5 m lightning cone ahead
        of her: 50 + 40% SD (80 from T2), +30% (+40% from T2) to troopers."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        end, _ = self._clip(u.pos, _add(u.pos, d, stat(a, "distance", tier)))

        def cone(u=u, a=a, tier=tier, d=d):
            if not u.alive:
                return
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            got = self.in_cone_units(u, u.pos, d, stat(a, "length", tier), half_angle=stat(a, "angle", tier) / 2)
            for v in got:
                self.deal(u, v, dmg * (1 + stat(a, "trooper_bonus", tier)) if v.kind == "trooper" else dmg, "sd",
                          a["name"])
            self.event("tailwind_cone", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"],
                       n=len(got))
        self._start_motion(u, end, stat(a, "dash_time", tier), on_end=cone, kind="dash")

    def _fire_storm(self, u, a, c):                                      # Perfect Storm (ultimate)
        tier = c["tier"]
        u.storm = {"a": a, "tier": tier, "left": int(stat(a, "bolts", tier)), "next": self.t,
                   "until": round(self.t + stat(a, "duration", tier), 6), "aim": c.get("point")}
        self.event("storm", name=u.name, team=u.team)

    def storm_aim(self, u):
        """Where the stream points: the nearest enemy Hero she can see within reach, else her group's target, else
        the last aim (PICK; she turns freely while firing)."""
        foes = sorted((f for f in self.units.values() if f.kind == "hero" and f.alive and f.team != u.team
                       and self.sees(u.team, f) and dist(f.pos, u.pos) <= stat(u.storm["a"], "range", u.storm["tier"])),
                      key=lambda f: (round(dist(f.pos, u.pos), 4), f.sym))
        if foes:
            return foes[0].pos
        return u.storm.get("aim") or _add(u.pos, u.facing, 10.0)

    def _vyx_tick(self):
        for u in self.units.values():
            if u.kind != "hero" or not getattr(u, "kit", None):
                continue
            slot = next((i for i, a in enumerate(u.kit) if a["kind"] == "tailwind"), None)
            if slot is not None and u.ab[slot]["unlocked"] and u.alive:      # Tailwind's passive and momentum
                a, t = u.kit[slot], u.ab[slot]["tier"]
                since = self.t - getattr(u, "fought_at", -1e9)
                mom = 0.0
                if since > stat(a, "momentum_after", t):
                    mom = stat(a, "momentum", t) * min(1.0, (since - stat(a, "momentum_after", t)) /
                                                       stat(a, "momentum_build", t))
                u.st["move_pct"] = [s_ for s_ in u.st.get("move_pct", []) if s_[3].get("from") != "Tailwind passive"]
                self.add_status(u, "move_pct", stat(a, "passive_move", t) + mom, 0.25, u, {"from": "Tailwind passive"})
            ec = getattr(u, "electro", None)
            if ec:
                if not u.alive or self.stunned(u) or self.silenced(u):
                    u.electro = None                              # interrupted: lost, cooldown spent (PICK)
                    u.st["slow"] = [s_ for s_ in u.st.get("slow", []) if s_[3].get("from") != ec["a"]["name"]]
                elif self.t + 1e-9 >= ec["full"]:
                    foes = sorted((f for f in self.enemies_near(u, u.pos, stat(ec["a"], "range", ec["tier"]),
                                                                heroes_only=True, pos={}) if not self.invisible(f)),
                                  key=lambda f: (round(dist(f.pos, u.pos), 4), f.sym))
                    self.electro_release(u, ec["slot"], foes[0].pos if foes else ec.get("aim"))
            sm = getattr(u, "storm", None)
            if sm:
                if not u.alive or self.stunned(u) or self.silenced(u) or sm["left"] <= 0 or \
                        self.t > sm["until"] + 1e-9:
                    u.storm = None                                # a stun or silence ends the stream (PICK)
                    continue
                if self.t + 1e-9 >= sm["next"]:
                    sm["next"] = round(sm["next"] + stat(sm["a"], "every", sm["tier"]), 6)
                    sm["left"] -= 1
                    self._storm_bolt(u, sm)

    def _storm_bolt(self, u, sm):
        """One bolt toward her aim: it stops at the first enemy in its line - Hero, trooper, monster or structure."""
        from .world import STRUCT_RADIUS
        a, tier = sm["a"], sm["tier"]
        pt = self.storm_aim(u)
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        u.facing = d
        L, half = stat(a, "range", tier), stat(a, "width", tier) / 2
        best = None
        cands = self.enemies_near(u, u.pos, L + half, pos={}) + self._enemy_structures_near(u, u.pos, L)
        for v in cands:
            pad = STRUCT_RADIUS if v.kind == "structure" else 0.0
            w_ = (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1])
            along = w_[0] * d[0] + w_[1] * d[1]
            lat = abs(w_[0] * d[1] - w_[1] * d[0])
            if 0 <= along <= L + pad + 1e-9 and lat <= half + pad + 1e-9:
                key = (round(along - pad, 6), v.sym)
                if best is None or key < best[0]:
                    best = (key, v)
        if best is None:
            return
        v = best[1]
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        if v.kind == "structure":
            self.deal_siege(u, v, dmg, "sd", a["name"])
        else:
            self.deal(u, v, dmg, "sd", a["name"])

    # ---- Flynn (Year 1 Spring drop, Dan, Dec 14-16; Hero Roster) ----
    # The mount (Dan, Dec 15-16): the pair's health splits 70% Marcy / 30% Flynn, items and levels too. u.hp and
    # u.max_hp are the body in front: Marcy while mounted, Flynn on foot; the other pool is kept in u.mount. Marcy
    # breaking dismounts him (no overflow: he lands with his own pool). Mounted, heals and regen fill Marcy, the
    # rest tops up Flynn; on foot they go to Flynn. The two move sets keep separate cooldowns; slot tiers are shared
    # and so is the ultimate's cooldown. He always respawns mounted; on foot before level 6 he stays on foot.
    def mount_init(self, u):
        import copy
        from .kits_o2 import FOOT_KITS_O2, MOUNT_O2
        share = MOUNT_O2[u.name]["marcy"]
        full = u.max_hp
        own = MOUNT_O2[u.name].get("own", 0)                           # 1.3 (Dan): +10 on Flynn himself, outside the split
        marcy = (full - own) * share
        u.mount = {"on": True, "share": share, "mount_kit": u.kit, "foot_kit": FOOT_KITS_O2[u.name],
                   "mount_ab": u.ab, "foot_ab": copy.deepcopy(u.ab), "own": own, "marcy_max": marcy,
                   "flynn_max": full - marcy, "flynn_hp": full - marcy, "speed": u.speed,
                   "foot_speed": MOUNT_O2[u.name]["foot_speed"], "calling": None}
        u.max_hp = u.hp = marcy

    def mount_split(self, u):
        """After a level or a buy: u.max_hp was just set to the pair's full health. Split it; the body not in front
        gains its share of any growth the same way (League style: added to current health too)."""
        m = u.mount
        full = u.max_hp
        new_marcy = (full - m["own"]) * m["share"]
        new_flynn = full - new_marcy
        if m["on"]:
            m["flynn_hp"] = max(0.0, m["flynn_hp"] + new_flynn - m["flynn_max"])
            u.max_hp = new_marcy
        else:
            u.max_hp = new_flynn
        m["marcy_max"], m["flynn_max"] = new_marcy, new_flynn
        m["flynn_hp"] = min(m["flynn_hp"], new_flynn)

    def mount_overflow(self, u, extra):
        """Mounted: healing past Marcy's full pool tops up Flynn's."""
        m = u.mount
        if m["on"] and extra > 1e-9:
            m["flynn_hp"] = min(m["flynn_max"], m["flynn_hp"] + extra)

    def _mount_swap(self, u, on):
        m = u.mount
        old, new = (m["foot_ab"], m["mount_ab"]) if on else (m["mount_ab"], m["foot_ab"])
        for i in range(len(old)):
            new[i]["unlocked"], new[i]["tier"] = old[i]["unlocked"], old[i]["tier"]
        new[3]["cd_until"] = old[3]["cd_until"]                        # the ultimate's cooldown is shared
        u.ab = new
        u.kit = m["mount_kit"] if on else m["foot_kit"]
        u.cast, u.channel = None, None
        m["on"] = on
        u.speed = m["speed"] if on else m["foot_speed"]

    def dismount(self, u):
        m = u.mount
        u.hp, u.max_hp = m["flynn_hp"], m["flynn_max"]                # no overflow (Dan, Dec 16)
        self._mount_swap(u, False)
        self.event("dismount", name=u.name, team=u.team)

    def remount(self, u, frac):
        m = u.mount
        m["flynn_hp"] = u.hp
        self._mount_swap(u, True)
        u.max_hp = m["marcy_max"]
        u.hp = m["marcy_max"] * frac
        self.event("remount", name=u.name, team=u.team, marcy=round(u.hp, 1))

    def mount_respawn(self, u):
        m = u.mount
        if not m["on"]:
            self._mount_swap(u, True)
        m["calling"] = None
        u.max_hp = u.hp = m["marcy_max"]
        m["flynn_hp"] = m["flynn_max"]

    def mount_refunds(self, v, lst):
        """On foot, every basic attack and every ability (once per cast) that lands on an enemy shortens Here
        Marcy!'s cooldown (Roster): 1 s / 2.5 s at base, 2 s / 4 s from T2."""
        for e in lst:
            u = e["src"]
            m = getattr(u, "mount", None) if u is not None else None
            if not m or m["on"] or u.team == v.team or e.get("amt", 0) <= 0 or not u.ab[3]["unlocked"]:
                continue
            a, tier = m["foot_kit"][3], u.ab[3]["tier"]
            if e["basic"]:
                cut = stat(a, "refund_basic", tier)
            else:
                key = (e["ability"], round(self.t, 1))
                if key in m.setdefault("refunded", set()):
                    continue
                m["refunded"].add(key)
                cut = stat(a, "refund_ability", tier)
            ab = u.ab[3]
            ab["cd_until"] = round(max(self.t, ab["cd_until"] - cut), 6)

    def _first_in_line(self, u, d, L, half, window, ability, pos=None, heroes=False):
        """The first enemy (Hero, trooper or monster) along a line; Heroes may step out during `window`.
        heroes: it passes through everything else (Flynn's Lasso)."""
        from .abilities import BODY
        best = None
        for v in self.enemies_near(u, u.pos, L + half, pos=pos):
            if heroes and v.kind != "hero":
                continue
            p = (pos or self._start).get(v.uid, v.pos)
            w = (p[0] - u.pos[0], p[1] - u.pos[1])
            along = w[0] * d[0] + w[1] * d[1]
            lat = abs(w[0] * d[1] - w[1] * d[0])
            if along < 0 or along > L + 1e-9 or lat > half + 1e-9:
                continue
            if best is None or (round(along, 6), v.sym) < (round(best[0], 6), best[1].sym):
                best = (along, v, lat)
        if best is None:
            return None
        along, v, lat = best
        if v.kind == "hero" and window > 0 and self.dodged(u, v, window, half + BODY - lat, ability):
            return None
        return v

    def _fire_lasso(self, u, a, c):                                      # Lasso (mounted)
        """A lasso along a line: the first enemy Hero hit (1.3, Dan, Jan 1: it passes through minions and
        monsters) takes damage (+50% under half health from
        T2), is stunned, then jerked toward Flynn. PICKs: it lands at the end of the 0.2 s windup (a Hero can step
        out, like Hook Drag); the jerk is a 0.2 s pull when the stun ends."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        v = self._first_in_line(u, d, stat(a, "range", tier), stat(a, "width", tier) / 2, stat(a, "cast", tier),
                                a["name"], heroes=True)
        if v is None:
            self.event("lasso", name=u.name, team=u.team, hit=None)
            return
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        if v.hp < 0.5 * v.max_hp:
            dmg *= 1 + stat(a, "low_bonus", tier)
        self.deal(u, v, dmg, "ad", a["name"])
        stun = stat(a, "stun", tier)
        self.cc(v, "stun", 1, stun, u)

        def jerk(u=u, v=v, a=a, tier=tier):
            if not v.alive or not u.alive:
                return
            dd = self._dir(v, (u.pos[0] - v.pos[0], u.pos[1] - v.pos[1]))
            gap = max(0.0, dist(u.pos, v.pos) - 1.5)
            self.cc(v, "displace", 1, 0, u, {"to": _add(v.pos, dd, min(stat(a, "jerk", tier), gap)),
                                             "time": stat(a, "jerk_time", tier), "kind": "pull"})
        self.after(stun, jerk)
        self.event("lasso", name=u.name, team=u.team, hit=v.name)

    def _fire_trap_net(self, u, a, c):                                   # Trap Net (mounted)
        """A net over a circle within 10 m, landing 0.4 s later: damage and a slow; anyone still inside when the
        slow ends is rooted for 1 s. Heroes may step out before it lands."""
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        rad = stat(a, "radius", tier)

        def land(u=u, a=a, tier=tier, pt=pt, rad=rad):
            got = [v for v in self.enemies_near(u, pt, rad, pos={})
                   if not self._area_dodge(u, v, pt, rad, stat(a, "land", tier), a["name"])]
            for v in got:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
            self.event("trap_net", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"])

            def close(u=u, a=a, tier=tier, pt=pt, rad=rad, got=got):
                held = [v for v in got if v.alive and dist(v.pos, pt) <= rad + 1e-9]
                for v in held:
                    self.cc(v, "root", 1, stat(a, "root", tier), u)
                self.event("trap_net_root", name=u.name, team=u.team, held=[v.name for v in held if v.kind == "hero"])
            self.after(stat(a, "slow_time", tier), close)
        self.after(stat(a, "land", tier), land)

    def _fire_outrun(self, u, a, c):                                     # Outrun (mounted)
        tier = c["tier"]
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), stat(a, "time", tier), u, a["name"])
        cut = stat(a, "cd_cut", tier)
        if cut:
            for i, ab in enumerate(u.ab[:3]):
                if i != c["slot"] and ab["cd_until"] > self.t:
                    ab["cd_until"] = round(max(self.t, ab["cd_until"] - cut), 6)
        u.outrun = {"slot": c["slot"], "a": a, "tier": tier, "until": round(self.t + stat(a, "heal_time", tier), 6)}
        self.event("outrun", name=u.name, team=u.team)

    def _outrun_tick(self):
        """1.2.1 (Dan, Dec 28): for 5 s after Outrun, the first ally Hero Marcy touches is healed: 10% of its max health
        (1.3, Dan, Jan 1; was 10% of its missing health). PICKs: touching = within OUTRUN_TOUCH; an ally at full health doesn't use it up; it is lost if Marcy
        breaks or Flynn dies."""
        for u in [x for x in self.units.values() if getattr(x, "outrun", None)]:
            o = u.outrun
            if not u.alive or not u.mount["on"] or self.t + 1e-9 >= o["until"]:
                u.outrun = None
                continue
            near = [v for v in self.units.values() if v.kind == "hero" and v.alive and v.team == u.team and v is not u
                    and v.hp < v.max_hp - 1.0 and dist(u.pos, v.pos) <= OUTRUN_TOUCH]
            if near:
                v = min(near, key=lambda x: (round(dist(u.pos, x.pos), 3), x.sym))
                self.heal(v, stat(o["a"], "heal_max", o["tier"]) * v.max_hp, u)
                self.event("outrun_heal", name=u.name, team=u.team, on=v.name)
                u.outrun = None

    def outrun_recast(self, u, slot):
        """The recast: Flynn heals himself for 5% of the pair's missing health instead (Marcy fills first)."""
        o = getattr(u, "outrun", None)
        if not o or o["slot"] != slot or not u.mount["on"] or self.t + 1e-9 >= o["until"]:
            return False
        m = u.mount
        gone = (u.max_hp - u.hp) + (m["flynn_max"] - m["flynn_hp"])
        self.heal(u, stat(o["a"], "self_missing", o["tier"]) * gone, u)
        self.event("outrun_heal", name=u.name, team=u.team, on=u.name)
        u.outrun = None
        return True

    def _fire_corral(self, u, a, c):                                     # Corral Herd (mounted ultimate)
        """Marcy charges to a spot within 14 m at 18 m/s; crowd control can't stop her once she runs. Every enemy
        along the path takes damage and is feared: it walks along the charge's direction for 1.25 s.
        Fear from an ultimate: only an item dispel removes it. Who is hit is read when she passes them."""
        tier = c["tier"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))
        R = stat(a, "range", tier)
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, d, R)
        end, _ = self._clip(u.pos, pt)
        L = dist(u.pos, end)
        dur = max(DT, L / stat(a, "speed", tier))
        start = u.pos
        half = stat(a, "width", tier) / 2
        self.add_status(u, "unstoppable", 1, dur, u, {"from": "corral"})
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        for v in self.enemies_near(u, start, L + half, pos={}):
            w = (v.pos[0] - start[0], v.pos[1] - start[1])
            along = w[0] * d[0] + w[1] * d[1]
            lat = abs(w[0] * d[1] - w[1] * d[0])
            if along < -0.5 or along > L + half or lat > half + 1e-9:
                continue

            def hit(v=v, u=u, a=a, tier=tier, d=d, dmg=dmg):
                if not v.alive:
                    return
                self.deal(u, v, dmg, "ad", a["name"])
                if v.kind == "hero":
                    self.cc(v, "fear", 1, stat(a, "fear", tier), u, {"dir": d, "ult": True})
            self.after(max(0.0, along) / stat(a, "speed", tier), hit, ult=True)
        self._start_motion(u, end, dur, kind="dash")
        self.event("corral", name=u.name, team=u.team, to=(round(end[0], 1), round(end[1], 1)))

    def _fire_short_rope(self, u, a, c):                                 # Short Rope (on foot)
        """A rope that tethers the first enemy in 7 m (troopers block it): damage, then a slow while the tether
        holds, up to 3 s; it snaps if the target gets more than 9 m from Flynn. No stun. PICK: it lands at once."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        v = self._first_in_line(u, d, stat(a, "range", tier), stat(a, "width", tier) / 2, 0.0, a["name"])
        if v is None:
            return
        self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
        self._o2_lists()
        self.ropes.append({"owner": u.uid, "on": v.uid, "a": a, "tier": tier,
                           "until": round(self.t + stat(a, "tether", tier), 6)})
        self.event("short_rope", name=u.name, team=u.team, on=v.name)

    def _ropes_tick(self):
        for r in list(self.ropes):
            u, v = self.units.get(r["owner"]), self.units.get(r["on"])
            a, tier = r["a"], r["tier"]
            if u is None or v is None or not u.alive or not v.alive or self.t + 1e-9 >= r["until"] or \
                    dist(u.pos, v.pos) > stat(a, "snap", tier) + 1e-9:
                self.ropes.remove(r)
                continue
            self.cc(v, "slow", stat(a, "slow", tier), 0.25, u)

    def _fire_sling(self, u, a, c):                                      # Sharpslinger (on foot)
        """A quick stone at the first enemy in its line. T3: half the cooldown back when it hits an enemy Hero.
        PICK: it lands at once (a quick stone)."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        v = self._first_in_line(u, d, stat(a, "range", tier), stat(a, "width", tier) / 2, 0.0, a["name"])
        if v is None:
            return
        self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
        if v.kind == "hero" and stat(a, "refund", tier):
            ab = u.ab[c["slot"]]
            left = ab["cd_until"] - self.t
            ab["cd_until"] = round(self.t + left * (1 - stat(a, "refund", tier)), 6)
        self.event("sling", name=u.name, team=u.team, on=v.name)

    def _fire_scramble(self, u, a, c):                                   # Scramble (on foot)
        """A 4 m tumble (6 m at T1) in 0.3 s the way he aims; a little damage to each enemy he passes through
        (within 1 m of the path); T3 knocks them 3 m the way he tumbles."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        end, _ = self._clip(u.pos, _add(u.pos, d, stat(a, "distance", tier)))
        L = dist(u.pos, end)
        half = stat(a, "width", tier)
        got = []
        for v in self.enemies_near(u, u.pos, L + half, pos={}):
            w = (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1])
            along = w[0] * d[0] + w[1] * d[1]
            if -0.5 <= along <= L + 0.5 and abs(w[0] * d[1] - w[1] * d[0]) <= half:
                got.append(v)
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            if stat(a, "knock", tier) and v.kind == "hero":
                self.cc(v, "displace", 1, 0, u, {"to": _add(v.pos, d, stat(a, "knock", tier)), "time": 0.2,
                                                 "kind": "knockback"})
        self._start_motion(u, end, stat(a, "dash_time", tier), kind="dash")
        self.event("scramble", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"])

    def _fire_here_marcy(self, u, a, c):                                 # Here Marcy! (on-foot ultimate)
        """Marcy charges in from 10 m behind him (toward his own base) and reaches him 0.6 s later (Dan, Dec 16),
        damaging and slowing enemies along that 3 m wide path; he remounts 0.5 s after she arrives, with her at
        50% of her max. If he dies first she doesn't come (the cooldown is spent)."""
        tier = c["tier"]
        bd = self._dir(u, (u.base[0] - u.pos[0], u.base[1] - u.pos[1]))
        u.mount["calling"] = self.t

        def arrive(u=u, a=a, tier=tier, bd=bd):
            if not u.alive or getattr(u, "mount", None) is None or u.mount["on"]:
                return
            start = _add(u.pos, bd, stat(a, "back", tier))
            half = stat(a, "width", tier) / 2
            got = [v for v in self.enemies_near(u, u.pos, stat(a, "back", tier) + half, pos={})
                   if point_seg_dist(v.pos, start, u.pos) <= half + 1e-9]
            for v in got:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u, {"ult": True})
            self.event("marcy_arrives", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"])

            def up(u=u, a=a, tier=tier):
                if u.alive and getattr(u, "mount", None) and not u.mount["on"]:
                    self.remount(u, stat(a, "return_frac", tier))
                if getattr(u, "mount", None):
                    u.mount["calling"] = None
            self.after(stat(a, "remount", tier), up)
        self.after(stat(a, "time", tier), arrive, ult=True)
        self.event("here_marcy", name=u.name, team=u.team)

    # ---- Hildy (Year 1 Spring drop, Dan, Dec 14-16; Hero Roster) ----
    def resist_bonus_mult(self, a, v, dtype):
        """Hildy's hits on Heroes, while Shatter is learned: +0.8% damage for every 1% of the resist the hit checks (AD Resist for basic
        attacks, SD Resist for abilities). Read on the target's resist with its items and its other enemies'
        shreds, before Hildy's own shreds and penetration (Dan, Dec 16), never below 0."""
        k = self.ability_stat(a, "resist_bonus") if getattr(a, "kind", None) == "hero" else 0.0   # part of Shatter
        if not k or v.kind != "hero" or dtype not in ("ad", "sd"):
            return 1.0
        r = self.resist(v, dtype)                                      # no src: no penetration
        r += sum(s_[0] for s_ in self._st(v, "shred") if s_[2] == a.uid and s_[3].get("type") in (dtype, "both"))
        return 1.0 + k * max(0.0, r)

    def _fire_shatter(self, u, a, c):                                    # Shatter
        tier = c["tier"]
        v = self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        self.cc(v, "shred", stat(a, "shred", tier), stat(a, "shred_time", tier), u, {"type": "both", "from": a["name"]})
        self.event("shatter", name=u.name, team=u.team, on=v.name)

    def _fire_ritual(self, u, a, c):                                     # Runic Ritual
        """A rune circle at a spot within 8 m that pulses 0.5 s and 1.5 s after the cast (and 2.5 s at T2),
        damaging every enemy inside; +40% to monsters; T3: each pulse silences for 0.5 s. A Hero standing in it
        can read it and step out before a pulse (like other areas that land late)."""
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        rad = stat(a, "radius", tier)
        left = set()                                                   # Heroes who read it and stepped out

        def pulse(n, u=u, a=a, tier=tier, pt=pt, rad=rad, left=left):
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            got = []
            for v in self.enemies_near(u, pt, rad, pos={}):
                if v.kind == "hero" and (v.uid in left or self._area_dodge(u, v, pt, rad, 0.5 + n, a["name"])):
                    left.add(v.uid)
                    continue
                got.append(v)
                self.deal(u, v, dmg * (1 + stat(a, "monster_bonus", tier)) if v.kind == "neutral" else dmg, "sd",
                          a["name"])
                if v.kind == "hero" and stat(a, "silence", tier):
                    self.cc(v, "silence", 1, stat(a, "silence", tier), u)
            self.event("ritual_pulse", name=u.name, team=u.team, n=n + 1, hit=[v.name for v in got if v.kind == "hero"],
                       count=len(got))
        for n in range(int(stat(a, "pulses", tier))):
            self.after(0.5 + n, lambda n=n: pulse(n))
        self.event("ritual", name=u.name, team=u.team, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _fire_mason(self, u, a, c):                                      # Mason's Mark
        """Throws her chisel-staff to a spot within reach: damage to enemies within 2.5 m where it lands. The recast
        teleports her to it 0.25 s later, damaging enemies there again. The staff stays 4 s (5 s at T1), then
        returns on its own. The cooldown starts when she teleports or the staff returns (Roster). PICKs: the staff
        lands at once; a stun or grounding during the 0.25 s cancels the teleport (the staff returns, cooldown
        starts); she can fight while it is out."""
        tier, slot = c["tier"], c["slot"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "range", tier))
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        if not self.map.in_bounds(pt) or not self.map.clear_of_walls(pt, 0.5):
            pt = self.open_spot_near(pt) or u.pos
        u.ab[slot]["cd_until"] = float("inf")
        u.staff = {"slot": slot, "a": a, "tier": tier, "pos": pt, "until": round(self.t + stat(a, "stay", tier), 6),
                   "tp_at": None}
        self._mason_hit(u, a, tier, pt, "staff")

    def _mason_hit(self, u, a, tier, pt, where):
        got = self.enemies_near(u, pt, stat(a, "radius", tier), pos={})
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        self.event("mason", name=u.name, team=u.team, at=where, pos=(round(pt[0], 1), round(pt[1], 1)),
                   hit=[v.name for v in got if v.kind == "hero"])

    def mason_recast(self, u, slot):
        sf = getattr(u, "staff", None)
        if not sf or sf["slot"] != slot or sf["tp_at"] is not None or self.t + 1e-9 >= sf["until"] or \
                self.stunned(u) or self.grounded(u) or not u.alive:
            return False
        sf["tp_at"] = round(self.t + stat(sf["a"], "tp_time", sf["tier"]), 6)
        return True

    def _mason_done(self, u, sf, why):
        u.staff, u.mason_go = None, False
        cd = stat(sf["a"], "cd", sf["tier"]) * (1 - self.cdr(u))
        u.ab[sf["slot"]]["cd_until"] = round(self.t + cd, 6)
        self.event("mason_end", name=u.name, team=u.team, why=why)

    def _staff_tick(self):
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "staff", None)]:
            sf = u.staff
            if sf["tp_at"] is not None and self.t + 1e-9 >= sf["tp_at"]:
                if not u.alive or self.stunned(u) or self.grounded(u):
                    self._mason_done(u, sf, "cancelled")
                    continue
                u.pos, u.path, u.wp, u.motion = sf["pos"], [], 0, None
                self._mason_hit(u, sf["a"], sf["tier"], sf["pos"], "teleport")
                self._mason_done(u, sf, "teleported")
            elif sf["tp_at"] is None and (self.t + 1e-9 >= sf["until"] or not u.alive):
                self._mason_done(u, sf, "returned")

    def _fire_spirit_break(self, u, a, c):                               # Spirit Break (ultimate)
        """A master rune on one enemy Hero: a slow ramping from 10% to 50% over 2.5 s, then it shatters for burst
        damage and a heavy shred of both resists on the target, and the burst damage plus a light shred on other
        enemies within 3 m. An ultimate debuff: nothing removes it, and it still shatters if Hildy dies."""
        tier = c["tier"]
        v = self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        self._o2_lists()
        self.runes.append({"owner": u.uid, "on": v.uid, "a": a, "tier": tier, "t0": self.t,
                           "until": round(self.t + stat(a, "last", tier), 6)})
        self.event("spirit_break", name=u.name, team=u.team, on=v.name)

    def _runes_tick(self):
        for r in list(self.runes):
            u, v = self.units.get(r["owner"]), self.units.get(r["on"])
            a, tier = r["a"], r["tier"]
            if v is None or not v.alive or u is None:
                self.runes.remove(r)
                continue
            if self.t + 1e-9 < r["until"]:
                f = (self.t - r["t0"]) / stat(a, "last", tier)
                slow = stat(a, "slow_from", tier) + (stat(a, "slow_to", tier) - stat(a, "slow_from", tier)) * f
                v.st["slow"] = [s_ for s_ in v.st.get("slow", []) if s_[3].get("from") != a["name"]]
                self.add_status(v, "slow", slow, 0.25, u, {"from": a["name"], "ult": True})
                continue
            self.runes.remove(r)
            v.st["slow"] = [s_ for s_ in v.st.get("slow", []) if s_[3].get("from") != a["name"]]
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            self.deal(u, v, dmg, "sd", a["name"])
            self.cc(v, "shred", stat(a, "shred", tier), stat(a, "shred_time", tier), u,   # lands after the burst
                    {"type": "both", "from": a["name"], "ult": True})
            splash = [x for x in self.enemies_near(u, v.pos, stat(a, "splash_radius", tier), heroes_only=True, pos={})
                      if x is not v]
            for x in splash:
                self.deal(u, x, dmg, "sd", a["name"])
                self.cc(x, "shred", stat(a, "splash_shred", tier), stat(a, "splash_time", tier), u,
                        {"type": "both", "from": a["name"] + " splash", "ult": True})
            self.event("spirit_shatter", name=u.name, team=u.team, on=v.name, splash=[x.name for x in splash])

    # ---- Uma (phase 3, Dan, Dec 14; Hero Roster) ----
    def thick_hide_hits(self, v, lst):
        """Thick Hide (passive): each hit from an enemy Hero adds a stack of AD and SD Resist, refreshed by each new
        hit; all stacks fall off when the duration runs out. Dan, Dec 14: basic attacks and each ability hit count,
        damage-over-time ticks don't - an ability adds at most one stack per HIDE_TICK s from the same enemy (so a
        burn or zone ticking every 0.1 s counts once)."""
        if v.kind != "hero" or not v.alive or not getattr(v, "kit", None):
            return
        slot = next((i for i, a in enumerate(v.kit) if a["kind"] == "thick_hide"), None)
        if slot is None or not v.ab[slot]["unlocked"]:
            return
        a, t = v.kit[slot], v.ab[slot]["tier"]
        h = getattr(v, "hide", None) or {"n": 0, "until": 0.0, "seen": {}, "per": 0.0}
        if self.t > h["until"] + 1e-9:
            h["n"] = 0
        got = False
        for e in lst:
            src = e["src"]
            if src is None or src.kind != "hero" or src.team == v.team or e["final"] <= 0:
                continue
            if not e["basic"]:
                key = (src.uid, e["ability"])
                if self.t - h["seen"].get(key, -1e9) < HIDE_TICK - 1e-9:
                    continue
                h["seen"][key] = self.t
            h["n"] = min(int(stat(a, "stacks", t)), h["n"] + 1)
            got = True
        if got:
            h["until"], h["per"] = round(self.t + stat(a, "duration", t), 6), stat(a, "per_stack", t)
        v.hide = h

    def hide_resist(self, u):
        """Thick Hide's AD and SD Resist right now (one source, Dan's Dec 9 resist rules)."""
        h = getattr(u, "hide", None)
        return h["n"] * h["per"] if h and h["n"] and self.t <= h["until"] + 1e-9 else 0.0

    def _fire_hoofquake(self, u, a, c):                                  # Hoofquake
        tier = c["tier"]
        self.grant_barrier(u, stat(a, "shield", tier) + stat(a, "shield_ad", tier) * u.damage,
                           self.t + stat(a, "shield_time", tier), u)
        got = [v for v in self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={}) if v.kind in ("hero", "trooper", "neutral")]
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            if v.kind == "hero":
                self.cc(v, "ground", 1, stat(a, "ground", tier), u)
        self.event("hoofquake", name=u.name, team=u.team, hit=[v.name for v in got if v.kind == "hero"])

    def _fire_bull_rush(self, u, a, c):                                  # Bull Rush
        """She charges in a line; the first enemy Hero in her path (every one at T3) is carried to the end and lands
        2 m past her. Dan, Dec 17: every caught Hero takes the hit damage when she catches it (unstoppable ones too,
        though they aren't carried); a Hero driven into a wall takes the wall damage on top and is stunned. Who is
        caught is decided at the start of the charge, from where the Heroes stand (PICK: within `width` m of her
        path, 1 m)."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L = stat(a, "distance", tier)
        end, hit_wall = self._clip(u.pos, _add(u.pos, d, L))
        span = dist(u.pos, end)
        dur = stat(a, "dash_time", tier) * (span / L if L else 1.0)
        width = stat(a, "width", tier) + 0.5
        cands = []
        for v in self.units.values():
            if v.kind != "hero" or not v.alive or v.team == u.team or self.untouchable(v):
                continue
            if point_seg_dist(v.pos, u.pos, end) <= width:
                along = (v.pos[0] - u.pos[0]) * d[0] + (v.pos[1] - u.pos[1]) * d[1]
                if along >= -0.5:
                    cands.append((round(along, 6), v.sym, v))
        cands.sort(key=lambda x: (x[0], x[1]))
        caught = [x[2] for x in cands] if stat(a, "catch_all", tier) else [x[2] for x in cands[:1]]
        dragged = []
        for v in caught:
            self.deal(u, v, stat(a, "hit_damage", tier) + stat(a, "hit_ad", tier) * u.damage, "ad", a["name"])
            if self.unstoppable(v):
                continue
            land, wall2 = self._clip(end, _add(end, d, stat(a, "release", tier)))
            wall = hit_wall or wall2

            def slam(v=v, u=u, a=a, tier=tier, wall=wall):
                if wall and v.alive:
                    self.deal(u, v, stat(a, "wall_damage", tier) + stat(a, "wall_ad", tier) * u.damage, "ad", a["name"])
                    self.cc(v, "stun", 1, stat(a, "stun", tier), u)
                    self.event("wall_slam", name=v.name, team=v.team, by=u.name)
            self._start_motion(v, land, max(dur, 0.1), forced=True, src=u, on_end=slam, kind="drag")
            dragged.append(v.name)
        self._start_motion(u, end, max(dur, 0.1), kind="dash")
        self.event("bull_rush", name=u.name, team=u.team, caught=dragged, wall=bool(hit_wall))

    def _fire_stampede(self, u, a, c):                                   # Stampede
        tier = c["tier"]
        tgt = self.units.get(c.get("target")) if c.get("target") is not None else None
        p = c.get("point")                                                  # she starts toward the point she aimed
        d = self._dir(u, (p[0] - u.pos[0], p[1] - u.pos[1])) if p is not None else self._aim_dir(u, c)
        dur = stat(a, "duration", tier)
        u.stampede = {"a": a, "tier": tier, "t0": self.t, "until": round(self.t + dur, 6), "dir": d, "run": 0.0,
                      "target": tgt.uid if tgt is not None else None}
        self.add_status(u, "unstoppable", 1, dur, u, {"from": "stampede"})    # no crowd control stops her
        self.event("stampede", name=u.name, team=u.team, target=tgt.name if tgt is not None else None)

    def stampede_stop(self, u):
        """Her recast: stop early and slam."""
        if getattr(u, "stampede", None):
            self._stampede_impact(u, "recast")

    def _stampede_tick(self):
        """Each tick she runs: speed +30% rising to +80% over the stampede; she steers toward her target at most
        `turn` degrees a second (Dan, Dec 14: 47.3); she stops and slams on reaching an enemy Hero (within `reach`
        m in front, PICK 2 m), on running into a wall, or when time runs out (PICK: the slam goes off then too)."""
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "stampede", None)]:
            s = u.stampede
            if not u.alive:
                u.stampede = None
                continue
            a, tier = s["a"], s["tier"]
            if self.t + 1e-9 >= s["until"]:
                self._stampede_impact(u, "time")
                continue
            tgt = self.units.get(s["target"]) if s["target"] is not None else None
            if tgt is not None and tgt.alive and self.sees(u.team, tgt):
                want = _norm((tgt.pos[0] - u.pos[0], tgt.pos[1] - u.pos[1]))
                cur = math.atan2(s["dir"][1], s["dir"][0])
                ang = math.atan2(want[1], want[0]) - cur
                ang = (ang + math.pi) % (2 * math.pi) - math.pi
                most = math.radians(stat(a, "turn", tier)) * DT_O2
                cur += max(-most, min(most, ang))
                s["dir"] = (math.cos(cur), math.sin(cur))
            reach = stat(a, "reach", tier)
            for v in self.units.values():
                if v.kind == "hero" and v.alive and v.team != u.team and dist(v.pos, u.pos) <= reach + 0.5 and \
                        (v.pos[0] - u.pos[0]) * s["dir"][0] + (v.pos[1] - u.pos[1]) * s["dir"][1] >= 0:
                    self._stampede_impact(u, "hero")
                    break
            if not getattr(u, "stampede", None):
                continue
            f = min(1.0, (self.t - s["t0"]) / max(1e-9, s["until"] - s["t0"]))
            bonus = stat(a, "speed_from", tier) + (stat(a, "speed_to", tier) - stat(a, "speed_from", tier)) * f
            step = self.eff_speed(u) * (1 + bonus) * DT_O2
            nxt, wall = self._clip(u.pos, _add(u.pos, s["dir"], step))
            u.facing = s["dir"]
            if not self.map.in_bounds(nxt):                 # the map's edge stops her like a wall (Dan, Jan 2, 1.4)
                nxt, wall = (min(max(nxt[0], 0.0), self.map.W), min(max(nxt[1], 0.0), self.map.H)), True
            if wall:
                s["run"] += dist(u.pos, nxt)
                u.pos = nxt
                self._stampede_impact(u, "wall")
                continue
            s["run"] += step
            self._start_motion(u, nxt, DT_O2, kind="stampede")
            u.motion["t0"], u.motion["t1"] = round(self.t - DT_O2, 6), self.t    # lands on nxt in this tick's movement

    def _stampede_impact(self, u, why):
        s = u.stampede
        u.stampede = None
        if s is None or not u.alive:
            return
        a, tier = s["a"], s["tier"]
        f = min(1.0, s["run"] / max(1e-9, stat(a, "full_dist", tier)))      # Dan, Dec 14: full at 42.7 m
        lerp = lambda k1, k2: stat(a, k1, tier) + (stat(a, k2, tier) - stat(a, k1, tier)) * f
        r = stat(a, "radius", tier)
        c = _add(u.pos, s["dir"], r / 2.0)                                  # the area in front of her (PICK)
        dmg = lerp("damage", "damage_max") + lerp("ad", "ad_max") * u.damage
        up = lerp("knockup", "knockup_max")
        got = [v for v in self.enemies_near(u, c, r, pos={}) if v.kind in ("hero", "trooper", "neutral")]
        for v in got:
            self.deal(u, v, dmg, "ad", a["name"])
            if v.kind == "hero":
                self.cc(v, "knockup", 1, up, u)
        u.st["unstoppable"] = [x for x in u.st.get("unstoppable", []) if x[3].get("from") != "stampede"
                               and x[1] > self.t]
        self.event("stampede_hit", name=u.name, team=u.team, why=why, run=round(s["run"], 1), mult=round(f, 3),
                   hit=[v.name for v in got if v.kind == "hero"])

    # ---- Nia (phase 3, Dec 15) ----
    def _fire_scatter(self, u, a, c):                                    # Scatterquill
        """A narrow fan of 3 feathers (5 at T2) to 10 m: each feather hurts every enemy it passes through on the
        way out (25 (30 at T1) + 15% (20% at T3) SD per feather), then lies where it lands for 9 s (Dan, Dec 15; was 6). At most 6 (10 at
        T2) on the ground; the oldest go first (PICK). PICKs: the fan is 20 degrees wide, a feather's path 1 m wide;
        Heroes roll to dodge over the cast time, once for the whole throw."""
        from .abilities import BODY
        tier = c["tier"]
        d = self._aim_dir(u, c)
        n, L, half = int(stat(a, "feathers", tier)), stat(a, "range", tier), stat(a, "width", tier) / 2
        fan = math.radians(stat(a, "fan", tier))
        base = math.atan2(d[1], d[0])
        dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
        dodged, hits = set(), {}
        feathers = getattr(u, "feathers", [])
        for k in range(n):
            ang = base - fan / 2 + fan * k / max(1, n - 1)
            b = (u.pos[0] + math.cos(ang) * L, u.pos[1] + math.sin(ang) * L)
            for v in self.enemies_near(u, u.pos, L + half + BODY):
                if v.kind not in ("hero", "trooper", "neutral") or v.uid in dodged:
                    continue
                p = self._start.get(v.uid, v.pos)
                lat = point_seg_dist(p, u.pos, b)
                if lat > half + BODY + 1e-9:
                    continue
                if v.kind == "hero" and v.uid not in hits and self.dodged(u, v, stat(a, "cast", tier),
                                                                           half + BODY - lat, a["name"]):
                    dodged.add(v.uid)
                    continue
                self.deal(u, v, dmg, "sd", a["name"])
                hits[v.uid] = hits.get(v.uid, 0) + 1
            feathers.append({"pos": b, "until": round(self.t + stat(a, "life", tier), 6)})
        cap = int(stat(a, "max", tier))
        feathers = [f for f in feathers if f["until"] > self.t + 1e-9]
        u.feathers = feathers[-cap:]
        self.event("scatter", name=u.name, team=u.team, hits=sum(hits.values()), on_ground=len(u.feathers))

    def _fire_carve(self, u, a, c):                                      # Feathercarve
        """She leaps 4 m (6 at T2) backward in 0.3 s and calls every feather back: each flies straight from where
        it lies to her, and every enemy it passes through takes 30 (40 at T1) + 20% SD per feather, at most 5 per
        enemy, slowed 15% and 0.5 s per feather hit (up to 75% for 2.5 s). T3: a barrier of 75 + 30% SD for 2.5 s
        on cast. PICKs: backward = straight away from the point she aims at; the feathers fly to where she lands,
        all at once when she lands, over walls; a feather's path is 1 m wide."""
        from .abilities import BODY
        tier = c["tier"]
        d = self._aim_dir(u, c)
        if stat(a, "barrier", tier):
            self.grant_barrier(u, stat(a, "barrier", tier) + stat(a, "barrier_sd", tier) * self.spirit(u),
                               self.t + stat(a, "barrier_time", tier), u)
        feathers = [f for f in getattr(u, "feathers", []) if f["until"] > self.t + 1e-9]
        u.feathers = []
        to = _add(u.pos, d, -stat(a, "leap", tier))

        def land(u=u, a=a, tier=tier, feathers=feathers):
            if not u.alive:
                return
            half = stat(a, "width", tier) / 2
            count = {}
            for f in feathers:
                for v in self.enemies_near(u, u.pos, dist(f["pos"], u.pos) + half + BODY, pos={}):
                    if v.kind not in ("hero", "trooper", "neutral"):
                        continue
                    if point_seg_dist(v.pos, f["pos"], u.pos) <= half + BODY + 1e-9 and \
                            count.get(v.uid, 0) < int(stat(a, "max_hits", tier)):
                        count[v.uid] = count.get(v.uid, 0) + 1
            dmg = stat(a, "per_hit", tier) + stat(a, "sd", tier) * self.spirit(u)
            for uid, n in count.items():
                v = self.units[uid]
                self.deal(u, v, dmg * n, "sd", a["name"])
                self.cc(v, "slow", stat(a, "slow", tier) * n, stat(a, "slow_time", tier) * n, u)
            self.event("carve", name=u.name, team=u.team, feathers=len(feathers),
                       hit={self.units[k].name: n for k, n in count.items() if self.units[k].kind == "hero"})
        self._start_motion(u, to, stat(a, "leap_time", tier), on_end=land, kind="leap")

    def _fire_flight(self, u, a, c):                                     # Night Flight
        """Up for 6 s after a 0.5 s takeoff (the cast): +40% (+50% at T1) move speed, over walls, no attacks or
        other moves. Damage from an enemy Hero or tower knocks her down; minions and monsters don't; her recast
        lands early. T2: +15% attack speed for 3 s after landing. PICKs: she flies straight at the point she cast
        at, or keeps after a target Hero when cast at one, and lands on her own once within 8 m of it (or on
        reaching the point); a landing over a wall moves to the nearest open spot."""
        tier = c["tier"]
        u.flight = {"a": a, "tier": tier, "until": round(self.t + stat(a, "duration", tier), 6),
                    "to": c.get("point") or u.pos, "target": c.get("target")}
        u.path, u.wp, u.target = [], 0, None
        self.event("flight", name=u.name, team=u.team)

    def flight_land(self, u, why):
        fl = u.flight
        u.flight = None
        if not self.map.clear_of_walls(u.pos, 0.5) or not self.map.in_bounds(u.pos):
            u.pos = self.open_spot_near(u.pos) or u.pos
        a, tier = fl["a"], fl["tier"]
        if stat(a, "land_as", tier) and u.alive and why != "knocked down":
            self.refresh_status(u, "attack_speed", stat(a, "land_as", tier), stat(a, "land_as_time", tier), u,
                                a["name"])
        u.mode = "idle"
        self.event("flight_end", name=u.name, team=u.team, why=why)

    def flight_hits(self, v, lst):
        """Damage from an enemy Hero or structure knocks Night Flight down (called from World._resolve)."""
        if getattr(v, "flight", None) and any(e["src"] is not None and e["src"].team != v.team and
                                              e["src"].kind in ("hero", "structure") for e in lst):
            self.flight_land(v, "knocked down")

    def _flight_tick(self):
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "flight", None)]:
            fl = u.flight
            a, tier = fl["a"], fl["tier"]
            if not u.alive:
                u.flight = None
                continue
            if self.stunned(u) or self._has(u, "root"):
                self.flight_land(u, "knocked down")
                continue
            tgt = self.units.get(fl["target"]) if fl["target"] is not None else None
            if tgt is not None and tgt.alive and self.sees(u.team, tgt):
                fl["to"] = tgt.pos
            stop = 8.0 if tgt is not None else 0.3
            if dist(u.pos, fl["to"]) <= stop + 1e-9:
                self.flight_land(u, "arrived")
                continue
            if self.t + 1e-9 >= fl["until"]:
                self.flight_land(u, "time")
                continue
            step = min(self.eff_speed(u) * (1 + stat(a, "move", tier)) * DT_O2, max(0.0, dist(u.pos, fl["to"]) - stop))
            d = self._dir(u, (fl["to"][0] - u.pos[0], fl["to"][1] - u.pos[1]))
            u.facing = d
            u.pos = _add(u.pos, d, step)                       # over walls: no clipping while she flies

    def flight_recast(self, u, slot):
        if getattr(u, "flight", None):
            self.flight_land(u, "recast")
            return True
        return False

    def _fire_crescent(self, u, a, c):                                   # Waning Crescent
        """3 strikes (4 at T2) to fire within 10 s, at least 1 s apart; the cast fires the first and her recasts
        the rest. Each is a 10 m (12 at T1) line, 3 m (4 at T1) wide, through every enemy: 65 + 35% (45% at T2)
        SD, 25 of the 65 as true damage. PICKs: the true part is flat (the scaling adds to the Spell Damage part);
        a strike lands at once, Heroes rolling to dodge over 0.25 s; the cooldown starts when the last strike is
        fired or the window closes."""
        tier, slot = c["tier"], c["slot"]
        u.ab[slot]["cd_until"] = float("inf")
        u.crescent = {"a": a, "tier": tier, "slot": slot, "left": int(stat(a, "strikes", tier)),
                      "until": round(self.t + stat(a, "window", tier), 6), "next": self.t}
        self._crescent_strike(u, c.get("point"))

    def _crescent_strike(self, u, point):
        from .abilities import BODY
        cr = u.crescent
        a, tier = cr["a"], cr["tier"]
        d = self._dir(u, (point[0] - u.pos[0], point[1] - u.pos[1])) if point is not None else u.facing
        L, half = stat(a, "range", tier), stat(a, "width", tier) / 2
        b = _add(u.pos, d, L)
        pure = stat(a, "true", tier)
        sd = stat(a, "damage", tier) - pure + stat(a, "sd", tier) * self.spirit(u)
        hit = []
        for v in self.enemies_near(u, u.pos, L + half + BODY):
            if v.kind not in ("hero", "trooper", "neutral"):
                continue
            lat = point_seg_dist(self._start.get(v.uid, v.pos), u.pos, b)
            if lat > half + BODY + 1e-9:
                continue
            if v.kind == "hero" and self.dodged(u, v, 0.25, half + BODY - lat, a["name"]):
                continue
            self.deal(u, v, pure, "pure", a["name"])
            self.deal(u, v, sd, "sd", a["name"])
            hit.append(v)
        cr["left"] -= 1
        cr["next"] = round(self.t + stat(a, "gap", tier), 6)
        u.facing = d
        self.event("crescent", name=u.name, team=u.team, left=cr["left"], hit=[v.name for v in hit if v.kind == "hero"])
        if cr["left"] <= 0:
            self._crescent_end(u)

    def _crescent_end(self, u):
        cr = u.crescent
        u.crescent = None
        cd = stat(cr["a"], "cd", cr["tier"]) * (1 - self.cdr(u))
        u.ab[cr["slot"]]["cd_until"] = round(self.t + cd, 6)

    def crescent_recast(self, u, slot, point):
        cr = getattr(u, "crescent", None)
        if not cr or cr["slot"] != slot or self.t + 1e-9 < cr["next"] or self.stunned(u) or self.silenced(u) \
                or getattr(u, "flight", None):
            return False
        cr["next"] = float("inf")                       # one strike at a time; it lands in the next tick, with
        self.later.append(lambda u=u, cr=cr, point=point:    # the other effects (damage dealt between ticks is lost)
                          self._crescent_strike(u, point) if getattr(u, "crescent", None) is cr and u.alive else None)
        return True

    def _crescent_tick(self):
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "crescent", None)]:
            if not u.alive or self.t + 1e-9 >= u.crescent["until"]:
                self._crescent_end(u)

    # ---- Seira (phase 3, Dec 15) ----
    def _fire_minds_eye(self, u, a, c):                                  # Mind's Eye
        """A ground point within 25 m (35 at T3); after 1 s every enemy within 8 m takes Spell Damage and her team
        sees the area for 4 s (8 at T1). PICKs: the vision starts when it bursts; Heroes may step out before the burst,
        like other delayed areas; it lands where she aimed even past walls."""
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        rad = stat(a, "radius", tier)

        def burst(uu, z, pt=pt):
            dmg = stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u)
            hit = [v for v in self.enemies_near(u, pt, rad, pos={})
                   if not self._area_dodge(u, v, pt, rad, stat(a, "delay", tier) + stat(a, "cast", tier), a["name"])]
            for v in hit:
                self.deal(u, v, dmg, "sd", a["name"])
            if not hasattr(self, "strips"):
                self.strips = []
            self.strips.append({"team": u.team, "a": pt, "b": pt, "half": rad,
                                "until": self.t + stat(a, "vision", tier)})
            self.update_vision(force=True)
            self.event("minds_eye", name=u.name, team=u.team, pos=(round(pt[0], 2), round(pt[1], 2)),
                       hit=[v.name for v in hit if v.kind == "hero"])
        self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "delay", tier), "fn": burst})

    def _fire_phase_shot(self, u, a, c):                                 # Phase Shot
        """Blink up to 8 m (10 at T3) the way she aims; on landing a dart hits the nearest enemy within 11.5 m,
        minions included, for Spell Damage. T2: a barrier of 90 + 30% SD for 2 s on cast. PICKs: the blink can't
        cross walls (stops at them, like Blink); the dart lands at once and needs a clear line."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        if stat(a, "barrier", tier):
            self.grant_barrier(u, stat(a, "barrier", tier) + stat(a, "barrier_sd", tier) * self.spirit(u),
                               self.t + stat(a, "barrier_time", tier), u)
        p = c.get("point")
        L = stat(a, "distance", tier) if p is None else min(stat(a, "distance", tier), dist(u.pos, p))
        u.pos, _ = self._clip(u.pos, _add(u.pos, d, L))
        u.path, u.wp = [], 0
        R = stat(a, "strike", tier)
        foes = [v for v in self.enemies_near(u, u.pos, R, pos={}) if v.kind in ("hero", "trooper", "neutral")
                and not self.untouchable(v) and not (v.kind == "hero" and not self.sees(u.team, v))
                and self._los(u.pos, v.pos)]
        if foes:
            # Dec 16 (2nd round): 20% SD + 20% AD; split by source (Dan): half the base + the AD share as AD damage,
            # half the base + the SD share as SD damage
            base = stat(a, "damage", tier) / 2
            self.deal(u, foes[0], base + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.deal(u, foes[0], base + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        self.event("phase_shot", name=u.name, team=u.team, on=foes[0].name if foes else None)

    def _fire_pact(self, u, a, c):                                       # Pact's Power (the active)
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "attack_speed", stat(a, "attack_speed", tier), dur, u, a["name"])
        self.refresh_status(u, "pact", 1, dur, u, a["name"])
        u.st["pact"][-1][3].update(bonus=stat(a, "bonus", tier), sd=stat(a, "bonus_sd", tier))
        self.event("pact", name=u.name, team=u.team)

    def pact_hit(self, a, v):
        """Pact's Power on each dart (basic attack): the passive's Spell Damage (8% SD, 18% at T3) once she has
        learned it, plus the active's 15 (25 at T1) + 10% SD while it lasts; one Spell Damage hit (PICK)."""
        for i, ab in enumerate(getattr(a, "kit", None) or []):
            if ab["kind"] != "pact" or not a.ab[i]["unlocked"]:
                continue
            amt = stat(ab, "passive_sd", a.ab[i]["tier"]) * self.spirit(a)
            act = self._st(a, "pact")
            if act:
                amt += act[0][3]["bonus"] + act[0][3]["sd"] * self.spirit(a)
            if amt > 0:
                self.deal(a, v, amt, "sd", ab["name"])

    def _fire_door(self, u, a, c):                                       # Dimension Door
        """Any point on the map. Dan, Dec 15: she stands still for the 3 s wait (no walking, attacking or casting),
        then vanishes and reappears there. Damage (until T2), a stun, root, knock-back, pull or silence during the
        wait interrupts it: 5 s before she can cast again, cooldown not spent. T3: +20% attack and move speed for
        5 s on arrival. PICKs: the cooldown starts when she arrives; a point inside a wall moves to the nearest open
        spot; her team doesn't reveal the destination to the enemy."""
        tier, slot = c["tier"], c["slot"]
        pt = c.get("point") or u.pos
        if not self.map.in_bounds(pt) or not self.map.clear_of_walls(pt, 0.5):
            pt = self.open_spot_near(pt) or u.pos
        u.ab[slot]["cd_until"] = float("inf")
        u.door = {"slot": slot, "a": a, "tier": tier, "to": pt, "start": self.t,
                  "until": round(self.t + stat(a, "wait", tier), 6)}
        u.path, u.wp, u.target = [], 0, None
        self.event("door", name=u.name, team=u.team, to=(round(pt[0], 1), round(pt[1], 1)))

    def open_spot_near(self, p):
        """The nearest point to p (rings 1 m apart, up to 20 m) that is in bounds and clear of walls."""
        for r in range(1, 21):
            for k in range(16):
                q = (p[0] + r * math.cos(2 * math.pi * k / 16), p[1] + r * math.sin(2 * math.pi * k / 16))
                if self.map.in_bounds(q) and self.map.clear_of_walls(q, 0.5):
                    return q
        return None

    def _door_tick(self):
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "door", None)]:
            dr = u.door
            a, tier = dr["a"], dr["tier"]
            why = None
            if not u.alive:
                why = "died"
            elif u.damaged_at > dr["start"] + 1e-9 and not stat(a, "dmg_ok", tier):
                why = "damage"
            elif self.stunned(u) or self._has(u, "root") or self.silenced(u):
                why = "crowd control"                  # stunned() covers knock-backs and pulls (forced motion)
            if why:
                u.door = None
                u.ab[dr["slot"]]["cd_until"] = round(self.t + stat(a, "lockout", tier), 6)
                self.event("door_cancel", name=u.name, team=u.team, why=why)
                continue
            if self.t + 1e-9 >= dr["until"]:
                u.door = None
                cd = stat(a, "cd", tier) * (1 - self.cdr(u))
                u.ab[dr["slot"]]["cd_until"] = round(self.t + cd, 6)
                u.pos, u.path, u.wp, u.target, u.mode = dr["to"], [], 0, None, "idle"
                if stat(a, "arrive_as", tier):
                    t5 = stat(a, "arrive_time", tier)
                    self.refresh_status(u, "attack_speed", stat(a, "arrive_as", tier), t5, u, a["name"])
                    self.refresh_status(u, "move_pct", stat(a, "arrive_move", tier), t5, u, a["name"])
                self.event("door_arrive", name=u.name, team=u.team, pos=(round(u.pos[0], 1), round(u.pos[1], 1)))

    # ---- Zhari (phase 3, Dec 15) ----
    def swing_anchor(self, u, d, R):
        """Where a grapnel fired along d catches within R m: the first wall, or a standing structure (any team),
        whichever comes first (Dan, Dec 15: option B). Returns (pivot, structure uid or None) or (None, None).
        PICK: a structure catches when the line passes within its radius (3 m); she swings around its centre."""
        from .world import STRUCT_RADIUS
        end, wall = self._clip(u.pos, _add(u.pos, d, R))
        best = (dist(u.pos, end), end, None) if wall else None
        for s in self.units.values():
            if s.kind != "structure" or not s.alive:
                continue
            rx, ry = s.pos[0] - u.pos[0], s.pos[1] - u.pos[1]
            along = rx * d[0] + ry * d[1]
            lat = abs(-rx * d[1] + ry * d[0])
            if lat > STRUCT_RADIUS or along < 0:
                continue
            reach = along - math.sqrt(max(0.0, STRUCT_RADIUS ** 2 - lat ** 2))
            if reach <= R + 1e-9 and (best is None or reach < best[0]) and self._los(u.pos, _add(u.pos, d, max(0.0, reach))):
                best = (reach, s.pos, s.uid)
        return (best[1], best[2]) if best else (None, None)

    def _fire_swing(self, u, a, c):                                      # Boarding Swing (1st cast: the hook)
        """The grapnel: aimed, catches the first wall or structure within 12 m; then up to 2 s to start the swing.
        The cooldown starts when the move ends. PICKs: the hook lands at once; a miss costs half the cooldown."""
        tier, slot = c["tier"], c["slot"]
        d = self._aim_dir(u, c)
        cd = stat(a, "cd", tier) * (1 - self.cdr(u))
        pivot, sid = self.swing_anchor(u, d, stat(a, "hook_range", tier))
        if pivot is None:
            u.ab[slot]["cd_until"] = round(self.t + cd / 2, 6)
            self.event("swing_miss", name=u.name, team=u.team)
            return
        u.ab[slot]["cd_until"] = float("inf")
        u.swing = {"stage": "prep", "slot": slot, "a": a, "tier": tier, "cd": cd, "pivot": pivot, "sid": sid,
                   "until": round(self.t + stat(a, "prep", tier), 6), "shots": 0}
        self.event("swing_hook", name=u.name, team=u.team, pivot=(round(pivot[0], 2), round(pivot[1], 2)),
                   on="structure" if sid is not None else "wall")

    def _swing_end(self, u, why, land=True):
        sw = u.swing
        u.swing = None
        u.ab[sw["slot"]]["cd_until"] = round(self.t + sw["cd"], 6)
        a, tier = sw["a"], sw["tier"]
        if land and u.alive and stat(a, "shield", tier):                  # T3: a shield when she lands
            self.grant_barrier(u, stat(a, "shield", tier) + stat(a, "shield_ad", tier) * u.damage,
                               self.t + stat(a, "shield_time", tier), u)
        self.event("swing_end", name=u.name, team=u.team, why=why, shots=sw["shots"])

    def _swing_shot(self, u, sw):
        """A shot at the nearest seen enemy Hero within her shot range, with a clear line (PICK: 11.5 m, her attack
        range)."""
        a, tier = sw["a"], sw["tier"]
        R = stat(a, "shot_range", tier)
        foes = [v for v in self.enemies_near(u, u.pos, R, heroes_only=True, pos={})
                if self.sees(u.team, v) and not self.untouchable(v) and self._los(u.pos, v.pos)]
        if foes:
            self.deal(u, foes[0], stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", sw["a"]["name"])
            sw["shots"] += 1

    def swing_recast(self, u, slot, point=None):
        """2nd cast: swing around the pivot, clockwise or counter-clockwise, whichever way carries her toward
        `point` (Akshan's rule, Dan Dec 15). 3rd cast, 0.5 s into the swing: jump up to 6 m toward `point` and fire
        one last shot."""
        sw = getattr(u, "swing", None)
        if not sw or sw["slot"] != slot:
            return False
        a, tier = sw["a"], sw["tier"]
        if sw["stage"] == "prep":
            if self.stunned(u) or self._has(u, "root") or self.grounded(u):
                return False
            px, py = sw["pivot"]
            rel = (u.pos[0] - px, u.pos[1] - py)
            r = math.hypot(*rel)
            MIN_R = 3.0                                                     # PICK: too close, she steps out to 3 m
            if r < MIN_R:
                rd = _norm(rel) if r > 1e-9 else (-u.facing[0], -u.facing[1])
                u.pos, _ = self._clip(u.pos, (px + rd[0] * MIN_R, py + rd[1] * MIN_R))
                rel = (u.pos[0] - px, u.pos[1] - py)
                r = max(1e-6, math.hypot(*rel))
            ccw = (-rel[1], rel[0])                                         # tangent, counter-clockwise
            want = (point[0] - u.pos[0], point[1] - u.pos[1]) if point is not None else u.facing
            sw.update(stage="swing", sense=1 if ccw[0] * want[0] + ccw[1] * want[1] >= 0 else -1, r=r,
                      t0=self.t, until=round(self.t + stat(a, "swing_time", tier), 6),
                      next_shot=round(self.t + stat(a, "shot_every", tier), 6))
            self.event("swing", name=u.name, team=u.team, sense="ccw" if sw["sense"] > 0 else "cw", r=round(r, 2))
            return True
        if sw["stage"] == "swing" and self.t + 1e-9 >= sw["t0"] + stat(a, "dismount_after", tier):
            d = self._dir(u, (point[0] - u.pos[0], point[1] - u.pos[1])) if point is not None else u.facing
            L = min(stat(a, "dismount", tier), dist(u.pos, point)) if point is not None else stat(a, "dismount", tier)
            sw["stage"] = "jump"

            def land(u=u, sw=sw):
                if not u.alive or getattr(u, "swing", None) is not sw:
                    return
                self._swing_shot(u, sw)
                self._swing_end(u, "dismount")
            self._start_motion(u, _add(u.pos, d, L), stat(a, "jump_time", tier), on_end=land, kind="dismount")
            self.event("dismount", name=u.name, team=u.team)
            return True
        return False

    def _swing_tick(self):
        """Prep: cancelled by a stun, root, grounding or being moved, or when the 2 s run out. Swing: 14.7 m/s around
        the pivot (Dan, Dec 15), a shot every 0.25 s; she stops on terrain, on reaching an enemy Hero (PICK: within
        1 m of her), when the structure falls, or after 1.5 s (she lands there, no last shot); a stun, root or
        knock-up knocks her down (PICK: no landing shield then)."""
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "swing", None)]:
            sw = u.swing
            a, tier = sw["a"], sw["tier"]
            if not u.alive:
                self._swing_end(u, "dead", land=False)
                continue
            gone = sw["sid"] is not None and not (self.units.get(sw["sid"]) and self.units[sw["sid"]].alive)
            if sw["stage"] == "prep":
                if self.stunned(u) or self._has(u, "root") or self.grounded(u):
                    self._swing_end(u, "cancelled", land=False)
                elif gone or self.t + 1e-9 >= sw["until"]:
                    self._swing_end(u, "unused", land=False)
                continue
            if sw["stage"] != "swing":
                continue
            if self.stunned(u) or self._has(u, "root"):
                self._swing_end(u, "knocked down", land=False)
                continue
            if self.t + 1e-9 >= sw["next_shot"] and self.t <= sw["until"] + 1e-9:
                self._swing_shot(u, sw)
                sw["next_shot"] = round(sw["next_shot"] + stat(a, "shot_every", tier), 6)
            if gone or self.t + 1e-9 >= sw["until"]:
                self._swing_end(u, "structure fell" if gone else "time")
                continue
            px, py = sw["pivot"]
            ang = math.atan2(u.pos[1] - py, u.pos[0] - px) + sw["sense"] * stat(a, "speed", tier) * DT_O2 / sw["r"]
            nxt = (px + math.cos(ang) * sw["r"], py + math.sin(ang) * sw["r"])
            if any(v.kind == "hero" and v.alive and v.team != u.team and dist(v.pos, nxt) <= 1.0
                   for v in self.units.values()):
                self._swing_end(u, "hero")
                continue
            to, wall = self._clip(u.pos, nxt)
            u.facing = self._dir(u, (nxt[0] - u.pos[0], nxt[1] - u.pos[1]))
            if wall:
                u.pos = to
                self._swing_end(u, "wall")
                continue
            self._start_motion(u, nxt, DT_O2, kind="swing")
            u.motion["t0"], u.motion["t1"] = round(self.t - DT_O2, 6), self.t    # lands on nxt in this tick's movement

    def _fire_hogtie(self, u, a, c):                                     # Hogtie
        """A bola that flies past minions to the first enemy Hero in its path: damage and a root (Roster). PICK: it
        flies at 25 m/s, so a Hero can step out of it like any thrown move."""
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def hit(p, v, where, u=u, a=a, tier=tier):
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.cc(v, "root", 1, stat(a, "root", tier), u)
            self.event("hogtie", name=u.name, team=u.team, on=v.name)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "hogtie", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "heroes",
                                 "on_hit": hit})

    def _fire_ricochet(self, u, a, c):                                   # Ricochet
        """A shot at the first enemy in its path (Hero or minion), then 3 bounces (5 at T2), each 0.15 s after the
        last hit, to the nearest enemy within 5 m other than the one just hit; with no other enemy there it goes back
        to the same one. Dan, Dec 15: each bounce does 25% less than the hit before it (20% at T3). At T3 it can also
        bounce off Zhari for no damage. PICKs: the shot flies at 40 m/s; a bounce picks its target when it lands,
        from where the last hit was; a bounce off Zhari counts as one of the bounces and as a step of falloff."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        base = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        keep = 1.0 - stat(a, "falloff", tier)
        R = stat(a, "radius", tier)
        run = {"left": int(stat(a, "bounces", tier)), "n": 0, "hits": []}

        def strike(v, where):
            run["hits"].append(v.name)
            if v is not u:
                self.deal(u, v, base * keep ** run["n"], "ad", a["name"])
            if run["left"] <= 0:
                self.event("ricochet", name=u.name, team=u.team, hits=run["hits"])
                return
            run["left"] -= 1
            run["n"] += 1

            def bounce(uu, z, last=v, where=where):
                frm = last.pos if last.alive else where
                pool = [x for x in self.enemies_near(u, frm, R, pos={}) if x.kind in ("hero", "trooper", "neutral")
                        and not self.untouchable(x) and not (x.kind == "hero" and self.invisible(x))]
                if stat(a, "self_bounce", tier) and u.alive and last is not u and dist(u.pos, frm) <= R + 1e-9:
                    pool.append(u)
                pool.sort(key=lambda x: (round(dist(x.pos, frm), 6), x.sym))
                others = [x for x in pool if x is not last]
                nxt = others[0] if others else (last if last.alive and last is not u and last in pool else None)
                if nxt is None:
                    self.event("ricochet", name=u.name, team=u.team, hits=run["hits"])
                    return
                strike(nxt, nxt.pos)
            self.zones.append({"owner": u.uid, "fire_at": self.t + stat(a, "delay", tier), "fn": bounce})

        def hit(p, v, where):
            strike(v, where)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "ricochet", "pos": u.pos, "dir": d,
                                 "t0": self.t, "speed": stat(a, "speed", tier), "left": stat(a, "range", tier),
                                 "hits": "all", "on_hit": hit})

    def cannonade_aim(self, u, a, t, v):
        """AI aim for Cannonade (PICK): the lane points from her at the Hero and starts 3 m short of it (no further
        than 14 m out), so the Hero sits in the first bands and anyone behind it is in the rest."""
        d = dist(u.pos, v.pos)
        R, L = stat(a, "reach", t), stat(a, "length", t)
        if d > R + L - 2.0:
            return False, {}
        dv = self._dir(u, (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1]))
        s = min(R, max(0.0, d - 3.0))
        return True, {"point": _add(u.pos, dv, s), "direction": dv}

    def _fire_cannonade(self, u, a, c):                                  # Cannonade
        """A 20 m lane (6 m wide, 8 at T2) from a start point within 14 m, turned to any angle (order direction).
        After a 0.5 s wind-up (Dan, Dec 15; was 1 s) the cannonballs land from the start outward over 1 s: damage to every enemy in the lane
        and a silence on enemy Heroes, once each. PICKs: no cast time (the wind-up is a delay; she can act); the lane
        lands in 10 bands of 2 m, one per tick; a Hero may step out of its band before it lands, like other areas."""
        from .abilities import BODY
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "reach", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        dv = c.get("direction")
        d = self._dir(u, dv) if dv is not None else self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        L, half = stat(a, "length", tier), stat(a, "width", tier) / 2
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
        bands, t0 = 10, self.t
        done, got = set(), []
        for k in range(bands):
            lo, hi = L * k / bands, L * (k + 1) / bands
            at = stat(a, "windup", tier) + stat(a, "sweep", tier) * k / bands

            def land(uu, z, lo=lo, hi=hi, at=at, last=(k == bands - 1)):
                for v in self.enemies_near(u, pt, L + half, pos={}):
                    if v.uid in done or v.kind not in ("hero", "trooper", "neutral"):
                        continue
                    along = (v.pos[0] - pt[0]) * d[0] + (v.pos[1] - pt[1]) * d[1]
                    side = abs(-(v.pos[0] - pt[0]) * d[1] + (v.pos[1] - pt[1]) * d[0])
                    if not (lo - 1e-9 <= along <= hi + 1e-9 and side <= half + 1e-9):
                        continue
                    done.add(v.uid)
                    if v.kind == "hero" and self.dodged(u, v, at, half + BODY - side, a["name"]):
                        continue
                    self.deal(u, v, dmg, "ad", a["name"])
                    if v.kind == "hero":
                        self.cc(v, "silence", 1, stat(a, "silence", tier), u)
                        got.append(v.name)
                if last:
                    self.event("cannonade_hit", name=u.name, team=u.team, hit=list(got))
            self.zones.append({"owner": u.uid, "fire_at": t0 + at, "fn": land})
        self.event("cannonade", name=u.name, team=u.team, pos=(round(pt[0], 2), round(pt[1], 2)),
                   dir=(round(d[0], 3), round(d[1], 3)))

    def _fire_turret(self, u, a, c):                                     # Pepperbox
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        pt, _ = self._clip(u.pos, pt)
        tr = self._new("trap", u.team, "%s's Pepperbox" % u.name, pt, 0.0, sym=("turret", u.sym, self.t))
        tr.hp = tr.max_hp = float(stat(a, "hp", tier))
        tr.owner_uid, tr.tier, tr.expires, tr.revealed = u.uid, tier, self.t + stat(a, "life", tier), True
        tr.turret = {"a": a, "next": self.t}
        self.event("turret", name=u.name, pos=(round(pt[0], 2), round(pt[1], 2)))

    def _turrets_tick(self):
        """Shoots enemy Heroes in reach first (2 shots/s), else the nearest minion or monster (1 shot/s). PICK:
        each shot lands at once, Attack Damage from Wickward's AD."""
        for tr in [x for x in self.units.values() if x.kind == "trap" and x.alive and getattr(x, "turret", None)]:
            u = self.units.get(tr.owner_uid)
            if u is None or self.t > tr.expires + 1e-9:
                tr.alive = False
                continue
            z = tr.turret
            a, tier = z["a"], tr.tier
            if self.t + 1e-9 < z["next"]:
                continue
            R = stat(a, "reach", tier)
            pool = [v for v in self.units.values() if v.alive and v.team != tr.team and v.kind in ("hero", "trooper", "neutral")
                    and not (v.kind == "trooper" and v.progress < 0) and dist(v.pos, tr.pos) <= R + 1e-9
                    and (v.kind != "hero" or self.sees(tr.team, v)) and self._los(tr.pos, v.pos)]
            heroes = [v for v in pool if v.kind == "hero"]
            pick = min(heroes or pool, key=lambda v: (round(dist(v.pos, tr.pos), 4), v.sym)) if pool else None
            if pick is None:
                continue
            self.deal(u, pick, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            z["next"] = round(self.t + 1.0 / stat(a, "hero_rate" if pick.kind == "hero" else "rate", tier), 6)

    def _fire_proof(self, u, a, c):                                      # Proof Charge (always held to full, PICK)
        tier = c["tier"]
        d = self._aim_dir(u, c)
        dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage

        def hit(p, v, where, u=u, a=a, dmg=dmg):
            self.deal(u, v, dmg, "ad", a["name"])
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "proof", "pos": u.pos, "dir": d,
                                 "t0": self.t, "speed": stat(a, "speed", tier), "left": stat(a, "range", tier),
                                 "hits": "all", "on_hit": hit})
        self.event("proof", name=u.name)

    def _fire_kickback(self, u, a, c):                                   # Kickback
        tier = c["tier"]
        d = self._aim_dir(u, c)
        got = self.in_cone_units(u, u.pos, d, stat(a, "length", tier), half_angle=stat(a, "angle", tier) / 2)
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            dv = self._dir(u, (v.pos[0] - u.pos[0], v.pos[1] - u.pos[1]))
            self.cc(v, "displace", 1, stat(a, "knock_time", tier), u,
                    {"to": _add(v.pos, dv, stat(a, "knockback", tier)), "time": stat(a, "knock_time", tier),
                     "kind": "knockback"})
        if stat(a, "ad_pct", tier):
            self.refresh_status(u, "ad_pct", stat(a, "ad_pct", tier), stat(a, "ad_time", tier), u, a["name"])
        self._start_motion(u, _add(u.pos, d, -stat(a, "distance", tier)), stat(a, "dash_time", tier), kind="kickback")
        self.event("kickback", name=u.name, hit=[v.name for v in got])

    def _fire_cannon(self, u, a, c):                                     # Eldritch Cannon
        tier = c["tier"]
        d = self._aim_dir(u, c)
        self._o2_lists()
        L = stat(a, "range", tier)                                      # Dan, Dec 17: 30 m (was the whole map)
        self.cannons.append({"owner": u.uid, "team": u.team, "a": a, "tier": tier, "pos": u.pos, "dir": d, "left": L,
                             "t0": self.t - stat(a, "cast", tier), "hit": set(),
                             "dmg": stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage})
        self.event("cannon", name=u.name)

    def _cannons_tick(self):
        """One shot across the whole map: every enemy in the 5 m line; a Hero who read the 1 s set-up may dodge."""
        from .abilities import BODY
        for z in list(self.cannons):
            u = self.units.get(z["owner"])
            a, tier = z["a"], z["tier"]
            step = min(z["left"], stat(a, "speed", tier) * DT)
            p0, p1 = z["pos"], _add(z["pos"], z["dir"], step)
            half = stat(a, "width", tier) / 2
            for v in self.units.values():
                if not v.alive or v.team == z["team"] or v.kind not in ("hero", "trooper", "neutral") or v.uid in z["hit"]:
                    continue
                if v.kind == "trooper" and v.progress < 0:
                    continue
                q = self._start.get(v.uid, v.pos)
                lat = point_seg_dist(q, p0, p1)
                if lat > half + 1e-9:
                    continue
                z["hit"].add(v.uid)
                if v.kind == "hero" and u is not None and self.dodged(u, v, self.t - z["t0"], half + BODY - lat, a["name"]):
                    continue
                if u is not None:
                    self._ult_ctx = True
                    self.deal(u, v, z["dmg"], "ad", a["name"])
                    self._ult_ctx = False
            z["pos"], z["left"] = p1, z["left"] - step
            if z["left"] <= 1e-9 or not self.map.in_bounds(p1):
                self.cannons.remove(z)

    # ---- Miyabi (phase 2, Dec 13) ----
    def _fire_echo(self, u, a, c):                                       # Echo Strike
        tier = c["tier"]
        self.refresh_status(u, "echo", stat(a, "share", tier), stat(a, "duration", tier), u, a["name"])
        self.event("echo", name=u.name)

    def _fire_stillness(self, u, a, c):                                  # Stillness
        tier, slot = c["tier"], c.get("slot")
        dur, key = stat(a, "duration", tier), a["name"]
        self.refresh_status(u, "resist", stat(a, "dr", tier), dur, u, key)
        u.st["resist"][-1][3]["type"] = "both"
        self.add_status(u, "root", 1, dur, u, {"self": True, "from": key})
        heal = stat(a, "heal_pct", tier)
        i = next(k for k, x in enumerate(u.kit) if x["kind"] == "stillness")

        def tick(u, d):
            self.heal(u, heal * u.max_hp * DT, u)

        def cleanup(u, key=key):
            for k in ("resist", "root"):
                u.st[k] = [s for s in u.st.get(k, []) if s[3].get("from") != key]

        def full(u, a=a, tier=tier, i=i):                                # completed: half the cooldown back
            ab = u.ab[i]
            ab["cd_until"] = round(ab["cd_until"] - stat(a, "refund", tier) * stat(a, "cd", tier) * (1 - self.cdr(u)), 6)
            self.event("stillness_full", name=u.name)
        u.channel = {"name": key, "until": self.t + dur, "next": self.t, "tick": DT, "dir": u.facing, "target": None,
                     "fn": tick, "end": full, "cleanup": cleanup, "no_attack": True, "no_cast": True}
        self._channel_tick(u)
        self.event("stillness", name=u.name)

    def stillness_cancel(self, u, slot):
        ch = getattr(u, "channel", None)
        if ch and ch["name"] == u.kit[slot]["name"]:
            self._end_channel(u, interrupted=True)                       # an early cancel forfeits the refund
            return True
        return False

    def _fire_draw(self, u, a, c):                                       # Flash Draw: the charge starts
        tier = c["tier"]
        pt = c.get("point") or _add(u.pos, u.facing, stat(a, "max_dist", tier))
        lo, hi, full = stat(a, "min_dist", tier), stat(a, "max_dist", tier), stat(a, "charge", tier)
        need = dist(u.pos, pt) + 1.0                                     # PICK: the AI holds just long enough to reach
        hold = max(0.0, min(full, (need - lo) / (hi - lo) * full))
        i = next(k for k, x in enumerate(u.kit) if x["kind"] == "draw")
        self._o2_lists()
        self.draws = [z for z in self.draws if z["owner"] != u.uid]
        self.draws.append({"owner": u.uid, "a": a, "tier": tier, "slot": i, "t0": self.t, "release": self.t + hold,
                           "point": pt, "target": c.get("target")})
        self.refresh_status(u, "slow", stat(a, "slow_self", tier), full + DT, u, a["name"] + " charge")
        self.event("draw_charge", name=u.name, hold=round(hold, 2))

    def draw_release(self, u, slot):
        z = next((z for z in getattr(self, "draws", []) if z["owner"] == u.uid), None)
        if z is None:
            return False
        z["release"] = self.t
        return True

    def _draws_tick(self):
        for z in list(self.draws):
            u = self.units.get(z["owner"])
            a, tier = z["a"], z["tier"]
            if u is None or not u.alive:
                self.draws.remove(z)
                continue
            if self.stunned(u) or self.silenced(u):                      # cancelled: the cooldown resets
                self.draws.remove(z)
                u.ab[z["slot"]]["cd_until"] = self.t
                u.st["slow"] = [s for s in u.st.get("slow", []) if s[3].get("from") != a["name"] + " charge"]
                self.event("draw_cancelled", name=u.name)
                continue
            tv = self.units.get(z["target"]) if z.get("target") is not None else None
            if tv is not None and tv.alive:
                z["point"] = tv.pos                                      # he turns freely while charging
            if self.t + 1e-9 < z["release"]:
                continue
            self.draws.remove(z)
            u.st["slow"] = [s for s in u.st.get("slow", []) if s[3].get("from") != a["name"] + " charge"]
            held = min(stat(a, "charge", tier), self.t - z["t0"])
            L = stat(a, "min_dist", tier) + (stat(a, "max_dist", tier) - stat(a, "min_dist", tier)) * held / stat(a, "charge", tier)
            d = self._dir(u, (z["point"][0] - u.pos[0], z["point"][1] - u.pos[1]))
            end, _ = self._clip(u.pos, _add(u.pos, d, L))
            half = stat(a, "width", tier) / 2
            dmg = stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage
            got = [v for v in self.units.values() if v.alive and v.team != u.team and v.kind in ("hero", "trooper", "neutral")
                   and not (v.kind == "trooper" and v.progress < 0)
                   and point_seg_dist(v.pos, u.pos, end) <= half + 1.0]          # his body's width counted (PICK)
            for v in got:
                self.deal(u, v, dmg, "ad", a["name"])
                self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
            self._start_motion(u, end, stat(a, "dash_time", tier), kind="draw")
            self.event("draw", name=u.name, dist=round(L, 2), hit=[v.name for v in got])

    def _fire_kitsune(self, u, a, c):                                    # Kitsunebi
        tier = c["tier"]
        dur, key = stat(a, "duration", tier), a["name"]
        self.grant_overhealth(u, stat(a, "overhealth", tier) * u.max_hp, self.t + dur, u)
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), dur, u, key)
        self.refresh_status(u, "kitsune", 1, dur, u, key)
        u.st["kitsune"][-1][3].update({"burn": stat(a, "burn", tier), "burn_ad": stat(a, "burn_ad", tier),
                                       "max": int(stat(a, "stacks", tier)), "time": stat(a, "burn_time", tier)})
        self.event("kitsune", name=u.name)

    # ---- Ghasha (phase 2, Dec 13; Emberwall's barrier is phase 3) ----
    HEAT_MAX, HEAT_FADE, HEAT_QUIET = 100.0, 10.0, 5.0

    def add_heat(self, u, amt):
        if getattr(u, "heat", None) is None or amt <= 0:
            return
        u.heat = min(self.HEAT_MAX, u.heat + amt)
        u.heat_at = self.t

    def _heat_tick(self):
        """Heat fades 10 a second once she has gone 5 s without dealing or taking damage."""
        for u in self.units.values():
            if u.kind != "hero" or getattr(u, "heat", None) is None:
                continue
            quiet = min(self.t - getattr(u, "heat_at", -1e9), self.t - u.damaged_at,
                        self.t - (getattr(u, "hit_hero_at", None) or -1e9))
            if quiet > self.HEAT_QUIET:
                u.heat = max(0.0, u.heat - self.HEAT_FADE * DT)

    def _heat_hits(self, u, a, tier, got):
        self.add_heat(u, sum(stat(a, "heat_hero" if v.kind == "hero" else "heat_npc", tier) for v in got))

    def _fire_kindle(self, u, a, c):                                     # Kindle
        tier = c["tier"]
        d = self._aim_dir(u, c)

        def burst(where, u=u, a=a, tier=tier):
            got = self.enemies_near(u, where, stat(a, "radius", tier), pos={})
            for v in got:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self._heat_hits(u, a, tier, got)
        self.projectiles.append({"owner": u.uid, "team": u.team, "kind": "kindle", "pos": u.pos, "dir": d, "t0": self.t,
                                 "speed": stat(a, "speed", tier), "left": stat(a, "range", tier), "hits": "all",
                                 "on_hit": lambda p, v, where: burst(where), "on_end": lambda p, where: burst(where)})
        self.event("kindle", name=u.name)

    def _fire_emberwall(self, u, a, c):                                  # Emberwall (rise damage only for now)
        tier = c["tier"]
        pt = c.get("point") or u.pos
        R = stat(a, "range", tier)
        if dist(u.pos, pt) > R:
            pt = _add(u.pos, self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1])), R)
        d = self._dir(u, (pt[0] - u.pos[0], pt[1] - u.pos[1]))
        perp, half = (-d[1], d[0]), stat(a, "length", tier) / 2
        p0, p1 = _add(pt, perp, -half), _add(pt, perp, half)
        got = [v for v in self.units.values() if v.alive and v.team != u.team and v.kind in ("hero", "trooper", "neutral")
               and not (v.kind == "trooper" and v.progress < 0)
               and point_seg_dist(self._start.get(v.uid, v.pos), p0, p1) <= stat(a, "thick", tier) / 2 + 1.0]
        for v in got:
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
        spent = u.heat >= stat(a, "heat_cost", tier) - 1e-9
        if spent:
            u.heat -= stat(a, "heat_cost", tier)                         # the wall stands 2 s longer
        self._heat_hits(u, a, tier, got)
        half_t = stat(a, "thick", tier) / 2
        inside = {v.uid for v in self.units.values() if v.alive and v.kind in ("hero", "trooper", "neutral")
                  and point_seg_dist(v.pos, p0, p1) <= half_t + WALL_BODY}         # not trapped: may walk out
        self._o2_lists()
        self.walls.append({"owner": u.uid, "p0": p0, "p1": p1, "half": half_t, "inside": inside,
                           "until": self.t + stat(a, "duration", tier) + (stat(a, "heat_time", tier) if spent else 0.0)})
        self.event("emberwall", name=u.name, hit=[v.name for v in got], heat_spent=spent)

    def _fire_flicker(self, u, a, c):                                    # Flicker
        tier = c["tier"]
        d = self._aim_dir(u, c)
        if u.heat >= stat(a, "heat_cost", tier) - 1e-9:
            u.heat -= stat(a, "heat_cost", tier)
            self.heal(u, stat(a, "heat_heal", tier), u)

        def blast(u=u, a=a, tier=tier):
            got = self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={})
            for v in got:
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self._heat_hits(u, a, tier, got)
            self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), stat(a, "move_time", tier), u, a["name"])
        self._start_motion(u, _add(u.pos, d, stat(a, "distance", tier)), stat(a, "dash_time", tier), on_end=blast,
                           kind="flicker")
        self.event("flicker", name=u.name)

    # ---- Emberwall's barrier (phase 3, Dec 13): blocks walking for everyone, not projectiles or dashes (PICK) ----
    def wall_between(self, u, a, b):
        for z in self.walls:
            if u.uid in z["inside"]:
                continue
            if _seg_seg_dist(a, b, z["p0"], z["p1"]) <= z["half"] + WALL_BODY:
                return z
        return None

    def wall_detours(self, u, path):
        """Route a path around standing walls: past the nearer end of the wall, 1.5 m beyond it."""
        if not path:
            return path
        out = [path[0]]
        for q in path[1:]:
            a = out[-1]
            for _ in range(3):
                z = self.wall_between(u, a, q)
                if z is None:
                    break
                d = self._dir(u, (z["p1"][0] - z["p0"][0], z["p1"][1] - z["p0"][1]))
                ends = [_add(z["p0"], d, -(WALL_BODY + 1.5)), _add(z["p1"], d, WALL_BODY + 1.5)]
                e = min(ends, key=lambda e: (round(dist(a, e) + dist(e, q), 4), e))
                if e in out:
                    break
                out.append(e)
                a = e
            out.append(q)
        return out

    def _walls_block(self, start):
        """After everyone has walked this tick: a step that crosses a standing wall is undone (dashes, knockbacks
        and pulls pass); a Hero stopped by it gets a path around."""
        for u in self.units.values():
            if not u.alive or u.kind not in ("hero", "trooper", "neutral") or u.motion is not None \
                    or getattr(u, "motion_done_at", None) == self.t:
                continue
            a = start.get(u.uid)
            if a is None or a == u.pos:
                continue
            for z in self.walls:
                if u.uid in z["inside"]:
                    if point_seg_dist(u.pos, z["p0"], z["p1"]) > z["half"] + WALL_BODY:
                        z["inside"].discard(u.uid)                  # out: the wall holds it from now on
                    continue
                if _seg_seg_dist(a, u.pos, z["p0"], z["p1"]) <= z["half"] + WALL_BODY:
                    u.pos = a
                    if u.kind == "hero":
                        goal = u.path[-1] if u.path and u.wp < len(u.path) else None
                        tgt = self.units.get(u.target) if u.target is not None else None
                        goal = goal or (tgt.pos if tgt is not None else None)
                        if goal is not None:
                            u.path, u.wp = self.wall_detours(u, [u.pos, goal]), 1
                            u.next_repath = self.t + 1.0
                    break

    def flamewake(self, u):
        """When something would kill her and Flamewake is learned and ready: back up with health, 0.5 s untouchable,
        a fire burst around her, then 25% more damage taken for 2 s (gone at T3). Cooldown starts when it fires."""
        i = next((k for k, x in enumerate(u.kit or []) if x["kind"] == "flamewake"), None)
        if i is None or not u.ab[i]["unlocked"] or self.t + 1e-9 < u.ab[i]["cd_until"]:
            return False
        a, tier = u.kit[i], u.ab[i]["tier"]
        u.ab[i]["cd_until"] = round(self.t + stat(a, "cd", tier) * (1 - self.cdr(u)), 6)
        u.hp = min(u.max_hp, stat(a, "hp", tier))
        self.refresh_status(u, "immune", 1, stat(a, "protect", tier), u, a["name"])
        if stat(a, "vuln", tier):
            self.refresh_status(u, "resist", -stat(a, "vuln", tier), stat(a, "protect", tier) + stat(a, "vuln_time", tier),
                                u, a["name"] + " vulnerable")
            u.st["resist"][-1][3]["type"] = "both"

        def boom(u=u, a=a, tier=tier):
            self._ult_ctx = True
            for v in self.enemies_near(u, u.pos, stat(a, "radius", tier), pos={}):
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            self._ult_ctx = False
        self.later.append(boom)
        self.event("flamewake", name=u.name, team=u.team)
        return True

    def _fire_dot(self, u, a, c):                                        # Infect
        tier, v = c["tier"], self.units.get(c.get("target"))
        if v is None or not v.alive:
            return
        targets = [v]
        if stat(a, "bounce", tier):
            near = [x for x in self.enemies_near(u, v.pos, stat(a, "bounce", tier), pos={}) if x is not v]
            if near:
                targets.append(near[0])
        for x in targets:
            dots = [d for d in getattr(x, "dots", []) if not (d["src"] == u.uid and d["name"] == a["name"])]
            dots.append({"src": u.uid, "name": a["name"], "dps": stat(a, "dps", tier), "ad": stat(a, "ad", tier),
                         "type": "ad", "until": self.t + stat(a, "duration", tier)})
            x.dots = dots                                   # refreshes, never stacks (Dan's Roster)
        self.event("infect", name=u.name, targets=[x.name for x in targets])

    def _fire_vanish(self, u, a, c):                                     # Vanish
        tier = c["tier"]
        d = self._aim_dir(u, c)
        dash = stat(a, "dash_time", tier)
        self._start_motion(u, _add(u.pos, d, stat(a, "distance", tier)), dash, kind="vanish")
        u.invis = {"until": self.t + dash + stat(a, "invisible", tier), "as": stat(a, "attack_speed", tier),
                   "as_time": stat(a, "as_time", tier)}
        self.event("vanish", name=u.name, team=u.team)

    # ---- Perra (Year 1 Summer drop, Dec 16) ----
    def talon_alone(self, u):
        """Talon Strike's passive: (bonus AD, bonus attack speed) while no allied Hero is within 12 m (troopers and
        summons don't count), once Talon Strike is learned; else None. Its numbers grow by level, not by tier."""
        i = next((k for k, a in enumerate(getattr(u, "kit", None) or []) if a["kind"] == "talon"), None)
        if i is None or not u.alive or not u.ab[i]["unlocked"]:
            return None
        a, t = u.kit[i], u.ab[i]["tier"]
        r = stat(a, "alone_radius", t)
        if any(m.kind == "hero" and m.alive and m.team == u.team and m is not u and dist(m.pos, u.pos) <= r + 1e-9
               for m in self.units.values()):
            return None
        lv = u.level - 1
        return (stat(a, "alone_ad", t) + stat(a, "alone_ad_lv", t) * lv,
                stat(a, "alone_as", t) + stat(a, "alone_as_lv", t) * lv)

    def talon_ad(self, u):
        al = self.talon_alone(u) if getattr(u, "kind", None) == "hero" and getattr(u, "kit", None) else None
        return al[0] if al else 0.0

    def talon_as(self, u):
        al = self.talon_alone(u) if getattr(u, "kind", None) == "hero" and getattr(u, "kit", None) else None
        return al[1] if al else 0.0

    def _fire_talon(self, u, a, c):                                      # Talon Strike (the active)
        """For 5 s (6 at T2): AD lifesteal (all her AD damage, as with items) and a cleave: each basic attack also
        hits every other enemy within 2.5 m of its target for 40% (80% at T3) of the attack's damage."""
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "ad_lifesteal", stat(a, "lifesteal", tier), dur, u, a["name"])
        self.refresh_status(u, "talon_cleave", stat(a, "cleave", tier), dur, u, a["name"])
        u.st["talon_cleave"][-1][3]["radius"] = stat(a, "cleave_radius", tier)
        self.event("talon_strike", name=u.name, team=u.team)

    def talon_cleave_hit(self, a, v, amt):
        """Talon Strike's cleave on one basic attack (called from the basic-attack hook)."""
        cl = self._st(a, "talon_cleave")
        if not cl or amt <= 0:
            return
        frac, ex = cl[0][0], cl[0][3]
        for x in self.enemies_near(a, v.pos, ex["radius"]):
            if x is not v:
                self.deal(a, x, amt * frac, "ad", "Talon Strike")

    def _fire_chi_guardian(self, u, a, c):                               # Chi Guardian
        """A spirit floats around her for 6 s (8 at T1), blasting 1.5 times a second (9 blasts, 12 at T1): each blast
        hits the nearest enemy Hero within 8 m (10 at T3) of her, else the nearest enemy (troopers, monsters; never
        structures), for 20 (25 at T2) + 15% (20% at T3) SD. Instant, no dodge (Dan, Dec 16). The first blast fires
        one interval after the cast; it ends early if she dies."""
        tier = c["tier"]
        self._o2_lists()
        every = 1.0 / stat(a, "rate", tier)
        self.chis = [z for z in self.chis if z["owner"] != u.uid]
        self.chis.append({"owner": u.uid, "a": a, "tier": tier, "every": every, "next": round(self.t + every, 6),
                          "left": int(round(stat(a, "duration", tier) * stat(a, "rate", tier)))})
        self.event("chi_guardian", name=u.name, team=u.team)

    def _chi_tick(self):
        for z in list(self.chis):
            u = self.units.get(z["owner"])
            if u is None or not u.alive or z["left"] <= 0:
                self.chis.remove(z)
                continue
            while z["left"] > 0 and self.t + 1e-9 >= z["next"]:
                z["next"] = round(z["next"] + z["every"], 6)
                z["left"] -= 1
                a, t = z["a"], z["tier"]
                r = stat(a, "range", t)
                cands = [v for v in self.enemies_near(u, u.pos, r, pos={})
                         if v.kind in ("hero", "trooper", "neutral") and not self.untouchable(v)
                         and not (v.kind == "hero" and not self.sees(u.team, v))]
                heroes = [v for v in cands if v.kind == "hero"]
                v = (heroes or cands or [None])[0]
                if v is not None:
                    self.deal(u, v, stat(a, "damage", t) + stat(a, "sd", t) * self.spirit(u), "sd", a["name"])
                self.event("chi_blast", name=u.name, target=None if v is None else v.name)

    def _fire_wingbeat(self, u, a, c):                                   # Wingbeat
        """A 7 m, 1.1 m wide line at the end of the 0.25 s cast (a Hero may step out): the first enemy hit takes
        40 (65 at T1) + 25% AD + 25% SD, split by source (Dan, Dec 16: half the base and the AD share as AD damage,
        half the base and the SD share as SD damage) and is slowed 30% for 1.5 s (40% for 2 s at T2). She recoils
        4 m the opposite way in 0.25 s, hit or not."""
        tier = c["tier"]
        d = self._aim_dir(u, c)
        v = self._first_in_line(u, d, stat(a, "range", tier), stat(a, "width", tier) / 2, stat(a, "cast", tier),
                                a["name"])
        if v is not None:
            base = stat(a, "damage", tier) / 2
            self.deal(u, v, base + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.deal(u, v, base + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            self.cc(v, "slow", stat(a, "slow", tier), stat(a, "slow_time", tier), u)
        self._start_motion(u, _add(u.pos, d, -stat(a, "distance", tier)), stat(a, "dash_time", tier), kind="wingbeat")
        self.event("wingbeat", name=u.name, team=u.team, hit=None if v is None else v.name)

    def _fire_sky_dive(self, u, a, c):                                   # Sky Dive (ultimate)
        """1.3 (Dan, Dec 31): after the 0.25 s takeoff (unstoppable from T1) she is in the air for up to 3 s, over walls
        and untargetable, steering the landing spot (steer_dive) up to 25 m from the takeoff; everyone sees it. She
        smashes down when she chooses, or at the end (smash_dive): the spot locks and she lands 0.75 s later, so
        Heroes may step out from then on. Landing: a talon slam on the enemy Hero closest to the spot within 8 m
        (85 + 125% AD, 140% at T2; knock-up 1 s) and a dragonfire burst on every enemy within 8 m (80 + 95% SD, 115%
        at T2). A spot in a wall moves to the nearest open one."""
        tier = c["tier"]
        R, smash = stat(a, "range", tier), stat(a, "smash", tier)
        pt = self._dive_spot(u, u.pos, c.get("point") or _add(u.pos, u.facing, R), R)
        fly = stat(a, "air", tier) + smash
        self.add_status(u, "untouchable", 1, fly, u, {"from": a["name"]})
        u.path, u.target = [], None
        u.motion = {"from": u.pos, "to": pt, "t0": self.t, "t1": round(self.t + fly, 6), "forced": False,
                    "can_act": False, "airborne": True, "on_end": None, "src": u, "wall_stun": 0.0, "kind": "sky_dive",
                    "home": u.pos, "reach": R, "smash": smash, "smash_at": round(self.t + fly - smash, 6),
                    "locked": False}
        m = u.motion

        def land(u=u, a=a, tier=tier, m=m, lock=smash):
            u.st["untouchable"] = [x for x in u.st.get("untouchable", []) if x[3].get("from") != a["name"]]
            if not u.alive:
                return
            pt = m["to"]
            r = stat(a, "radius", tier)
            got = [v for v in self.enemies_near(u, pt, r, pos={}) if not self._area_dodge(u, v, pt, r, lock, a["name"])]
            heroes = [v for v in got if v.kind == "hero"]
            if heroes:
                v = heroes[0]                                   # closest to the spot (enemies_near is sorted)
                self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
                self.cc(v, "knockup", 1, stat(a, "knockup", tier), u)
            for v in got:
                self.deal(u, v, stat(a, "blast", tier) + stat(a, "sd", tier) * self.spirit(u), "sd", a["name"])
            self.event("sky_dive", name=u.name, team=u.team, slam=heroes[0].name if heroes else None,
                       hit=[v.name for v in got])
        u.motion["on_end"] = land
        self.event("sky_dive_up", name=u.name, team=u.team, spot=(round(pt[0], 2), round(pt[1], 2)))

    def _dive_spot(self, u, home, pt, R):
        """Where a Sky Dive aimed at pt comes down: at most R from the takeoff, and not inside a wall."""
        if dist(home, pt) > R:
            pt = _add(home, self._dir(u, (pt[0] - home[0], pt[1] - home[1])), R)
        if not (self.map.in_bounds(pt) and self.map.clear_of_walls(pt, 0.5)):
            pt = self.open_spot_near(pt) or home
        return pt

    def steer_dive(self, u, pt):
        """Move the landing spot of a Sky Dive in the air (1.3, Dan, Dec 31). False once she is smashing down."""
        m = u.motion
        if not u.alive or not m or m.get("kind") != "sky_dive" or m["locked"]:
            return False
        m["from"], m["t0"], m["to"] = u.pos, self.t, self._dive_spot(u, m["home"], pt, m["reach"])
        return True

    def smash_dive(self, u):
        """Smash down now: the spot locks and she lands in 0.75 s."""
        m = u.motion
        if not u.alive or not m or m.get("kind") != "sky_dive" or m["locked"]:
            return False
        m.update({"from": u.pos, "t0": self.t, "t1": round(self.t + m["smash"], 6), "locked": True})
        self.event("sky_dive_smash", name=u.name, team=u.team, spot=(round(m["to"][0], 2), round(m["to"][1], 2)))
        return True

    def _dive_tick(self):
        for u in self.units.values():
            m = getattr(u, "motion", None)
            if m and m.get("kind") == "sky_dive" and not m["locked"] and self.t + 1e-9 >= m["smash_at"]:
                self.smash_dive(u)

    # ---- Szaro (Year 1 Summer drop, Dec 16) ----
    def _fire_fang(self, u, a, c):                                       # Fang Bullets
        """For 4 s (6 at T2) his basic attacks pierce a 1 m line out to his range (Dan, Dec 16: 1 m): enemies past
        the target take 50% (90% at T3) of the attack's damage; every enemy hit gets a barb (see fang_hit)."""
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "fang", stat(a, "pierce", tier), dur, u, a["name"])
        u.st["fang"][-1][3].update(width=stat(a, "width", tier), barb=stat(a, "barb", tier),
                                   barb_ad=stat(a, "barb_ad", tier), barb_time=stat(a, "barb_time", tier))
        self.event("fang_bullets", name=u.name, team=u.team)

    def _barb(self, a, v, ex):
        """A barb: 12 (16) + 10% AD over 2 s (AD damage), refreshed by each new hit rather than stacked."""
        T_ = ex["barb_time"]
        v.dots = [d for d in getattr(v, "dots", []) if not (d["src"] == a.uid and d["name"] == "Fang Bullets")]
        v.dots.append({"src": a.uid, "name": "Fang Bullets", "dps": ex["barb"] / T_, "ad": ex["barb_ad"] / T_,
                       "sd": 0.0, "type": "ad", "until": self.t + T_})

    def fang_hit(self, a, v, entry):
        """Fang Bullets on one basic attack (called from the basic-attack hook)."""
        fb = self._st(a, "fang")
        if not fb:
            return
        frac, ex = fb[0][0], fb[0][3]
        self._barb(a, v, ex)
        dv = (v.pos[0] - a.pos[0], v.pos[1] - a.pos[1])
        L = math.hypot(*dv) or 1.0
        end = (a.pos[0] + dv[0] / L * self.eff_range(a), a.pos[1] + dv[1] / L * self.eff_range(a))
        half = ex["width"] / 2
        for x in self.enemies_near(a, a.pos, self.eff_range(a) + half):
            if x is v or x.kind not in ("hero", "trooper", "neutral"):
                continue
            p = self._start.get(x.uid, x.pos)
            w_ = (p[0] - a.pos[0], p[1] - a.pos[1])
            if w_[0] * dv[0] + w_[1] * dv[1] < 0:
                continue                                        # only forward, through the target's line
            if point_seg_dist(p, a.pos, end) <= half + 1e-9:
                self.deal(a, x, entry["amt"] * frac, "ad", "Fang Bullets")
                self._barb(a, x, ex)

    def _fire_pinpoint(self, u, a, c):                                   # Pinpoint
        """An 11 m (15 at T1), 1 m wide line at the end of the 0.25 s cast (Dan, Dec 16; a Hero may step out):
        the first enemy Hero in it takes 70 (85 at T2) + 65% (80%) AD and is rooted 1.25 s (1.75 at T3).
        Troopers and monsters don't block it."""
        from .abilities import BODY
        tier = c["tier"]
        d = self._aim_dir(u, c)
        L, half = stat(a, "range", tier), stat(a, "width", tier) / 2
        best = None
        for v in self.enemies_near(u, u.pos, L + half, heroes_only=True):
            p = self._start.get(v.uid, v.pos)
            w_ = (p[0] - u.pos[0], p[1] - u.pos[1])
            along = w_[0] * d[0] + w_[1] * d[1]
            lat = abs(w_[0] * d[1] - w_[1] * d[0])
            if 0 <= along <= L + 1e-9 and lat <= half + 1e-9 and \
                    (best is None or (round(along, 6), v.sym) < (round(best[0], 6), best[1].sym)):
                best = (along, v, lat)
        v = None
        if best is not None and not self.dodged(u, best[1], stat(a, "cast", tier), half + BODY - best[2], a["name"]):
            v = best[1]
            self.deal(u, v, stat(a, "damage", tier) + stat(a, "ad", tier) * u.damage, "ad", a["name"])
            self.cc(v, "root", 1, stat(a, "root", tier), u)
        self.event("pinpoint", name=u.name, team=u.team, hit=None if v is None else v.name)

    SHED = ("stun", "root", "tethered", "leash", "taunt", "fear")

    def _fire_shed(self, u, a, c):                                       # Shed Skin
        """Instant, castable while stunned: removes stun, root, tether, leash, taunt and fear that enemies put on him
        with regular moves (ultimate ones stay; knock-ups, slows, silences and disarms stay), then +30% (+45% at T3)
        move speed for 2.5 s (3.5 s); from T2 a 125 + 25% AD barrier for 3 s."""
        tier = c["tier"]
        for k in self.SHED:
            keep = []
            for s_ in u.st.get(k, []):
                src = self.units.get(s_[2])
                if (src is not None and src.team == u.team) or s_[3].get("ult"):
                    keep.append(s_)
            u.st[k] = keep
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier), stat(a, "move_time", tier), u, a["name"])
        if stat(a, "barrier", tier):
            self.grant_barrier(u, stat(a, "barrier", tier) + stat(a, "barrier_ad", tier) * u.damage,
                               self.t + stat(a, "barrier_time", tier), u)
        self.event("shed_skin", name=u.name, team=u.team)

    def wall_walking(self, u):
        """Scout's Edge: walls don't block Szaro while it lasts."""
        return bool(getattr(u, "edge_on", False)) and self._has(u, "edge")

    ON_WALL = 1.0

    def on_wall(self, u):
        """Clinging to a wall (1.3, Dan, Dec 31: like a gecko): during Scout's Edge, within 1 m of one. There he sees
        both sides of it, and both sides see him."""
        return self.wall_walking(u) and any(point_seg_dist(u.pos, a, b) <= self.ON_WALL + 1e-9 for a, b in self.map.walls)

    def _fire_edge(self, u, a, c):                                       # Scout's Edge (ultimate)
        """For 8 s (10 at T1) walls don't block him (he walks over them in straight lines), +2 m attack range (+4 at
        T2), +10% move speed and attack speed (+2% per level), and the cast resets Fang Bullets, Pinpoint and Shed Skin. If it ends
        while he stands in a wall he steps to the nearest open spot (PICK, as Night Flight's landing)."""
        tier = c["tier"]
        dur = stat(a, "duration", tier)
        self.refresh_status(u, "edge", 1, dur, u, a["name"])
        self.refresh_status(u, "range_flat", stat(a, "range_flat", tier), dur, u, a["name"])
        lv = stat(a, "speed_lv", tier) * (u.level - 1)
        self.refresh_status(u, "move_pct", stat(a, "move_pct", tier) + lv, dur, u, a["name"])
        self.refresh_status(u, "attack_speed", stat(a, "as_pct", tier) + lv, dur, u, a["name"])
        u.edge_at = self.t
        for i in range(3):
            u.ab[i]["cd_until"] = round(min(u.ab[i]["cd_until"], self.t), 6)
        u.edge_on = True
        if u.path and u.wp < len(u.path):
            u.path, u.wp = [u.pos, u.path[-1]], 1                     # straight over the walls from here
        self.event("scouts_edge", name=u.name, team=u.team)

    def _edge_tick(self):
        for u in [x for x in self.units.values() if x.kind == "hero" and getattr(x, "edge_on", False)]:
            if u.alive and self._has(u, "edge"):
                continue
            u.edge_on = False
            if u.alive and not (self.map.in_bounds(u.pos) and self.map.clear_of_walls(u.pos, 0.5)):
                u.pos = self.open_spot_near(u.pos) or u.pos
            if u.alive and u.path and u.wp < len(u.path):
                u.path, u.wp = self._path(u, u.pos, u.path[-1]), 1     # back to walking around walls
            self.event("scouts_edge_end", name=u.name, team=u.team)
