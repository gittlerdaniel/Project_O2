"""Phase 6b: the team plan (objective calls, the contest check) and the jungler. A mixin used by Brain.

Team plan, every 2 s, for each team, using only what that team sees (enemies it can't see count where they
were last seen):
  * Basilisk dens (6:00): each side-lane pair takes the den on its own team's half of the river; mid and
    the jungler take the centre den (Dan, Dec 9).
  * Tithe (12, 18, 24 min): the one or two nearest Heroes.
  * Manticore (14:00, then 6-10 min after it falls): the whole team.
  * Tarrasque (22:00): the whole team.
  Precedence when one Hero is wanted twice: Tarrasque, Manticore, Tithe, Basilisks.

Contest check (Phase 6 plan, numbers PLACEHOLDERS): each side's strength at the objective is the sum, over its
living Heroes that can walk there within 15 s, of effective health x damage per second. At 90% or more of the
enemy's strength the team goes; under 75% it concedes (keeps laning; the jungler takes camps on the far side);
in between it waits nearby and checks again every 2 s (Dan, Dec 9).
A monster is also checked for whether the group can kill it: the group's damage per second must kill it within
60 s, and the damage the monster deals in that time must be at most half the group's effective health
(PLACEHOLDERS). On a monster the Hero with the most effective health hits first, so the monster turns on it.

Jungler (Phase 6 plan): buys Hunter's Knife first; clears its own camps nearest-first as they come up, using its
abilities; recalls under 35% health; ganks an enemy laner that is under 50% health or past the river when an
allied laner is within 15 m of it; invades enemy camps when the enemy jungler was last seen on the far side.
Laners take the small camp beside their lane when no enemy trooper is near and no enemy Hero is close.
"""
import os
from .kits import stat
from .world import BASILISK, TITHE, MANTICORE, TARRASQUE, DT

PLAN_EVERY = 2.0
LANE_PHASE_T = 14 * 60       # = siege.LANE_PHASE (no import cycle)
REACH_TIME = 15.0            # s: Heroes that can get there in this time count toward a side's strength
GO_AT, CONCEDE_UNDER = 0.90, 0.75
KILL_TIME, KILL_HP_SHARE = 60.0, 0.5
# Jungle downtime (Dan, Dec 15): when the jungler's next camp is still a while off, it uses the time instead of waiting
# at the camp. "B" = objective set-up, then reset, then gank hover (Dan's lean); "A" = reset first; "0" = off (old).
JG_DOWNTIME = os.environ.get("O2_JG_DOWNTIME", "0")
JG_CAMPS = os.environ.get("O2_JG_CAMPS", "0").replace("0", "")   # Dan, Dec 15: "A" laners keep their small camps,
                                                                 # "B" soonest-start camp choice, "AB" both
DOWNTIME_FROM = 120.0        # s: not before the first camps spawn (2:00): the opening clear comes first
DOWNTIME_AT = 20.0           # s: the next camp spawns more than this after the jungler could get there = downtime
DOWNTIME_OBJ = 45.0          # s: an objective appearing within this goes to its staging spot to wait
DOWNTIME_RESET_HP = 0.70     # under this share of health a jungler in downtime recalls
HOVER_NEAR = 25.0            # m: enemy Heroes this close to one of our laners count for that lane's hover score
HOVER_BACK = 18.0            # m: the hover spot sits this far back from our laner along the jungler's path to it
ARRIVE_EARLY = 5.0           # s: be there this long before an objective appears
JUNGLE_LOW = 0.35
GANK_HP = 0.50
GANK_HELP = 15.0             # m: an allied laner this close to the target makes a gank worth it
GANK_RANGE = 50.0            # m: how far the jungler will travel for a gank
GANK_RANGE_LOW = 70.0        # m: ...or this far for a target under GANK_LOW_HP (Dan, Dec 14: C)
GANK_LOW_HP = 0.30
GANK_FIGHTING = 3.0          # s: our laner hit the target this recently = a fight already on (Dan, Dec 14: A)
GANK_COMMIT = 8.0            # s: once started, the jungler keeps at a gank this long at most (Dan, Dec 14; PICK)
GANK_LEASH = 60.0            # m: ...unless the target gets this far away (PICK)
GANK_LOST = 2.0              # s: ...or is out of sight this long (PICK)
GANK_FOLLOW = 25.0           # m: a laner this close to its jungler's gank target joins in (Dan, Dec 14; PICK)
GANK_CASTS = ("cone_strike", "stance", "kick", "launch", "bolt", "orb", "net", "strike", "dot", "hook", "appraise",
              "heckle", "mark", "chain", "fireball", "sweep", "empower", "salvo", "cask", "pierce_line", "band",
              "ink_blot", "barbed_bolt", "curse", "ball", "stars", "rot", "proof", "kindle", "roar", "thunderclap",
              "shove", "magnet", "cage",
              "skip_stone", "hogtie", "ricochet", "minds_eye", "scatter", "crescent")   # phase 3 (Dec 15; were missing)
INVADE_MEMORY = 30.0         # s: how recent the enemy jungler sighting must be
LANER_CAMP = 45.0            # m: a laner takes an own small camp this close to it
STAGE_RADIUS = 8
PULL_STUCK = 15.0              # s (Dec 15, B): the puller waits this long at the staging spot at most, then pulls anyway
STANDOFF = 20.0                # s a contested objective stand-off lasts before the team with priority starts it (Dan, Dec 9)
PRIORITY_AT = 1.0              # strength at the objective that gives a team priority after a stand-off
STANDOFF_LEAVE = 0.9           # under this after a stand-off, a team leaves
MUST_CONTEST = os.environ.get("O2_MUST_CONTEST", "1") not in ("", "0")   # Dan, Dec 12: no free Tarrasque / Manticore
BEHIND_SOULS = float(os.environ.get("O2_BEHIND_SOULS", "0.85"))             # Manticore: a team down 15%+ on souls may let it go (Claude's pick of "down a decent amount")
BEHIND_ALIVE = int(os.environ.get("O2_BEHIND_ALIVE", "2"))                # ... or with 2+ fewer Heroes alive
AWARE = os.environ.get("O2_AWARE", "") not in ("", "0")   # Dec 12 test: Manticore contests need awareness
AWARE_SETUP, AWARE_SEE, AWARE_NEAR = 45.0, 30.0, 60.0          # s before spawn / m (Claude's picks)
MUST_LOCK = os.environ.get("O2_MUST_LOCK", "1") not in ("", "0")   # standard (Dan, Dec 12, "for now"): a Manticore contest, once on, holds
MUST_STAKES = {"tarrasque": 0.5, "manticore": float(os.environ.get("O2_BEH_STAKE", "0.7"))}   # strength a team fights at once it must contest (Claude's picks)
STAKES = {"tarrasque": 0.85, "manticore": 0.95, "den": 1.0, "tithe": 1.0}   # strength a team fights at to stop the enemy taking it.0           # m: a group gathers this close to the staging spot before the toughest Hero pulls


def _d(a, b):
    from .brain import dist
    return dist(a, b)


class TeamPlanMixin:
    # ---------------- strength ----------------
    def _ehp(self, h):
        w = self.w
        hp = h.hp + sum(b[0] for b in h.barriers if b[1] > w.t)
        keep = 1 - (w.resist(h, "ad") + w.resist(h, "sd")) / 2
        return hp / max(0.05, keep)

    def _dps(self, h):
        w = self.w
        d = h.damage * w.eff_attack_speed(h)
        for i in range(len(h.ab or [])):
            from .brain import NO_DMG_KINDS
            if h.ab[i]["unlocked"] and h.kit[i]["kind"] not in NO_DMG_KINDS:
                cd = stat(h.kit[i], "cd", h.ab[i]["tier"]) * (1 - w.cdr(h))
                d += self._ab_damage(h, i) / max(1.0, cd)
        return d

    def _where(self, team, h):
        """Where `team` thinks Hero h is: its real spot if seen (or its own), else where it was last seen."""
        w = self.w
        if h.team == team or w.sees(team, h):
            return h.pos
        seen = w.last_seen[team].get(h.uid)
        return seen[0] if seen else h.base

    def strength(self, team, side, pos):
        """Strength of `side` at pos, as `team` sees it."""
        w = self.w
        tot = 0.0
        for h in w.units.values():
            if h.kind != "hero" or h.team != side or not h.alive:
                continue
            if _d(self._where(team, h), pos) / max(1.0, w.eff_speed(h)) <= REACH_TIME:
                tot += self._ehp(h) * self._dps(h)
        return tot

    def can_kill(self, heroes, hp, dps, kind=None):
        tdps = sum(self._dps(h) for h in heroes)
        if kind == "tarrasque":                            # the Tarrasque's resist depends on the headcount
            tdps *= 1 - TARRASQUE["resist"].get(len(heroes), TARRASQUE["resist_else"])
        if tdps <= 0:
            return False
        ttk = hp / tdps
        return ttk <= KILL_TIME and dps * ttk <= KILL_HP_SHARE * sum(self._ehp(h) for h in heroes)

    # ---------------- objectives ----------------
    def objectives(self):
        """Every objective with where it is, whether it is up, and when it appears next (None if never)."""
        w, out = self.w, []
        for dn in w.dens:
            u = w.units.get(dn["uid"]) if dn["uid"] is not None else None
            up = u is not None and u.alive
            nxt = None if dn["spawned"] or w.t >= BASILISK["end"] else BASILISK["spawn"]
            out.append({"key": dn["id"], "kind": "den", "pos": dn["pos"], "up": up, "at": nxt, "unit": u,
                        "hp": BASILISK["hp"], "mdps": BASILISK["dps"]})
        k = w.tithe["spawned"]
        out.append({"key": "tithe", "kind": "tithe", "pos": w.map.objectives["tithe"], "up": w.tithe["up"],
                    "at": TITHE["times"][k] if k < len(TITHE["times"]) else None, "unit": None})
        b = w.manticore
        bu = w.units.get(b["uid"]) if b["uid"] is not None else None
        out.append({"key": "manticore", "kind": "manticore", "pos": w.map.objectives["manticore"],
                    "up": bu is not None and bu.alive, "at": b["next"], "unit": bu, "hp": MANTICORE["hp"],
                    "mdps": MANTICORE["dps"]})
        a = w.tarrasque
        au = w.units.get(a["uid"]) if a["uid"] is not None else None
        out.append({"key": "tarrasque", "kind": "tarrasque", "pos": w.map.objectives["centre"],
                    "up": au is not None and au.alive, "at": None if a["spawned"] else TARRASQUE["spawn"],
                    "unit": au, "hp": TARRASQUE["hp"], "mdps": TARRASQUE["dps"]})
        return out

    def _own_half(self, team, p):
        return p[1] < self.w.map.river_y if team == "A" else p[1] > self.w.map.river_y

    def _lane_by_x(self, team, x):
        """Which of `team`'s lanes (named as it sees them) runs nearest to x."""
        paths = self.w.map.lane_paths[team]
        return min(paths, key=lambda ln: (abs(paths[ln][0][0] - x), ln))

    def _team(self, team):
        return [self.w.units[u] for u in self.lanes if self.w.units[u].team == team]

    def _soon(self, ob, heroes):
        """Is it time to head there? Up now, or appearing before the slowest Hero could arrive (+5 s)."""
        if ob["up"]:
            return True
        if ob["at"] is None:
            return False
        w = self.w
        travel = max([_d(h.pos, ob["pos"]) * 1.3 / max(1.0, w.eff_speed(h)) for h in heroes] or [0.0])
        return ob["at"] - w.t <= travel + ARRIVE_EARLY

    def must_contest(self, team, kind):
        """Dan, Dec 12: the Tarrasque is never given up; the Manticore is contested unless the team is down a decent
        amount (15%+ souls or 2+ fewer Heroes alive) or its base is open (both Batteries down)."""
        if not MUST_CONTEST or kind not in ("tarrasque", "manticore"):
            return False
        w = self.w
        lock = getattr(self, "must_lock", {})
        if MUST_LOCK and kind == "manticore" and lock.get(team) is not None:
            # (Dec 12) once a team has committed to contest this Manticore it sees it through, unless it falls 3+
            # Heroes behind: no flip-flopping between going and giving up every 2 s
            b = w.manticore
            if lock[team] == b["uid"] and b["uid"] is not None:
                al = lambda tm: sum(1 for h in w.units.values() if h.kind == "hero" and h.team == tm and h.alive)
                foe = "B" if team == "A" else "A"
                if al(team) > 0 and al(foe) - al(team) < BEHIND_ALIVE + 1:
                    return True
            lock[team] = None
        ok = self._must_now(team, kind)
        if ok and kind == "manticore" and AWARE and not self._aware_of_manticore(team):
            ok = False
        if ok and kind == "manticore" and w.manticore["uid"] is not None:
            self.must_lock = lock
            lock[team] = w.manticore["uid"]
        return ok

    def _aware_of_manticore(self, team):
        """Dan, Dec 12 ("if you are aware of the Manticore and you can contest it"): before it spawns both teams
        know the timer (setting up from AWARE_SETUP s before); once up, a team knows it is being taken only if it
        sees an enemy Hero within AWARE_SEE m of it, sees the Manticore hurt, or has a Hero within AWARE_NEAR m."""
        w = self.w
        b = w.manticore
        p = w.map.objectives["manticore"]
        if b["uid"] is None:
            return b["next"] is not None and b["next"] - w.t <= AWARE_SETUP
        m = w.units.get(b["uid"])
        if m is None or not m.alive:
            return False
        if any(h.kind == "hero" and h.team == team and h.alive and _d(h.pos, p) <= AWARE_NEAR for h in w.units.values()):
            return True
        if w.sees(team, m) and m.hp < m.max_hp - 1e-6:
            return True
        return any(h.kind == "hero" and h.team != team and h.alive and _d(h.pos, p) <= AWARE_SEE and w.sees(team, h)
                   for h in w.units.values())

    def _must_now(self, team, kind):
        w = self.w
        alive = lambda tm: sum(1 for h in w.units.values() if h.kind == "hero" and h.team == tm and h.alive)
        foe = "B" if team == "A" else "A"
        if alive(team) == 0:
            return False
        if kind == "tarrasque":
            return True
        if self._lead(team) < BEHIND_SOULS or alive(foe) - alive(team) >= BEHIND_ALIVE:
            return False
        if not any(s.alive for s in w.structs if s.team == team and s.skind == "battery"):
            return False
        return True

    def plan_team(self, team):
        """Decide this team's calls. Returns {objective key: {"call", "heroes", "ratio"}} and sets tasks."""
        w = self.w
        foe = "B" if team == "A" else "A"
        mine = [h for h in self._team(team) if h.alive]
        calls, taken = {}, set()
        prev = self.calls_seen.get(team, {})

        def decide(ob, group):
            must = self.must_contest(team, ob["kind"])
            if must:                                    # Dan, Dec 12: the whole team goes; never conceded
                ours, theirs = self.strength(team, team, ob["pos"]), self.strength(team, foe, ob["pos"])
                ratio = ours / theirs if theirs > 0 else float("inf")
                ok = not ob.get("hp") or self.can_kill(group, ob["unit"].hp if ob["unit"] else ob["hp"], ob["mdps"],
                                                       ob["kind"])
                call = "go" if ok and ratio >= GO_AT else "wait"
                calls[ob["key"]] = {"call": call, "heroes": [h.uid for h in group], "ratio": round(min(ratio, 99), 2),
                                    "kind": ob["kind"], "pos": ob["pos"], "up": ob["up"], "must": True}
                taken.update(h.uid for h in group)
                return
            if self.conceded.get((team, ob["key"]), -1.0) > w.t:
                calls[ob["key"]] = {"call": "concede", "heroes": [h.uid for h in group], "ratio": 0.0,
                                    "kind": ob["kind"], "pos": ob["pos"], "up": ob["up"]}
                return
            ours, theirs = self.strength(team, team, ob["pos"]), self.strength(team, foe, ob["pos"])
            ratio = ours / theirs if theirs > 0 else float("inf")
            if ob.get("hp") and not self.can_kill(group, ob["unit"].hp if ob["unit"] else ob["hp"], ob["mdps"],
                                                  ob["kind"]):
                call = "concede"                        # can't kill it yet
            elif ratio >= GO_AT or (prev.get(ob["key"]) == "go" and ratio >= CONCEDE_UNDER):
                call = "go"                             # once committed, a team stays until it drops under 75%
            elif ratio < CONCEDE_UNDER:
                call = "concede"
            else:
                call = "wait"
            calls[ob["key"]] = {"call": call, "heroes": [h.uid for h in group], "ratio": round(min(ratio, 99), 2),
                                "kind": ob["kind"], "pos": ob["pos"], "up": ob["up"]}
            if call in ("go", "wait"):
                taken.update(h.uid for h in group)

        obs = {o["key"]: o for o in self.objectives()}
        for key in ("tarrasque", "manticore"):
            ob = obs[key]
            group = [h for h in mine if h.uid not in taken]
            if key == "manticore" and not (self.must_contest(team, "manticore") and w.t >= LANE_PHASE_T):
                from .brain import FARM_FIRST_NEAR
                group = [h for h in group if self.joins_team_plays(h) or _d(h.pos, ob["pos"]) <= FARM_FIRST_NEAR]
            if group and self._soon(ob, group):
                decide(ob, group)
        ob = obs["tithe"]
        free = [h for h in mine if h.uid not in taken and self.lanes[h.uid] != "jungle" and
                (self.joins_team_plays(h) or self.good_wave(h) or self.state[h.uid].get("den_go") == "tithe")]
        if free and self._soon(ob, free):
            free.sort(key=lambda h: (_d(h.pos, ob["pos"]), h.sym))
            decide(ob, free[:2])
        # Basilisks (Dan, Dec 9: the original plan): each side-lane pair takes the den on its own team's half
        # of the river; mid and the jungler take the centre den
        for o in sorted((o for o in obs.values() if o["kind"] == "den"), key=lambda o: o["key"]):
            if not (o["up"] or o["at"] is not None):
                continue
            centre = abs(o["pos"][0] - w.map.W / 2) < 1.0
            if centre:
                group = [h for h in mine if h.uid not in taken and self.lanes[h.uid] in ("mid", "jungle")]
            elif self._own_half(team, o["pos"]):
                lane = self._lane_by_x(team, o["pos"][0])
                group = [h for h in mine if h.uid not in taken and self.lanes[h.uid] == lane]
            else:
                continue                                 # the enemy team's den
            # Dan, Dec 11: a farm-first laner rotates for its den when its wave state is good; once it has gone,
            # it sees the den through
            group = [h for h in group if self.joins_team_plays(h) or self.good_wave(h) or
                     (self.state[h.uid].get("den_go") == o["key"])]
            if group and self._soon(o, group):
                decide(o, group)
        self.plan[team] = calls
        # tasks for each Hero
        for h in self._team(team):
            self.state[h.uid]["task"] = None
        for key, c in calls.items():
            if c["call"] in ("go", "wait"):
                for uid in c["heroes"]:
                    if c["call"] == "wait" and c["kind"] in ("den", "tithe") and not self.joins_team_plays(w.units[uid]):
                        continue                       # a farm-first laner doesn't stand off at a den (Dec 11)
                    self.state[uid]["task"] = dict(c, key=key)
        for h in self._team(team):                     # remember a den rotation until that den call ends
            t = self.state[h.uid].get("task")
            self.state[h.uid]["den_go"] = t["key"] if t and t.get("kind") in ("den", "tithe") and \
                t.get("call") == "go" else None
        prev = self.calls_seen.get(team, {})
        for key, c in calls.items():
            if prev.get(key) != c["call"]:
                w.event("team_call", team=team, objective=key, call=c["call"], ratio=c["ratio"],
                        heroes=[w.units[u].name for u in c["heroes"]], up=c["up"])
        self.calls_seen[team] = {k: c["call"] for k, c in calls.items()}
        return calls

    # ---------------- doing a task ----------------
    def do_task(self, u, task):
        """Go to the objective; wait nearby on 'wait'; on a monster the toughest Hero hits first."""
        w, st = self.w, self.state[u.uid]
        pos = task["pos"]
        back = 4.0 if getattr(u, "role", None) in ("Caster", "Marksman", "Support") else 0.0   # line up (6c-2)
        foe_side = (pos[0], pos[1] - 12.0 - back) if u.team == "A" else (pos[0], pos[1] + 12.0 + back)
        if task["call"] != "go" or (task.get("kind") in ("manticore", "tarrasque", "den") and
                                    self.contested(u.team, pos)):
            self.__dict__.setdefault("pull_state", {}).setdefault(u.team, {}).pop(task.get("key"), None)   # Dec 15
        if task["call"] == "wait":
            self._goto(u, foe_side)
            self._standoff_poke(u, pos)
            return
        if task["kind"] == "tithe":
            group = [w.units[x] for x in task["heroes"] if w.units[x].alive]
            taker = min(group, key=lambda h: (_d(h.pos, pos), h.sym)) if group else u
            self._goto(u, pos if taker is u else foe_side)
            return
        ob = next((o for o in self.objectives() if o["key"] == task["key"]), None)
        m = ob["unit"] if ob else None
        so = self.standoff.setdefault(u.team, {})
        theirs = m is not None and m.aggro is not None and self.w.units.get(m.aggro) is not None and \
            self.w.units[m.aggro].team != u.team
        if self.contested(u.team, pos) and not (m is not None and m.aggro is not None and
                                                self.w.units.get(m.aggro) is not None and
                                                self.w.units[m.aggro].team == u.team and m.hp < 0.25 * m.max_hp):
            # fight first, take after (unless it's nearly dead); a stand-off ends after STANDOFF s (Dan, Dec 9)
            start = so.setdefault(task["key"], w.t)
            ratio = task.get("ratio", 1.0)
            if task.get("must"):
                pass                                     # must contest (Dan, Dec 12): no leaving
            elif theirs and ratio < STAKES.get(task["kind"], 1.0):
                self._concede(u.team, task, "enemy took it and we can't stop it")
                return
            if w.t - start >= STANDOFF and m is not None and m.alive:
                if ratio < STANDOFF_LEAVE and not task.get("must"):
                    self._concede(u.team, task, "stand-off lost")
                    return
                if ratio >= PRIORITY_AT:
                    if not so.get(("started", task["key"])):
                        so[("started", task["key"])] = True
                        w.event("standoff_start", team=u.team, objective=task["key"], secs=round(w.t - start, 1),
                                ratio=ratio)
                    contested_go = True
                else:
                    contested_go = False
            else:
                contested_go = False
            if not contested_go:
                self._goto(u, foe_side)
                self._standoff_poke(u, pos)
                return
        else:
            so.pop(task["key"], None)
            so.pop(("started", task["key"]), None)
        if m is None or not m.alive:
            self._goto(u, foe_side)                      # be there when it appears
            return
        group = [w.units[x] for x in task["heroes"] if w.units[x].alive]
        tank = max(group, key=lambda h: (round(self._ehp(h), 3), h.sym)) if group else u
        aggro = w.units.get(m.aggro) if m.aggro is not None else None
        engaged = aggro is not None and aggro.team == u.team
        # Dec 15 (seed 46s, 13 min stuck): the puller walking in to reach the monster left the staging radius, which
        # cancelled the pull every second. (A) once the group has gathered, the pull is locked in for this monster;
        # (B) safety net: the puller has waited PULL_STUCK s at the staging spot without the monster on us: pull anyway.
        ps = self.__dict__.setdefault("pull_state", {}).setdefault(u.team, {})
        rec = ps.get(task["key"])
        if rec is None or rec["uid"] != m.uid:
            rec = ps[task["key"]] = {"uid": m.uid, "arrived": None, "locked": False}
        if not any(_d(h.pos, foe_side) > STAGE_RADIUS for h in group):
            rec["locked"] = True
        tback = 4.0 if getattr(tank, "role", None) in ("Caster", "Marksman", "Support") else 0.0
        tank_spot = (pos[0], pos[1] - 12.0 - tback) if u.team == "A" else (pos[0], pos[1] + 12.0 + tback)
        if rec["arrived"] is None and _d(tank.pos, tank_spot) <= STAGE_RADIUS:
            rec["arrived"] = w.t
        stuck = rec["arrived"] is not None and w.t - rec["arrived"] >= PULL_STUCK
        if not engaged and not self.standoff.get(u.team, {}).get(("started", task["key"])) and \
                not rec["locked"] and not stuck:
            self._goto(u, foe_side)                      # gather: the whole group reaches the staging spot first
            return
        if engaged or tank is u:                 # the toughest Hero pulls; once it's on any of us, everyone hits
            if u.mode != "attack" or u.target != m.uid:
                w.order_attack(u.uid, m.uid)
            self._cast_at(u, m, ("bolt", "orb", "net", "chill_cone", "drain_cone", "spray", "cone_strike",
                                 "aura", "spin", "self_bomb", "pulse", "slam", "self_barrier", "self_buff",
                                 "reflect_barrier", "stance", "rally", "fireball", "chain", "sweep", "dot",
                                 "ground_zone", "empower", "ward"))
        else:
            self._goto(u, foe_side)

    def _concede(self, team, task, why):
        """The team leaves this objective for 30 s (the plan won't call it meanwhile)."""
        w = self.w
        if self.conceded.get((team, task["key"]), -1.0) <= w.t:
            w.event("standoff_leave", team=team, objective=task["key"], why=why, ratio=task.get("ratio"))
        self.conceded[(team, task["key"])] = w.t + 30.0
        for uid in task["heroes"]:
            if uid in self.state:
                self.state[uid]["task"] = None
        self.standoff.get(team, {}).pop(task["key"], None)

    def _standoff_poke(self, u, pos):
        """Waiting at a contested objective: poke an enemy in range when it is safe to (not inside its threat)."""
        from .brain import POKE_KINDS
        foes = [f for f in self._visible_enemies(u, "hero", 30.0) if _d(f.pos, pos) <= 30.0]
        if not foes:
            return False
        f = min(foes, key=lambda x: (round(_d(x.pos, u.pos), 4), x.sym))
        if _d(f.pos, u.pos) < self._threat_range(f):
            return False
        if self._cast_at(u, f, POKE_KINDS):
            self.stats[u.uid]["pokes"] += 1
            return True
        return False

    # ---------------- jungler ----------------
    def _own_camps(self, team):
        return [c for c in self.w.camps if c["team"] == team]

    def decide_jungle(self, u):
        w, st = self.w, self.state[u.uid]
        if w.at_shop(u) == "base":
            self.shop(u)
        foes = self._visible_enemies(u, "hero", 40.0)
        threats, deadly = self._danger(u, foes)
        if st.get("task"):
            deadly = False          # on a team task the team's contest check has already weighed the enemy
        hp = u.hp / u.max_hp
        if hp < JUNGLE_LOW or deadly:
            if not threats and w.at_shop(u) != "base" and self._can_recall(u):
                if w.order_recall(u.uid):
                    self.stats[u.uid]["recalls_low"] += 1
                    return
            if hp < JUNGLE_LOW or deadly:
                self._goto(u, u.base)
                return
        f = st.get("fight")                              # its group's fight call first (6c-1, 6c-2)
        if f and (f["call"] == "retreat" or hp >= JUNGLE_LOW) and self.fight_act(u):
            return
        if st.get("task"):
            return self.do_task(u, st["task"])
        if st.get("roam") and hp >= JUNGLE_LOW and self.roam_act(u):   # Dan, Dec 14 (C): to a fight elsewhere
            return
        # gank: Dan, Dec 14 - once started, the jungler commits (up to GANK_COMMIT s) instead of re-checking the
        # entry conditions every half second
        tgt = self.gank_committed(u)
        if tgt is None:
            tgt = self._gank_target(u)
            if tgt is not None:
                st["gank"] = {"to": tgt.uid, "start": w.t, "until": w.t + GANK_COMMIT, "seen": w.t}
        if tgt is not None:
            if st["gank"]["start"] == w.t and (u.mode != "attack" or u.target != tgt.uid):
                self.stats[u.uid]["ganks"] += 1
                w.event("gank", name=u.name, team=u.team, at=tgt.name, uid=u.uid, at_uid=tgt.uid)
            if _d(u.pos, tgt.pos) > 20.0 and hp >= 0.50 and self.jungle_fly(u, tgt.pos, tgt.uid):
                return                                   # Nia: Night Flight instead of the walk (Dan, Dec 15)
            if u.mode != "attack" or u.target != tgt.uid:
                w.order_attack(u.uid, tgt.uid)
            self._cast_at(u, tgt, GANK_CASTS)
            return
        # keep clearing a camp already started
        if u.mode == "camp" and w._group(u.goal):
            self._camp_casts(u)
            return
        cost = self._next_cost(u)                        # Dec 10 shop recall, for junglers too (Dec 11):
        if cost is not None and u.souls >= cost and not threats and self._can_recall(u) and \
                w.at_shop(u) != "base" and w.order_recall(u.uid):    # between camps, it goes back to buy
            self.stats[u.uid]["recalls_shop"] = self.stats[u.uid].get("recalls_shop", 0) + 1
            w.event("recall_why", name=u.name, team=u.team, why="shop", wave_pushed=False)
            return
        camp = self._pick_camp(u)
        if JG_DOWNTIME not in ("", "0") and self._jungle_downtime(u, camp, threats):
            return
        if camp is None:
            return
        if _d(u.pos, camp["pos"]) > 6.0:
            from .jobs import NIA_HOP, NIA_HOPS
            if NIA_HOPS and _d(u.pos, camp["pos"]) > NIA_HOP and camp["team"] == u.team and w._group(camp["id"]) \
                    and self.jungle_fly(u, camp["pos"], why="Hop"):
                return                                   # Nia's camp hop instead of the walk (Dan, Dec 15)
            self._goto(u, camp["pos"])
        else:
            w.order_clear_camp(u.uid, camp["id"])
            self._camp_casts(u)

    def _jungle_downtime(self, u, camp, threats):
        """Dan, Dec 15: "a jungler never sits waiting for camps". With nothing up to clear soon, it sets up for an
        objective that is about to appear, resets (recall) when hurt, or hovers by the most gankable lane, where the
        gank rules above fire from much closer. Returns True when it gave an order."""
        w, st = self.w, self.state[u.uid]
        if w.t < DOWNTIME_FROM:
            return False
        if camp is not None:
            if w._group(camp["id"]) or camp.get("next") is None:
                return False                             # a camp is up: farm it
            travel = _d(u.pos, camp["pos"]) * 1.3 / max(1.0, w.eff_speed(u))
            if camp["next"] - w.t <= travel + DOWNTIME_AT:
                return False                             # it will be up by the time we get there: go
        order = ("obj", "reset", "hover") if JG_DOWNTIME == "B" else ("reset", "obj", "hover")
        for what in order:
            if what == "obj" and self._downtime_objective(u):
                return self._downtime_count(u, "obj")
            if what == "reset" and u.hp < DOWNTIME_RESET_HP * u.max_hp and not threats and \
                    w.at_shop(u) != "base" and self._can_recall(u):
                if w.order_recall(u.uid):
                    self.stats[u.uid]["recalls_low"] += 1
                    w.event("recall_why", name=u.name, team=u.team, why="downtime", wave_pushed=False)
                    return self._downtime_count(u, "reset")
            if what == "hover" and self._downtime_hover(u):
                return self._downtime_count(u, "hover")
        return False

    def _downtime_count(self, u, what):
        s = self.stats[u.uid].setdefault("downtime", {"obj": 0.0, "reset": 0, "hover": 0.0, "_t": {}})
        if what == "reset":
            s["reset"] += 1
        else:                                            # seconds spent: time since its last decision, at most 0.5 s
            last = s["_t"].get(what)
            s[what] = round(s[what] + (min(0.5, self.w.t - last) if last is not None else 0.5), 1)
            s["_t"][what] = self.w.t
        return True

    def _downtime_objective(self, u):
        """The Manticore, the Tarrasque or the centre Basilisk den appears within DOWNTIME_OBJ s: wait at its
        staging spot (our side of it)."""
        w = self.w
        for ob in self.objectives():
            if ob["kind"] not in ("manticore", "tarrasque", "den") or ob["up"] or ob["at"] is None:
                continue
            if ob["kind"] == "den" and abs(ob["pos"][0] - w.map.W / 2) >= 1.0:
                continue                                 # side dens belong to the side-lane pairs
            if ob["kind"] == "manticore" and not self.must_contest(u.team, "manticore"):
                continue
            if 0.0 < ob["at"] - w.t <= DOWNTIME_OBJ:
                p = ob["pos"]
                spot = (p[0], p[1] - 12.0) if u.team == "A" else (p[0], p[1] + 12.0)
                self._goto(u, spot)
                return True
        return False

    def _downtime_hover(self, u):
        """Wait at the jungle edge by the lane that is most gankable now: an enemy laner low on health, our laner
        already trading with it, or it pushed past the river; nearer lanes win ties."""
        w = self.w
        best = None
        for uid, lane in self.lanes.items():
            a = w.units[uid]
            if a.team != u.team or lane == "jungle" or not a.alive or w.at_shop(a) == "base":
                continue
            score = 0.0
            for f in self._visible_enemies(a, "hero", HOVER_NEAR):
                score += 1.0 - f.hp / f.max_hp
                if f.hero_hits.get(a.uid, -1e9) >= w.t - GANK_FIGHTING or a.hero_hits.get(f.uid, -1e9) >= w.t - GANK_FIGHTING:
                    score += 0.5
                if self._own_half(u.team, f.pos):
                    score += 0.3
            if self._under_enemy_tower(u.team, a.pos):
                score -= 1.0                             # a gank under their tower won't fire anyway
            key = (-round(score - _d(u.pos, a.pos) / 200.0, 4), a.sym)    # best score first; ties by sym (mirrors)
            if best is None or key < best[0]:
                best = (key, a)
        if best is None:
            return False
        a = best[1]
        if _d(u.pos, a.pos) <= HOVER_BACK + 2.0:
            if u.mode not in ("hold", "idle"):
                w.order_hold(u.uid)
            return True
        path = w._path(u, u.pos, a.pos) or [a.pos]
        pts = [u.pos] + list(path)
        left = HOVER_BACK                                # walk back from the laner along the path
        spot = pts[-1]
        for i in range(len(pts) - 1, 0, -1):
            seg = _d(pts[i - 1], pts[i])
            if seg >= left:
                k = left / seg if seg else 0.0
                spot = (pts[i][0] + (pts[i - 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i - 1][1] - pts[i][1]) * k)
                break
            left -= seg
            spot = pts[i - 1]
        self._goto(u, spot)
        return True

    def _camp_casts(self, u):
        ms = self.w._group(u.goal)
        if ms and not getattr(u, "cast", None):
            m = min(ms, key=lambda x: (_d(u.pos, x.pos), x.sym))
            if _d(u.pos, m.pos) <= 8.0:
                self._cast_at(u, m, ("cone_strike", "stance", "bolt", "orb", "net", "chill_cone", "drain_cone",
                                     "spray", "aura", "spin", "self_bomb", "pulse", "slam", "self_barrier",
                                     "self_buff", "reflect_barrier", "rally", "dot", "sweep", "chain", "fireball",
                                     "ground_zone", "empower", "scatter"))
                if u.mode != "camp":
                    self.w.order_clear_camp(u.uid, u.goal)

    def _pick_camp(self, u):
        """Own camps that are up, nearest first; else an enemy camp on the far side from the enemy jungler."""
        w = self.w
        if JG_CAMPS:
            return self._pick_camp_v2(u)
        up = [c for c in self._own_camps(u.team) if w._group(c["id"])]
        inv = self._invade_camps(u)
        cands = up + inv
        if cands:
            return min(cands, key=lambda c: (round(_d(u.pos, c["pos"]), 4), c["id"]))
        waiting = [c for c in self._own_camps(u.team) if c["next"] is not None]
        if waiting:
            c = min(waiting, key=lambda c: (c["next"], c["id"]))
            return c
        return None

    def _pick_camp_v2(self, u):
        """Dan, Dec 15 (B): the camp it can start clearing soonest - walk time, plus any wait for a camp not up yet -
        own camps (up or coming back) and safe enemy ones that are up; ties go to the nearer. (A) a small camp an
        allied laner is clearing, or is nearer to and within LANER_CAMP of, is left to the laner. The choice is
        remembered so laners leave the jungler's target alone."""
        w, st = self.w, self.state[u.uid]
        speed = max(1.0, w.eff_speed(u))
        laners = [w.units[x] for x, ln in self.lanes.items() if ln != "jungle" and w.units[x].team == u.team
                  and w.units[x].alive]

        def laners_camp(c):
            if c["kind"] != "small" or c["team"] != u.team:
                return False
            d = _d(u.pos, c["pos"])
            return any((a.mode == "camp" and a.goal == c["id"]) or
                       (_d(a.pos, c["pos"]) <= LANER_CAMP and _d(a.pos, c["pos"]) < d) for a in laners)

        best = None
        cands = [(c, True) for c in self._invade_camps(u)] + \
                [(c, bool(w._group(c["id"]))) for c in self._own_camps(u.team)]
        for c, up in cands:
            if not up and c["next"] is None:
                continue
            if "A" in JG_CAMPS and laners_camp(c):
                continue
            d = _d(u.pos, c["pos"])
            if "B" in JG_CAMPS:
                start = max(d * 1.3 / speed, 0.0 if up else c["next"] - w.t)
                key = (round(start, 3), round(d, 4), c["id"])
            else:                                        # the old rule: nearest up camp, else the soonest back
                key = (0, round(d, 4), c["id"]) if up else (1, c["next"], c["id"])
            if best is None or key < best[0]:
                best = (key, c)
        st["camp_target"] = best[1]["id"] if best else None
        return best[1] if best else None

    def _enemy_jungler_seen(self, u):
        w = self.w
        for uid, ln in self.lanes.items():
            h = w.units[uid]
            if ln == "jungle" and h.team != u.team:
                seen = w.last_seen[u.team].get(uid)
                if w.sees(u.team, h):
                    return h.pos
                if seen and w.t - seen[1] <= INVADE_MEMORY:
                    return seen[0]
        return None

    def _invade_camps(self, u):
        w = self.w
        ej = self._enemy_jungler_seen(u)
        if ej is None:
            return []
        mid = w.map.W / 2
        out = []
        for c in w.camps:
            if c["team"] == u.team or not w._group(c["id"]):
                continue
            if (c["pos"][0] < mid) == (ej[0] < mid):
                continue                                 # same side as the enemy jungler
            if any(_d(f.pos, c["pos"]) <= 25.0 for f in self._visible_enemies(u, "hero", 80.0)):
                continue
            out.append(c)
        return out

    def gank_committed(self, u):
        """The target of the gank this jungler is committed to, or None once it is over: target dead, out of
        sight for GANK_LOST s, beyond GANK_LEASH, back under its own structure, or GANK_COMMIT s gone by."""
        w, st = self.w, self.state[u.uid]
        g = st.get("gank")
        if not g:
            return None
        t = w.units.get(g["to"])
        if t is not None and t.alive and w.sees(u.team, t):
            g["seen"] = w.t
        over = t is None or not t.alive or w.t > g["until"] or w.t - g["seen"] > GANK_LOST or \
            _d(u.pos, t.pos) > GANK_LEASH or self._under_enemy_tower(u.team, t.pos)
        if over:
            w.event("gank_end", name=u.name, team=u.team, at=t.name if t else None, after=round(w.t - g["start"], 1),
                    why="dead" if t is None or not t.alive else "time" if w.t > g["until"] else
                    "lost" if w.t - g["seen"] > GANK_LOST else "far" if _d(u.pos, t.pos) > GANK_LEASH else "tower")
            st["gank"] = None
            return None
        return t

    def gank_follow(self, u):
        """Dan, Dec 14: a laner follows up its jungler's gank - when an allied jungler is committed to a target
        within GANK_FOLLOW m of this laner (and not under the target's structure), it attacks that target too."""
        w = self.w
        for j in w.units.values():
            if j.kind != "hero" or j.team != u.team or j is u or not j.alive:
                continue
            g = self.state[j.uid].get("gank")
            t = w.units.get(g["to"]) if g else None
            if t is None or not t.alive or _d(u.pos, t.pos) > GANK_FOLLOW or self._under_enemy_tower(u.team, t.pos):
                continue
            if u.mode != "attack" or u.target != t.uid:
                w.order_attack(u.uid, t.uid)
                w.event("gank_follow", name=u.name, team=u.team, at=t.name)
            self._cast_at(u, t, GANK_CASTS)
            return True
        return False

    def _gank_target(self, u):
        w = self.w
        allies = [w.units[x] for x in self.lanes if w.units[x].team == u.team and w.units[x].alive
                  and self.lanes[x] != "jungle"]
        best = None
        for f in self._visible_enemies(u, "hero", GANK_RANGE_LOW):
            if self._under_enemy_tower(u.team, f.pos):
                continue
            # Dan, Dec 14 (gank target choice): walk up to 70 m for a target under 30%, 50 m otherwise (C); go when
            # the target is under 50%, or our laner is already fighting it (A); a healthy target on our half only
            # when it is slowed or held, or our laner is fighting it (B)
            if _d(u.pos, f.pos) > (GANK_RANGE_LOW if f.hp < GANK_LOW_HP * f.max_hp else GANK_RANGE):
                continue
            weak = f.hp < GANK_HP * f.max_hp
            fighting = any(f.hero_hits.get(a.uid, -1e9) >= w.t - GANK_FIGHTING for a in allies)
            held = bool(w._has(f, "slow") or w.stunned(f) or w._has(f, "root"))
            past = self._own_half(u.team, f.pos) and (held or fighting)
            helper = any(_d(a.pos, f.pos) <= GANK_HELP for a in allies)
            if (weak or fighting or past) and helper:
                key = (round(f.hp / f.max_hp, 4), f.sym)
                if best is None or key < best[0]:
                    best = (key, f)
        return best[1] if best else None

    # ---------------- laners: the small camp by their lane ----------------
    def laner_camp(self, u):
        """A laner takes its own small camp nearby when no enemy trooper is near and no enemy Hero is close."""
        w = self.w
        if u.mode == "camp" and w._group(u.goal):
            return True
        if self._visible_enemies(u, "trooper", 30.0) or self._visible_enemies(u, "hero", 30.0):
            return False
        taken = {self.state[x].get("camp_target") for x, ln in self.lanes.items()
                 if "A" in JG_CAMPS and ln == "jungle" and w.units[x].team == u.team}      # Dec 15 (A): the jungler's pick
        small = [c for c in self._own_camps(u.team) if c["kind"] == "small" and w._group(c["id"])
                 and _d(u.pos, c["pos"]) <= LANER_CAMP and c["id"] not in taken]
        if not small:
            return False
        c = min(small, key=lambda c: (round(_d(u.pos, c["pos"]), 4), c["id"]))
        if _d(u.pos, c["pos"]) > 6.0:
            self._goto(u, c["pos"])
        else:
            w.order_clear_camp(u.uid, c["id"])
        self.stats[u.uid]["laner_camps"] += 1
        return True
