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
  7. otherwise stand behind its own wave and last hit; never inside an enemy structure's range.

Skill: each last-hit chance succeeds with a chance set by the Hero's rating (PLACEHOLDER curve, see LH_CHANCE).
"""
from .geometry import dist as _raw_dist


def dist(a, b):
    """Distances the brain compares are rounded, so mirrored positions (equal up to float noise) decide alike."""
    return round(_raw_dist(a, b), 4)
from .items import ITEMS, TIER_COST, MAX_ITEMS
from .kits import stat
from .world import DT, STRUCT_RANGE, ACQUIRE

DECIDE_EVERY = 0.5
SAFE_MARGIN = 2.0              # m outside an enemy structure's range
LOW_HP = 0.30                  # back under 30% (Phase 6 plan)
TRADE_LEAD = 0.10
TRADE_TIME = 2.0
BEHIND = {"melee": 3.0, "ranged": 6.0}   # m behind the front of the own wave (placeholder)
POKE_KINDS = ("bolt", "orb", "net", "chill_cone", "drain_cone", "spray", "cone_strike")
SELF_KINDS = ("self_barrier", "self_buff", "reflect_barrier", "stance", "rally")
NEAR_KINDS = ("aura", "spin", "self_bomb", "pulse", "slam", "global_pulse", "tether")
LEAP_KINDS = ("leap_slam", "launch")

BUILDS = {   # draft role build lists (Phase 6 plan); bought in order
    "Manzo": ["Hearty Charm", "Chainmail", "Titan Carapace", "Resilience", "Guardian Banner", "Spirit Bulwark",
              "Duelist's Sash"],
    "Cyrus": ["Focus Charm", "Magic Talisman", "Guardian Banner", "Echo Stone", "Titan Carapace", "Archmage's Orb",
              "Last Stand"],
    "Krixx": ["Crystal Essence", "Focus Charm", "Archmage's Orb", "Echo Stone", "Spellshredder", "Soul Drinker",
              "Last Stand"],
    "Zofia": ["Hip Dagger", "Squire's Sword", "Giant's Blade", "Storm Gauntlet", "Bloodthirst", "Wound Fester",
              "Resilience"],
    "Okafor": ["Hearty Charm", "Crystal Essence", "Spirit Bulwark", "Soul Drinker", "Duelist's Sash",
               "Titan Carapace", "Resilience"],
    "Nyra": ["Hunter's Knife", "Squire's Sword", "Wound Fester", "Giant's Blade", "Blink", "Bloodthirst",
             "Resilience"],
}


def lh_chance(rating):
    """PLACEHOLDER: chance a last-hit attempt is timed right. Scaled over OVERDRIVE's rating range 45-98:
    45 -> 50%, 98 -> 95% (75 -> 75.5%, 80 -> 79.7%, 70 -> 71.2%)."""
    r = max(45.0, min(98.0, float(rating)))
    return 0.50 + (r - 45.0) / 53.0 * 0.45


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


class Brain:
    def __init__(self, world, lanes):
        """lanes: Hero uid -> 'left' | 'mid' | 'right' (named as that Hero's team sees them)."""
        self.w = world
        self.lanes = dict(lanes)
        self.next_decide = 0.0
        self.state = {uid: {"trade_until": -1.0, "missed": set(), "goal": None, "duo": None} for uid in lanes}
        self.stats = {uid: {"lh_tries": 0, "lh_ok": 0, "recalls_low": 0, "recalls_shop": 0, "trades": 0,
                            "pokes": 0, "allins": 0} for uid in lanes}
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

    def _burst(self, u, v):
        """Rough 3 s damage: basic attacks plus every ready damage ability (Phase 6 plan)."""
        d = self._hit(u, v) * self.w.eff_attack_speed(u) * 3.0
        for i in range(len(u.ab or [])):
            if self._ready(u, i) and u.kit[i]["kind"] not in SELF_KINDS + ("trap",):
                d += self._ab_damage(u, i) * (1 - self.w.resist(v, "sd"))
        return d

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
            if a["kind"] in SELF_KINDS:
                ok = True
            elif a["kind"] in NEAR_KINDS:
                ok = d <= stat(a, "radius", t)
            elif a["kind"] in LEAP_KINDS:
                ok, kw = d <= stat(a, "distance", t), {"point": v.pos}
            elif a["kind"] == "kick":
                ok, kw = d <= stat(a, "range", t), {"target": v.uid}
            elif "range" in a:
                ok, kw = d <= stat(a, "range", t), {"point": v.pos}
            if ok and self.w.order_cast(u.uid, i, **kw):
                n += 1
        return n

    def _goto(self, u, p):
        st = self.state[u.uid]
        if u.mode == "move" and st["goal"] is not None and dist(st["goal"], p) < 1.5:
            return
        if dist(u.pos, p) < 0.5:
            st["goal"] = p
            if u.mode not in ("idle", "move"):
                self.w.order_hold(u.uid)
            return
        st["goal"] = p
        self.w.order_move(u.uid, p)

    def _lane_s(self, u, path):
        """Roughly how far along its lane path the Hero stands (nearest of 1 m samples)."""
        L = _length(path)
        return float(min(range(0, int(L) + 1), key=lambda k: (dist(_point_at(path, k), u.pos), k)))

    # ---------------- shopping ----------------
    def _next_item(self, u):
        sold = self.state[u.uid].setdefault("sold", set())
        return next((n for n in BUILDS.get(u.name, []) if n not in u.items and n not in sold), None)

    def _next_cost(self, u):
        n = self._next_item(u)
        return TIER_COST[ITEMS[n]["tier"]] if n else None

    def shop(self, u):
        while True:
            n = self._next_item(u)
            if n is None:
                return
            cost = TIER_COST[ITEMS[n]["tier"]]
            if len(u.items) >= MAX_ITEMS:
                t1 = [x for x in u.items if ITEMS[x]["tier"] == 1]
                if ITEMS[n]["tier"] == 1 or not t1 or u.souls + TIER_COST[1] * 0.5 < cost:
                    return
                build = BUILDS.get(u.name, [])
                out = min(t1, key=lambda x: (x in build, build.index(x) if x in build else 0, x))   # off-build first
                if self.w.sell(u.uid, out):
                    self.state[u.uid].setdefault("sold", set()).add(out)
            if u.souls + 1e-9 < cost or not self.w.buy(u.uid, n):
                return

    # ---------------- per tick ----------------
    def tick(self):
        """Call once before every World.step()."""
        w = self.w
        if w.t + 1e-9 >= self.next_decide:
            self.next_decide = round(w.t + DECIDE_EVERY, 6)
            for uid in sorted(self.lanes, key=lambda k: w.units[k].sym):
                self._decide(w.units[uid])
        for uid in sorted(self.lanes, key=lambda k: w.units[k].sym):
            self._last_hit(w.units[uid])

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
        s = self.stats[u.uid]
        s["lh_tries"] += 1
        if w.roll("lh", u.name, self.lanes[u.uid], best.sym, round(w.t, 1)) < lh_chance(u.rating):
            s["lh_ok"] += 1
            w.order_attack(u.uid, best.uid)
        else:
            st["missed"].add(best.uid)
            w.event("lh_miss", name=u.name, team=u.team, trooper=best.name)

    def _decide(self, u):
        w, st = self.w, self.state[u.uid]
        lane = self.lanes[u.uid]
        st["busy"] = False
        if not u.alive or u.mode == "recall" or getattr(u, "cast", None):
            st["busy"] = u.alive
            return
        path = w.map.lane_paths[u.team][lane]
        # 1. in base: shop
        if w.at_shop(u) == "base":
            self.shop(u)
        hp = u.hp / u.max_hp
        foes = self._visible_enemies(u, "hero", 40.0)
        foe = min(foes, key=lambda v: (round(dist(u.pos, v.pos), 6), v.sym)) if foes else None
        safe = self._safe_s(u, lane)
        home_s = min(self._own_tower_s(u, lane), safe)
        # 1b. enemy troopers have turned on it: step back out of their reach
        aggro = [t for t in self._visible_enemies(u, "trooper", 20.0) if t.target == u.uid]
        if aggro and hp < 0.9:
            self._goto(u, _point_at(path, max(0.0, self._lane_s(u, path) - 8.0)))
            st["busy"] = True
            return
        # 2. low health: back off, then recall
        if hp < LOW_HP:
            near = [v for v in foes if dist(u.pos, v.pos) <= 20.0]
            if not near and not aggro and w.at_shop(u) != "base":
                if w.order_recall(u.uid):
                    self.stats[u.uid]["recalls_low"] += 1
                    st["busy"] = True
                    return
            self._goto(u, _point_at(path, max(0.0, home_s - 8.0)))
            st["busy"] = True
            return
        # 3. shop trip
        cost = self._next_cost(u)
        if cost is not None and u.souls >= cost and w.at_shop(u) != "base" and \
                not self._visible_enemies(u, "trooper", 15.0) and not [v for v in foes if dist(u.pos, v.pos) <= 20]:
            if w.order_recall(u.uid):
                self.stats[u.uid]["recalls_shop"] += 1
                st["busy"] = True
                return
        if foe is not None and not self._under_enemy_tower(u.team, foe.pos) and \
                not self._under_enemy_tower(u.team, u.pos):
            # 4. kill attempt
            partner = w.units.get(st["duo"]) if st["duo"] else None
            burst = self._burst(u, foe)
            if partner is not None and partner.alive and dist(partner.pos, foe.pos) <= 15.0:
                burst += self._burst(partner, foe)
            if dist(u.pos, foe.pos) <= 15.0 and burst >= foe.hp:
                if u.mode != "attack" or u.target != foe.uid:
                    self.stats[u.uid]["allins"] += 1
                    w.event("all_in", name=u.name, team=u.team, at=foe.name)
                    w.order_attack(u.uid, foe.uid)
                self._cast_at(u, foe, SELF_KINDS + NEAR_KINDS + LEAP_KINDS + POKE_KINDS + ("kick",))
                st["busy"] = True
                return
            # 5. trade
            if w.t < st["trade_until"]:
                if hp < 0.5 or not w.sees(u.team, foe):
                    st["trade_until"] = -1.0
                else:
                    st["busy"] = True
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
            if not self._visible_enemies(u, "trooper", ACQUIRE + 1.0) and self._cast_at(u, foe, POKE_KINDS):
                self.stats[u.uid]["pokes"] += 1
                return
        if u.mode == "attack":
            tgt = w.units.get(u.target)
            if tgt is not None and tgt.alive and tgt.kind == "trooper":
                return                                   # a last hit in flight
        # 7. stand behind the own wave, outside enemy structure range
        front = self._front(u, lane)
        s = home_s + 3.0 if front is None else front - BEHIND[self._melee(u)]
        s = max(0.0, min(s, safe))
        p = _point_at(path, s)
        q = _point_at(path, s + 1.0)
        L = dist(p, q) or 1.0
        nx, ny = -(q[1] - p[1]) / L, (q[0] - p[0]) / L
        side = st["side"]
        spot = (p[0] + nx * side, p[1] + ny * side)
        # within last-hit reach of the nearest enemy trooper, if that spot is safe
        ets = self._visible_enemies(u, "trooper", 30.0)
        if ets and self._melee(u) == "melee":
            # melee: step in only for a trooper that will be last-hittable by the time it gets there
            soon = []
            for v in ets:
                dps = sum(t.damage * t.attack_speed for t in w.units.values() if t.alive and t.team == u.team
                          and t.target == v.uid and t.kind in ("trooper", "structure"))
                walk = max(0.0, dist(u.pos, v.pos) - w.eff_range(u)) / max(1.0, w.eff_speed(u))
                if v.hp - self._hit(u, v) <= dps * (walk + 0.5) and v.uid not in st["missed"]:
                    soon.append(v)
            ets = soon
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
