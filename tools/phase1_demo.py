"""Phase 1 demo: six test Heroes per team walk to set spots while waves push. Writes a game log and position plots."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from o2.world import World

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
w = World()
g = w.map
# Team A heroes and where they walk (Team B mirrors them)
plan = [("Warden", (44, 160)), ("Firefighter", (308, 160)), ("Diplomat", (60, 165)),
        ("Peace", g.objectives["manticore"]), ("Captain", (176, 160)), ("Sunshine", (110, 140))]
trails = {}
for name, goal in plan:
    for team in "AB":
        u = w.add_hero(team, name)
        w.order_move(u.uid, goal if team == "A" else g.rot(goal))
        trails[u.uid] = [u.pos]

shots = {}
for t in (45.0, 60.0, 90.0):
    while w.t + 1e-9 < t:
        w.step()
        for uid in trails:
            trails[uid].append(w.units[uid].pos)
    shots[t] = w.snapshot()

json.dump(w.log, open(os.path.join(OUT, "phase1_log.json"), "w"), indent=0)

def base(ax, title):
    ax.set_xlim(0, g.W); ax.set_ylim(0, g.H); ax.set_aspect("equal"); ax.set_title(title, fontsize=10)
    ax.axhline(g.river_y, color="#7fb3d5", lw=6, alpha=.4)
    for a, b in g.walls:
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#333", lw=2)
    for s in g.structures:
        ax.plot(*s["pos"], marker="s", ms=6, color="#2e86c1" if s["team"] == "A" else "#c0392b")
    for c in g.camps:
        ax.plot(*c["pos"], marker="o", ms={"small": 3, "medium": 4, "large": 6}[c["kind"]], color="#7d6608", alpha=.6)
    for k, p in g.objectives.items():
        for q in (p if k == "basilisk_dens" else [p]):
            ax.plot(*q, marker="*", ms=11, color="#8e44ad", ls="none")

fig, axes = plt.subplots(1, 3, figsize=(15, 7))
for ax, (t, snap) in zip(axes, shots.items()):
    base(ax, "Troopers at %d:%02d" % (t // 60, t % 60))
    for u in snap["units"]:
        if u["kind"] == "trooper":
            ax.plot(*u["pos"], marker="^" if u["role"] == "ranged" else ".", ms=5,
                    color="#2e86c1" if u["team"] == "A" else "#c0392b")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "phase1_troopers.png"), dpi=110)

fig, ax = plt.subplots(figsize=(7, 8.75))
base(ax, "Hero paths, 0:00 to 1:30 (blue = Team A, red = Team B)")
for uid, tr in trails.items():
    u = w.units[uid]
    xs, ys = zip(*tr)
    ax.plot(xs, ys, color="#2e86c1" if u.team == "A" else "#c0392b", lw=1.3)
    ax.annotate(u.name, tr[-1], fontsize=7)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "phase1_heroes.png"), dpi=110)

arr = [e for e in w.log if e["e"] == "arrive"]
for e in arr:
    print(e)
print("events:", len(w.log), "units:", len(w.units))
