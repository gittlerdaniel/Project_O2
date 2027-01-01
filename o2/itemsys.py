"""Phase 5: items. A mixin used by World: buying and selling, item stats, passive effects and actives.

Where a Hero may buy is not decided yet (asked in the Phase 5 report), so buying works anywhere for now.
"""
from .geometry import dist
from .items import ITEMS, MAX_ITEMS, CDR_CAP, SELL_SHARE, PEN_CAP, TENACITY_KINDS, FLASK, GROW_KEYS, grow_frac

# Crowd-control dispel (Duelist's Sash, Shepherd's Crook): crowd control only (Hero Roster conventions, Dec 13); slows,
# damage over time and shreds stay (only a full dispel removes those).
CC_KINDS = ("stun", "root", "disarm", "knockup", "tethered", "silence", "taunt", "ground", "nearsight", "leash",
            "fear")                         # fear: groundwork, no fear in the launch 30 yet (design chat, Dec 15)


class ItemMixin:
    # ---------------- buying ----------------
    def buy(self, uid, name, anywhere=False):
        """Dan, Dec 9: in base or at a neutral lane shop. anywhere=True is for tests and scripts only."""
        u = self.units[uid]
        it = ITEMS.get(name)
        why = None
        if not anywhere and not self.at_shop(u):
            why = "not at a shop"
        elif it is None:
            why = "no such item"
        elif name in u.items:
            why = "already has it"                       # Dan, Dec 9: no duplicates
        elif len(u.items) >= MAX_ITEMS:
            why = "no free slot"                         # 5 items at most
        elif u.souls + 1e-9 < it["cost"]:
            why = "not enough souls"
        if why:
            self.event("buy_fail", name=u.name, team=u.team, item=name, why=why)
            return False
        u.souls -= it["cost"]
        old_max = u.max_hp
        u.items.append(name)
        if name == FLASK:
            u.flask_charges = it["flask_charges"]
        self._refresh_stats(u)
        u.hp += u.max_hp - old_max                       # bought health is added to current health too
        self.event("buy", name=u.name, team=u.team, item=name, cost=it["cost"], bank=round(u.souls, 1))
        return True

    def sell(self, uid, name, anywhere=False):
        u = self.units[uid]
        if not anywhere and not self.at_shop(u):
            self.event("sell_fail", name=u.name, item=name, why="not at a shop")
            return False
        if name not in u.items:
            self.event("sell_fail", name=u.name, item=name)
            return False
        u.items.remove(name)
        refund = ITEMS[name]["cost"] * SELL_SHARE        # half back (Dan, Dec 8)
        if name == FLASK:
            u.flask_charges = 0
        u.souls += refund
        self._refresh_stats(u)
        u.hp = min(u.hp, u.max_hp)
        self.event("sell", name=u.name, team=u.team, item=name, refund=refund, bank=round(u.souls, 1))
        return True

    def item_total(self, u, key):
        tot = 0.0
        for n in getattr(u, "items", ()):
            it = ITEMS[n]
            v = it.get(key, 0.0)
            if v and it.get("grows") and key in GROW_KEYS:
                v *= grow_frac(self.t)                   # Hunter's Knife, Beggar's Purse (Dan, Dec 14)
            tot += v
        return tot

    def has_item(self, u, name):
        return name in getattr(u, "items", ())

    def _refresh_stats(self, u):
        """Recompute AD and max health from level and items (League style: bought stats add straight on)."""
        d = u.data
        lv = u.level
        u.max_hp = float(d.get("health", 0) + d.get("health_per_level", 0) * (lv - 1)) + self.item_total(u, "health")
        u.base_damage = d.get("attack_damage", 0.0) * (1 + d.get("attack_growth_pct", 0.0) / 100.0 * (lv - 1)) \
            + d.get("attack_damage_per_level", 0.0) * (lv - 1) + self.item_total(u, "ad")     # O2: flat per level
        u.damage = (u.base_damage + self.ad_flat(u)) * (1 + self.ad_pct(u))
        if getattr(u, "mount", None):                            # Flynn: the pair's health splits 70/30 (Dec 15)
            self.mount_split(u)
        u.max_hp += sum(o[0] for o in getattr(u, "overhealth", ()))      # 1.3 (Dan, Dec 30): real extra health
        if "attack_speed_per_level" in d:                       # O2 Heroes: attack speed grows by a % per level
            u.attack_speed = d.get("attack_speed", 1.0) * (1 + d["attack_speed_per_level"] * (lv - 1))

    def ad_pct(self, u):
        """Bonus AD as a share of AD (Fan Favorite)."""
        return sum(v for v, *_ in self._st(u, "ad_pct")) if getattr(u, "st", None) is not None else 0.0

    def ad_flat(self, u):
        """Flat bonus AD from statuses (Wild Gallop)."""
        st = sum(v for v, *_ in self._st(u, "ad_flat")) if getattr(u, "st", None) is not None else 0.0
        if getattr(u, "stoke", None):                                # Crucible's Stoking Blaze (Dec 16)
            st += self.stoke_ad(u)
        if getattr(u, "kind", None) == "hero" and getattr(u, "ab", None):   # Perra's Talon Strike, alone (Dec 16)
            st += self.talon_ad(u)
        return st

    def cdr(self, u):
        return min(CDR_CAP, self.item_total(u, "cdr"))   # adds up, capped at 40% (Dan, Dec 9)

    def heal_power(self, u):
        """Healing and barrier power from items (Healer's Charm, Saint's Reliquary): adds up."""
        return self.item_total(u, "heal_power") if getattr(u, "kind", None) == "hero" else 0.0

    def penetration(self, a, dtype):
        """Share of the target's AD or Spell Resist that a's items ignore: adds up, capped at 25% (Items doc)."""
        if getattr(a, "kind", None) != "hero" or dtype not in ("ad", "sd"):
            return 0.0
        return min(PEN_CAP, self.item_total(a, "pen_" + dtype))

    def tenacity_duration(self, tgt, kind, dur):
        """Iron Will: crowd control on the holder lasts 20% less."""
        if kind in TENACITY_KINDS and getattr(tgt, "kind", None) == "hero":
            ten = self.item_total(tgt, "tenacity")
            if ten:
                return dur * (1 - ten)
        return dur

    def item_dealt_mult(self, a, v):
        """Damage multipliers from items 16-25: Finisher's Edge and Reaper's Scythe (Heroes below 50% health),
        Kobold Cleaver (troopers), Beastbane Harness (monsters)."""
        m = 1.0
        if v.kind == "hero" and v.hp < 0.5 * v.max_hp:
            m *= 1 + self.item_total(a, "low_dmg")
        elif v.kind == "trooper":
            m *= 1 + self.item_total(a, "trooper_dmg")
        elif v.kind == "neutral":
            m *= 1 + self.item_total(a, "monster_dmg")
        return m

    def scorch_tick(self):
        """Scorching Staff's burn: a quarter of it a second, on whatever max health the target has then. Normal Spell
        Damage (resists, barriers, kill credit), flagged as an item hit so it sets off no other item or lifesteal."""
        for v in self.units.values():
            if v.kind != "hero" or not v.scorched:
                continue
            if not v.alive:
                v.scorched.clear()
                continue
            it = ITEMS["Scorching Staff"]
            for uid, b in sorted(v.scorched.items()):
                if self.t + 1e-9 < b["next"]:
                    continue
                b["next"] = round(b["next"] + 1.0, 6)
                self.carry.append({"src": self.units[uid], "tgt": v, "amt": it["scorch"] / it["scorch_time"] * v.max_hp,
                                   "type": "sd", "basic": False, "ability": "Scorching Staff", "heal_frac": 0.0,
                                   "item": True})
                if b["next"] > b["until"] + 1e-9:
                    del v.scorched[uid]

    def item_upkeep_tick(self):
        """Per tick: Beggar's Purse soul income, Field Rations' regen on the nearest ally, growing starters' stats
        (their added max health is added to current health too, like a buy) and flask refills in base."""
        dt = self._dt()
        for u in self.units.values():
            if u.kind != "hero" or not getattr(u, "items", None):
                continue
            if any(ITEMS[n].get("grows") for n in u.items):
                old_max = u.max_hp
                self._refresh_stats(u)
                if u.alive:
                    u.hp = min(u.max_hp, u.hp + max(0.0, u.max_hp - old_max))
            if FLASK in u.items and getattr(u, "flask_charges", 0) < ITEMS[FLASK]["flask_charges"] \
                    and self.at_shop(u) == "base":
                u.flask_charges = ITEMS[FLASK]["flask_charges"]
            rate = self.item_total(u, "soul_rate")
            if rate:
                u.souls += rate * dt                     # souls only, no XP (PICK); not counted as earned
                if "purse_souls" in getattr(u, "stats", {}):
                    u.stats["purse_souls"] += rate * dt  # 1.1: reports count it
            reg = self.item_total(u, "ally_regen")
            if reg and u.alive:
                r = max(ITEMS[n].get("ally_radius", 0.0) for n in u.items)
                mates = [m for m in self.units.values() if m.kind == "hero" and m.team == u.team and m.alive
                         and m is not u and dist(m.pos, u.pos) <= r + 1e-9]
                if mates:
                    m = min(mates, key=lambda x: (round(dist(x.pos, u.pos), 6), x.sym))
                    m.hp = min(m.max_hp, m.hp + reg * dt * self.heal_mult(m))

    def _dt(self):
        from .world import DT
        return DT

    def item_takedown(self, h):
        """Reaper's Scythe: a Hero kill or assist heals 10% of max health."""
        p = self.item_total(h, "takedown_heal")
        if p and h.alive:
            self.heal(h, p * h.max_hp, h, power=False)

    def item_monster_kill(self, h):
        """Beastbane Harness: killing a monster heals 8% of max health."""
        p = self.item_total(h, "monster_heal")
        if p and h.alive:
            self.heal(h, p * h.max_hp, h, power=False)

    def item_thorns(self, v, e):
        """Barbed Gauntlet: a Hero that basic-attacks the holder takes 20 + 2% of the holder's max health
        (Spell damage), landing next tick. Not lifesteal, not an ability (no on-ability item effects)."""
        a = e["src"]
        if not (e["basic"] and a is not None and a.kind == "hero" and v.kind == "hero" and a.team != v.team):
            return
        th = self.item_total(v, "thorns")
        if th:
            amt = th + self.item_total(v, "thorns_pct") * v.max_hp
            self.carry.append({"src": v, "tgt": a, "amt": amt, "type": "sd", "basic": False,
                               "ability": "Barbed Gauntlet", "heal_frac": 0.0, "item": True})

    def heal_mult(self, u):
        return 1 - max([s[0] for s in self._st(u, "heal_cut")] or [0.0])

    def untouchable(self, u):
        return self._has(u, "untouchable")

    # ---------------- actives ----------------
    def order_item(self, uid, name, point=None, target=None):
        u = self.units[uid]
        it = ITEMS.get(name)
        if not u.alive or it is None or name not in u.items or not it.get("active"):
            return self._item_fail(u, name, "no such active")
        if u.mode == "recall":
            u.mode = "idle"                                   # using an item cancels a recall
        if self.t + 1e-9 < u.item_cd.get(name, 0.0):
            return self._item_fail(u, name, "on cooldown")
        kind = it["active"]
        if self.untouchable(u):
            return self._item_fail(u, name, "untouchable")
        if kind != "cleanse" and self.stunned(u):        # only Duelist's Sash works while stunned
            return self._item_fail(u, name, "stunned")
        if kind == "blink" and self.grounded(u):          # grounding: no dashes, blinks or leaps
            return self._item_fail(u, name, "grounded")
        if kind == "flask":
            if getattr(u, "flask_charges", 0) <= 0:
                return self._item_fail(u, name, "no charges")
            u.flask_charges -= 1
        u.item_cd[name] = round(self.t + it["cd"], 6)
        if kind == "flask":                                  # keeps healing through damage (Dan, Dec 14)
            self.add_status(u, "regen", it["flask_heal"] / it["flask_time"], it["flask_time"] + 0.5 * self._dt(), u,
                            {"from": "flask"})             # +half a tick: exactly flask_time worth of ticks
        elif kind == "haste":
            self.add_status(u, "move_pct", it["move_pct"], it["duration"], u)
        elif kind == "cleanse":
            self._dispel(u)                              # remove every crowd control enemies put on the Hero
            self.add_status(u, "unstoppable", 1, it["duration"], u)
        elif kind == "blink":
            if point is None:
                return self._item_fail(u, name, "no point")
            d = dist(u.pos, point)
            to = point if d <= it["distance"] else (u.pos[0] + (point[0] - u.pos[0]) * it["distance"] / d,
                                                    u.pos[1] + (point[1] - u.pos[1]) * it["distance"] / d)
            u.pos, _ = self._clip(u.pos, to)
            u.path, u.wp = [], 0
        elif kind == "stasis":
            self.add_status(u, "untouchable", 1, it["duration"], u)
            u.cast, u.channel = None, None
        elif kind == "banner":
            for v in self._allies_in(u, it["radius"]):
                self.grant_barrier(v, it["barrier"] + it.get("barrier_pct", 0.0) * v.max_hp, self.t + it["duration"], u)
        elif kind == "relic":                                # Saint's Reliquary: heal allies 10% of their max health
            for v in self._allies_in(u, it["radius"]):
                self.heal(v, it["heal_pct"] * v.max_hp, u)
        elif kind == "crook":                                # Shepherd's Crook: dispel one ally's crowd control
            v = self.units.get(target) if target is not None else None
            if v is None or not v.alive or v.team != u.team or v.kind != "hero" or dist(v.pos, u.pos) > it["reach"] + 1e-9:
                u.item_cd[name] = 0.0
                return self._item_fail(u, name, "no ally in reach")
            self._dispel(v)
            self.add_status(v, "move_pct", it["move_pct"], it["duration"], u)
        elif kind == "warhorn":                              # Warhorn of Marching: you and allies near move faster
            for v in self._allies_in(u, it["radius"]):
                self.add_status(v, "move_pct", it["move_pct"], it["duration"], u)
        elif kind == "cloak":                                # Shadow Cloak: invisible 2 s; attacking or casting breaks it
            u.invis = {"until": self.t + it["duration"]}
        self.event("item_active", name=u.name, team=u.team, item=name)
        return True

    def _dispel(self, u):
        for k in CC_KINDS:
            u.st[k] = [s_ for s_ in u.st.get(k, []) if s_[2] == u.uid]
        if u.motion and u.motion.get("forced"):
            u.motion = None

    def _allies_in(self, u, radius):
        if self._start:
            return self.allies_near(u, u.pos, radius)
        return [x for x in self.units.values() if x.kind == "hero" and x.team == u.team and x.alive
                and dist(x.pos, u.pos) <= radius + 1e-9]

    def _item_fail(self, u, name, why):
        self.event("item_fail", name=u.name, team=u.team, item=name, why=why)
        return False

    # ---------------- passive hooks ----------------
    def _item_basic_hit(self, a, v, entry):
        """Giant's Blade (every third basic attack +50% AD) and Armor Cracker (stacking AD shred on Heroes)."""
        if self.has_item(a, "Giant's Blade"):
            it = ITEMS["Giant's Blade"]
            a.attack_count += 1
            if a.attack_count % it["every"] == 0:
                entry["amt"] += it["bonus_ad"] * a.damage
                entry["giant"] = True
        if v.kind == "hero" and self.has_item(a, "Armor Cracker"):
            it = ITEMS["Armor Cracker"]
            self.cc(v, "shred", it["shred"], it["shred_time"], a, {"type": "ad", "from": "cracker"})
        if not getattr(a, "items", None):
            return
        if v.kind == "hero":
            hob = self.item_total(a, "hobble")                  # Hobbling Bolt
            if hob:
                self.cc(v, "slow", hob, max(ITEMS[n].get("hobble_time", 0.0) for n in a.items), a)
            pr = self.item_total(a, "prowl")                    # Prowler (Dan, Dec 14)
            if pr:
                quiet = max(ITEMS[n].get("prowl_quiet", 0.0) for n in a.items)
                last = max([a.hit_hero_at] + list(a.hero_hits.values()))
                if self.t - last >= quiet - 1e-9:
                    self.cc(v, "slow", pr, max(ITEMS[n].get("prowl_time", 0.0) for n in a.items), a,
                            {"from": "prowler"})
                    entry["prowl"] = True
        far = self.item_total(a, "far_dmg")                     # Longbow of the Marches
        if far:
            at = max(ITEMS[n].get("far_at", 0.0) for n in a.items)
            if dist(a.pos, v.pos) > at * self.eff_range(a) + 1e-9:
                entry["amt"] *= 1 + far
        mh = self.item_total(a, "maxhp_hit")                    # Trollhunter's Edge
        if mh and v.kind != "structure":
            x = mh * v.max_hp
            if v.kind in ("trooper", "neutral"):
                x = min(x, max(ITEMS[n].get("maxhp_cap", 0.0) for n in a.items))
            entry["amt"] += x

    def _ambush_hit(self, a, v, e, used):
        """Backstabber's Blade (Dan, Dec 28): the first hit of ANY kind on an enemy Hero after 5 s without fighting
        one also deals 80% of the holder's AD, as AD damage. One target, once per opening. Returns the extra hit
        or None. (Before 1.2 only a basic attack counted, so an ability opener used the bonus up.)"""
        if a is None or a.kind != "hero" or v.kind != "hero" or a.team == v.team or a.uid in used \
                or e.get("item") or e.get("shared"):
            return None
        amb = self.item_total(a, "ambush")
        if not amb:
            return None
        quiet = max(ITEMS[n].get("ambush_quiet", 0.0) for n in a.items)
        if self.t - max([a.hit_hero_at] + list(a.hero_hits.values())) < quiet - 1e-9:
            return None
        used.add(a.uid)
        self.event("item_trigger", name=a.name, team=a.team, item="Backstabber's Blade", on=v.name)
        return {"src": a, "tgt": v, "amt": amb * a.damage, "type": "ad", "basic": False,
                "ability": "Backstabber's Blade", "heal_frac": 0.0}

    def _fury_hit(self, a, v, e, used):
        """Focused Fury (Dan, Dec 28): the first ABILITY hit on an enemy Hero after 5 s without fighting one also deals
        25% of the holder's SD. Hitting first with a basic attack, or being hit, uses the quiet up. Returns the hit or None."""
        if a is None or a.kind != "hero" or v.kind != "hero" or a.team == v.team or a.uid in used or e["basic"] \
                or not e.get("ability") or e["ability"] in ITEMS or e.get("item") or e.get("shared"):
            return None
        fury = self.item_total(a, "fury")
        if not fury:
            return None
        quiet = max(ITEMS[n].get("fury_quiet", 0.0) for n in a.items)
        if self.t - max([a.hit_hero_at] + list(a.hero_hits.values())) < quiet - 1e-9:
            return None
        used.add(a.uid)
        self.event("item_trigger", name=a.name, team=a.team, item="Focused Fury", on=v.name)
        return {"src": a, "tgt": v, "amt": fury * self.spirit(a), "type": "sd", "basic": False,
                "ability": "Focused Fury", "heal_frac": 0.0}

    def _item_after_damage(self, a, v, e):
        """Runs for each landed hit from Hero `a`: Wound Fester and Spellshredder."""
        if v.kind != "hero" or a.team == v.team or e.get("item"):
            return                                              # Barbed Gauntlet's thorns trigger nothing else
        if self.has_item(a, "Wound Fester"):
            it = ITEMS["Wound Fester"]
            self.cc(v, "heal_cut", it["heal_cut"], it["duration"], a, {"from": "fester"})
        b = self.item_total(a, "belt")                          # Pit Fighter's Belt: one stack a tick, 5 at most
        if b:
            mine = [s for s in a.st.get("resist", []) if s[3].get("from") == "belt" and s[1] > self.t + 1e-9]
            if not any(abs(s[1] - (self.t + ITEMS["Pit Fighter's Belt"]["belt_time"])) < 1e-9 for s in mine):
                mine = sorted(mine, key=lambda s: s[1])[-(ITEMS["Pit Fighter's Belt"]["belt_stacks"] - 1):]
                a.st["resist"] = [s for s in a.st.get("resist", []) if s[3].get("from") != "belt"] + mine
                self.add_status(a, "resist", b, ITEMS["Pit Fighter's Belt"]["belt_time"], a,
                                {"type": "both", "from": "belt"})
        if e.get("ability") and not e.get("basic") and not e.get("shared") and e["ability"] not in ITEMS \
                and self.has_item(a, "Scorching Staff"):
            mine = v.scorched.setdefault(a.uid, {"next": round(self.t + 1.0, 6)})
            mine["until"] = round(self.t + ITEMS["Scorching Staff"]["scorch_time"], 6)     # the once-a-second beat goes on
        if e.get("ability") and not e.get("basic") and self.has_item(a, "Spellshredder"):
            it = ITEMS["Spellshredder"]
            v.st["shred"] = [s for s in v.st.get("shred", []) if not (s[2] == a.uid and s[3].get("from") == "spellshred")]
            self.cc(v, "shred", it["shred"], it["duration"], a, {"type": "sd", "from": "spellshred"})

    def _item_low_health(self, v):
        """Warded Bulwark: dropping below 30% health gives a 300 barrier for 5 s (60 s cooldown).
        Safeguard (Dan, Dec 14): an allied holder whose nearest allied Hero within 12 m is v shields v."""
        if v.kind == "hero" and v.alive:
            self._safeguard(v)
        if v.kind == "hero" and v.alive and self.has_item(v, "Warded Bulwark"):
            it = ITEMS["Warded Bulwark"]
            if v.hp < it["below"] * v.max_hp and self.t + 1e-9 >= v.item_cd.get("Warded Bulwark", 0.0):
                v.item_cd["Warded Bulwark"] = round(self.t + it["cd"], 6)
                v.barriers.append([it["barrier"] + it.get("barrier_pct", 0.0) * v.max_hp, self.t + it["duration"], 0.0])
                self.event("item_trigger", name=v.name, team=v.team, item="Warded Bulwark")

    def _safeguard(self, v):
        it = ITEMS["Safeguard"]
        if v.hp >= it["guard_below"] * v.max_hp:
            return
        for h in sorted(self.units.values(), key=lambda x: x.sym):
            if h.kind != "hero" or h is v or not h.alive or h.team != v.team or "Safeguard" not in h.items:
                continue
            if self.t + 1e-9 < h.item_cd.get("Safeguard", 0.0):
                continue
            mates = [m for m in self.units.values() if m.kind == "hero" and m.team == h.team and m.alive
                     and m is not h and dist(m.pos, h.pos) <= it["guard_radius"] + 1e-9]
            if not mates or min(mates, key=lambda x: (round(dist(x.pos, h.pos), 6), x.sym)) is not v:
                continue
            h.item_cd["Safeguard"] = round(self.t + it["guard_cd"], 6)
            self.grant_barrier(v, it["guard"] + it["guard_pct"] * h.max_hp, self.t + it["guard_time"], h, power=False)
            self.event("item_trigger", name=h.name, team=h.team, item="Safeguard", on=v.name)
            return

    def _cap_cracker(self, v):
        """Armor Cracker stacks up to 3 times: keep the 3 newest stacks from each source."""
        sh = v.st.get("shred", [])
        mine = [s for s in sh if s[3].get("from") == "cracker"]
        if len(mine) > ITEMS["Armor Cracker"]["stacks"]:
            by = {}
            for s in mine:
                by.setdefault(s[2], []).append(s)
            keep = []
            for src, lst in by.items():
                keep += sorted(lst, key=lambda s: s[1])[-ITEMS["Armor Cracker"]["stacks"]:]
            v.st["shred"] = [s for s in sh if s[3].get("from") != "cracker"] + keep
