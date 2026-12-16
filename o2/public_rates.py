"""Public win rates, pick rates and KDA from pro data (Dan, Dec 16; Design Decisions "Public win rates"). Cosmetic:
for drama and storylines; balance stays on pro play. No public games are played.

  Public win rate = 50 + Pro carry + Difficulty + Crowd drag + Learning curve + Weekly wobble, then every Hero shifted
  by the same amount so the pick-weighted average is 50 (each game has one winner and one loser)
  Public pick rate = popularity x ease bonus x hype, scaled so the roster's rates add up to the picks in a game
  Public KDA = pro KDA x 0.87, +0.13 (Easy, Very easy) / -0.13 (Hard, Very hard)

Inputs, per Hero: its pro record since its last balance change ({"games", "wins", "k", "d", "a"}), how many weeks
since it was released, and whether this week follows a buff or a nerf. Difficulty and popularity come from
data/dragnarok_heroes.json.
"""
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARRY = 0.8
DIFFICULTY_SHIFT = {"Very easy": 4.6, "Easy": 2.3, "Medium": 0.0, "Hard": -2.3, "Very hard": -4.6}
EASE_BONUS = {"Very easy": 1.24, "Easy": 1.12, "Medium": 1.00, "Hard": 0.90, "Very hard": 0.81}  # PICK: the middle steps
CROWD_DRAG = -0.37                 # per 10 points of public pick rate above the average
LEARN_START, LEARN_PER_WEEK = -4.1, 1.3
WOBBLE = 0.6
HYPE_NEW, HYPE_NEW_WEEKS, HYPE_BUFF, HYPE_NERF = 1.63, 2, 1.18, 0.86
KDA_SCALE, KDA_EASE = 0.87, 0.13
PRIOR_GAMES = 23.6                 # PICK: small samples are pulled toward 50% as if they had this many 50% games
PICKS_PER_GAME = 12                # 6 Heroes a side


def _meta():
    """Live Heroes only: locked ones (data/live_roster.json) have no public stats until they are released."""
    d = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
    lr = os.path.join(ROOT, "data", "live_roster.json")
    locked = set(json.load(open(lr)).get("locked", [])) if os.path.exists(lr) else set()
    return {n: (h["difficulty"], h["popularity"]) for n, h in d.items() if n not in locked}


def pro_rate(rec):
    """Pro win rate in %, pulled toward 50 while the sample is small."""
    g, w = rec.get("games", 0), rec.get("wins", 0)
    return 100.0 * (w + 0.5 * PRIOR_GAMES) / (g + PRIOR_GAMES)


def pick_rates(heroes, meta, weeks_out, hype):
    """{Hero: public pick rate in %}. hype: {Hero: "buff" | "nerf"} for this week."""
    raw = {}
    for n in heroes:
        diff, pop = meta[n]
        h = HYPE_NEW if weeks_out.get(n, 99) < HYPE_NEW_WEEKS else {"buff": HYPE_BUFF, "nerf": HYPE_NERF}.get(hype.get(n), 1.0)
        raw[n] = pop * EASE_BONUS[diff] * h
    total = sum(raw.values())
    return {n: 100.0 * PICKS_PER_GAME * v / total for n, v in raw.items()}


def week(pro, weeks_out, hype, year, week_no, meta=None):
    """pro: {Hero: {"games", "wins", "k", "d", "a"}} since each Hero's last change; weeks_out: {Hero: weeks since
    release} (missing = long out); hype: {Hero: "buff" | "nerf"}. Returns {Hero: {"win_rate", "pick_rate", "kda"}}."""
    meta = meta or _meta()
    heroes = sorted(meta)
    picks = pick_rates(heroes, meta, weeks_out, hype)
    avg = 100.0 * PICKS_PER_GAME / len(heroes)
    out = {}
    for n in heroes:
        diff, _ = meta[n]
        rec = pro.get(n, {})
        wr = 50.0 + CARRY * (pro_rate(rec) - 50.0) + DIFFICULTY_SHIFT[diff]
        wr += CROWD_DRAG * (picks[n] - avg) / 10.0
        wk = weeks_out.get(n)
        if wk is not None:
            wr += min(0.0, LEARN_START + LEARN_PER_WEEK * wk)
        wr += random.Random(f"public-{year}-{week_no}-{n}").uniform(-WOBBLE, WOBBLE)
        kda = None
        if rec.get("games"):
            kda = (rec.get("k", 0) + rec.get("a", 0)) / max(1, rec.get("d", 0)) * KDA_SCALE
            kda += KDA_EASE if diff in ("Easy", "Very easy") else -KDA_EASE if diff in ("Hard", "Very hard") else 0.0
        out[n] = {"win_rate": wr, "pick_rate": round(picks[n], 1),
                  "kda": round(kda, 2) if kda is not None else None}
    # every win is someone's loss: shift all win rates so the pick-weighted average is exactly 50 (Claude, Dec 16;
    # without this the roster's mix of difficulties pushed the average to about 50.3)
    shift = 50.0 - sum(out[n]["win_rate"] * picks[n] for n in heroes) / sum(picks.values())
    for n in heroes:
        out[n]["win_rate"] = round(out[n]["win_rate"] + shift, 1)
    return out
