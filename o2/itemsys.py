"""Phase 5: items. A mixin used by World: buying and selling, item stats, passive effects and actives.

Where a Hero may buy is not decided yet (asked in the Phase 5 report), so buying works anywhere for now.
"""
from .geometry import dist
from .items import ITEMS, MAX_ITEMS, CDR_CAP, SELL_SHARE

CC_KINDS = ("stun", "root", "disarm", "slow", "knockup", "tethered", "shred", "amp")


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
        u.souls += refund
        self._refresh_stats(u)
        u.hp = min(u.hp, u.max_hp)
        self.event("sell", name=u.name, team=u.team, item=name, refund=refund, bank=round(u.souls, 1))
        return True

    def item_total(self, u, key):
        return sum(ITEMS[n].get(key, 0.0) for n in getattr(u, "items", ()))

    def has_item(self, u, name):
        return name in getattr(u, "items", ())

    def _refresh_stats(self, u):
        """Recompute AD and max health from level and items (League style: bought stats add straight on)."""
        d = u.data
        lv = u.level
        u.max_hp = float(d.get("health", 0) + d.get("health_per_level", 0) * (lv - 1)) + self.item_total(u, "health")
        u.base_damage = d.get("attack_damage", 0.0) * (1 + d.get("attack_growth_pct", 0.0) / 100.0 * (lv - 1)) \
            + d.get("attack_damage_per_level", 0.0) * (lv - 1) + self.item_total(u, "ad")     # O2: flat per level
        u.damage = u.base_damage * (1 + self.ad_pct(u))
        if "attack_speed_per_level" in d:                       # O2 Heroes: attack speed grows by a % per level
            u.attack_speed = d.get("attack_speed", 1.0) * (1 + d["attack_speed_per_level"] * (lv - 1))

    def ad_pct(self, u):
        """Bonus AD as a share of AD (Fan Favorite)."""
        return sum(v for v, *_ in self._st(u, "ad_pct")) if getattr(u, "st", None) is not None else 0.0

    def cdr(self, u):
        return min(CDR_CAP, self.item_total(u, "cdr"))   # adds up, capped at 40% (Dan, Dec 9)

    def heal_mult(self, u):
        return 1 - max([s[0] for s in self._st(u, "heal_cut")] or [0.0])

    def untouchable(self, u):
        return self._has(u, "untouchable")

    # ---------------- actives ----------------
    def order_item(self, uid, name, point=None):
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
        u.item_cd[name] = round(self.t + it["cd"], 6)
        if kind == "haste":
            self.add_status(u, "move_pct", it["move_pct"], it["duration"], u)
        elif kind == "cleanse":
            for k in CC_KINDS:                           # remove every crowd control enemies put on the Hero
                u.st[k] = [s_ for s_ in u.st.get(k, []) if s_[2] == u.uid]
            if u.motion and u.motion.get("forced"):
                u.motion = None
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
            for v in self.allies_near(u, u.pos, it["radius"]) if self._start else \
                    [x for x in self.units.values() if x.kind == "hero" and x.team == u.team and x.alive
                     and dist(x.pos, u.pos) <= it["radius"] + 1e-9]:
                v.barriers.append([it["barrier"] + it.get("barrier_pct", 0.0) * v.max_hp, self.t + it["duration"], 0.0])
        self.event("item_active", name=u.name, team=u.team, item=name)
        return True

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

    def _item_after_damage(self, a, v, e):
        """Runs for each landed hit from Hero `a`: Wound Fester and Spellshredder."""
        if v.kind != "hero" or a.team == v.team:
            return
        if self.has_item(a, "Wound Fester"):
            it = ITEMS["Wound Fester"]
            self.cc(v, "heal_cut", it["heal_cut"], it["duration"], a, {"from": "fester"})
        if e.get("ability") and not e.get("basic") and self.has_item(a, "Spellshredder"):
            it = ITEMS["Spellshredder"]
            v.st["shred"] = [s for s in v.st.get("shred", []) if not (s[2] == a.uid and s[3].get("from") == "spellshred")]
            self.cc(v, "shred", it["shred"], it["duration"], a, {"type": "sd", "from": "spellshred"})

    def _item_low_health(self, v):
        """Warded Bulwark: dropping below 30% health gives a 300 barrier for 5 s (60 s cooldown)."""
        if v.kind == "hero" and v.alive and self.has_item(v, "Warded Bulwark"):
            it = ITEMS["Warded Bulwark"]
            if v.hp < it["below"] * v.max_hp and self.t + 1e-9 >= v.item_cd.get("Warded Bulwark", 0.0):
                v.item_cd["Warded Bulwark"] = round(self.t + it["cd"], 6)
                v.barriers.append([it["barrier"] + it.get("barrier_pct", 0.0) * v.max_hp, self.t + it["duration"], 0.0])
                self.event("item_trigger", name=v.name, team=v.team, item="Warded Bulwark")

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
