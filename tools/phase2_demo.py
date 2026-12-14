"""Phase 2 demo. Two scripted 10-minute games with all 12 test Heroes on attack-move orders (no decisions yet):
  1. Mirrored: both teams send the same Heroes to mirrored spots. Should stay exactly even.
  2. Uneven: Team A sends a third Hero to mid, so Team B's mid is outnumbered. Should push and take structures.
Writes a readable game log, the raw event log and position plots for each."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from o2.world import World

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
LANE_X = {"left": 44, "mid": 176, "right": 308}
# Team A's plan (Team B mirrors it): two Heroes per lane, holding just short of the river
PLAN = [("Warden", "left", 216), ("Sunshine", "left", 213), ("Captain", "mid", 213), ("Peace", "mid", 216),
        ("Firefighter", "right", 216), ("Diplomat", "right", 213)]


def mmss(t):
    return "%d:%04.1f" % (t // 60, t % 60)


def run(uneven):
    w = World()
    orders = {}
    for i, (n, lane, y) in enumerate(PLAN):
        for team in "AB":
            u = w.add_hero(team, n, slot=i)
            spot = (LANE_X[lane], y)
            if uneven and team == "A" and n == "Sunshine":
                spot = (176, 213)                       # Team A sends Sunshine mid instead
            spot = spot if team == "A" else w.map.rot(spot)
            orders[u.uid] = spot
            w.order_attack_move(u.uid, spot)
    snaps, n_seen = {}, 0
    t0 = time.time()
    while w.t + 1e-9 < 600 and not w.winner:
        w.step()
        for e in w.log[n_seen:]:
            if e["e"] == "respawn":
                w.order_attack_move(e["uid"], orders[e["uid"]])     # back to its spot (script, not a decision)
        n_seen = len(w.log)
        for ts in (180.0, 360.0, 600.0):
            if abs(w.t - ts) < 1e-6:
                snaps[ts] = w.snapshot()
    return w, snaps, time.time() - t0


def readable(w, name):
    uid_team = {u.uid: u.team for u in w.units.values() if u.kind == "hero"}
    lines = []
    for e in w.log:
        t, k = mmss(e["t"]), e["e"]
        if k == "wave_spawn" and e["wave"] in (1, 2):
            lines.append("%s wave %d spawns in every lane (3 close-range + 1 ranged per team)" % (t, e["wave"]))
        elif k == "trooper_death" and e["last_hit"]:
            lines.append("%s %s last-hits %s: +%.1f souls" % (t, e["by"], e["name"], e["souls"]))
        elif k == "hero_death":
            lines.append("%s DEATH %s (Team %s) killed by %s; back at %s" % (t, e["name"], e["team"], e["by"], mmss(e["respawn_at"])))
        elif k == "respawn":
            lines.append("%s %s (Team %s) respawns at the Mainframe" % (t, e["name"], e["team"]))
        elif k == "level_up":
            lines.append("%s %s (Team %s) reaches level %d" % (t, e["name"], uid_team[e["uid"]], e["level"]))
        elif k == "structure_down":
            lines.append("%s STRUCTURE %s destroyed by %s: +%d souls split across the other team" % (t, e["name"], e["by"], e["team_souls"]))
        elif k == "game_over":
            lines.append("%s GAME OVER, Team %s wins" % (t, e["winner"]))
    lines.append("")
    lines.append("At %s:" % mmss(w.t))
    for u in sorted((u for u in w.units.values() if u.kind == "hero"), key=lambda u: (u.team, u.name)):
        lines.append("  Team %s %-6s level %2d  souls earned %6.0f  bank %6.0f  last hits %3d  deaths %d  health %4.0f/%4.0f"
                     % (u.team, u.name, u.level, u.souls_earned, u.souls, u.last_hits, u.deaths, u.hp, u.max_hp))
    for s in w.structs:
        if s.hp < s.max_hp or not s.alive:
            lines.append("  %-16s %s" % (s.name, "destroyed" if not s.alive else "%.0f/%.0f" % (s.hp, s.max_hp)))
    open(os.path.join(OUT, name + ".txt"), "w").write("\n".join(lines) + "\n")
    json.dump(w.log, open(os.path.join(OUT, name + "_events.json"), "w"))
    return lines


def plot(w, snaps, name, title):
    g = w.map
    fig, axes = plt.subplots(1, 3, figsize=(15, 7))
    for ax, (t, snap) in zip(axes, sorted(snaps.items())):
        ax.set_xlim(0, g.W); ax.set_ylim(0, g.H); ax.set_aspect("equal")
        ax.set_title("%s at %s" % (title, mmss(t)), fontsize=9)
        ax.axhline(g.river_y, color="#7fb3d5", lw=6, alpha=.4)
        for a, b in g.walls:
            ax.plot([a[0], b[0]], [a[1], b[1]], color="#333", lw=1.5)
        for u in snap["units"]:
            c = "#2e86c1" if u["team"] == "A" else "#c0392b"
            if u["kind"] == "structure":
                ax.plot(*u["pos"], marker="s", ms=7, color=c, alpha=1 if u["alive"] else .15)
                if u["alive"]:
                    ax.annotate("%d" % u["hp"], u["pos"], fontsize=5, xytext=(4, -2), textcoords="offset points")
            elif u["kind"] == "trooper":
                ax.plot(*u["pos"], marker="." if u["role"] == "close" else "^", ms=4, color=c)
            elif u["alive"]:
                ax.plot(*u["pos"], marker="o", ms=7, color=c, mec="k")
                ax.annotate(u["name"], u["pos"], fontsize=5, xytext=(4, 3), textcoords="offset points")
    plt.tight_layout(); plt.savefig(os.path.join(OUT, name + ".png"), dpi=110); plt.close()


for uneven, name, title in ((False, "phase2_mirrored", "Mirrored"), (True, "phase2_uneven", "Team A 3 mid")):
    w, snaps, secs = run(uneven)
    lines = readable(w, name)
    plot(w, snaps, name, title)
    print("== %s: %.1f s to simulate %s, %d events" % (name, secs, mmss(w.t), len(w.log)))
    print("\n".join(lines[-20:]))
