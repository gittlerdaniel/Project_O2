"""Phase 5 demo: the Phase 4 fight script, both teams level 12, Team A with items, Team B with none.
Team A's builds (3 Tier 2 + 2 Tier 1 each, 19,200 souls, about a 20-minute build) are in BUILDS below.
Item actives are scripted too: Last Stand under 35% health, Duelist's Sash when stunned, Guardian Banner and
Blessed Boots when an enemy Hero is within 10 m, Blink toward an enemy 12-20 m away.
Script (not decisions, which are Phase 6): every 0.5 s each Hero casts its first ready ability that can reach
the nearest enemy Hero (a fixed reach per ability; Rising Palm is never used), aimed at that Hero, otherwise it
attack-moves into the fight."""
import math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from o2.world import World, LEVEL_SOULS

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
NAMES = ["Warden", "Firefighter", "Diplomat", "Peace", "Captain", "Sunshine"]
SPOTS = [(150.0, 200.0), (162.0, 196.0), (170.0, 192.0), (182.0, 198.0), (192.0, 193.0), (202.0, 196.0)]
USE_RANGE = {"self_barrier": 10, "aura": 7, "leap_slam": 20, "tether": 12, "spin": 5, "chill_cone": 18,
             "drain_cone": 9, "self_bomb": 10, "self_buff": 13, "reflect_barrier": 10, "net": 24, "trap": 3,
             "cone_strike": 18, "launch": 0, "stance": 5, "kick": 12, "bolt": 28, "ink": 7, "orb": 30,
             "global_pulse": 40, "spray": 13, "pulse": 7, "rally": 10, "slam": 11}
BUILDS = {"Warden": ["Titan Carapace", "Resilience", "Guardian Banner", "Chainmail", "Mender's Band"],
          "Firefighter": ["Spirit Bulwark", "Soul Drinker", "Duelist's Sash", "Hearty Charm", "Crystal Essence"],
          "Diplomat": ["Giant's Blade", "Storm Gauntlet", "Bloodthirst", "Hip Dagger", "Long Sight"],
          "Peace": ["Wound Fester", "Giant's Blade", "Blink", "Squire's Sword", "Armor Cracker"],
          "Captain": ["Archmage's Orb", "Echo Stone", "Spellshredder", "Crystal Essence", "Focus Charm"],
          "Sunshine": ["Guardian Banner", "Echo Stone", "Titan Carapace", "Magic Talisman", "Blessed Boots"]}
w = World(waves=False, structures=False, jungle=False)
hs = {}
for i, (n, p) in enumerate(zip(NAMES, SPOTS)):
    for team, lv in (("A", 12), ("B", 12)):
        u = w.add_hero(team, n, pos=p if team == "A" else (352 - p[0], 440 - p[1]), slot=i)
        w._give(u, LEVEL_SOULS[lv - 1])
        if team == "A":
            u.souls = 19200
            for it in BUILDS[n]:
                assert w.buy(u.uid, it, anywhere=True), it
        hs[(team, n)] = u
tiers = {k: tuple(ab["tier"] for ab in u.ab) for k, u in hs.items()}
snaps, t0 = {}, time.time()
for tick in range(250):
    if tick % 5 == 0:
        for (team, n), u in hs.items():
            foes = [v for v in w.units.values() if v.kind == "hero" and v.team != team and v.alive]
            if not u.alive or not foes:
                continue
            f = min(foes, key=lambda v: (round(math.dist(u.pos, v.pos), 6), v.sym))
            fd = math.dist(u.pos, f.pos)
            for it, ok in (("Duelist's Sash", w.stunned(u)), ("Last Stand", u.hp < 0.35 * u.max_hp),
                           ("Guardian Banner", fd <= 10), ("Blessed Boots", fd <= 10), ("Blink", 12 <= fd <= 20)):
                if ok and it in u.items and w.t + 1e-9 >= u.item_cd.get(it, 0.0):
                    w.order_item(u.uid, it, point=f.pos)
            for slot in range(4):
                ab, a = u.ab[slot], u.kit[slot]
                ready = ab["unlocked"] and ((ab["charges"] > 0) if "charges" in a else w.t + 1e-9 >= ab["cd_until"])
                if not ready:
                    continue
                if math.dist(u.pos, f.pos) > USE_RANGE[a["kind"]]:
                    continue                      # script: only cast when the nearest enemy is in reach
                if w.order_cast(u.uid, slot, point=f.pos, target=f.uid if a["kind"] in ("kick", "drain_cone") else None):
                    break
            else:
                if u.mode in ("idle", "hold", "move"):
                    w.order_attack_move(u.uid, (176.0, 220.0))
    w.step()
    if round(w.t, 1) in (0.5, 3.0, 6.0, 12.0, 25.0):
        snaps[round(w.t, 1)] = w.snapshot()
secs = time.time() - t0

keep = {"cast", "strike", "blast", "pulse", "slam", "land", "kick", "explode", "erupt", "tether", "tether_pull",
        "trap_laid", "trap_sprung", "projectile_hit", "stun", "root", "disarm", "knockup", "wall_slam", "reflect",
        "cast_interrupted", "channel_interrupted", "hero_death", "backblast", "cc_blocked", "item_active", "item_trigger"}
lines = ["Phase 5 demo fight (scripted, no decisions yet): both teams level 12; Team A with items, Team B none. Simulated %.1f s in %.2f s." % (w.t, secs), ""]
lines.append("Team A's items:")
for n in NAMES:
    lines.append("  %-6s %s" % (n, ", ".join(BUILDS[n])))
lines.append("")
lines.append("Ability tiers (Base = 0, T1-T3) bought League style:")
for (team, n), tr in sorted(tiers.items()):
    lines.append("  Team %s %-6s %s" % (team, n, ", ".join("%s %s" % (hs[(team, n)].kit[i]["name"], "T%d" % t if t else "Base") for i, t in enumerate(tr))))
lines.append("")
for e in w.log:
    k = e["e"]
    if k not in keep:
        continue
    t = "%5.1fs" % e["t"]
    if k == "cast":
        lines.append("%s %s (%s) casts %s%s" % (t, e["name"], e["team"], e["ability"], (" at " + e["target"]) if e.get("target") else ""))
    elif k == "hero_death":
        lines.append("%s DEATH %s (%s) by %s" % (t, e["name"], e["team"], e["by"]))
    elif k in ("stun", "root", "disarm", "knockup"):
        lines.append("%s   %s (%s) %s %.2f s by %s" % (t, e["name"], e["team"], {"stun": "stunned", "root": "rooted", "disarm": "disarmed", "knockup": "knocked up"}[k], e["time"], e["by"]))
    elif k in ("strike", "blast", "pulse", "slam", "explode"):
        lines.append("%s   %s's %s hits: %s" % (t, e["name"], e["ability"], ", ".join(e["hit"]) or "nobody"))
    elif k == "kick":
        lines.append("%s   %s kicks %s%s" % (t, e["name"], e["target"], (" into " + ", ".join(e["line"])) if e["line"] else ""))
    elif k == "tether":
        lines.append("%s   %s tethers: %s" % (t, e["name"], ", ".join(e["targets"]) or "nobody"))
    elif k == "projectile_hit":
        lines.append("%s   %s's %s hits %s" % (t, e["name"], e["ability"], e["target"]))
    elif k == "reflect":
        lines.append("%s   %s's barrier sends %.0f back at %s" % (t, e["name"], e["amt"], e["at"]))
    elif k == "wall_slam":
        lines.append("%s   %s slams into a wall" % (t, e["name"]))
    elif k in ("cast_interrupted", "channel_interrupted"):
        lines.append("%s   %s's %s is interrupted" % (t, e["name"], e["ability"]))
    elif k in ("item_active", "item_trigger"):
        lines.append("%s   %s (%s) uses %s" % (t, e["name"], e["team"], e["item"]))
    elif k == "cc_blocked":
        lines.append("%s   %s is unstoppable: %s blocked" % (t, e["name"], e["kind"]))
    elif k in ("land", "erupt", "trap_laid", "trap_sprung", "tether_pull", "backblast"):
        lines.append("%s   %s: %s" % (t, e.get("name") or e.get("owner"), k.replace("_", " ")))
lines += ["", "Damage to enemy Heroes by source (after resists):"]
for (team, n), u in sorted(hs.items()):
    parts = sorted(((ab, d) for (uid, ab, kind), d in w.dmg_stats.items() if uid == u.uid and kind == "hero"), key=lambda x: -x[1])
    tot = sum(d for _, d in parts)
    lines.append("  Team %s %-6s %6.0f  (%s)  deaths %d, at the end %s" % (team, n, tot, ", ".join("%s %.0f" % p for p in parts),
                 u.deaths, ("dead" if not u.alive else "back at base after respawning, %.0f/%.0f" % (u.hp, u.max_hp)
                            if u.deaths and math.dist(u.pos, u.base) < 20 else "alive, %.0f/%.0f" % (u.hp, u.max_hp))))
open(os.path.join(OUT, "phase5_fight.txt"), "w").write("\n".join(lines) + "\n")

fig, axes = plt.subplots(1, len(snaps), figsize=(4 * len(snaps), 4.2))
for ax, (t, snap) in zip(axes, sorted(snaps.items())):
    ax.set_xlim(130, 222); ax.set_ylim(180, 260); ax.set_aspect("equal"); ax.set_title("%.1f s" % t, fontsize=10)
    ax.axhline(220, color="#7fb3d5", lw=8, alpha=.35)
    for a, b in w.map.walls:
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#333", lw=1.5)
    for u in snap["units"]:
        if u["kind"] == "hero" and u["alive"]:
            c = "#2e86c1" if u["team"] == "A" else "#c0392b"
            ax.plot(*u["pos"], marker="o", ms=8, color=c, mec="k")
            ax.annotate("%s %d" % (u["name"], u["hp"]), u["pos"], fontsize=6, xytext=(5, 3), textcoords="offset points")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "phase5_fight.png"), dpi=110); plt.close()
print("\n".join(lines[:8])); print("..."); print("\n".join(lines[-14:]))
