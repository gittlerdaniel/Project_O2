"""Phase 6d-1: pushing, sieging and defending structures (Dan, Dec 10).

Siege: every team-plan pass (2 s) a team looks at each enemy structure it may hit (map gating). It sieges one when
its own wave is at that structure (2+ troopers within reach of it) or a team buff is up (Manticore buff, Tarrasque
revive), and the free Heroes it can bring within SIEGE_REACH seconds are SIEGE_AT+ of the enemy Heroes near the
structure plus the structure itself. Heroes hit the structure only while it is shooting a trooper (the wave tanks);
otherwise they wait just outside its range. A siege ends when the structure falls, after SIEGE_LIMIT s, when the
wave is gone and no buff is up, or when the side drops under SIEGE_LEAVE.

Defence: a structure with enemy Heroes near it is answered like an objective. Free Heroes within DEFEND_REACH s go
there when they plus the structure are at least the structure's stakes (lower the deeper it is: Pillar 1.0, Bastion
0.9, Battery 0.8, Mainframe 0.6) against the attackers; otherwise they leave it.
"""
import os as _os

from .world import STRUCT_RANGE, STRUCT_DAMAGE

# Dec 20 test switch (Dan: "a little bit heavier of a push lean"; Claude's picks, off until a batch says otherwise):
# after a won fight a team presses a structure more readily, and a Manticore-buffed team commits to a closer push
# at a lower bar. Year 1 week 1: 18 of 28 games went to the Tarrasque (target 15-20%), with fights won and no
# structures taken for 12 minutes in Zenith vs Be Kind!.
PUSH_LEAN = _os.environ.get("O2_PUSH_LEAN", "") not in ("", "0")

SIEGE_AT = 1.2
SIEGE_LEAVE = 0.9
SIEGE_REACH = 15.0
SIEGE_LIMIT = 60.0
DEAD_PUSH = 2             # with this many enemy Heroes dead a team pushes even without its wave
KEEP_UNDER = 0.6          # a structure under this share of health keeps the siege going between waves
TANK_ABOVE = 0.5
REST_HP = 0.45            # (c) under this a sieging Hero steps back to the staging point and rejoins later
LEAVE_HP = 0.25           # under this it leaves the siege          # a front-liner tanks the structure's shots down to this share of its health
WAVE_MIN = 2
DEFEND_REACH = 20.0
DEFEND_NEAR = 25.0
DEFEND_STAKES = {"pillar": 1.0, "bastion": 0.9, "battery": 0.8, "mainframe": 0.6}
ORDER = {"pillar": 0, "bastion": 1, "battery": 2, "mainframe": 3}
LANE_PHASE = 14 * 60.0   # Dan, Dec 11: 14:00, confirmed
GROUP_MIN = 4             # after laning a team sieges as a group: at least this many Heroes (Dec 10)
GROUP_WAIT = 25.0         # s it waits at the staging point for the group to gather
STAGE_BACK = 8.0          # m outside the structure's range where the group gathers
# 6d-1 decision fixes (Dan, Dec 10: "Fixes are good"; numbers provisional)
LEAD_AT = 1.10            # souls earned this much over the enemy = ahead (the scoreboard is public)
PRESS_UP = 1 if PUSH_LEAN else 2         # press the win: 2+ more Heroes alive than the enemy ...
PRESS_MIN = 3             # ... with at least this many healthy Heroes free
PRESS_HP = 0.32 if PUSH_LEAN else 0.40   # a Hero under this share of health doesn't join the press
PRESS_AT = 1.0 if PUSH_LEAN else SIEGE_AT   # strength bar for a press (the dead don't count against it)
PRESS_MARGIN = 2.4 if PUSH_LEAN else 5.0  # s before the first respawn the press must be able to start hitting
DEFEND_REACH_BEHIND = 30.0
CLOSE_BUFFED = 3          # closer push (Dec 10, Dan: "sure"): 3+ Heroes with a Manticore buff or Tarrasque revive ...
CLOSE_MIN = 4             # ... send every free Hero above CLOSE_HP (at least this many) straight at a structure
CLOSE_HP = 0.50
CLOSE_AT = 0.86 if PUSH_LEAN else 1.0   # commit bar (the buff and revives aren't in the strength formula)
CLOSE_LIMIT = 120.0       # s per structure
HOLDER_CLOSE_HP = 0.30    # Dec 11 (O2_TARRASQUE_V2, Claude's picks): Tarrasque holders push down to 30% health ...
HOLDER_CLOSE_AT = 0.60    # ... at 0.6 of the defenders' strength
# test switch (Dec 22, closing games): when a team is ahead (LEAD_AT), the structure it sieges counts this much in its
# "outnumbered" check (1.0 = as before)
# test switch (Dec 22): in laning, a farm-first laner may push its OWN lane's tower (as it already defends only its own
# lane); without it every laner is farm-first in laning and no laning siege ever starts (0 of 2,481 in 100 games)
LANE_PUSH = __import__("os").environ.get("O2_LANE_PUSH", "1") not in ("", "0")   # on (Dan, Dec 22)
AHEAD_STRUCT_W = float(__import__("os").environ.get("O2_SIEGE_AHEAD_STRUCT", "0.5"))   # Dan, Dec 22: 0.5
# Dan, Dec 23, defaults since batch final_b (0 = before), from five replays: pushes with 3+ Heroes at the building at once took it
# 62% of the time, with 0-2 13%.
# O2_PUSH_TOGETHER: a push only counts Heroes who can be there within PUSH_WALK s, waits just outside the structure's
# range until PUSH_NEED of them are there, and is called off if they never gather (they used to walk in one by one)
PUSH_TOGETHER = __import__("os").environ.get("O2_PUSH_TOGETHER", "1") not in ("", "0")
PUSH_NEED, PUSH_WALK, PUSH_SLACK = 3, 45.0, 3.0
# O2_PUSH_FOCUS: a Hero on a push leaves it for a fight only when an enemy Hero is in the way (within PUSH_BLOCK m of
# it, or hitting it or a teammate beside it in the last 2 s); retreats still count
PUSH_FOCUS = __import__("os").environ.get("O2_PUSH_FOCUS", "1") not in ("", "0")
PUSH_BLOCK, PUSH_MATE = 15.0, 20.0
# O2_JG_WAVE_WALK=N (Dan, Dec 23, test switch, off by default): before the team groups up, a routine push behind a wave
# only counts the jungler when he is within N s of it; after a won fight or a Manticore he goes from anywhere. (With
# him in 3 of 4 pushes he fell from level 13.5 to 12.0)
# O2_JG_PUSH=2 (Dan, Dec 23, default): before the team groups up, pushes neither count nor take the jungler (he farms, ganks
# and roams to fights, and still defends); 1 = he goes on them; 0 = counted but never went (the bug)
JG_OFF_PUSH = __import__("os").environ.get("O2_JG_PUSH", "2") == "2"
# Dan, Dec 23, defaults since batch nosoft (0 = before): in five recorded games a team had 2+ more Heroes alive for 9 min a game and its Heroes
# spent 38% of that pushing. O2_CASH_IN: with CASH_AT+ more alive, camps and Tithes don't keep anyone (the jungler
# included) from a push. O2_MEN_DOWN: with MEN_DOWN_AT+ fewer alive, wait by a safe building (hold_back)
CASH_IN, CASH_AT = __import__("os").environ.get("O2_CASH_IN", "1") not in ("", "0"), 2
MEN_DOWN, MEN_DOWN_AT = __import__("os").environ.get("O2_MEN_DOWN", "1") not in ("", "0"), 2
JG_WAVE_WALK = float(__import__("os").environ.get("O2_JG_WAVE_WALK", "0") or 0)
# O2_BASE_CLEAR (Dan, Dec 25, bug fix; 0 = before): defences only answered enemy HEROES, so Troopers or summons alone could
# take a Roost or the Effigy (year1h game 76: a nymph spirit won a title against six living Heroes). Now the nearest
# Heroes go home and clear them: BASE_HANDS for the Effigy, one for a Roost
BASE_CLEAR = __import__("os").environ.get("O2_BASE_CLEAR", "1") not in ("", "0")
BASE_HANDS = {"mainframe": 2, "battery": 1}
CLEAR_HP = 0.30
# O2_CLOSE_OUT (Dan, Dec 25, bug fix; 0 = before; "map pressure should always be the priority"). Replays of batch games
# 8305 and 8333s: five enemies dead, the Effigy open and 20 s away, and the team did the Tarrasque; a push on the Effigy
# was called off with the third Hero seconds away; healed Heroes stayed marked "low" on a task, which bars every push.
# With WIPE_AT+ enemies dead a building the team can reach in time comes before the Manticore and Tarrasque (one we have
# nearly killed is finished first); a push waits up to GATHER_MORE s for Heroes under NEARLY s away; "low" ends at half health
CLOSE_OUT = __import__("os").environ.get("O2_CLOSE_OUT", "1") not in ("", "0")
WIPE_AT, NEARLY, GATHER_MORE = 4, 8.0, 12.0
RAID_NEAR, RAID_HURT, RAID_FAR = 6.0, 0.50, 40.0   # raiders count within range + 6 m; under half health, within 40 m
# O2_STAND_IN (Dan, Dec 29, bug fix; 0 = before): see _stand_in
STAND_IN = _os.environ.get("O2_STAND_IN", "1") not in ("", "0")
STAND_IN_WAIT = 20.0
# O2_REST_HEAL (Dan, Jan 2, 1.4 bug fix; 0 = before): a Hero under REST_HP stepped back from a siege and then stood there
# until it ended (batch game 12841: Elowen 1.5 min at a third of her health). With no enemy Hero in sight within
# REST_CLEAR m it goes home to heal instead
REST_HEAL = _os.environ.get("O2_REST_HEAL", "1") not in ("", "0")
REST_CLEAR = 30.0
AHEAD_NO_WAVE = False     # an ahead team sieges without its wave: tested Dec 10, cost fights; off


def _d(a, b):
    return round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5, 4)


class SiegeMixin:
    def _struct_strength(self, s):
        """A structure counts in a fight like a Hero: health x damage per second."""
        return s.hp * STRUCT_DAMAGE.get(s.skind, 120) * s.attack_speed if s.alive else 0.0

    def _buffed(self, team):
        w = self.w
        return any(h.kind == "hero" and h.team == team and h.alive and
                   (h.manticore_until > w.t or getattr(h, "revive_ready", False)) for h in w.units.values())

    def _fight_live(self, h):
        """An enemy Hero is still within 15 m of h (its fight isn't over)."""
        return any(f.kind == "hero" and f.team != h.team and f.alive and _d(f.pos, h.pos) <= 15.0
                   for f in self.w.units.values())

    def stays_on_push(self, u):
        """O2_PUSH_FOCUS: True when u is on a push and its fight call isn't about an enemy in its way."""
        st = self.state[u.uid]
        f = st.get("fight")
        if not PUSH_FOCUS or not st.get("siege") or not f or f.get("call") == "retreat":
            return False
        w = self.w
        if any(x.kind == "hero" and x.team != u.team and x.alive and w.sees(u.team, x) and
               _d(x.pos, u.pos) <= PUSH_BLOCK for x in w.units.values()):
            return False
        return not any(m.kind == "hero" and m.team == u.team and m.alive and _d(m.pos, u.pos) <= PUSH_MATE and
                       w.t - max(m.hero_hits.values(), default=-1e9) <= 2.0 for m in w.units.values())

    def hold_back(self, u):
        """O2_MEN_DOWN (Dan, Dec 23, test): with two or more fewer Heroes alive, after laning, a Hero waits by a
        building of its own the enemy isn't at (else its base) and fights only what comes within that building's
        range, until the team is back. The Tarrasque is still contested. True if it acted."""
        w, st = self.w, self.state[u.uid]
        if not MEN_DOWN or w.t < LANE_PHASE or w.men_up(u.team) > -MEN_DOWN_AT or self.holds_tarrasque(u.team) or \
                (st.get("task") or {}).get("kind") == "tarrasque":
            return False
        own = [s for s in w.structs if s.alive and s.team == u.team]
        seen = [f for f in w.units.values() if f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f)]
        safe = [s for s in own if not any(_d(f.pos, s.pos) <= DEFEND_NEAR for f in seen)]
        f = st.get("fight")
        tgt = w.units.get(f["target"]) if f and f.get("target") is not None else None
        if tgt is not None and tgt.alive and f["call"] == "fight" and \
                any(_d(tgt.pos, s.pos) <= STRUCT_RANGE for s in own) and self.fight_act(u):
            return True
        st["siege"] = st["roam"] = None
        if f and f["call"] == "retreat":
            return self.fight_act(u)
        if u.hp < 0.5 * u.max_hp and not any(_d(x.pos, u.pos) <= 30.0 for x in seen) and self._can_recall(u) and \
                w.order_recall(u.uid):
            return True                                    # hurt and nobody near: go heal while it waits
        if not own or not safe:
            back = u.base
        else:
            s = min(safe, key=lambda s: (round(_d(s.pos, u.pos), 4), s.sym))
            dx, dy = u.base[0] - s.pos[0], u.base[1] - s.pos[1]
            L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
            back = (round(s.pos[0] + dx / L * 5.0, 3), round(s.pos[1] + dy / L * 5.0, 3))
        if _d(u.pos, back) <= 12.0:                        # there: clear what walks in
            ts = [t for t in self._visible_enemies(u, "trooper", w.eff_range(u) + 2.0)]
            if ts:
                t = min(ts, key=lambda x: (round(_d(x.pos, u.pos), 4), x.sym))
                if u.mode != "attack" or u.target != t.uid:
                    w.order_attack(u.uid, t.uid)
                return True
        self._goto(u, back)
        return True

    def _pushers(self, group):
        if CASH_IN and group and self.w.men_up(group[0].team) >= CASH_AT:
            return group                                   # two or more up: the jungler comes too (Dec 23)
        return [h for h in group if self.lanes[h.uid] != "jungle"] if JG_OFF_PUSH else group

    def _walk_time(self, h, s):
        return max(0.0, _d(h.pos, s.pos) - STRUCT_RANGE) / max(1.0, self.w.eff_speed(h))

    def _gather(self, group, s, least):
        """O2_PUSH_TOGETHER: (seconds to wait for the group at most, Heroes needed before it goes in)."""
        need = min(PUSH_NEED, len(group))
        walk = sorted(self._walk_time(h, s) for h in group)
        return max(least, walk[need - 1] + PUSH_SLACK), need

    def _gathered(self, u, s):
        """O2_PUSH_TOGETHER, at the end of the wait: go in with enough of the group there, else call the push off."""
        w, sg = self.w, self.state[u.uid]["siege"]
        group = [x for x in sg["group"] if x in w.units and w.units[x].alive and
                 (self.state.get(x, {}).get("siege") or {}).get("sid") == sg["sid"]]
        here = sum(1 for x in group if _d(w.units[x].pos, s.pos) <= STRUCT_RANGE + STAGE_BACK + 10.0)
        go = here >= sg["need"]
        for x in group:
            if go:
                self.state[x]["siege"]["in"] = True
            else:
                h = w.units[x]
                w.event("siege_end", name=h.name, team=h.team, target=sg["name"], why="never gathered",
                        struct_hp=round(s.hp / s.max_hp, 2))
                self.state[x]["siege"] = None
        return go

    def _wave_at(self, team, s):
        return [t for t in self.w.units.values() if t.kind == "trooper" and t.alive and t.team == team
                and t.progress >= 0 and _d(t.pos, s.pos) <= STRUCT_RANGE + 6.0]

    def _free_for(self, team, pos, reach, fights_ok=False, lane=None):
        """Own Heroes not fighting, on a task, roaming or low, who can walk to pos within `reach` s (any distance
        when reach is None)."""
        w = self.w
        out = []
        for uid in sorted(self.lanes, key=lambda k: w.units[k].sym):
            h, st = w.units[uid], self.state[uid]
            fighting = st.get("fight") and not (fights_ok and not self._fight_live(h))
            task = st.get("task")
            if CASH_IN and task and w.t >= LANE_PHASE and task.get("kind") not in ("manticore", "tarrasque") and \
                    w.men_up(team) >= CASH_AT:
                task = None                                # two or more up: a building before a camp (Dec 23)
            if h.team != team or not h.alive or fighting or task or st.get("roam") or st.get("clear") or \
                    st.get("low") or h.mode == "recall":
                continue
            if w.t < LANE_PHASE and self.lanes[uid] == "jungle":
                continue
            if not self.joins_team_plays(h) and (lane is None or self.lanes[uid] != lane):
                continue                                 # farms first; defends only its own lane (Dec 11)
            if reach is None or _d(h.pos, pos) / max(1.0, w.eff_speed(h)) <= reach:
                out.append(h)
        return out

    def _lane_of_struct(self, team, s):
        """The lane a Pillar or Bastion guards (None for Batteries and the Mainframe)."""
        return getattr(s, "lane", None) if s.skind in ("pillar", "bastion") else None

    def _lead(self, team):
        """Own souls earned over the enemy's (1.0 = even)."""
        w = self.w
        foe = "B" if team == "A" else "A"
        hs = [h for h in w.units.values() if h.kind == "hero"]
        a = sum(h.souls_earned for h in hs if h.team == team)
        b = sum(h.souls_earned for h in hs if h.team == foe)
        return a / b if b > 0 else 1.0

    def _press(self, team):
        """After a won fight: free healthy Heroes push the structure they can reach before the dead respawn.
        Returns True if a press siege started."""
        w = self.w
        foe = "B" if team == "A" else "A"
        dead = [h for h in w.units.values() if h.kind == "hero" and h.team == foe and not h.alive]
        if len(dead) < DEAD_PUSH or w.t < LANE_PHASE * 0.5:
            return False
        alive_us = sum(1 for h in w.units.values() if h.kind == "hero" and h.team == team and h.alive)
        alive_them = sum(1 for h in w.units.values() if h.kind == "hero" and h.team == foe and h.alive)
        if alive_us - alive_them < PRESS_UP:
            return False
        back = sorted(h.respawn_at for h in dead)
        window = back[1 if CLOSE_OUT and len(dead) >= WIPE_AT else 0] - w.t    # after a wipe one returning Hero is no stop
        seen = [h for h in w.units.values() if h.kind == "hero" and h.team == foe and h.alive and w.sees(team, h)]
        best = None
        for s in sorted((x for x in w.structs if x.team == foe and x.alive and w.hittable(x)), key=lambda x: x.sym):
            group = [h for h in self._pushers(self._free_for(team, s.pos, None, fights_ok=True))
                     if h.hp >= PRESS_HP * h.max_hp]
            if len(group) < PRESS_MIN:
                continue
            walk = sorted(max(0.0, _d(h.pos, s.pos) - STRUCT_RANGE) / max(1.0, w.eff_speed(h)) for h in group)
            arrive = walk[PRESS_MIN - 1]                       # when the PRESS_MIN-th Hero is there
            if arrive > window - PRESS_MARGIN:                 # no time left to hit it before they're back
                continue
            group = [h for h, t in zip(sorted(group, key=lambda h: (max(0.0, _d(h.pos, s.pos) - STRUCT_RANGE) /
                                                                       max(1.0, w.eff_speed(h)), h.sym)), walk)
                     if t <= window - PRESS_MARGIN]
            near = [f for f in seen if _d(f.pos, s.pos) <= DEFEND_NEAR + 10.0]
            ratio = self._side_strength(group) / max(1e-9, self._side_strength(near) + self._struct_strength(s))
            key = (arrive, s.sym)
            if ratio >= PRESS_AT and (best is None or key < best[0]):
                best = (key, s, group, ratio)
        if not best:
            return False
        _, s, group, ratio = best
        wait, need = self._gather(group, s, 0.0) if PUSH_TOGETHER else (0.0, 0)
        for h in group:
            self.state[h.uid]["fight"] = None
            self.state[h.uid]["siege"] = {"sid": s.uid, "name": s.name, "until": w.t + window + 5.0,
                                          "go_at": w.t + wait, "need": need, "group": [x.uid for x in group],
                                          "press": True}
        w.event("siege_start", team=team, target=s.name, heroes=[h.name for h in group], ratio=round(ratio, 2),
                press=True, window=round(window, 1))
        return True

    def close_out(self, team):
        """O2_CLOSE_OUT: after a wipe, push a building instead of going to the Manticore or Tarrasque. True while the team
        is on a push with 3+ enemies still dead, or when one starts now."""
        w = self.w
        if not CLOSE_OUT or w.t < LANE_PHASE:
            return False
        hs = [h for h in w.units.values() if h.kind == "hero"]
        dead = sum(1 for h in hs if h.team != team and not h.alive)
        mine = [h for h in hs if h.team == team and h.alive and h.uid in self.lanes]
        if dead >= WIPE_AT - 1 and any((self.state[h.uid].get("siege") or {}).get("press") for h in mine):
            return True
        if dead < WIPE_AT:
            return False
        for ob in self.objectives():
            m = ob.get("unit")
            if ob["kind"] in ("manticore", "tarrasque") and m is not None and m.alive and m.hp < 0.25 * m.max_hp and \
                    w.units.get(m.aggro) is not None and w.units[m.aggro].team == team:
                return False                               # nearly ours: finish it
        if any(self.state[h.uid].get("siege") for h in mine):
            return True                                    # already on a building
        kept = {h.uid: self.state[h.uid].get("task") for h in mine}
        for h in mine:
            if (kept[h.uid] or {}).get("kind") in ("manticore", "tarrasque"):
                self.state[h.uid]["task"] = None
        if self._press(team):
            return True
        for h in mine:
            self.state[h.uid]["task"] = kept[h.uid]
        return False

    def _nearly_gathered(self, u, s):
        """O2_CLOSE_OUT: enough of the push is here or under NEARLY s away, and it has waited under GATHER_MORE s extra."""
        w, sg = self.w, self.state[u.uid]["siege"]
        if not CLOSE_OUT or w.t > sg["go_at"] + GATHER_MORE:
            return False
        at = STRUCT_RANGE + STAGE_BACK + 10.0
        away = sorted(max(0.0, _d(w.units[x].pos, s.pos) - at) / max(1.0, w.eff_speed(w.units[x])) for x in sg["group"]
                      if x in w.units and w.units[x].alive and (self.state.get(x, {}).get("siege") or {}).get("sid") == sg["sid"])
        return len(away) >= sg["need"] and 0.0 < away[sg["need"] - 1] <= NEARLY

    def _closer(self, team):
        """Right after taking the Manticore or the Tarrasque: push with the buff while it lasts."""
        w = self.w
        if w.t < LANE_PHASE:
            return False
        mine = [h for h in w.units.values() if h.kind == "hero" and h.team == team and h.alive]
        holder = self.holds_tarrasque(team)
        buffed = [h for h in mine if h.manticore_until > w.t or h.revive_ready or holder]
        if len(buffed) < CLOSE_BUFFED:
            return False
        close_hp, close_at = (HOLDER_CLOSE_HP, HOLDER_CLOSE_AT) if holder else (CLOSE_HP, CLOSE_AT)
        foe = "B" if team == "A" else "A"
        seen = [h for h in w.units.values() if h.kind == "hero" and h.team == foe and h.alive and w.sees(team, h)]
        best = None
        for s in sorted((x for x in w.structs if x.team == foe and x.alive and w.hittable(x)), key=lambda x: x.sym):
            group = [h for h in self._pushers(self._free_for(team, s.pos, None, fights_ok=True))
                     if h.hp >= close_hp * h.max_hp]
            if PUSH_TOGETHER:
                group = [h for h in group if self._walk_time(h, s) <= PUSH_WALK]
            if len(group) < CLOSE_MIN:
                continue
            walk = sorted(max(0.0, _d(h.pos, s.pos) - STRUCT_RANGE) / max(1.0, w.eff_speed(h)) for h in group)
            arrive = walk[CLOSE_MIN - 1]
            near = [f for f in seen if _d(f.pos, s.pos) <= DEFEND_NEAR + 10.0]
            ratio = self._side_strength(group) / max(1e-9, self._side_strength(near) + self._struct_strength(s))
            if ratio >= close_at and (best is None or (arrive, s.sym) < best[0]):
                best = ((arrive, s.sym), s, group, ratio)
        if not best:
            return False
        _, s, group, ratio = best
        wait, need = self._gather(group, s, 0.0) if PUSH_TOGETHER else (0.0, 0)
        for h in group:
            self.state[h.uid]["fight"] = None
            self.state[h.uid]["task"] = None
            self.state[h.uid]["siege"] = {"sid": s.uid, "name": s.name, "until": w.t + CLOSE_LIMIT,
                                          "go_at": w.t + wait, "need": need, "group": [x.uid for x in group],
                                          "closer": True}
        w.event("siege_start", team=team, target=s.name, heroes=[h.name for h in group], ratio=round(ratio, 2),
                closer=True, buffed=len(buffed))
        return True

    # ---------------- siege ----------------
    def siege_pass(self, team):
        w = self.w
        foe = "B" if team == "A" else "A"
        seen = [h for h in w.units.values() if h.kind == "hero" and h.team == foe and h.alive and w.sees(team, h)]
        sieging = [w.units[u] for u in self.lanes if w.units[u].team == team and self.state[u].get("siege")]
        for h in sieging:                                  # keep or end running sieges
            sg = self.state[h.uid]["siege"]
            s = w.units.get(sg["sid"])
            near = [f for f in seen if _d(f.pos, s.pos) <= DEFEND_NEAR] if s else []
            mates = [m for m in sieging if (self.state[m.uid].get("siege") or {}).get("sid") == sg["sid"]]
            sw = AHEAD_STRUCT_W if AHEAD_STRUCT_W != 1.0 and self._lead(team) >= LEAD_AT else 1.0
            ratio = self._side_strength(mates) / max(1e-9, self._side_strength(near) +
                                                     sw * (self._struct_strength(s) if s else 0.0))
            why = None
            if s is None or not s.alive:
                why = "structure down"
            elif w.t > sg["until"]:
                why = "time limit"
            elif ratio < (SIEGE_LEAVE * 0.75 if sg.get("closer") and self._buffed(team) else SIEGE_LEAVE):
                why = "outnumbered"
            elif not self._wave_at(team, s) and not self._buffed(team) and s.hp >= KEEP_UNDER * s.max_hp and \
                    not (AHEAD_NO_WAVE and w.t >= LANE_PHASE and self._lead(team) >= LEAD_AT) and \
                    sum(1 for x in w.units.values() if x.kind == "hero" and x.team == foe and not x.alive) < DEAD_PUSH:
                why = "wave gone"
            elif h.hp < LEAVE_HP * h.max_hp:
                why = "hurt"
            if why:
                w.event("siege_end", name=h.name, team=team, target=sg["name"], why=why,
                        struct_hp=round(s.hp / s.max_hp, 2) if s is not None and s.alive else 0.0)
                self.state[h.uid]["siege"] = None
        if any(self.state[u].get("siege") for u in self.lanes if w.units[u].team == team):
            return                                          # one siege at a time
        if self._press(team) or self._closer(team):
            return
        lead = self._lead(team)
        ahead = AHEAD_NO_WAVE and w.t >= LANE_PHASE and lead >= LEAD_AT
        behind = w.t >= LANE_PHASE and lead <= 1.0 / LEAD_AT
        best = None
        for s in sorted((x for x in w.structs if x.team == foe and x.alive and w.hittable(x)), key=lambda x: x.sym):
            wave = self._wave_at(team, s)
            dead = sum(1 for h in w.units.values() if h.kind == "hero" and h.team == foe and not h.alive)
            if behind and dead < DEAD_PUSH:                 # behind: defend, don't trade lanes
                continue
            if len(wave) < WAVE_MIN and not self._buffed(team) and dead < DEAD_PUSH and not ahead:
                continue
            if w.t < LANE_PHASE:                            # in laning only the lane's own laners push its tower
                group = [h for h in self._free_for(team, s.pos, SIEGE_REACH,
                                                   lane=getattr(s, "lane", None) if LANE_PUSH else None)
                         if self.lanes[h.uid] == getattr(s, "lane", None)]
            else:                                           # after laning the team groups up for it
                group = self._pushers(self._free_for(team, s.pos, None))
                if JG_WAVE_WALK:
                    group = [h for h in group if self.lanes[h.uid] != "jungle" or self._walk_time(h, s) <= JG_WAVE_WALK]
                if PUSH_TOGETHER:
                    group = [h for h in group if self._walk_time(h, s) <= PUSH_WALK]
                if len(group) < GROUP_MIN:
                    continue
            if not group:
                continue
            near = [f for f in seen if _d(f.pos, s.pos) <= DEFEND_NEAR + 10.0]
            ratio = self._side_strength(group) / max(1e-9, self._side_strength(near) + self._struct_strength(s))
            if ratio >= SIEGE_AT:
                key = (ORDER.get(s.skind, 0), -ratio, s.sym)
                if best is None or key > (best[0], best[1], best[2]):
                    best = (ORDER.get(s.skind, 0), -ratio, s.sym, s, group, ratio)
        if best:
            s, group, ratio = best[3], best[4], best[5]
            staged = w.t < LANE_PHASE
            wait, need = self._gather(group, s, GROUP_WAIT) if PUSH_TOGETHER and not staged else (GROUP_WAIT, 0)
            for h in group:
                self.state[h.uid]["siege"] = {"sid": s.uid, "name": s.name, "until": w.t + SIEGE_LIMIT + wait,
                                              "go_at": w.t if staged else w.t + wait, "need": need,
                                              "group": [x.uid for x in group]}
            w.event("siege_start", team=team, target=s.name, heroes=[h.name for h in group], ratio=round(ratio, 2))

    def siege_act(self, u):
        """Hit the structure while it shoots a trooper; otherwise wait just outside its range."""
        w, st = self.w, self.state[u.uid]
        sg = st.get("siege")
        s = w.units.get(sg["sid"]) if sg else None
        if s is None or not s.alive:
            st["siege"] = None
            return False
        if w.t < sg.get("go_at", w.t):                     # gather first, outside its range
            stage = self._stage_point(u.team, s)
            here = sum(1 for x in sg.get("group", []) if x in w.units and w.units[x].alive and
                       _d(w.units[x].pos, stage) <= 10.0)
            if here >= (sg.get("need") or min(GROUP_MIN, len(sg.get("group", [])))):
                for x in sg.get("group", []):
                    if self.state.get(x, {}).get("siege"):
                        self.state[x]["siege"]["go_at"] = w.t
            else:
                self._goto(u, stage)
                return True
        if sg.get("need") and not sg.get("in") and self._nearly_gathered(u, s):
            self._goto(u, self._stage_point(u.team, s))
            return True
        if sg.get("need") and not sg.get("in") and not self._gathered(u, s):
            return False                                   # Dec 23: the group never gathered: the push is off
        tgt = w.units.get(s.target) if s.target is not None else None
        if REST_HEAL and u.hp < REST_HP * u.max_hp and self._can_recall(u) and not any(
                f.kind == "hero" and f.alive and f.team != u.team and w.sees(u.team, f) and _d(f.pos, u.pos) <= REST_CLEAR
                for f in w.units.values()) and w.order_recall(u.uid):
            w.event("siege_end", name=u.name, team=u.team, target=sg["name"], why="went to heal",
                    struct_hp=round(s.hp / s.max_hp, 2))
            st["siege"] = None
            return True
        if u.hp < REST_HP * u.max_hp or (tgt is u and u.hp < TANK_ABOVE * u.max_hp):
            self._goto(u, self._stage_point(u.team, s))      # (c) step out, let another take the shots
            return True
        # (c) the group hits while the tower's shots are on a trooper, or on a teammate still healthy enough to
        # hold them (it keeps that target until it dies or leaves range)
        holder = tgt is not None and tgt.kind == "hero" and tgt.team == u.team and tgt is not u and \
            tgt.hp > REST_HP * tgt.max_hp
        tanked = (tgt is not None and tgt.kind == "trooper" and tgt.team == u.team) or holder
        tank = getattr(u, "role", None) in ("Frontline", "Bruiser") and u.hp > TANK_ABOVE * u.max_hp and \
            (tgt is None or tgt is u)                       # a front-liner takes the shots itself
        foe = "B" if u.team == "A" else "A"
        if sum(1 for x in w.units.values() if x.kind == "hero" and x.team == foe and not x.alive) >= DEAD_PUSH and \
                u.hp > TANK_ABOVE * u.max_hp:
            tank = True                                     # enemies dead: everyone hits it (the heat-up still bites)
        if tanked or tank:
            sg["stuck"] = None
        elif self._stand_in(u, s, tgt):
            tank = True
        if tanked or tank or s.hp < 0.1 * s.max_hp:
            if u.mode != "attack" or u.target != s.uid:
                w.order_attack(u.uid, s.uid)
            return True
        dx, dy = u.pos[0] - s.pos[0], u.pos[1] - s.pos[1]
        L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
        r = STRUCT_RANGE + 2.0
        self._goto(u, (round(s.pos[0] + dx / L * r, 3), round(s.pos[1] + dy / L * r, 3)))
        return True

    def _stand_in(self, u, s, tgt):
        """Dan, Dec 29 (1.2 hotfix, year1h #1193): a push with the Manticore or Tarrasque buff needs no Troopers, but with no
        front-liner there either everyone waited outside (150 s). Now the healthiest Hero there takes the shots; when
        he drops under TANK_ABOVE he steps out as usual and the next one takes over. Only after STAND_IN_WAIT s with
        nobody able to hit it (as the stand-off rule), so ordinary pushes stay as they were."""
        w = self.w
        if not STAND_IN or not self._buffed(u.team) or u.hp <= TANK_ABOVE * u.max_hp:
            return False
        sg = self.state[u.uid]["siege"]
        if tgt is not None:
            return tgt is u and bool(sg.get("stand"))
        if self._wave_at(u.team, s) or _d(u.pos, s.pos) > STRUCT_RANGE + STAGE_BACK + 10.0:
            sg["stuck"] = None
            return False
        if sg.get("stuck") is None:
            sg["stuck"] = w.t
        if not sg.get("stand") and w.t - sg["stuck"] < STAND_IN_WAIT:
            return False
        mates = [w.units[x] for x in self.lanes if w.units[x].team == u.team and w.units[x].alive and
                 (self.state[x].get("siege") or {}).get("sid") == s.uid]
        if any(getattr(m, "role", None) in ("Frontline", "Bruiser") and m.hp > TANK_ABOVE * m.max_hp and
               self._walk_time(m, s) <= NEARLY for m in mates):
            return False                                   # a front-liner is here or seconds away
        here = [m for m in mates if _d(m.pos, s.pos) <= STRUCT_RANGE + STAGE_BACK + 10.0]
        fit = [m for m in here if m.hp > TANK_ABOVE * m.max_hp]
        if len(here) < PUSH_NEED or u is not min(fit, key=lambda m: (-round(m.hp, 4), m.sym), default=None):
            return False
        if not sg.get("stand"):
            w.event("stand_in", name=u.name, team=u.team, target=s.name)
            for m in mates:
                self.state[m.uid]["siege"]["stand"] = True   # the next one needn't wait again on this push
        return True

    def _stage_point(self, team, s):
        """Outside structure s's range on the attackers' side (toward their own base)."""
        base = self.w.map.mainframe(team)
        dx, dy = base[0] - s.pos[0], base[1] - s.pos[1]
        L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
        r = STRUCT_RANGE + STAGE_BACK
        return (round(s.pos[0] + dx / L * r, 3), round(s.pos[1] + dy / L * r, 3))

    # ---------------- defence ----------------
    def defend_pass(self, team):
        w = self.w
        foe = "B" if team == "A" else "A"
        seen = [h for h in w.units.values() if h.kind == "hero" and h.team == foe and h.alive and w.sees(team, h)]
        for uid in self.lanes:
            st = self.state[uid]
            if w.units[uid].team == team and st.get("defend"):
                s = w.units.get(st["defend"]["sid"])
                if s is None or not s.alive or not any(_d(f.pos, s.pos) <= DEFEND_NEAR for f in seen):
                    st["defend"] = None
        for s in sorted((x for x in w.structs if x.team == team and x.alive), key=lambda x: -ORDER.get(x.skind, 0)):
            attackers = [f for f in seen if _d(f.pos, s.pos) <= DEFEND_NEAR]
            if not attackers:
                continue
            behind = w.t >= LANE_PHASE and self._lead(team) <= 1.0 / LEAD_AT
            group = self._free_for(team, s.pos, DEFEND_REACH_BEHIND if behind else DEFEND_REACH,
                                   lane=self._lane_of_struct(team, s))
            if not group:
                continue
            ratio = (self._side_strength(group) + self._struct_strength(s)) / max(1e-9, self._side_strength(attackers))
            if ratio >= DEFEND_STAKES.get(s.skind, 1.0):
                for h in group:
                    if not self.state[h.uid].get("defend"):
                        self.state[h.uid]["defend"] = {"sid": s.uid, "name": s.name}
                w.event("defend", team=team, target=s.name, heroes=[h.name for h in group], ratio=round(ratio, 2))
                return

    def _raiders(self, team, s):
        """Enemy Troopers and summons at building s, nearest first."""
        reach = max(RAID_FAR, STRUCT_RANGE + RAID_NEAR) if s.hp < RAID_HURT * s.max_hp else STRUCT_RANGE + RAID_NEAR
        return sorted((t for t in self.w.units.values() if t.kind == "trooper" and t.alive and t.team != team and
                       t.progress >= 0 and _d(t.pos, s.pos) <= reach),
                      key=lambda t: (round(_d(t.pos, s.pos), 4), t.sym))

    def clear_pass(self, team):
        """O2_BASE_CLEAR: send the nearest free Heroes to clear Troopers at an attackable Roost or the Effigy."""
        if not BASE_CLEAR:
            return
        w = self.w
        mine = [w.units[uid] for uid in sorted(self.lanes, key=lambda k: w.units[k].sym) if w.units[uid].team == team]
        raided = {s.uid: s for s in w.structs if s.team == team and s.alive and s.skind in BASE_HANDS and
                  w.hittable(s) and self._raiders(team, s)}
        for h in mine:
            c = self.state[h.uid].get("clear")
            if c and (not h.alive or c["sid"] not in raided):
                self.state[h.uid]["clear"] = None
        for s in sorted(raided.values(), key=lambda x: (-ORDER[x.skind], x.sym)):
            short = BASE_HANDS[s.skind] - sum((self.state[h.uid].get("clear") or {}).get("sid") == s.uid for h in mine)
            free = []
            for h in mine:
                st = self.state[h.uid]
                sg = w.units.get(st["siege"]["sid"]) if st.get("siege") else None
                if not h.alive or h.mode == "recall" or st.get("clear") or h.hp < CLEAR_HP * h.max_hp or \
                        self._fight_live(h) or (st.get("task") or {}).get("kind") in ("manticore", "tarrasque") or \
                        (sg is not None and sg.skind == "mainframe"):      # about to win the game: keep hitting
                    continue
                free.append(h)
            free.sort(key=lambda h: (round(_d(h.pos, s.pos) / max(1.0, w.eff_speed(h)), 4), h.sym))
            for h in free[:max(0, short)]:
                self.state[h.uid]["clear"] = {"sid": s.uid, "name": s.name}
                w.event("base_clear", name=h.name, team=team, target=s.name)

    def clear_act(self, u):
        """Walk home and kill what is hitting the building. A live fight, low health or an enemy Hero nearby ends it."""
        w, st = self.w, self.state[u.uid]
        s = w.units.get(st["clear"]["sid"]) if st.get("clear") else None
        ts = self._raiders(u.team, s) if s is not None and s.alive else []
        if not ts or u.hp < CLEAR_HP * u.max_hp or self._fight_live(u):
            st["clear"] = None
            return False
        t = min(ts, key=lambda x: (round(_d(x.pos, u.pos), 4), x.sym))
        if _d(t.pos, u.pos) <= w.eff_range(u) + 2.0:
            if u.mode != "attack" or u.target != t.uid:
                w.order_attack(u.uid, t.uid)
        else:
            self._goto(u, t.pos)
        return True

    def defend_act(self, u):
        """Stand inside its own structure's range, between it and the attackers; the fight calls do the rest."""
        w, st = self.w, self.state[u.uid]
        s = w.units.get(st["defend"]["sid"]) if st.get("defend") else None
        if s is None or not s.alive:
            st["defend"] = None
            return False
        foes = [f for f in w.units.values() if f.kind == "hero" and f.team != u.team and f.alive and
                _d(f.pos, s.pos) <= DEFEND_NEAR]
        if not foes:
            return False
        f = min(foes, key=lambda x: (_d(x.pos, s.pos), x.sym))
        dx, dy = f.pos[0] - s.pos[0], f.pos[1] - s.pos[1]
        L = max(1e-9, (dx * dx + dy * dy) ** 0.5)
        r = min(L, STRUCT_RANGE * 0.6)
        self._goto(u, (round(s.pos[0] + dx / L * r, 3), round(s.pos[1] + dy / L * r, 3)))
        return True
