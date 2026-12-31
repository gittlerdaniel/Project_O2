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
from .fights import CONTEST_NEAR
from .world import BASILISK, TITHE, MANTICORE, TARRASQUE, DT, STRUCT_RANGE

PLAN_EVERY = 2.0
LANE_PHASE_T = 14 * 60       # = siege.LANE_PHASE (no import cycle)
REACH_TIME = 15.0            # s: Heroes that can get there in this time count toward a side's strength
GO_AT, CONCEDE_UNDER = 0.90, 0.75
KILL_TIME, KILL_HP_SHARE = 60.0, 0.5
ARRIVE_EARLY = 5.0           # s: be there this long before an objective appears
JUNGLE_LOW = 0.35
GANK_HP = 0.50
GANK_HELP = 15.0             # m: an allied laner this close to the target makes a gank worth it
GANK_RANGE = 50.0            # m: how far the jungler will travel for a gank
GANK_RANGE_LOW = 70.0        # m: ...or this far for a target under GANK_LOW_HP (Dan, Dec 14: C)
GANK_LOW_HP = 0.30
GANK_FIGHTING = 3.0          # s: our laner hit the target this recently = a fight already on (Dan, Dec 14: A)
GANK_COMMIT = 8.0            # s: once started, the jungler keeps at a gank this long at most (Dan, Dec 14; PICK)
GANK_LEASH = 75.0            # m: ...unless the target gets this far away (PICK; Dan, Dec 21: was 60, under the 70 m low-HP reach, so those ganks ended as they started)
GANK_LOST = 2.0              # s: ...or is out of sight this long (PICK)
GANK_FOLLOW = 25.0           # m: a laner this close to its jungler's gank target joins in (Dan, Dec 14; PICK)
# Jungle cycle (Dan, Dec 21; his Dec 12 "the jungler ganks as part of jungling" and Dec 15 "never sit waiting for
# camps"): clear 2-3 camps, then make a play - a gank trip every 2-3 minutes in the laning phase; a camp that isn't up
# yet is play time, never waiting time; a missed gank costs only the farm skipped (no extra penalty)
JG_CYCLE = os.environ.get("O2_JG_CYCLE", "1") not in ("", "0")
# Bug fix (Dan, Dec 23): the jungler was counted in his team's pushes and defences from 14:00 to 25:00 but had no step
# for either (0 of 1,498 s acted on in five replays), so every such push went in a man short. O2_JG_PUSH=0 = before
JG_PUSH = os.environ.get("O2_JG_PUSH", "2") not in ("", "0")
TRIP_CAMPS = (2, 3)          # camps cleared before the next play (rolled per cycle)
TRIP_GAP = (120.0, 180.0)    # s between gank trips (rolled per cycle)
TRIP_FREE_GAP = 45.0         # s: with no camp up, a trip may start this soon after the last one
TRIP_TIME = 30.0             # s a trip may take to reach its target before it is called off
TRIP_ENGAGE = 25.0           # m: the jungler commits to the gank this close to the target
TRIP_SEEN = 10.0             # s: a target seen this recently can be picked
TRIP_TOWER_GAP = 15.0        # m: a target this far inside the edge of its structure's range is not picked
TRIP_FIRST = 150.0           # s: no trip before this (the first full clear)
TRIP_UNTIL = float(os.environ.get("O2_TRIP_UNTIL", 25 * 60.0))   # s: trips run until the team groups up (brain.GROUP_FROM); Dan, Dec 22: 0-25 min, not
                             # just the laning phase - the jungler only farmed from 14:00 to 25:00 (#41, year1d #23)
GANK_CASTS = ("cone_strike", "stance", "kick", "launch", "bolt", "orb", "net", "strike", "dot", "hook", "appraise",
              "heckle", "mark", "chain", "fireball", "sweep", "empower", "salvo", "cask", "pierce_line", "band",
              "ink_blot", "barbed_bolt", "curse", "ball", "stars", "rot", "proof", "kindle", "roar", "thunderclap",
              "shove", "magnet", "cage",
              "skip_stone", "hogtie", "ricochet", "minds_eye", "scatter", "crescent")   # phase 3 (Dec 15; were missing)
INVADE_MEMORY = 30.0         # s: how recent the enemy jungler sighting must be
LANER_CAMP = 45.0            # m: a laner takes an own small camp this close to it
COMMIT_NEAR = 25.0             # m: Heroes this close count once a team is already hitting the monster (= fights.CONTEST_NEAR)
STAGE_RADIUS = 8
# 1.2 hotfix (Dan, Dec 29: "there's just absolutely no reason to give it up"; six late June games). O2_COMMIT=0 = before.
# Once a team has the Manticore at COMMIT_HP or lower it fully commits (commit_act). O2_NO_WAIT=0 = before: with nobody
# in the way, Heroes who can kill the monster start without teammates more than LATE_BY s away
COMMIT = os.environ.get("O2_COMMIT", "1") not in ("", "0")
NO_WAIT = os.environ.get("O2_NO_WAIT", "1") not in ("", "0")
COMMIT_HP = 1 / 3
COMMIT_ALONE = 30.0          # m: a low Hero the Manticore isn't hitting stays on it with no enemy Hero this close
COMMIT_FLOOR = 0.12          # ... down to this share of its health
# Dan, Dec 30 (year1h #1398: dropped at 36% to chase two enemies, then a minute's wait at a full one with two enemies
# dead): with AHEAD more Heroes at the pit than the enemy a team commits at any health (O2_AHEAD_STAY=0 = off), and with
# AHEAD more alive it starts the Manticore if the ones at the pit can kill it (O2_AHEAD_GO=0 = off).
AHEAD = 2
AHEAD_STAY = os.environ.get("O2_AHEAD_STAY", "1") not in ("", "0")
AHEAD_GO = os.environ.get("O2_AHEAD_GO", "1") not in ("", "0")
CLEAN_HITS = 2               # an enemy in range who dies to this many hits is worth turning on
LATE_BY = 5.0
MONSTER_CASTS = ("bolt", "orb", "net", "chill_cone", "drain_cone", "spray", "cone_strike",
                 "aura", "spin", "self_bomb", "pulse", "slam", "self_barrier", "self_buff",
                 "reflect_barrier", "stance", "rally", "fireball", "chain", "sweep", "dot",
                 "ground_zone", "empower", "ward")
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

    def finish_it(self, team, ob, group):
        """Dan, Dec 29 (year1h #898: the Manticore healed back to full 10 times in one game, once from 18% with nobody near):
        a team already hitting the Manticore or Tarrasque finishes it. The monster hurting its tank, or enemies it only
        remembers seeing, don't call it off: only enemies it can see at the pit who would win the fight (strength under
        CONCEDE_UNDER), or not being able to survive the rest of the kill."""
        w, m, pos = self.w, ob["unit"], ob["pos"]
        if m is None or not m.alive or m.aggro is None or m.hp >= m.max_hp:
            return False
        hit = w.units.get(m.aggro)
        if hit is None or hit.team != team:
            return False
        near = [h for h in group if h.alive and _d(h.pos, pos) <= COMMIT_NEAR]
        if not near or not self.can_kill(near, m.hp, ob["mdps"], ob["kind"]):
            return False
        return self._holds_pit(near, self._at_pit(team, pos))

    def _at_pit(self, team, pos):
        """The enemy Heroes this team can see at the pit."""
        w = self.w
        return [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != team and w.sees(team, f)
                and _d(f.pos, pos) <= COMMIT_NEAR]

    def _holds_pit(self, near, foes):
        power = lambda hs: sum(self._ehp(h) * self._dps(h) for h in hs)
        return not foes or power(near) >= CONCEDE_UNDER * power(foes)

    def men_ahead(self, team, ob, group):
        """AHEAD or more Heroes up on the enemy, and the ones at the pit can kill the Manticore and wouldn't lose it to
        the enemies they see there: go now."""
        w, m, pos = self.w, ob["unit"], ob["pos"]
        if not AHEAD_GO or ob["kind"] != "manticore" or m is None or not m.alive or w.men_up(team) < AHEAD:
            return False
        near = [h for h in group if h.alive and _d(h.pos, pos) <= COMMIT_NEAR]
        return bool(near) and self.can_kill(near, m.hp, ob["mdps"], ob["kind"]) and \
            self._holds_pit(near, self._at_pit(team, pos))

    def committed(self, team):
        """The Manticore, when this team has it at COMMIT_HP or lower, or at any health with AHEAD more Heroes at the pit,
        and can finish it (finish_it: it survives the rest, and no enemies at the pit would win the fight); else None.
        Worked out once a tick."""
        w = self.w
        if not COMMIT or w.manticore["uid"] is None:
            return None
        memo = self.__dict__.setdefault("_commit", {})
        if memo.get(team, (None,))[0] == w.t:
            return memo[team][1]
        ob = next((o for o in self.objectives() if o["key"] == "manticore"), None)
        m = ob["unit"] if ob else None
        mine = [h for h in self._team(team) if h.alive]
        ok = m is not None and m.alive
        if ok and m.hp > COMMIT_HP * m.max_hp:
            ok = AHEAD_STAY and sum(_d(h.pos, ob["pos"]) <= COMMIT_NEAR for h in mine) - \
                len(self._at_pit(team, ob["pos"])) >= AHEAD
        ok = ok and self.finish_it(team, ob, mine)
        if ok and self.__dict__.get("_committed") != (team, m.uid):
            self._committed = (team, m.uid)
            w.event("commit", team=team, objective="manticore", hp=round(m.hp))
        memo[team] = (w.t, m if ok else None)
        return memo[team][1]

    def commits(self, u):
        """The Manticore this Hero stays on, or None. It lets go only when it is low and being hit by it or an enemy is
        near, or for a clean kill: an enemy in its range who dies to CLEAN_HITS hits."""
        m = self.committed(u.team) if u.alive and u.uid in self.lanes else None
        if m is None or _d(u.pos, m.home) > COMMIT_NEAR:
            return None
        hp = u.hp / u.max_hp
        if hp < 0.30 and (hp < COMMIT_FLOOR or m.aggro == u.uid or self._visible_enemies(u, "hero", COMMIT_ALONE)):
            return None
        if any(f.hp <= CLEAN_HITS * self._hit(u, f) for f in self._visible_enemies(u, "hero", self.w.eff_range(u))):
            return None
        return m

    def commit_act(self, u):
        m = self.commits(u)
        if m is None:
            return False
        if u.mode != "attack" or u.target != m.uid:
            self.w.order_attack(u.uid, m.uid)
        self._cast_at(u, m, MONSTER_CASTS)
        return True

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
        closing = self.close_out(team)                    # after a wipe a building comes first (Dan, Dec 25)
        if closing:
            mine = [h for h in mine if not self.state[h.uid].get("siege")]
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
                if call == "wait" and (self.finish_it(team, ob, group) or self.men_ahead(team, ob, group)):
                    call = "go"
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
            if call != "go" and ob["kind"] in ("manticore", "tarrasque") and \
                    (self.finish_it(team, ob, group) or self.men_ahead(team, ob, group)):
                call = "go"
            calls[ob["key"]] = {"call": call, "heroes": [h.uid for h in group], "ratio": round(min(ratio, 99), 2),
                                "kind": ob["kind"], "pos": ob["pos"], "up": ob["up"]}
            if call in ("go", "wait"):
                taken.update(h.uid for h in group)

        obs = {o["key"]: o for o in self.objectives()}
        for key in () if closing else ("tarrasque", "manticore"):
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
            if task.get("must") and self._forced_contest(u, task, pos):
                return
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
        here = [h for h in group if _d(h.pos, foe_side) <= STAGE_RADIUS]
        if rec.get("puller") is not None and rec["puller"] not in [h.uid for h in group]:
            rec["puller"], rec["locked"] = None, False       # he died or left: choose again
        # (a pull already locked in can also wait on a tank who has gone home: then the toughest one here goes)
        if NO_WAIT and not engaged and rec.get("puller") is None and (not rec["locked"] or tank not in here) and 0 < len(here) < len(group) and task["kind"] == "manticore" and \
                all(_d(h.pos, foe_side) / max(1.0, w.eff_speed(h)) > LATE_BY for h in group if h not in here) and \
                self.can_kill(here, m.hp, ob["mdps"], ob["kind"]):
            rec["locked"], tank = True, max(here, key=lambda h: (round(self._ehp(h), 3), h.sym))
            rec["puller"] = tank.uid
            said = self.__dict__.setdefault("_without", {})
            if w.t - said.get(u.team, -99.0) > 10.0:
                w.event("start_without", team=u.team, late=[h.name for h in group if h not in here])
            said[u.team] = w.t
        if not len(here) < len(group):
            rec["locked"] = True
        tback = 4.0 if getattr(tank, "role", None) in ("Caster", "Marksman", "Support") else 0.0
        tank_spot = (pos[0], pos[1] - 12.0 - tback) if u.team == "A" else (pos[0], pos[1] + 12.0 + tback)
        if rec["arrived"] is None and _d(tank.pos, tank_spot) <= STAGE_RADIUS:
            rec["arrived"] = w.t
        stuck = rec["arrived"] is not None and w.t - rec["arrived"] >= PULL_STUCK
        if not engaged and tank is not u and rec.get("puller") == u.uid:
            tank = u                                     # he started it without the late one: he sees it through
        if not engaged and not self.standoff.get(u.team, {}).get(("started", task["key"])) and \
                not rec["locked"] and not stuck:
            self._goto(u, foe_side)                      # gather: the whole group reaches the staging spot first
            return
        if engaged or tank is u:                 # the toughest Hero pulls; once it's on any of us, everyone hits
            if u.mode != "attack" or u.target != m.uid:
                w.order_attack(u.uid, m.uid)
            self._cast_at(u, m, MONSTER_CASTS)
        else:
            self._goto(u, foe_side)

    def _forced_contest(self, u, task, pos):
        """Dan, Dec 22 (year1e #2 and #21): a must-contest team (Dec 12) on 'wait' (it can't kill the monster itself)
        stood at the pit's edge and watched the enemy take it. Now, with enemy Heroes at the pit, it fights them when
        the enemy is taking the monster or the fight there favours it (strength >= GO_AT); if the enemy has the monster
        with no one in reach, it goes for the steal."""
        w = self.w
        ob = next((o for o in self.objectives() if o["key"] == task["key"]), None)
        m = ob["unit"] if ob else None
        if m is None or not m.alive:
            return False
        agg = w.units.get(m.aggro) if m.aggro is not None else None
        theirs = agg is not None and agg.team != u.team
        if not (theirs or (self.contested(u.team, pos) and task.get("ratio", 0.0) >= GO_AT)):
            return False
        so = self.standoff.setdefault(u.team, {})
        if not so.get(("forced", task["key"])):
            so[("forced", task["key"])] = True
            w.event("contest_forced", team=u.team, objective=task["key"], ratio=task.get("ratio"), taking=theirs)
        foes = [f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive and w.sees(u.team, f)
                and _d(f.pos, pos) <= CONTEST_NEAR]
        tgt = min(foes, key=lambda f: (round(f.hp / f.max_hp, 3), f.sym)) if foes else m
        if u.mode != "attack" or u.target != tgt.uid:
            w.order_attack(u.uid, tgt.uid)
        self._cast_at(u, tgt, ("bolt", "orb", "fireball", "chain", "dot", "spray", "cone_strike", "net", "slam",
                               "chill_cone", "drain_cone", "pulse"))
        return True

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
        if st.get("clearing") is not None and not w._group(st["clearing"]):
            st["camps_done"] = st.get("camps_done", 0) + 1     # jungle cycle: a camp it was clearing is down
            st["clearing"], st["cleared_any"] = None, True
        if u.mode == "idle" and w.at_shop(u) != "base" and st.get("cleared_any"):   # not the wait for first spawn       # idle seconds away from base (decided every 0.5 s)
            self.stats[u.uid]["jg_idle"] = self.stats[u.uid].get("jg_idle", 0.0) + 0.5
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
        if f and (f["call"] == "retreat" or hp >= JUNGLE_LOW) and not self.stays_on_push(u) and self.fight_act(u):
            return
        from .siege import CASH_IN, CASH_AT
        pushing = CASH_IN and st.get("siege") and w.men_up(u.team) >= CASH_AT      # a building before a camp (Dec 23)
        if st.get("task") and not pushing:
            return self.do_task(u, st["task"])
        if st.get("roam") and hp >= JUNGLE_LOW and self.roam_act(u):   # Dan, Dec 14 (C): to a fight elsewhere
            return
        if JG_PUSH and w.structs and hp >= JUNGLE_LOW:                 # Dec 23: the pushes and defences he's counted in
            if st.get("defend") and self.defend_act(u):
                return
            if st.get("siege") and self.siege_act(u):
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
        if st.get("trip") and self._trip_act(u, hp, threats):
            return
        # keep clearing a camp already started
        if u.mode == "camp" and w._group(u.goal):
            self._camp_casts(u)
            return
        if self._trip_start(u, hp, threats, free=False) and self._trip_act(u, hp, threats):
            return
        cost = self._next_cost(u)                        # Dec 10 shop recall, for junglers too (Dec 11):
        if cost is not None and u.souls >= cost and not threats and self._can_recall(u) and \
                w.at_shop(u) != "base" and w.order_recall(u.uid):    # between camps, it goes back to buy
            self.stats[u.uid]["recalls_shop"] = self.stats[u.uid].get("recalls_shop", 0) + 1
            w.event("recall_why", name=u.name, team=u.team, why="shop", wave_pushed=False)
            return
        camp = self._pick_camp(u)
        if JG_CYCLE and (camp is None or not w._group(camp["id"])):
            # nothing up: play time, never waiting time (Dan, Dec 15 / Dec 21)
            if self._trip_start(u, hp, threats, free=True) and self._trip_act(u, hp, threats):
                return
            if w.t >= LANE_PHASE_T and self._join_ally(u):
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
            if w._group(camp["id"]):
                st["clearing"] = camp["id"]              # counts once its monsters are down (not a camp not up yet)
            self._camp_casts(u)

    # ---------------- jungle cycle: gank trips (Dan, Dec 21) ----------------
    def _trip_roll(self, st):
        r = self.w.rng
        st["trip_camps"] = r.choice(range(TRIP_CAMPS[0], TRIP_CAMPS[1] + 1))
        st["trip_gap"] = TRIP_GAP[0] + r.random() * (TRIP_GAP[1] - TRIP_GAP[0])

    def _trip_target(self, u):
        """The enemy laner most worth a gank: low health, pushed up onto our half, our laner close by, near to walk
        to; skipped under its own structure. The read is off by the jungler's fighting-skill spread (a better
        jungler picks better lanes)."""
        w = self.w
        allies = [w.units[x] for x in self.lanes if w.units[x].team == u.team and w.units[x].alive
                  and self.lanes[x] != "jungle"]
        from .brain import judge_spread
        spread = judge_spread(u.skills["fighting"])
        best = None
        for uid, ln in self.lanes.items():
            f = w.units[uid]
            if f.team == u.team or not f.alive or ln == "jungle":
                continue
            if w.sees(u.team, f):
                pos = f.pos
            else:
                seen = w.last_seen[u.team].get(uid)
                if not seen or w.t - seen[1] > TRIP_SEEN:
                    continue
                pos = seen[0]
            if self._near_enemy_tower(u.team, pos, TRIP_TOWER_GAP):
                continue                                 # hugging its tower: the trip would be called off on arrival
            score = (1.0 - f.hp / f.max_hp) + 0.5 * self._own_half(u.team, pos) \
                + 0.3 * any(_d(a.pos, pos) <= GANK_HELP * 2 for a in allies) - _d(u.pos, pos) / 300.0
            score *= 1.0 + w.rng.uniform(-spread, spread)
            if best is None or score > best[0] or (score == best[0] and f.sym < best[1].sym):
                best = (score, f, pos)
        return best

    def _trip_start(self, u, hp, threats, free):
        w, st = self.w, self.state[u.uid]
        if not JG_CYCLE or st.get("trip") or w.t < TRIP_FIRST or w.t >= TRIP_UNTIL or threats or hp < GANK_HP:
            return False
        if "trip_camps" not in st:
            self._trip_roll(st)
        since = w.t - st.get("last_trip", -1e9)
        due = st.get("camps_done", 0) >= st["trip_camps"] and since >= st["trip_gap"]
        if not due and not (free and since >= TRIP_FREE_GAP):
            return False
        pick = self._trip_target(u)
        if pick is None:
            return False
        _, f, pos = pick
        st["trip"] = {"to": f.uid, "start": w.t, "until": w.t + TRIP_TIME, "engaged": False}
        st["last_trip"], st["camps_done"] = w.t, 0
        self._trip_roll(st)
        self.stats[u.uid]["trips"] = self.stats[u.uid].get("trips", 0) + 1
        if w.t >= LANE_PHASE_T:
            self.stats[u.uid]["trips_mid"] = self.stats[u.uid].get("trips_mid", 0) + 1
        w.event("gank_trip", name=u.name, team=u.team, at=f.name, uid=u.uid, at_uid=f.uid, free=free)
        return True

    def _trip_act(self, u, hp, threats):
        """Walk to the trip's target; commit to the gank (the Dec 14 gank rules from there) once close."""
        w, st = self.w, self.state[u.uid]
        tr = st["trip"]
        f = w.units.get(tr["to"])
        pos = None
        if f is not None and f.alive:
            if w.sees(u.team, f):
                pos = f.pos
            else:
                seen = w.last_seen[u.team].get(f.uid)
                pos = seen[0] if seen and w.t - seen[1] <= TRIP_SEEN else None
        why = "dead" if f is None or not f.alive else "engaged" if tr["engaged"] else "time" if w.t > tr["until"] \
            else "lost" if pos is None else "tower" if self._under_enemy_tower(u.team, pos) else \
            "low" if hp < JUNGLE_LOW or threats and not tr["engaged"] and hp < GANK_HP else None
        if why:
            w.event("gank_trip_end", name=u.name, team=u.team, at=f.name if f else None, why=why,
                    after=round(w.t - tr["start"], 1))
            st["trip"] = None
            return False
        if _d(u.pos, pos) <= TRIP_ENGAGE and w.sees(u.team, f):
            tr["engaged"] = True
            st["gank"] = {"to": f.uid, "start": w.t, "until": w.t + GANK_COMMIT, "seen": w.t}
            self.stats[u.uid]["ganks"] += 1
            w.event("gank", name=u.name, team=u.team, at=f.name, uid=u.uid, at_uid=f.uid, trip=True)
            w.order_attack(u.uid, f.uid)
            self._cast_at(u, f, GANK_CASTS)
            return True
        if _d(u.pos, pos) > 20.0 and hp >= 0.50 and self.jungle_fly(u, pos, f.uid):
            return True
        self._goto(u, pos)
        return True

    def _near_enemy_tower(self, team, p, extra):
        from .brain import SAFE_MARGIN
        return any(s.kind == "structure" and s.alive and s.team != team
                   and _d(s.pos, p) <= STRUCT_RANGE + SAFE_MARGIN + extra for s in self.w.units.values())

    def _join_ally(self, u):
        """After the laning phase, a jungler with no camp up goes to the nearest allied Hero instead of waiting."""
        w = self.w
        mates = [h for h in w.units.values() if h.kind == "hero" and h.team == u.team and h.alive and h is not u
                 and w.at_shop(h) != "base"]
        if not mates:
            return False
        m = min(mates, key=lambda h: (round(_d(u.pos, h.pos), 4), h.sym))
        if _d(u.pos, m.pos) > 12.0:
            self._goto(u, m.pos)
        return True

    def _camp_casts(self, u):
        ms = self.w._group(u.goal)
        if ms and not getattr(u, "cast", None):
            m = min(ms, key=lambda x: (_d(u.pos, x.pos), x.sym))
            if _d(u.pos, m.pos) <= 8.0:
                self._cast_at(u, m, ("cone_strike", "stance", "bolt", "orb", "net", "chill_cone", "drain_cone",
                                     "spray", "aura", "spin", "self_bomb", "pulse", "slam", "self_barrier",
                                     "self_buff", "reflect_barrier", "rally", "dot", "sweep", "chain", "fireball",
                                     "ground_zone", "empower", "scatter", "talon", "chi_guardian",
                                     "cask", "whirl", "murk"))     # 1.3 (Dan, Dec 30): Yago, Torvar and Ivar cast nothing
                if _d(u.pos, m.pos) <= self.w.eff_range(u) + 1.0:  # on camps before
                    self._cast_at(u, m, ("chug",))
                if u.mode != "camp":
                    self.w.order_clear_camp(u.uid, u.goal)

    def _pick_camp(self, u):
        """Own camps that are up, nearest first; else an enemy camp on the far side from the enemy jungler."""
        w = self.w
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
        small = [c for c in self._own_camps(u.team) if c["kind"] == "small" and w._group(c["id"])
                 and _d(u.pos, c["pos"]) <= LANER_CAMP]
        if not small:
            return False
        c = min(small, key=lambda c: (round(_d(u.pos, c["pos"]), 4), c["id"]))
        if _d(u.pos, c["pos"]) > 6.0:
            self._goto(u, c["pos"])
        else:
            w.order_clear_camp(u.uid, c["id"])
        self.stats[u.uid]["laner_camps"] += 1
        return True
