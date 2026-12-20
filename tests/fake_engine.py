"""A stand-in for the engine in season tests: plays no game, returns plausible rows seeded by the job."""
import random


def fake_engine(job):
    r = random.Random(job["seed"])
    winner = "A" if r.random() < 0.5 else "B"
    end = round(r.uniform(24, 44), 1)
    rows = []
    for side in "AB":
        lineup = job["roster"][side][0]
        players = job["players"][side]["players"]
        kills = 0
        side_rows = []
        for (hero, lane, pos), p in zip(lineup, players):
            k = r.randint(0, 8)
            kills += k
            side_rows.append({"team": side, "name": hero, "handle": p["handle"], "position": pos, "k": k,
                              "d": r.randint(0, 7), "a": r.randint(0, 12), "souls": r.uniform(8000, 16000),
                              "level": 14, "hero_dmg": r.uniform(5000, 50000), "dmg_structure": r.uniform(0, 30000),
                              "dmg_taken": r.uniform(10000, 40000), "dmg_mitigated": r.uniform(2000, 30000),
                              "heal_ally": r.uniform(0, 5000), "barrier_absorbed": r.uniform(0, 2000),
                              "engage_ults": r.choice([None, r.randint(0, 4)]), "engage_kills": r.randint(0, 3),
                              "objectives_present": r.randint(0, 2), "win": side == winner})
        for row in side_rows:
            row["kp"] = round((row["k"] + row["a"]) / kills, 4) if kills else 0.0
        rows += side_rows
    objs = [{"kind": "manticore", "team": winner, "t": 25.0}] if r.random() < 0.7 else []
    return {"winner": winner, "end": end, "rows": rows, "cap": None, "objectives": objs}


def fake_factory(data, reads, live, record):
    from o2.drafter import make_game_fn
    return make_game_fn(data, reads, record=record, live=live, engine=fake_engine)
