"""Phase 6c-1: small fights (picks, 2v2 and 3v3 skirmishes, target choice, disengaging). A mixin used by Brain.

Agreed with Dan, Dec 9 (numbers are PLACEHOLDERS):
  * Every 0.5 s each team groups its Heroes (within 20 m of each other) and gives each group ONE call.
  * Strength = sum over Heroes within 20 m of the fight of effective health x damage per second (the measure
    the contest check uses). ratio = ours / theirs, so the two sides always see inverse numbers.
  * Start a fight at 1.1 or more. Once in a fight, stay in while the ratio is 0.8 or more; under 0.8 the group
    tries to get out (walks back toward its own structure; escapes if one is about to die).
  * A Hero that is attacked by an enemy Hero is in the fight: it fights back unless its side is under 0.8.
  * A pick: an enemy Hero that no ally of its own can reach within 5 s (and none within 15 m), that two or more
    of ours can reach within 5 s and
    whose effective health their burst beats, gets collapsed on by those Heroes.
  * Target: the enemy the group can kill fastest (effective health / the group's damage); it only switches
    when another target would die at least 30% sooner.
  * Chases end at the edge of enemy structure range, or once the target is 25 m from where it was when the
    chase began; the group then leaves that target alone for 4 s. A dive under an
    enemy structure is allowed only with 3+ attackers whose burst kills the target, or 2 on a target under
    30% health that their burst kills; never 1 on 1.
  * Power spikes (Dan, Dec 9): each character's spike profile moves its threshold to start a fight; the test
    Heroes have none yet (the Project O2 characters get theirs in Phase 8), so every threshold is 1.1 for now.
  * Roaming waits for 6c-2: only Heroes already within 20 m join a fight (plus the jungler's ganks).
"""
from .world import STRUCT_RANGE
from .players import start_shift, stay_shift

FIGHT_EVERY = 0.5
FIGHT_RADIUS = 20.0
ENGAGE_AT = 1.10
LEAVE_UNDER = 0.80
PUBLIC_ENGAGE_AT = 0.87      # Dan, Dec 16: public games (w.public) start fights at 0.87 (pros 1.1) ...
PUBLIC_LEAVE_UNDER = 0.64    # ... and stay while 0.64+ early (pros 0.8), stepping down later by the pro curve's steps
import os as _os0
COMMIT_CURVE = _os0.environ.get("O2_COMMIT", "1") not in ("", "0")   # standard (Dan, Dec 12: late fights commit harder)
COMMIT_STEPS = ((14 * 60, 0.80, 0.30), (25 * 60, 0.65, 0.27), (35 * 60, 0.50, 0.24), (1e9, 0.35, 0.20))  # group line: Claude's picks; single Hero 30-27-24-20 (Dan, Dec 12)


# O2_LET_GO (Dan, Dec 23, default since batch nosoft; 0 = before): after laning 54% of deaths were Heroes already retreating. A group facing
# more Heroes than it has leaves under LET_LEAVE (not the late 0.65-0.35 lines), and a chaser gives up on a target that
# is out of its reach and LET_CHASE m from where the chase began, unless the group's burst would kill it
LET_GO = _os0.environ.get("O2_LET_GO", "1") not in ("", "0")
LET_LEAVE, LET_CHASE = 0.95, 8.4


LEASH = _os0.environ.get("O2_LEASH", "") not in ("", "0")   # Dec 12 test (Dan): late fights stay one fight
LEASH_FROM = 25 * 60                 # from 25:00
LEASH_M = 20.0                       # no chasing with no teammate within 20 m ...
LEASH_FINISH = 0.25                  # ... unless the target is under 25% health


def commit_curve(t):
    """(group pull-out line, single Hero's fight health line) at game time t; (0.80, 0.30) all game when off."""
    if not COMMIT_CURVE:
        return 0.80, 0.30
    for until, leave, low in COMMIT_STEPS:
        if t < until:
            return leave, low
    return COMMIT_STEPS[-1][1], COMMIT_STEPS[-1][2]
HOLDER_ENGAGE_AT = 0.75     # Dec 11 (O2_TARRASQUE_V2, Claude's picks): Tarrasque holders start fights at this ...
HOLDER_LEAVE_UNDER = 0.50   # ... and only pull out under this
PICK_ALONE = 15.0
PICK_REACH = 5.0
CHASE_LIMIT = 25.0
PICK_CHASE = 40.0           # m: a pick may chase further (placeholder, testing)
DIVE_LOW = 0.30
SWITCH_BETTER = 0.70
TOWER_MARGIN = 4.0          # m: a chase stops this far outside enemy structure range (a 0.5 s decision lag)
CHASE_BLOCK = 4.0           # s: after a chase ends, the group won't restart it on the same target (placeholder)
SPIKE_SHIFT = {}            # character name -> {"early": d, "mid": d, "late": d} added to ENGAGE_AT (none yet)
ENGAGE_KINDS = ("leap_slam", "launch", "kick", "tether", "hook", "strike", "banner")
DT_HIT = 0.1001             # "hit this tick"
MISS_WINDOW = 3.0           # s: an engage that locked nobody down within this time counts as missed
EXPOSED_NEAR = 10.0         # m: an enemy this close to two or more of ours ...
EXPOSED_ALONE = 12.0        # m: ... with no ally of its own this close is over-extended
PEEL_NEAR = 6.0             # m: an enemy this close to a locked-down or low teammate is diving it
READ_LOW, READ_HIGH = 0.60, 0.95   # chance to read a punish/peel moment at Fighting 45 / 98 (PLACEHOLDER)
BACK_ROLES = ("Caster", "Marksman", "Support")
FRONT_ROLES = ("Frontline", "Bruiser")
DIVE_REACH = 22.0           # m: an Assassin dives a back-liner this far away, when its engage is ready
PEEL_GUARD = 8.0            # m: a Frontliner turns on an enemy this close to one of its back-liners
SUPPORT_HELP = 0.60         # a Support uses its heals and buffs when a teammate nearby is under this health
CONTEST_NEAR = 25.0         # m: enemies this close to an objective are fought before it is taken (6c-2)
BIG_FIGHT = 3
BREAK_FOR = 15.0            # PICK (Dec 28): s the stronger side keeps going for the enemy after a stand-off ends
# Engine step 3 (Dan, Dec 18): a lock-down landing starts a fight on its target, and follow-up counts every lock kind
STEP3 = _os0.environ.get("O2_STEP3", "1") not in ("", "0")   # O2_STEP3=0 turns it off
LOCK_START = 0.90           # a group starts a fight on an enemy Hero our side has locked down at this ratio (vs ~1.1)
LOCK_KINDS = ("stun", "root", "knockup")                               # before step 3
LOCK_KINDS3 = ("stun", "root", "knockup", "tethered", "fear", "taunt", "leash")   # step 3: silence not counted
# Engine step 5 (Dan, Dec 18): enemies with every escape on cooldown are punished
STEP5 = _os0.environ.get("O2_STEP5", "0") not in ("", "0")   # on hold (Dan, Dec 18): off unless O2_STEP5=1
SPENT_START = 0.90          # a group starts a fight at this ratio on an enemy in reach with its escapes down ...
SPENT_LOW = 0.50            # ... and under 50% health
BOLD_ALONE = 0.236          # Dan, Dec 16: chance a Bold player starts a fight alone when only his own line is met ...
BOLD_WINDOW = 5.0           # ... rolled once per 5 s window
LANE_PHASE = 14 * 60.0   # s: the laning phase (Dan, Dec 11: 14:00, confirmed)
LANE_READ = 0.5           # share of the Fighting misread left for laners fighting their lane opponents
WAVE_NEAR = 10.0          # m: troopers this close to a side's Heroes count toward its fight strength
BAIL_EARLY = True         # 6c-3 (Dan, Dec 10): leave when the enemies' ready burst could kill, before it lands
KITE_FRAC = 0.5           # a back-liner steps away from an enemy within this share of its own range (min 4 m)
KITE_STEP = 2.0           # m it steps between basic attacks (Dec 10: was 3.5)
BACK_GAP = 6.0            # m a back-liner keeps behind its front-liner
ROAM_TIME = {"Support": 20.0}   # s of walking a laner will spend to join a fight elsewhere (others 15 s)
ROAM_DEFAULT = 15.0
JUNGLER_ROAM_TIME = 20.0    # s: the jungler walks this long to join a fight (Dan, Dec 14: C; the number is Claude's PICK)
JUNGLER_ROAMS = __import__("os").environ.get("O2_JUNGLER_ROAMS", "0") not in ("", "0")   # off (Dan, Dec 14: batch)
# Dan, Dec 22: after the laning phase the jungler roams to fights too (Dec 14's all-game roaming stays off)
JG_MID_ROAM = __import__("os").environ.get("O2_JG_MID_ROAM", "1") not in ("", "0")
import os as _os
ROAM_COOLDOWN = float(_os.environ.get("O2_ROAM_CD", "60") or 0)   # standard 60 s (Dan, Dec 12)   # s after a roam ends before the next (Dec 12 test)
ROAM_PUSHED_ONLY = _os.environ.get("O2_ROAM_PUSHED", "1") not in ("", "0")   # standard (Dan, Dec 12)   # mid worth only when pushed up (test)
ROAM_TIME_LANING = 30.0     # s: laning-phase partner roams may walk this long (O2_ROAM_LANING test, Dec 12)
ROAM_LIMIT = 25.0           # s: a roam ends this long after it started if nothing came of it               # a group this big needs an engage tool ready to start a fight (6c-2)
FIGHT_KINDS = ("self_barrier", "self_buff", "reflect_barrier", "stance", "rally", "aura", "spin", "self_bomb",
               "pulse", "slam", "global_pulse", "tether", "leap_slam", "launch", "bolt", "orb", "net",
               "chill_cone", "drain_cone", "spray", "cone_strike", "ink", "kick",
               "appraise", "hook", "sweep", "banner", "empower", "ground_zone", "ward", "ascend", "fireball", "chain",
               "mark", "hailfire", "heckle", "fan", "strike", "dot")


def _d(a, b):
    from .brain import dist
    return dist(a, b)


def _roam_laning():
    from .brain import ROAM_IN_LANING
    return ROAM_IN_LANING


class FightMixin:
    # ---------------- helpers ----------------
    @property
    def chase_block(self):
        if not hasattr(self, "_chase_block"):
            self._chase_block = {}
        return self._chase_block

    def _phase(self):
        t = self.w.t
        return "early" if t < 14 * 60 else ("mid" if t < 25 * 60 else "late")

    def holds_tarrasque(self, team):
        from .world import TARRASQUE_V2
        return TARRASQUE_V2 and self.w.tarrasque.get("team") == team

    def engage_at(self, u):
        if self.holds_tarrasque(u.team):
            return HOLDER_ENGAGE_AT                      # Tarrasque holders force fights (Dec 11)
        base = PUBLIC_ENGAGE_AT if getattr(self.w, "public", False) else ENGAGE_AT
        return base + SPIKE_SHIFT.get(u.name, {}).get(self._phase(), 0.0)

    def _wave_strength(self, team, near):
        """Troopers of `team` within WAVE_NEAR of the Heroes `near`: their health x damage per second each."""
        if team is None or not near:
            return 0.0
        tot = 0.0
        for t in self.w.units.values():
            if t.kind == "trooper" and t.alive and t.team == team and t.progress >= 0 and \
                    any(_d(t.pos, h.pos) <= WAVE_NEAR for h in near):
                tot += t.hp * t.damage * t.attack_speed
        return tot

    def _structs_near(self, team, heroes):
        """Live structures of `team` with any of `heroes` inside their range."""
        if team is None or not heroes:
            return 0.0
        from .world import STRUCT_RANGE
        return sum(self._struct_strength(s) for s in self.w.structs if s.team == team and s.alive and
                   any(_d(s.pos, h.pos) <= STRUCT_RANGE for h in heroes))

    def _side_strength(self, heroes):
        from .world import TARRASQUE_V2, TARRASQUE_BUFF
        tot = 0.0
        for h in heroes:
            x = self._ehp(h) * self._dps(h)
            if TARRASQUE_V2 and self.w.tarrasque.get("team") == h.team:
                x *= (1 + TARRASQUE_BUFF["dmg"]) / (1 - TARRASQUE_BUFF["dr"])   # the buff counts in fights (Dec 11)
            tot += x
        return tot

    def _protected(self, team, p, margin=0.0):
        """Is point p inside (or within `margin` of) the range of a live structure of the team that is NOT
        `team`?"""
        return any(s.kind == "structure" and s.alive and s.team != team and
                   _d(s.pos, p) <= STRUCT_RANGE + margin for s in self.w.units.values())

    def dive_ok(self, attackers, target):
        burst = sum(self._burst(a, target) for a in attackers)
        n = len(attackers)
        if n >= 3 and burst >= target.hp:
            return True
        return n >= 2 and target.hp < DIVE_LOW * target.max_hp and burst >= target.hp

    def _free(self, h):
        """Can this Hero take part in fights? On an objective task only when enemies are at the objective
        (6c-2: fight first, take after)."""
        st = self.state[h.uid]
        if not h.alive or h.mode == "recall" or self.w.at_shop(h) == "base":
            return False
        task = st.get("task")
        return not task or self.contested(h.team, task["pos"])

    def contested(self, team, pos):
        """Enemy Heroes this team can see within 25 m of an objective."""
        w = self.w
        return any(f.kind == "hero" and f.alive and f.team != team and w.sees(team, f) and
                   _d(f.pos, pos) <= CONTEST_NEAR for f in w.units.values())

    # ---------------- the opening: reading moments (Dan, Dec 9) ----------------
    @property
    def engages(self):
        if not hasattr(self, "_engages"):
            self._engages, self._log_i = [], 0
        return self._engages

    def track(self):
        """Read this tick's new log lines: engage casts, and who got locked down by whom. Returns the teams
        that have something to react to right now (hit, locked down, or an enemy engage just started)."""
        w = self.w
        eng = self.engages
        hot = set()
        for e in w.log[self._log_i:]:
            k = e["e"]
            if k == "cast" and e.get("team") in ("A", "B"):
                h = next((x for x in w.units.values() if x.kind == "hero" and x.name == e["name"]
                          and x.team == e["team"]), None)
                if h is not None and h.kit and any(a["name"] == e["ability"] and a["kind"] in ENGAGE_KINDS
                                                   for a in h.kit):
                    eng.append({"uid": h.uid, "team": h.team, "t": e["t"], "hit": False})
                    hot.add("B" if h.team == "A" else "A")
            elif k in ("stun", "root", "knockup") and e.get("by"):
                hot.add(e["team"])
                for g in eng:
                    gu = w.units.get(g["uid"])
                    if gu is not None and gu.name == e["by"] and gu.team != e["team"] and w.t - g["t"] <= MISS_WINDOW:
                        g["hit"] = True
        self._log_i = len(w.log)
        self._engages = [g for g in eng if w.t - g["t"] <= MISS_WINDOW + 2.0]
        for h in w.units.values():
            if h.kind == "hero" and h.alive and any(w.t - t <= DT_HIT for t in h.hero_hits.values()):
                hot.add(h.team)
        return hot

    def missed_engage(self, h):
        w = self.w
        return any(g["uid"] == h.uid and not g["hit"] and 0.8 <= w.t - g["t"] <= MISS_WINDOW for g in self.engages)

    def exposed(self, f, ours, foes):
        """Over-extended: within 10 m of two or more of ours, no ally of its own within 12 m."""
        near = sum(1 for x in ours if _d(x.pos, f.pos) <= EXPOSED_NEAR)
        alone = not any(o is not f and _d(o.pos, f.pos) <= EXPOSED_ALONE for o in foes)
        return near >= 2 and alone

    def reads(self, g, kind, f):
        """Fighting skill: does the group spot this moment now? Re-rolled every 0.5 s (mirror-safe key)."""
        best = max(x.skills["fighting"] for x in g)
        from .brain import SKILL_FLOOR                      # Dan, Dec 16: the line continues down to 25
        p = READ_LOW + (READ_HIGH - READ_LOW) * (max(SKILL_FLOOR, min(98, best)) - 45) / 53.0
        return self.w.roll("read", kind, f.name, int(self.w.t * 2)) < p

    def moment(self, g, foes):
        """The opening/reaction menu. Returns (kind, target) or (None, None)."""
        w = self.w
        allies = [x for x in w.units.values() if x.kind == "hero" and x.team == g[0].team and x.alive]
        # peel: a teammate locked down or low, with an enemy diving it
        for mate in sorted(allies, key=lambda x: (round(x.hp / x.max_hp, 4), x.sym)):
            if not any(_d(mate.pos, x.pos) <= FIGHT_RADIUS for x in g):
                continue
            if not (w._has(mate, "stun") or w._has(mate, "root") or w._has(mate, "knockup") or
                    w._has(mate, "tethered") or mate.hp < 0.4 * mate.max_hp):
                continue
            divers = [f for f in foes if _d(f.pos, mate.pos) <= PEEL_NEAR]
            if divers:
                f = min(divers, key=lambda f: (round(_d(f.pos, mate.pos), 4), f.sym))
                if self.reads(g, "peel", f):
                    return "peel", f
        # punish: an enemy that missed its engage (or is over-extended with its engage spent)
        for f in sorted(foes, key=lambda f: f.sym):
            if self.exposed(f, g, foes) and (self.missed_engage(f) or self._engage_down(f)):
                if self.reads(g, "punish", f):
                    return "punish", f
        # follow up: an enemy already locked down
        kinds = LOCK_KINDS3 if STEP3 else LOCK_KINDS
        locked = [f for f in foes if any(w._has(f, k) for k in kinds)]
        if locked:
            return "follow", min(locked, key=lambda f: (round(self._ehp(f), 3), f.sym))
        # step 5: an enemy in reach with every escape on cooldown, when the group reads it
        if STEP5:
            for f in sorted(self.spent_open(g, foes), key=lambda f: (round(self._ehp(f), 3), f.sym)):
                if self.reads(g, "spent", f):
                    return "spent", f
        return None, None

    def escapes_down(self, f):
        """Step 5: f has at least one unlocked Escape-tagged ability (primary or secondary) and none is ready.
        Heroes with no escape don't count."""
        esc = [i for i in range(len(f.ab or [])) if f.ab[i]["unlocked"]
               and "Escape" in (lambda p, s: (p,) + tuple(s))(*self.job_tags(f, f.kit[i]))]
        return bool(esc) and not any(self._ready(f, i) for i in esc)

    def spent_open(self, g, foes, low=None):
        """Step 5: enemy Heroes within reach of the group (attack range + 6 m) with their escapes down (and under
        `low` of their health, if given)."""
        w = self.w
        return [f for f in foes if (low is None or f.hp < low * f.max_hp) and self.escapes_down(f)
                and any(_d(f.pos, x.pos) <= w.eff_range(x) + 6.0 for x in g)]

    def locked_by(self, f, team):
        """Step 3: is enemy Hero f under a lock-down put on it by a unit of `team`?"""
        w = self.w
        for k in LOCK_KINDS3:
            for s in w._st(f, k):
                src = w.units.get(s[2]) if s[2] is not None else None
                if src is not None and src.team == team:
                    return True
        return False

    def lock_open(self, g, foes):
        """Step 3: an enemy Hero our side has locked down, within reach of the group (attack range + 6 m)."""
        w = self.w
        return [f for f in foes if self.locked_by(f, g[0].team)
                and any(_d(f.pos, x.pos) <= w.eff_range(x) + 6.0 for x in g)]

    def _engage_ready(self, g):
        """Someone in the group has an engage ability or its ultimate ready."""
        for h in g:
            for i in range(len(h.ab or [])):
                if (h.kit[i]["kind"] in ENGAGE_KINDS or h.kit[i].get("ult")) and self._ready(h, i):
                    return True
        return False

    # ---------------- roles in a fight (6c-2) ----------------
    def role_target(self, u, tgt, foes, mates):
        """Each Hero's own target inside its group's call, by its role."""
        w = self.w
        role = getattr(u, "role", None)
        backs = [m for m in mates if getattr(m, "role", None) in BACK_ROLES and m is not u]
        if role == "Frontline":
            near_back = [f for f in foes if any(_d(f.pos, b.pos) <= PEEL_GUARD for b in backs)
                         and _d(f.pos, u.pos) <= 15.0]
            if near_back:                                # peel for its back line
                return min(near_back, key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym)), "peel"
        if role == "Assassin":
            if self._engage_ready([u]) and any(_d(m.pos, u.pos) <= 15.0 for m in mates if m is not u):
                prey = [f for f in foes if getattr(f, "role", None) in BACK_ROLES and _d(f.pos, u.pos) <= DIVE_REACH
                        and not (self._protected(u.team, f.pos) and not self.dive_ok([u] + [m for m in mates
                                 if _d(m.pos, f.pos) <= FIGHT_RADIUS], f))]
                if prey:
                    return min(prey, key=lambda f: (round(self._ehp(f), 3), f.sym)), "dive"
        if role == "Bruiser":
            close = [f for f in foes if _d(f.pos, u.pos) <= 6.0]
            if close and tgt not in close:
                return min(close, key=lambda f: (round(_d(f.pos, u.pos), 4), f.sym)), "close"
        if role in BACK_ROLES and _d(tgt.pos, u.pos) > w.eff_range(u) + 2.0:
            inrange = [f for f in foes if _d(f.pos, u.pos) <= w.eff_range(u) + 2.0]
            if inrange:                                  # hit what is safely in range instead of walking in
                return min(inrange, key=lambda f: (round(self._ehp(f), 3), f.sym)), "in range"
        return tgt, None

    def _stake(self, team, g):
        """If the enemy is hitting an objective within reach of this group, the strength this group will fight at to
        stop it (lower the bigger the objective; Dan, Dec 9); else None. No engage tool needed for these."""
        from .teamplan import STAKES
        best = None
        for ob in self.objectives():
            m = ob.get("unit")
            if m is None or not m.alive or m.aggro is None:
                continue
            a = self.w.units.get(m.aggro)
            if a is None or a.team == team or a.kind != "hero":
                continue
            if any(_d(x.pos, ob["pos"]) <= CONTEST_NEAR + 10.0 for x in g):
                from .teamplan import MUST_STAKES
                v = MUST_STAKES[ob["kind"]] if self.must_contest(team, ob["kind"]) else STAKES.get(ob["kind"], 1.0)
                best = v if best is None else min(best, v)
        return best

    def _engage_down(self, f):
        for i in range(len(f.ab or [])):
            if f.kit[i]["kind"] in ENGAGE_KINDS and self._ready(f, i):
                return False
        return True

    # ---------------- the team pass ----------------
    def standoff_foes(self, team, g, foes):
        """Dan, Dec 28 (1.2; year1h #666: 6 against 4 at the Manticore for over a minute): the two staging spots are 24-32 m
        apart, past FIGHT_RADIUS, so neither side ever weighed a fight. When both teams have had 2+ Heroes at a living
        Manticore or Tarrasque for STANDOFF s and nobody has started it, the stronger side attacks the other: for
        BREAK_FOR s its fight call reaches the enemies at the pit. Returns those enemies, or []."""
        from .teamplan import STANDOFF
        w = self.w
        pits = self.__dict__.setdefault("pit_wait", {})
        out = []
        for key, b in (("manticore", w.manticore), ("tarrasque", w.tarrasque)):
            m = w.units.get(b.get("uid")) if b.get("uid") is not None else None
            if m is None or not m.alive:
                pits.pop(key, None)
                continue
            at = {tm: [h for h in w.units.values() if h.kind == "hero" and h.alive and h.team == tm
                       and _d(h.pos, m.pos) <= CONTEST_NEAR] for tm in "AB"}
            rec = pits.get(key)
            if min(len(at["A"]), len(at["B"])) < 2 or m.aggro is not None:
                pits.pop(key, None)                          # someone left, or someone started it
                continue
            if rec is None:
                rec = pits[key] = {"since": w.t, "team": None, "until": 0.0}
            if rec["team"] is None and w.t - rec["since"] >= STANDOFF:
                a, b_ = self._side_strength(at["A"]), self._side_strength(at["B"])
                rec["team"], rec["until"] = ("A" if a >= b_ else "B"), w.t + BREAK_FOR
                big, small = max(a, b_), max(1e-9, min(a, b_))
                w.event("standoff_break", team=rec["team"], objective=key, secs=round(w.t - rec["since"], 1),
                        ratio=round(big / small, 2))
            if rec["team"] is not None and w.t > rec["until"]:
                pits[key] = {"since": w.t, "team": None, "until": 0.0}       # it came to nothing: count again
                continue
            if rec["team"] == team and any(h in g for h in at[team]):
                out += [f for f in foes if f in at["B" if team == "A" else "A"] and f not in out]
        return out

    def fight_pass(self, team):
        w = self.w
        mine = [w.units[u] for u in self.lanes if w.units[u].team == team and self._free(w.units[u])]
        foes = [h for h in w.units.values() if h.kind == "hero" and h.team != team and h.alive
                and w.sees(team, h)]
        for u in self.lanes:
            if w.units[u].team == team and not self._free(w.units[u]):
                self.state[u]["fight"] = None
        # groups: our free Heroes linked within 20 m of each other
        groups, left = [], sorted(mine, key=lambda h: h.sym)
        while left:
            g = [left.pop(0)]
            grew = True
            while grew:
                grew = False
                for h in list(left):
                    if any(_d(h.pos, x.pos) <= FIGHT_RADIUS for x in g):
                        g.append(h)
                        left.remove(h)
                        grew = True
            groups.append(g)
        picked = self._picks(team, mine, foes)
        for g in groups:
            enemies = [f for f in foes if any(_d(f.pos, x.pos) <= FIGHT_RADIUS for x in g)]
            grew = bool(enemies)
            while grew:                                  # the whole enemy group, linked within 20 m, not only its front
                grew = False
                for f in foes:
                    if f not in enemies and any(_d(f.pos, e.pos) <= FIGHT_RADIUS for e in enemies):
                        enemies.append(f)
                        grew = True
            broke = self.standoff_foes(team, g, foes)        # the end of a stand-off at a pit (Dan, Dec 28)
            enemies += [f for f in broke if f not in enemies]
            enemies.sort(key=lambda f: f.sym)
            pick = next((p for p in picked if any(x.uid in p["by"] for x in g)), None)
            if not enemies and pick is None:
                for x in g:
                    if self.state[x.uid].get("fight"):
                        w.event("fight_end", name=x.name, team=team, why="no enemy in reach")
                    self.state[x.uid]["fight"] = None
                continue
            near_foes = enemies or [pick["target"]]
            if pick is not None and not enemies:
                attackers = [w.units[u] for u in pick["by"]]
                ours, theirs = self._side_strength(attackers), self._side_strength([pick["target"]])
            else:
                ours = self._side_strength(g)
                theirs = self._side_strength(near_foes)
            # 6c-3 (Dec 10): the waves count. Troopers turn on a Hero who attacks an enemy Hero near them, so
            # the troopers within WAVE_NEAR of the enemies add to the enemy side (and ours to ours)
            ours += self._wave_strength(team, near_foes)
            theirs += self._wave_strength(near_foes[0].team if near_foes else None, g)
            # 6d-1: structures count too - ours if the enemies stand in its range, theirs if we do
            ours += self._structs_near(team, near_foes)
            theirs += self._structs_near(near_foes[0].team if near_foes else None, g)
            ratio = ours / theirs if theirs > 0 else 99.0
            # Fighting skill (Dec 9): the group's read of the fight is off by up to judge_spread of its least
            # skilled member, a fixed error for 5 s at a time
            from .brain import judge_spread
            worst = min(g, key=lambda h: (h.skills["fighting"], h.sym))
            r = w.roll("judge", worst.name, int(w.t // 5))           # mirror-safe: no team in the key
            spread = judge_spread(worst.skills["fighting"])
            # (Dec 10) against its own lane opponents during laning it has watched their damage for minutes:
            # half the misread
            if w.t < LANE_PHASE and all(self.lanes.get(x.uid) not in (None, "jungle") for x in g) and \
                    all(self.lanes.get(f.uid) not in (None, "jungle") for f in near_foes):
                spread *= LANE_READ
            ratio *= 1 + spread * (2 * r - 1)
            fighting = any(self.state[x.uid].get("fight") and self.state[x.uid]["fight"]["call"] == "fight"
                           for x in g)
            attacked = any(w.t - t <= 1.0 for x in g for f, t in x.hero_hits.items()
                           if w.units.get(f) is not None and w.units[f].alive)
            leave = self.leave_under.get(team, LEAVE_UNDER) if hasattr(self, "leave_under") else LEAVE_UNDER
            leave = min(leave, commit_curve(w.t)[0])           # later fights commit harder (Dan, Dec 12)
            if getattr(w, "public", False):                    # public games: 0.16 lower all game (Dan, Dec 16)
                leave -= LEAVE_UNDER - PUBLIC_LEAVE_UNDER
            if LET_GO and w.t >= LANE_PHASE and len(near_foes) > len(g):
                leave = max(leave, LET_LEAVE)                  # outnumbered: go while there is health to go with
            if self.holds_tarrasque(team):
                leave = min(leave, HOLDER_LEAVE_UNDER)
            group_ratio = None
            if pick is not None and enemies:
                group_ratio = self._side_strength(g) / max(1e-9, self._side_strength(enemies))
            own = None                                   # Dec 16: per-Hero calls (personal fight lines), or None
            if pick is not None and not fighting and (group_ratio is None or group_ratio >= leave):
                call, kind = "fight", "pick"             # not a pick if the enemies around it already outweigh us
            elif fighting or attacked:
                call, kind = ("fight" if ratio >= leave else "retreat"), ("defend" if attacked and
                                                                                not fighting else "skirmish")
                prevk = next((self.state[x.uid]["fight"] for x in g if self.state[x.uid].get("fight")), None)
                if prevk and prevk.get("kind") == "pick" and call == "fight":
                    kind = "pick"                        # a pick stays a pick for the whole chase
                # personal stay lines (Dan, Dec 16): each Hero stays while the ratio is at its own line, the
                # group's line + its personality's shift (Reserved +0.06, Bold -0.06); Steady = the group's call
                if any(stay_shift(x.player) for x in g):
                    own = {x.uid: ("fight" if ratio >= leave + stay_shift(x.player) else "retreat") for x in g}
                    if call == "retreat" and any(c == "fight" for c in own.values()):
                        call = "fight"                   # someone stays: the group keeps a target for him
            elif broke:
                call, kind = "fight", "standoff"         # the stronger side goes in
            elif (stake := self._stake(team, g)) is not None and ratio >= stake:
                call, kind = "fight", "contest"          # the enemy is taking an objective: fight at its stakes
            elif len(g) < BIG_FIGHT or self._engage_ready(g):
                # start line (Dan, Dec 16): the average of the group's personal lines (engage line + personality
                # shift: Reserved +0.07, Bold -0.07); was the most eager member's line, the same while all were equal
                lines = {x.uid: self.engage_at(x) + start_shift(x.player) for x in g}
                if ratio >= sum(lines.values()) / len(lines):
                    call, kind = "fight", "skirmish"     # a big group needs an engage tool ready (6c-2)
                else:
                    call, kind = None, None
                    # a Bold player whose own line is met can go in alone: 23.6% per 5 s window (Dan, Dec 16);
                    # teammates join when they see him hit ("attacked" above) and leave on their own stay lines
                    for x in sorted(g, key=lambda h: h.sym):
                        if (x.player or {}).get("personality") == "Bold" and ratio >= lines[x.uid] and \
                                w.roll("bold", x.name, int(w.t // BOLD_WINDOW)) < BOLD_ALONE:
                            call, kind = "fight", "bold"
                            own = {h.uid: ("fight" if h is x else None) for h in g}
                            break
            else:
                call, kind = None, None
            if call is None and STEP3 and ratio >= LOCK_START and self.lock_open(g, near_foes):
                call, kind, own = "fight", "lock", None  # step 3: a lock-down landed - the group goes in on it
            if call is None and STEP5 and ratio >= SPENT_START and self.spent_open(g, near_foes, SPENT_LOW):
                call, kind, own = "fight", "spent", None  # step 5: a hurt enemy with its escapes down
            if call is None:
                for x in g:
                    self.state[x.uid]["fight"] = None
                continue
            target = None
            if call == "fight":
                target = self._choose_target(g, near_foes, pick)
                if target is None:
                    call = None
            prev = next((self.state[x.uid]["fight"] for x in g if self.state[x.uid].get("fight")), None)
            if prev and target is not None and prev.get("target") == target.uid:
                start = prev["start"]                    # where the target was when the chase began
            else:
                start = target.pos if target is not None else tuple(sum(c) / len(g) for c in zip(*[x.pos for x in g]))
            for x in g:
                old = self.state[x.uid].get("fight")
                xcall = own[x.uid] if own is not None and call is not None else call
                if xcall == "fight" and target is None:
                    xcall = None
                if xcall is None:
                    self.state[x.uid]["fight"] = None
                    continue
                xt = target if xcall == "fight" or own is None else None     # a Hero retreating alone drops it
                self.state[x.uid]["fight"] = {"call": xcall, "kind": kind, "target": xt.uid if xt else None,
                                              "ratio": round(min(ratio, 99), 2), "start": start,
                                              "moment": getattr(self, "_moment", None) if target else None}
                if old is None or old["call"] != xcall or (target and old.get("target") != target.uid):
                    w.event("fight_call", name=x.name, team=team, call=xcall, kind=kind, ratio=round(min(ratio, 99), 2),
                            target=target.name if target else None, group=[h.name for h in g],
                            enemies=[f.name for f in near_foes])

    # ---------------- roaming (6c-2) ----------------
    def roam_pass(self, team):
        """A laner leaves its lane to make a fight elsewhere: an enemy Hero in another lane that is worth jumping
        (under 60% health, past the river, or over 30 m from its structures) with one of ours within 25 m of it,
        when leaving is cheap (no enemy trooper within 25 m), its own lane is safe (no enemy Hero by its outer
        structure), the walk is within ROAM_TIME, and with it our side would be 1.1+ there. Ends when the target
        dies, is out of sight for 4 s, or after 25 s; on arrival the fight calls take over."""
        w = self.w
        for uid in sorted(self.lanes, key=lambda k: w.units[k].sym):
            if w.units[uid].team == team and self.state[uid].get("roam"):
                self._roam_over(w.units[uid])
        foes = [x for x in w.units.values() if x.kind == "hero" and x.team != team and x.alive and w.sees(team, x)]
        for uid in sorted(self.lanes, key=lambda k: w.units[k].sym):
            h, st = w.units[uid], self.state[uid]
            lane = self.lanes[uid]
            from .siege import LANE_PHASE, PUSH_FOCUS
            laning = _roam_laning() and w.t < LANE_PHASE
            jg = lane == "jungle"                        # Dan, Dec 14 (C): the jungler roams to fights too
            if jg and not (JUNGLER_ROAMS or (JG_MID_ROAM and w.t >= LANE_PHASE)):
                continue
            if laning and not jg:
                # Dan, Dec 12: in the laning phase only the side-lane partners (support / flex) roam; the carries
                # and mid stay, and the carry gets the lane to itself while its partner is away
                from .kits_o2 import FARMERS
                if lane == "mid" or self.is_farmer(h):
                    continue
            if PUSH_FOCUS and st.get("siege"):
                continue                                 # on a push: it doesn't leave for a fight elsewhere (Dec 23)
            if h.team != team or not h.alive or st.get("fight") or st.get("task") or \
                    st.get("roam") or h.mode == "recall" or w.at_shop(h) == "base" or h.hp < 0.6 * h.max_hp or \
                    (self.farm_first(h) and not laning):
                continue
            if not jg and self._visible_enemies(h, "trooper", 25.0):
                continue                                 # its wave needs it
            if not jg and self._lane_threatened(h, lane, foes):
                continue
            limit = JUNGLER_ROAM_TIME if jg else ROAM_TIME.get(getattr(h, "role", None), ROAM_DEFAULT)
            if laning and not jg:
                limit = max(limit, ROAM_TIME_LANING)        # a side lane to mid is ~24 s by this estimate
                if w.t < st.get("roam_ready", 0.0):
                    continue                                 # roam cooldown (Dec 12)
            best = None
            for f in sorted(foes, key=lambda x: x.sym):
                d = _d(h.pos, f.pos)
                if d <= (FIGHT_RADIUS if jg else 40.0) or d * 1.3 / max(1.0, w.eff_speed(h)) > limit:
                    continue                             # its own lane (a jungler: already in reach), or too far
                if self._protected(team, f.pos):
                    continue
                mates = [m for m in w.units.values() if m.kind == "hero" and m.team == team and m.alive
                         and m is not h and _d(m.pos, f.pos) <= 25.0]
                if not mates:
                    continue                             # nobody there to fight alongside
                worth = f.hp < 0.6 * f.max_hp or self._own_half(team, f.pos) or self._far_from_tower(f) or \
                    (laning and not ROAM_PUSHED_ONLY and self.lanes.get(f.uid) == "mid")   # (Dec 12)
                if not worth:
                    continue
                theirs = [x for x in foes if _d(x.pos, f.pos) <= 25.0]
                ratio = self._side_strength(mates + [h]) / max(1e-9, self._side_strength(theirs))
                if ratio >= (PUBLIC_ENGAGE_AT if getattr(w, "public", False) else ENGAGE_AT) and \
                        (best is None or d < best[0]):
                    best = (d, f, ratio)
            if best:
                if jg:
                    self.stats[uid]["jg_roams"] = self.stats[uid].get("jg_roams", 0) + 1     # Dec 22 batch read
                st["roam"] = {"to": best[1].uid, "pos": best[1].pos, "until": w.t + ROAM_LIMIT, "from": h.pos,
                              "start": w.t, "kills0": h.kills, "assists0": h.assists, "seen": w.t}
                self.stats[uid]["roams"] = self.stats[uid].get("roams", 0) + 1
                w.event("roam_start", name=h.name, team=team, lane=lane, to=best[1].name, ratio=round(best[2], 2))

    def _far_from_tower(self, f):
        """An enemy more than 30 m from its nearest live structure is out of position."""
        own = [s for s in self.w.units.values() if s.kind == "structure" and s.alive and s.team == f.team]
        return bool(own) and min(_d(s.pos, f.pos) for s in own) > 30.0

    def _lane_threatened(self, h, lane, foes):
        towers = [self.w.units[sid] for sid, _ in self.own_towers.get((h.team, lane), [])
                  if self.w.units.get(sid) is not None and self.w.units[sid].alive]
        return any(_d(f.pos, t.pos) <= 25.0 for f in foes for t in towers)

    def _roam_over(self, u):
        """Ends the roam (and logs it) if its target died, was out of sight for 4 s, fled under a structure, or
        ROAM_LIMIT passed. Checked every team pass, also while the roamer is in a fight."""
        w, st = self.w, self.state[u.uid]
        r = st.get("roam")
        if not r:
            return True
        tgt = w.units.get(r["to"])
        if tgt is not None and w.sees(u.team, tgt):
            r["seen"] = w.t
        over = not u.alive or tgt is None or not tgt.alive or w.t > r["until"] or w.t - r["seen"] > 4.0 or \
            self._protected(u.team, tgt.pos) or self._protected(u.team, u.pos, TOWER_MARGIN)  # (Dec 10: stop
        #   4 m before an enemy structure's range, not inside it)
        if over:
            w.event("roam_end", name=u.name, team=u.team, secs=round(w.t - r["start"], 1),
                    kills=u.kills - r["kills0"], assists=u.assists - r["assists0"])
            st["roam"] = None
            st["roam_ready"] = w.t + ROAM_COOLDOWN
        return over

    def roam_act(self, u):
        """Walk to the fight it is roaming to; end the roam when that fight is over or it took too long."""
        w, st = self.w, self.state[u.uid]
        r = st.get("roam")
        if not r:
            return False
        if self._roam_over(u):
            return False
        tgt = w.units.get(r["to"])
        if st.get("fight"):
            return False                                 # arrived: its group's fight call takes over
        if w.sees(u.team, tgt):
            r["pos"] = tgt.pos
        self._goto(u, (round(r["pos"][0], 3), round(r["pos"][1], 3)))
        return True

    def _picks(self, team, mine, foes):
        w, out = self.w, []
        for f in foes:
            if any(o is not f and (_d(o.pos, f.pos) <= PICK_ALONE or
                                   _d(o.pos, f.pos) / max(1.0, w.eff_speed(o)) <= PICK_REACH) for o in foes):
                continue                                 # not alone: an ally of the target is (nearly) there
            by = [h for h in mine if _d(h.pos, f.pos) / max(1.0, w.eff_speed(h)) <= PICK_REACH]
            if len(by) < 2:
                continue
            if self._protected(team, f.pos) and not self.dive_ok(by, f):
                continue
            if sum(self._burst(h, f) for h in by) >= self._ehp(f):
                out.append({"target": f, "by": {h.uid for h in by}})
        return out

    def _choose_target(self, g, enemies, pick):
        """A moment (peel, punish, follow up) first; otherwise the fastest kill among enemies the group can
        reach, else among all; keep the current target unless another dies 30% sooner."""
        w = self.w
        kind, m = self.moment(g, enemies)
        if m is not None and not (self._protected(g[0].team, m.pos) and not self.dive_ok(g, m)):
            prev = next((self.state[x.uid]["fight"] for x in g if self.state[x.uid].get("fight")), None)
            if not prev or prev.get("target") != m.uid or prev.get("moment") != kind:
                w.event("react", team=g[0].team, kind=kind, target=m.name, group=[x.name for x in g])
            self._moment = kind
            return m
        self._moment = None
        gdps = max(1.0, sum(self._dps(h) for h in g))
        ok = []
        blocked = self.chase_block.setdefault(g[0].team, {})
        for f in enemies:
            if self._protected(g[0].team, f.pos) and not self.dive_ok(g, f):
                continue
            if blocked.get(f.uid, -1.0) > w.t:
                continue                                 # a chase on it just ended: leave it a moment
            ok.append((round(self._ehp(f) / gdps, 4), f.sym, f))
        if pick is not None and pick["target"] in [o[2] for o in ok]:
            return pick["target"]
        if not ok:
            return None
        reach = [o for o in ok if any(_d(o[2].pos, x.pos) <= self.w.eff_range(x) + 6.0 for x in g)]
        best = min(reach or ok, key=lambda o: (o[0], o[1]))
        cur_uid = next((self.state[x.uid]["fight"]["target"] for x in g
                        if self.state[x.uid].get("fight") and self.state[x.uid]["fight"].get("target")), None)
        cur = next((o for o in ok if o[2].uid == cur_uid), None)
        if cur is not None and best[0] > SWITCH_BETTER * cur[0]:
            return cur[2]
        return best[2]

    # ---------------- each Hero acts on its group's call ----------------
    def fight_act(self, u):
        """Returns True if the Hero acted on a fight call."""
        w, st = self.w, self.state[u.uid]
        f = st.get("fight")
        if not f:
            return False
        if f["call"] == "retreat":
            if w.t - getattr(u, "ret_at", -1e9) > 5.0:
                u.retreats = getattr(u, "retreats", 0) + 1       # batch output (Dec 23)
            u.ret_at = w.t
            back = self._retreat_point(u)
            hit = w.t - max(u.hero_hits.values(), default=-1e9) <= 1.0
            if hit and u.hp < 0.5 * u.max_hp:
                foes = self._visible_enemies(u, "hero", 12.0)
                used = self._escape(u, foes[0] if foes else None, back) if foes else None
                if used:
                    self.stats[u.uid]["escapes"] += 1
                    w.event("escape", name=u.name, team=u.team, using=used)
                    return True
            self._goto(u, back)
            return True
        if getattr(u, "outrun", None):                    # Flynn: Marcy runs to a hurt ally while her heal is up (1.2.1)
            ally = self._outrun_ally(u)
            if ally is not None:
                self._goto(u, ally.pos)
                return True
        tgt = w.units.get(f["target"])
        if tgt is None or not tgt.alive or not w.sees(u.team, tgt):
            st["fight"] = None
            return False
        limit = PICK_CHASE if f.get("kind") == "pick" else CHASE_LIMIT
        near_tower = self._protected(u.team, tgt.pos, TOWER_MARGIN) or self._protected(u.team, u.pos, TOWER_MARGIN)
        if _d(tgt.pos, f["start"]) > limit or \
                (near_tower and not self.dive_ok(
                    [w.units[x] for x in self.lanes if w.units[x].team == u.team and w.units[x].alive
                     and _d(w.units[x].pos, tgt.pos) <= FIGHT_RADIUS], tgt)):
            w.event("chase_stop", name=u.name, team=u.team, target=tgt.name,
                    why="tower" if near_tower else "too far")
            self.chase_block.setdefault(u.team, {})[tgt.uid] = w.t + CHASE_BLOCK
            st["fight"] = None
            self._goto(u, self._retreat_point(u))
            return True
        if self.lets_go(u, tgt, f):
            w.event("chase_stop", name=u.name, team=u.team, target=tgt.name, why="let go")
            self.chase_block.setdefault(u.team, {})[tgt.uid] = w.t + CHASE_BLOCK
            st["fight"] = None
            return False                                   # back to the map: a push, a task, its lane
        # an attacker caught out (its engage missed, or it is alone among enemies and hurt) gets out on its own
        foes = [x for x in w.units.values() if x.kind == "hero" and x.team != u.team and x.alive and w.sees(u.team, x)]
        mates = [x for x in w.units.values() if x.kind == "hero" and x.team == u.team and x.alive]
        # chase leash (Dan, Dec 12, test switch O2_LEASH): late game a Hero doesn't run on alone after a target
        # that is out of its reach - with no teammate within LEASH_M it falls back toward the nearest one,
        # unless the target is nearly dead; a target in reach it still hits
        if LEASH and w.t >= LEASH_FROM and tgt.hp >= LEASH_FINISH * tgt.max_hp and \
                _d(tgt.pos, u.pos) > w.eff_range(u) + 1.0:
            others_alive = [m for m in mates if m is not u]
            if others_alive and min(_d(m.pos, u.pos) for m in others_alive) > LEASH_M:
                m = min(others_alive, key=lambda x: (round(_d(x.pos, u.pos), 4), x.sym))
                self._goto(u, m.pos)
                st["leashed"] = st.get("leashed", 0) + 1
                return True
        if self.exposed(u, foes, mates) and (self.missed_engage(u) or u.hp < 0.5 * u.max_hp) and f["ratio"] < 1.5:
            back = self._retreat_point(u)
            used = self._escape(u, min(foes, key=lambda x: (_d(x.pos, u.pos), x.sym)), back)
            w.event("get_out", name=u.name, team=u.team, using=used or "walk")
            if not used:
                self._goto(u, back)
            return True
        # 6c-3 (a): leave earlier - a Hero whose death is in reach of the enemies near it (their ready burst could
        # kill it, read through Positioning) gets out now, keeping its escape for this, unless its side is far ahead
        near, deadly = self._danger(u, foes) if BAIL_EARLY else ([], False)
        if deadly and f["ratio"] < 1.5 and u.hp < 0.7 * u.max_hp:
            back = self._retreat_point(u)
            used = self._escape(u, min(near, key=lambda x: (_d(x.pos, u.pos), x.sym)), back) if near else None
            if not used:
                self._goto(u, back)
            if not st.get("bailed") or w.t - st["bailed"] > 3.0:
                w.event("bail", name=u.name, team=u.team, using=used or "walk", hp=round(u.hp / u.max_hp, 2))
            st["bailed"] = w.t
            return True
        mine = [x for x in mates if _d(x.pos, u.pos) <= FIGHT_RADIUS]
        tgt, why = self.role_target(u, tgt, foes, mine)
        role = getattr(u, "role", None)
        others = [m for m in mates if m is not u]
        if f["call"] == "fight" and u.items:
            self.item_engage(u, tgt, foes, others)          # Blink, Shadow Cloak, Warhorn to go in (Dan, Dec 28)
        # 6c-3 spacing (Dan, Dec 10): a back-liner kites - with an enemy inside half its range it steps away
        # between basic attacks (attacking again when its next attack is ready) instead of standing still
        if role in BACK_ROLES and not w._has(u, "root"):
            # (Dec 10 fix) real kiting keeps the damage up: only away from melee enemies, and only in the first
            # half of the wait after an attack, so the next attack still goes out on time
            close = [x for x in foes if _d(x.pos, u.pos) <= max(4.0 if KITE_FRAC else 0.0, KITE_FRAC * w.eff_range(u))
                     and w.eff_range(x) < 5.0]
            period = 1.0 / max(0.1, w.eff_attack_speed(u))
            if close and u.cd > 0.5 * period:
                c = min(close, key=lambda x: (round(_d(x.pos, u.pos), 4), x.sym))
                back = self._retreat_point(u)
                dx, dy = u.pos[0] - c.pos[0], u.pos[1] - c.pos[1]
                L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
                bx, by = back[0] - u.pos[0], back[1] - u.pos[1]
                B = max(1e-9, (bx * bx + by * by) ** 0.5)
                vx, vy = dx / L + 0.5 * bx / B, dy / L + 0.5 * by / B
                V = max(1e-9, (vx * vx + vy * vy) ** 0.5)
                self._goto(u, (round(u.pos[0] + vx / V * KITE_STEP, 3), round(u.pos[1] + vy / V * KITE_STEP, 3)))
                st["kites"] = st.get("kites", 0) + 1
                self._fight_casts(u, tgt, foes, others, f)
                return True
        if role in BACK_ROLES and _d(tgt.pos, u.pos) > w.eff_range(u) + 2.0:
            fronts = [m for m in mine if getattr(m, "role", None) in FRONT_ROLES]
            if fronts and min(_d(m.pos, tgt.pos) for m in fronts) > _d(u.pos, tgt.pos) - 1.0:
                self._goto(u, self._behind(u, fronts, tgt))      # don't walk in ahead of its front line
                self._fight_casts(u, tgt, foes, others, f)
                return True
        if u.mode != "attack" or u.target != tgt.uid:
            w.order_attack(u.uid, tgt.uid)
        self._fight_casts(u, tgt, foes, others, f)
        return True

    def _fight_casts(self, u, tgt, foes, mates, f):
        """6c-3: abilities used for their jobs. A team in dump_teams uses everything as soon as it's ready (the
        6c-2 way; kept for the proof test)."""
        if u.team in getattr(self, "dump_teams", ()):
            if getattr(u, "role", None) == "Support" and any(m.hp < SUPPORT_HELP * m.max_hp and _d(m.pos, u.pos) <= 12.0
                                           for m in mates):
                self._cast_at(u, tgt, ("rally", "pulse", "self_barrier", "self_buff"))
            self._cast_at(u, tgt, FIGHT_KINDS)
            for e in sorted((x for x in foes if x is not tgt and _d(x.pos, u.pos) <= 9.0),
                            key=lambda x: (round(_d(x.pos, u.pos), 4), x.sym)):
                if getattr(u, "cast", None):
                    break
                self._cast_at(u, e, FIGHT_KINDS)
            return
        self.use_abilities(u, tgt, foes, mates, f)
        self.phase_attack(u, foes, f)                        # Seira's Phase Shot as an attack (1.3)

    def _behind(self, u, fronts, tgt):
        """Behind its nearest front-liner on the side away from the target, at the edge of its own range (but at
        least BACK_GAP behind the front-liner), so one area hit on the front does not catch it too."""
        f = min(fronts, key=lambda m: (round(_d(m.pos, u.pos), 4), m.sym))
        dx, dy = f.pos[0] - tgt.pos[0], f.pos[1] - tgt.pos[1]
        L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
        want = max(L + BACK_GAP, self.w.eff_range(u) - 1.0)
        return (round(tgt.pos[0] + dx / L * want, 3), round(tgt.pos[1] + dy / L * want, 3))

    def lets_go(self, u, tgt, f):
        """O2_LET_GO: the target got away (out of reach, LET_CHASE m gone) and the group can't burst it down."""
        w = self.w
        if not LET_GO or w.t < LANE_PHASE or _d(tgt.pos, f["start"]) <= LET_CHASE or \
                _d(tgt.pos, u.pos) <= w.eff_range(u) + 1.0:
            return False
        near = [x for x in w.units.values() if x.kind == "hero" and x.team == u.team and x.alive and
                _d(x.pos, tgt.pos) <= FIGHT_RADIUS]
        return sum(self._burst(x, tgt, reach_only=True) for x in near) < self._ehp(tgt)

    def _retreat_point(self, u):
        """Back toward the nearest live structure of its own team (5 m on its base side), or its base."""
        w = self.w
        own = [s for s in w.units.values() if s.kind == "structure" and s.alive and s.team == u.team]
        if not own:
            return u.base
        s = min(own, key=lambda s: (round(_d(s.pos, u.pos), 4), s.sym))
        dx, dy = u.base[0] - s.pos[0], u.base[1] - s.pos[1]
        L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
        return (round(s.pos[0] + dx / L * 5.0, 3), round(s.pos[1] + dy / L * 5.0, 3))
