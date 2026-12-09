"""Phase 3 demo: one scripted 30-minute game showing every timer, camp and objective in action.
The Heroes make no decisions (that's Phase 5): this script tells them what to do.
  Laners hold their lane spots (as in Phase 2). Each team's Nyra clears its own camps, nearest first, and
  goes home to heal under 35% health.
  6:05  each team's left and right pairs attack the Copperhead on their own side of the river.
  6:50  Team A's Krixx and Nyra meet, then at 7:00 attack the centre Copperhead.
  12:00 Team A's Zofia walks to the Data Cache.
  13:40 all of Team A gathers, then at 14:00 attacks the Behemoth.
  21:40 all of Team B gathers, then at 22:00 attacks the Anomaly.  Everyone else keeps laning."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from o2.world import World, STRAY
from o2.geometry import dist

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
LANE_X = {"left": 44, "mid": 176, "right": 308}
PLAN = [("Manzo", "left", 216), ("Cyrus", "left", 213), ("Krixx", "mid", 213), ("Okafor", "right", 216),
        ("Zofia", "right", 213), ("Nyra", "jungle", None)]


def mmss(t):
    return "%d:%02d" % (t // 60, t % 60)


w = World(seed=1)
hero, home = {}, {}
for i, (n, lane, y) in enumerate(PLAN):
    for team in "AB":
        u = w.add_hero(team, n, slot=i)
        hero[(team, n)] = u
        if lane != "jungle":
            spot = (LANE_X[lane], y)
            home[u.uid] = spot if team == "A" else w.map.rot(spot)
            w.order_attack_move(u.uid, home[u.uid])
        else:
            home[u.uid] = None
busy = {}          # uid -> objective monster uid (or "cache") while scripted onto one
healing = set()


def to_lane(u):
    busy.pop(u.uid, None)
    if home[u.uid] is not None:
        w.order_attack_move(u.uid, home[u.uid])
    else:
        u.mode = "idle"


def jungle(u):
    """Script for each Nyra: clear the nearest own camp that is up; go home to heal under 35% health."""
    if not u.alive:
        healing.discard(u.uid)
        return
    if u.uid in healing:
        if u.hp >= u.max_hp - 1e-6:
            healing.discard(u.uid)
        else:
            return
    if u.hp < 0.35 * u.max_hp:
        healing.add(u.uid)
        w.order_move(u.uid, u.base)
        return
    if u.mode == "camp":
        return
    up = [c for c in w.camps if c["team"] == u.team and any(m.group == c["id"] and m.alive for m in w.units.values() if m.kind == "neutral")]
    if up:
        w.order_clear_camp(u.uid, min(up, key=lambda c: (dist(u.pos, c["pos"]), c["id"]))["id"])


def monster_at(role, pos=None):
    return next((m for m in w.units.values() if m.kind == "neutral" and m.role == role and m.alive
                 and (pos is None or m.home == pos)), None)


def attack_obj(us, mon):
    for u in us:
        if u.alive and mon is not None:
            busy[u.uid] = mon.uid
            healing.discard(u.uid)
            w.order_attack(u.uid, mon.uid)


def rally(us, spot):
    for u in us:
        if u.alive:
            busy[u.uid] = "rally"
            healing.discard(u.uid)
            w.order_move(u.uid, spot)


snaps, seen, t0 = {}, 0, time.time()
souls_curve = {(u.team, u.name): [] for u in w.units.values() if u.kind == "hero"}
team = lambda tm: [hero[(tm, n)] for n, *_ in PLAN]
while w.t + 1e-9 < 1800 and not w.winner:
    w.step()
    t = round(w.t, 1)
    if t == 365.0:                       # side Copperheads: each team's lane pairs, own side of the river
        for tm in "AB":
            for pair in (("Manzo", "Cyrus"), ("Okafor", "Zofia")):
                us = [hero[(tm, n)] for n in pair]
                den = min(w.map.objectives["copperhead_dens"], key=lambda p: dist(p, home[us[0].uid]))
                attack_obj(us, monster_at("copperhead", den))
    if t == 410.0:
        rally([hero[("A", "Krixx")], hero[("A", "Nyra")]], (176.0, 208.0))
    if t == 420.0:
        attack_obj([hero[("A", "Krixx")], hero[("A", "Nyra")]], monster_at("copperhead", w.map.objectives["centre"]))
    if t == 720.0:
        u = hero[("A", "Zofia")]
        busy[u.uid] = "cache"
        w.order_move(u.uid, w.map.objectives["data_cache"])
    if t == 820.0:
        rally(team("A"), (99.0, 205.0))
    if t == 840.0:
        attack_obj(team("A"), monster_at("behemoth"))
    if t == 1300.0:
        rally(team("B"), (176.0, 236.0))
    if t == 1320.0:
        attack_obj(team("B"), monster_at("anomaly"))
    for u in w.units.values():           # back to lane once the job is done (or after a respawn)
        if u.kind != "hero" or not u.alive:
            continue
        job = busy.get(u.uid)
        if job == "cache":
            if not w.cache["up"]:
                to_lane(u)
            elif u.mode == "idle":                       # sent while dead: go now
                w.order_move(u.uid, w.map.objectives["data_cache"])
        elif job == "rally":
            pass
        elif job is not None:
            m = w.units.get(job)
            if m is None or not m.alive or u.mode != "attack":
                to_lane(u)
        elif u.mode == "idle" and home[u.uid] is not None:
            to_lane(u)
    for tm in "AB":
        u = hero[(tm, "Nyra")]
        if u.uid not in busy:
            jungle(u)
    if abs(t % 60) < 1e-6:
        for u in w.units.values():
            if u.kind == "hero":
                souls_curve[(u.team, u.name)].append((t / 60, u.souls_earned))
    if t in (420.0, 860.0, 1340.0, 1800.0):
        snaps[t] = w.snapshot()
secs = time.time() - t0

# ---------------- readable log ----------------
keep = {"camp_cleared", "copperhead_spawn", "copperhead_down", "stacks_end", "copperhead_gone", "data_cache_spawn",
        "data_cache_taken", "behemoth_spawn", "behemoth_down", "behemoth_buff_end", "anomaly_spawn", "anomaly_down",
        "execute", "revive", "hero_death", "structure_down", "game_over", "monster_leash"}
lines = ["Phase 3 demo game (scripted Heroes, no decisions yet). Simulated 30:00 in %.1f s." % secs, ""]
first_camp = set()
for e in w.log:
    k, t = e["e"], mmss(e["t"])
    if k == "camp_spawn" and e["kind"] not in first_camp:
        first_camp.add(e["kind"])
        lines.append("%s %s camps spawn (both teams)" % (t, e["kind"].capitalize()))
    if k not in keep:
        continue
    if k == "camp_cleared":
        lines.append("%s camp %s cleared; back at %s" % (t, e["camp"], mmss(e["back_at"])))
    elif k == "copperhead_spawn":
        if e["den"] == "den-0":
            lines.append("%s five Copperheads spawn" % t)
    elif k == "copperhead_down":
        lines.append("%s %s killed by %s (Team %s); stacks: %s" % (t, e["name"], e["by"], e["team"], ", ".join(e["stacks"]) or "none"))
    elif k == "stacks_end":
        lines.append("%s %s (Team %s) loses %d stacks: Copperheads end at 22:00" % (t, e["name"], e["team"], e["stacks"]))
    elif k == "copperhead_gone":
        lines.append("%s untaken Copperhead at %s leaves" % (t, e["den"]))
    elif k == "data_cache_spawn":
        lines.append("%s Data Cache %d appears" % (t, e["n"]))
    elif k == "data_cache_taken":
        lines.append("%s Data Cache taken by %s (Team %s): %.0f souls (700 to the taker, 500 to each teammate%s)" % (t, e["by"], e["team"], e["souls"], ", x1.2: team behind" if e["behind"] else ""))
    elif k == "behemoth_spawn":
        lines.append("%s Behemoth spawns" % t)
    elif k == "behemoth_down":
        lines.append("%s BEHEMOTH taken by Team %s (last hit %s): %d souls split six ways; buffed: %s; back at %s" % (t, e["team"], e["by"], e["souls"], ", ".join(e["buffed"]), mmss(e["back_at"])))
    elif k == "behemoth_buff_end":
        lines.append("%s %s (Team %s) Behemoth buff ends" % (t, e["name"], e["team"]))
    elif k == "anomaly_spawn":
        lines.append("%s Anomaly spawns at the centre" % t)
    elif k == "anomaly_down":
        lines.append("%s ANOMALY taken by Team %s (last hit %s): burn + execute + one free revive each" % (t, e["team"], e["by"]))
    elif k == "execute":
        lines.append("%s %s (Team %s) EXECUTED by %s" % (t, e["name"], e["team"], e["by"]))
    elif k == "revive":
        lines.append("%s %s (Team %s) uses the Anomaly revive" % (t, e["name"], e["team"]))
    elif k == "hero_death":
        extra = (" [lost %s]" % ", ".join(e["lost"])) if e.get("lost") else ""
        pay = (" -> %s gets the kill (%.0f souls%s)" % (e["killer"], e["souls"], ", bounty %.0f" % e["bounty"] if e.get("bounty") else "")) if e.get("killer") else ""
        lines.append("%s DEATH %s (Team %s) by %s%s%s" % (t, e["name"], e["team"], e["by"], pay, extra))
    elif k == "structure_down":
        lines.append("%s STRUCTURE %s destroyed by %s (+%d souls to the other team)" % (t, e["name"], e["by"], e["team_souls"]))
    elif k == "monster_leash":
        lines.append("%s %s can't reach its attacker inside its 12 m leash: walks home and heals" % (t, e["name"]))
    elif k == "game_over":
        lines.append("%s GAME OVER: Team %s wins" % (t, e["winner"]))
lines += ["", "At %s:" % mmss(w.t)]
for u in sorted((u for u in w.units.values() if u.kind == "hero"), key=lambda u: (u.team, u.name)):
    lines.append("  Team %s %-6s level %2d  souls earned %6.0f  last hits %3d  kills %2d  assists %2d  deaths %2d  stacks %d"
                 % (u.team, u.name, u.level, u.souls_earned, u.last_hits, u.kills, u.assists, u.deaths, u.stacks))
for s in w.structs:
    if s.hp < s.max_hp or not s.alive:
        lines.append("  %-16s %s" % (s.name, "destroyed" if not s.alive else "%.0f/%.0f" % (s.hp, s.max_hp)))
open(os.path.join(OUT, "phase3_game.txt"), "w").write("\n".join(lines) + "\n")
json.dump(w.log, open(os.path.join(OUT, "phase3_events.json"), "w"))

# ---------------- plots ----------------
g = w.map
fig, axes = plt.subplots(1, 4, figsize=(19, 7))
for ax, (t, snap) in zip(axes, sorted(snaps.items())):
    ax.set_xlim(0, g.W); ax.set_ylim(0, g.H); ax.set_aspect("equal"); ax.set_title(mmss(t), fontsize=10)
    ax.axhline(g.river_y, color="#7fb3d5", lw=6, alpha=.4)
    for a, b in g.walls:
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#333", lw=1.5)
    for u in snap["units"]:
        c = {"A": "#2e86c1", "B": "#c0392b", "N": "#7d6608"}[u["team"]]
        if u["kind"] == "structure":
            ax.plot(*u["pos"], marker="s", ms=6, color=c, alpha=1 if u["alive"] else .15)
        elif u["kind"] == "trooper":
            ax.plot(*u["pos"], marker=".", ms=3, color=c)
        elif u["kind"] == "neutral":
            big = u["role"] in ("behemoth", "anomaly", "copperhead")
            ax.plot(*u["pos"], marker="*" if big else "o", ms=12 if big else 4, color="#8e44ad" if big else c)
            if big:
                ax.annotate(u["role"], u["pos"], fontsize=6, xytext=(5, 4), textcoords="offset points", color="#8e44ad")
        elif u["alive"]:
            ax.plot(*u["pos"], marker="o", ms=7, color=c, mec="k")
            ax.annotate(u["name"], u["pos"], fontsize=5, xytext=(4, 3), textcoords="offset points")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "phase3_map.png"), dpi=100); plt.close()

fig, ax = plt.subplots(figsize=(10, 5.5))
for (team, name), pts in sorted(souls_curve.items()):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color="#2e86c1" if team == "A" else "#c0392b", lw=1.2, ls="-" if name != "Nyra" else "--")
    ax.annotate("%s %s" % (team, name), (xs[-1], ys[-1]), fontsize=6, xytext=(3, 0), textcoords="offset points")
for m, lab in ((6, "Copperheads"), (12, "Data Cache"), (14, "Behemoth"), (22, "Anomaly")):
    ax.axvline(m, color="#999", lw=.8, ls=":"); ax.text(m + .1, ax.get_ylim()[1] * .97, lab, fontsize=7, color="#666")
ax.set_xlabel("minute"); ax.set_ylabel("souls earned"); ax.set_title("Souls earned per Hero (blue Team A, red Team B; dashed = jungler)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "phase3_souls.png"), dpi=110); plt.close()
print("\n".join(lines))
