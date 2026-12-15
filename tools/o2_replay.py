"""Record one full game as a replay file for the browser viewer (Dec 14; built on the design side, the official
recorder from Dec 14).

Usage: python tools/o2_replay.py SEED [OUT.json]     (default out/replays/replay_SEED.json)

Format "dragnarok-replay" version 1 (all positions in map meters, Team A base at y = 0):
  header: format, version, seed, length (s), winner, frame_dt,
          map {W, H, walls, structures [uid, team, kind, lane, x, y, max_hp], camps [team, kind, x, y],
               objectives {manticore, tithe, centre, dens}, lanes {team: {lane: [[x, y], ...]}}},
          heroes [uid, team, name, position, role, max_hp at start, player handle or null],
          teams {"A": team name or null, "B": ...}  (Dec 14; set when the game was played with named teams)
  frames (every frame_dt seconds): {t, h: [[uid, x, y, hp, max_hp, alive, level, souls banked, souls earned], ...],
          s: [[uid, hp], ...]  (structures, only those changed since the last frame),
          tr: [[team, x, y], ...]  (living troopers), m: [[kind, x, y, hp, max_hp], ...]  (living monsters; kind s/m/l camp size, B Basilisk, M Manticore, T Tarrasque),
          it: [[uid, [item, ...]], ...]  (every Hero's items; only in a frame every ITEM_EVERY s and the last one)}
  events: [{t, e, ...}]  kills, structures, objectives, casts, buys, levels, recalls, respawns, game over
Only reads the World; changes nothing in the game.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phase6a                                                     # noqa: E402

FRAME_DT = 0.5
ITEM_EVERY = 5.0                 # s between item snapshots ("it" in a frame; Dec 14)
KEEP = {"hero_death", "structure_down", "manticore_down", "tarrasque_down", "tarrasque_spawn", "tithe_taken",
        "tithe_spawn", "game_over", "cast", "buy", "level_up", "recall_start", "respawn", "revive", "lineup",
        "basilisk_down", "stray_death"}


def r1(v):
    return round(float(v), 1)


class Recorder:
    """Samples a running game every FRAME_DT through run_laning's on_tick hook; write() saves the replay. Used by
    main() below and by tools/o2_fights_out.py when O2_REPLAY names an output file (o2_batch.py --replay)."""

    def __init__(self):
        self.frames, self.last_s, self.next, self.next_items = [], {}, 0.0, 0.0

    def on_tick(self, w, b=None):
        if w.t + 1e-9 < self.next and not w.winner:
            return
        self.next += FRAME_DT
        h, s, tr, m = [], [], [], []
        for u in w.units.values():
            if u.kind == "hero":
                h.append([u.uid, r1(u.pos[0]), r1(u.pos[1]), round(u.hp), round(u.max_hp), 1 if u.alive else 0,
                          u.level, round(u.souls), round(u.souls_earned)])
            elif u.kind == "structure":
                hp = round(u.hp) if u.alive else 0
                if self.last_s.get(u.uid) != hp:
                    self.last_s[u.uid] = hp
                    s.append([u.uid, hp])
            elif not u.alive:
                continue
            elif u.kind == "trooper":
                tr.append([u.team, round(u.pos[0]), round(u.pos[1])])
            else:
                nm = u.name
                k = "M" if nm == "Manticore" else "T" if nm == "Tarrasque" else "B" if nm.startswith("Basilisk") else \
                    "l" if "-large-" in nm else "m" if "-medium-" in nm else "s"
                m.append([k, round(u.pos[0]), round(u.pos[1]), round(u.hp), round(u.max_hp)])
        f = {"t": round(w.t, 1), "h": h, "tr": tr, "m": m}
        if s:
            f["s"] = s
        if w.t + 1e-9 >= self.next_items or w.winner:      # every Hero's items (Dec 14), every ITEM_EVERY s
            self.next_items += ITEM_EVERY
            f["it"] = [[u.uid, list(u.items)] for u in w.units.values() if u.kind == "hero"]
        self.frames.append(f)

    def write(self, w, seed, out):
        gm = w.map
        heroes = [[u.uid, u.team, u.name, getattr(u, "position", None), u.role, round(u.max_hp),
                   u.player["handle"] if getattr(u, "player", None) else None]
                  for u in w.units.values() if u.kind == "hero"]
        names = getattr(w, "team_names", {}) or {}
        structs = [[u.uid, u.team, u.skind, u.lane, r1(u.pos[0]), r1(u.pos[1]), round(u.max_hp)] for u in w.structs]
        lanes = {}
        for team, by_lane in gm.lane_paths.items():
            lanes[team] = {lane: [[r1(p[0]), r1(p[1])] for p in path] for lane, path in by_lane.items()}
        events = [e for e in w.log if e["e"] in KEEP]
        replay = {"format": "dragnarok-replay", "version": 1, "seed": seed, "length": round(w.t, 1),
                  "winner": w.winner, "frame_dt": FRAME_DT,
                  "teams": {"A": names.get("A"), "B": names.get("B")},
                  "map": {"W": gm.W, "H": gm.H, "walls": [[list(a), list(b2)] for a, b2 in gm.walls],
                          "structures": structs,
                          "camps": [[c["team"], c["kind"], r1(c["pos"][0]), r1(c["pos"][1])] for c in gm.camps],
                          "objectives": {"manticore": list(gm.objectives["manticore"]),
                                         "tithe": list(gm.objectives["tithe"]),
                                         "centre": list(gm.objectives["centre"]),
                                         "dens": [list(p) for p in gm.objectives["basilisk_dens"]]},
                          "lanes": lanes},
                  "heroes": heroes, "frames": self.frames, "events": events}
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w") as fh:
            json.dump(replay, fh, separators=(",", ":"), default=list)
        return len(self.frames), len(events), os.path.getsize(out) / 1e6


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join("out", "replays", "replay_%d.json" % seed)
    rec = Recorder()
    lineup = os.environ.get("O2_LINEUP", "random")
    players = json.load(open(os.environ["O2_PLAYERS"])) if os.environ.get("O2_PLAYERS") else None   # Dec 14
    w, b, _ = phase6a.run_laning(seed, 75, 75, minutes=50, jungle=True, roster=lineup, on_tick=rec.on_tick,
                                 players=players)
    nf, ne, mb = rec.write(w, seed, out)
    print("wrote %s: %.1f min, winner %s, %d frames, %d events, %.1f MB" % (out, w.t / 60, w.winner, nf, ne, mb))


if __name__ == "__main__":
    main()