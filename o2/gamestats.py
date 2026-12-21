"""Per-game player rows for season games, and the engine call a season makes (in-process or in a worker process).

run_engine(job) plays one engine game and returns only plain data (picklable), so a process pool can run many
games at once while the season's brackets wait in threads (o2/season.py run_all, o2/year.py).

rows(w, b): per Hero (and its player): team, Hero, handle, position, kills / deaths / assists, kill participation,
souls earned, level, damage to Heroes, structure damage, damage taken and mitigated, healing given (effective, no
overheal), barriers given, engage-ultimate casts and the enemy Heroes killed within 6 s after them (Hero Roster
Engage tag), the win.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGAGE_WINDOW = 6.0               # s after an engage ultimate (Pro Play award formula)


def engage(w, h):
    from .kits_o2 import JOBS_O2
    ult = h.kit[3]["name"] if h.kit and len(h.kit) > 3 else None
    jobs = JOBS_O2.get(h.name, {}).get(ult)
    if not jobs or "Engage" not in (jobs[0],) + tuple(jobs[1]):
        return None, None
    casts = [e["t"] for e in w.log if e.get("e") == "cast" and e.get("name") == h.name and e.get("team") == h.team
             and e.get("ability") == ult]
    kills = [e for e in w.log if e.get("e") == "hero_death" and e.get("team") != h.team]
    seen = set()
    for t in casts:
        for i, e in enumerate(kills):
            if t <= e["t"] <= t + ENGAGE_WINDOW:
                seen.add(i)
    return len(casts), len(seen)


def rows(w, b):
    heroes = [h for h in w.units.values() if h.kind == "hero"]
    out = []
    for h in heroes:
        team_kills = sum(u.kills for u in heroes if u.team == h.team)
        st = h.stats
        casts, ek = engage(w, h)
        out.append({"team": h.team, "name": h.name, "handle": h.player["handle"] if h.player else None,
                    "position": getattr(h, "position", None), "k": h.kills, "d": h.deaths, "a": h.assists,
                    "kp": round((h.kills + h.assists) / team_kills, 4) if team_kills else 0.0,
                    "souls": round(h.souls_earned, 1), "level": h.level,
                    "hero_dmg": round(st["dmg_hero_ad"] + st["dmg_hero_sd"] + st["dmg_hero_pure"], 1),
                    "dmg_structure": round(st["dmg_structure"], 1), "dmg_taken": round(st["dmg_taken"], 1),
                    "dmg_mitigated": round(st["dmg_mitigated"], 1), "heal_ally": round(st["heal_ally"], 1),
                    "barrier_absorbed": round(st.get("barrier_absorbed", st["shield_ally"]), 1),
                    "engage_ults": casts, "engage_kills": ek,
                    "objectives_present": st.get("objectives_present"),
                    "win": (w.winner == h.team) if w.winner else None})
    return out


NARRATE = ("hero_death", "basilisk_down", "tithe_taken", "manticore_down", "tarrasque_spawn", "tarrasque_down",
           "structure_down", "game_over")


def narration_events(w):
    """What happened, for the week's narration (Pro Play: narration is written from the engine's logs): kills with
    killer and assists, objectives, structures, and every ultimate cast."""
    ults = {u.name: u.kit[3]["name"] for u in w.units.values()
            if u.kind == "hero" and getattr(u, "kit", None) and len(u.kit) > 3}
    out = []
    for e in w.log:
        k = e.get("e")
        if k == "hero_death":
            out.append({"t": round(e["t"], 1), "e": k, "name": e["name"], "team": e["team"],
                        "killer": e.get("killer") or e.get("by"), "assists": list(e.get("assists") or [])})
        elif k == "cast" and ults.get(e.get("name")) == e.get("ability"):
            out.append({"t": round(e["t"], 1), "e": "ultimate", "name": e["name"], "team": e["team"],
                        "ability": e["ability"]})
        elif k in NARRATE:
            out.append({x: (round(v, 1) if isinstance(v, float) else v) for x, v in e.items()
                        if x in ("t", "e", "by", "team", "name", "winner")})
    return out


def run_engine(job):
    """job: {"seed", "roster": {"A": (lineup, farmers), "B": ...}, "players": {...}, "minutes"}. Returns
    {"winner": "A"/"B"/None, "end": minutes, "rows": [...], "cap": (side, reason) or None,
     "objectives": [{"kind", "team", "t"}]}."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import phase6a
    from .drafter import cap_winner
    w, b, x = phase6a.run_laning(job["seed"], 75, 75, minutes=job["minutes"], jungle=True,
                                 roster=job["roster"], players=job["players"])
    cap = None if w.winner in ("A", "B") else cap_winner(w)
    objs = [{"kind": e["e"].split("_")[0], "team": e.get("team"), "t": e["t"]} for e in w.log
            if e.get("e") in ("manticore_down", "tarrasque_down")]
    return {"winner": w.winner, "end": round(w.t / 60, 1), "rows": rows(w, b), "cap": cap, "objectives": objs,
            "events": narration_events(w)}
