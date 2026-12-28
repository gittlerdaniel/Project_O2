"""Roster moves (Dan, Dec 20 spec sections 4 and 5; Design Decisions "Free agency signings", "Orgless pickup teams",
"Orgless churn during the season", "Contracts", "Coaches over time").

Every signing, in season or in December, goes through sign(): a shortlist of up to the 5 best available players at the
position within 7.4 points of the best, weighted 31.7 / 24.3 / 19.6 / 14.1 / 10.3, times the nudges (x1.137 if his pool
covers Heroes the team lacks; x1.085 for a young high-potential player when the coach's Development is 70+), his
showcase level (x1.38 orgless match won, x1.62 an orgless team's best performer at an event, x1.19 BvT-TV series won,
never past x1.38 for BvT-TV; the highest level counts), x0.74 for a rookie in his first December window; free agents
rated 65-84 hold out 2.6% per window; 85+ never. After every signing the lineup rule runs: a Sub better than the starter
at his position takes the spot. A starter swapped out is released if the team already has 7, else he becomes the Sub.

Claude's readings, flagged for Dan (the docs don't say):
  * "Young high-potential": 21 or under with High or Elite potential.
  * A team's Sub steps in for a missing starter only if he plays that position; otherwise the team signs a stand-in.
  * A post-Masters 7th player is signed at the position of the team's lowest-rated starter.
  * A returning hiatus player who keeps his spot: the stand-in becomes the Sub, or is released if that makes 8.
  * An orgless player who takes a hiatus leaves his orgless team (it refills the spot).
  * An orgless core that is kept takes a new name half the time.
  * "Reaches a regional event's semifinal" (the 22.2% new-org roll) = finishes in the top 4.
"""
from .league import OLD_MEMBERS, ORGLESS_NAMES, contract_years, coach_contract_years, rng, roll
from .season import POSITIONS, REGIONS

SHORTLIST, WITHIN, SHORT_W = 5, 7.4, (31.7, 24.3, 19.6, 14.1, 10.3)
POOL_NUDGE, YOUNG_NUDGE, YOUNG_DEV = 1.137, 1.085, 70.0
SHOWCASE = {"orgless_win": 1.38, "orgless_best": 1.62, "bvt_win": 1.19}
ROOKIE_X = 0.74
HOLDOUT, HOLDOUT_RANGE = 0.026, (65.0, 85.0)
STRUGGLE_BOTTOM, STRUGGLE_OTHER, STANDOUT = 0.185, 0.042, 0.125
SEVENTH = 0.372
HIATUS_MONTHLY, HIATUS_MONTHS, HIATUS_KEEP = 0.0005, (1, 2, 3, 4), 3
ORGLESS_CORE = 0.338
ORGLESS_APART = {"mixed": 0.186, "winless": 0.526}  # Dan, Dec 28: break up for a reason; a winning team doesn't
ORGLESS_LOST = 0.142                                # more for each player lost that month
ORGLESS_GUT, ORGLESS_GUTTED = 3, 0.384              # a winning team that lost this many of its six
ORGLESS_NEW = ((1, 0.462), (2, 0.297), (3, 0.074), (0, 0.167))
ORGLESS_WEEK_APART, ORGLESS_WALK = 0.018, 0.023
CORE_RENAME = 0.5                                   # flagged reading
NEW_ORG = 0.222
BUYOUT, BUYOUT_PLACES = 0.286, ("1st", "2nd", "3rd", "4th")   # Dan, Dec 27
COACH_FIRE_MID = 0.147
MIN_ROSTER, MAX_ROSTER = 6, 7


# ---------------- looking things up ----------------
def team_of(lg, handle):
    for r in REGIONS:
        for t in lg.teams[r]:
            if handle in lg.roster(t):
                return t
    return None


def orgless_of(lg, handle):
    for r in REGIONS:
        for t in lg.orgless[r]:
            if handle in lg.roster(t):
                return t
    return None


def coach_dev(lg, team):
    c = lg.coaches.get(team.get("coach")) if team else None
    return c["development"] if c else None


def roster_size(lg, team):
    return len(lg.roster(team))


# ---------------- signing ----------------
def showcase_x(player):
    lv = player.get("showcase") or {}
    xs = [SHOWCASE[k] for k, on in lv.items() if on]
    return max(xs) if xs else 1.0


def candidates(lg, region, pos, holdouts=()):
    pro = lg.on_pro_roster(region)
    return [p for p in lg.free(region) + [lg.players[h] for h in lg.on_orgless(region)]
            if p["pos"] == pos and p["handle"] not in pro and p["handle"] not in holdouts and not p.get("retired")
            and not p.get("hiatus_months_left")]


def sign(lg, team, pos, r, month, reason, holdouts=(), better_than=None, december=False):
    """Pick a player for team at pos through the shortlist; returns the handle or None. better_than: only players
    rated above this (struggling-team swaps)."""
    region = team["region"]
    pool = [p for p in candidates(lg, region, pos, holdouts)
            if better_than is None or p["overall"] > better_than]
    if not pool:
        return None
    pool.sort(key=lambda p: (-p["overall"], p["handle"]))
    best = pool[0]["overall"]
    short = [p for p in pool[:SHORTLIST] if p["overall"] >= best - WITHIN]
    have = set().union(*[set(lg.players[h].get("pool", {})) for h in lg.roster(team)]) if lg.roster(team) else set()
    dev = coach_dev(lg, team)
    weights = []
    for i, p in enumerate(short):
        w = SHORT_W[i]
        if set(p.get("pool", {})) - have:
            w *= POOL_NUDGE
        if p["age"] <= 21 and p.get("potential") in ("High", "Elite") and dev is not None and dev >= YOUNG_DEV:
            w *= YOUNG_NUDGE
        w *= showcase_x(p)
        if december and p.get("rookie_year") == lg.year:
            w *= ROOKIE_X
        weights.append(w)
    pick = r.choices(short, weights=weights)[0]
    place(lg, team, pick["handle"], pos, month, reason)
    return pick["handle"]


def place(lg, team, handle, pos, month, reason):
    """Put a signed player on a pro team: an open starting spot at his position, else the Sub spot."""
    p = lg.players[handle]
    orgs = [t for r in REGIONS for t in lg.orgless[r] if handle in lg.roster(t)]
    if team["starters"].get(pos) is None:
        team["starters"][pos] = handle
    elif team.get("sub") is None:
        team["sub"] = handle
    else:
        raise ValueError(f"{team['name']} has no room for {handle}")
    for org in orgs:       # after he is on the pro roster, so the orgless refill can't pick him straight back
        leave_orgless(lg, org, handle, month, f"Signed by {team['name']}")
    p["contract_years"] = contract_years(p["overall"])
    p["pro_roster_this_year"] = True
    p["showcase"] = {}
    lg.note(month, team["region"], "sign", handle, team["name"], reason)
    lineup_rule(lg, team, month)


def lineup_rule(lg, team, month):
    """A Sub better than the starter at his position takes the spot."""
    sub = team.get("sub")
    if not sub:
        return
    pos = lg.players[sub]["pos"]
    st = team["starters"].get(pos)
    if st is None or lg.players[sub]["overall"] > lg.players[st]["overall"]:
        team["starters"][pos], team["sub"] = sub, st
        lg.note(month, team["region"], "lineup", sub, team["name"],
                f"Starts at {pos} over {st}" if st else f"Starts at {pos}")


def release(lg, team, handle, month, reason):
    if team.get("sub") == handle:
        team["sub"] = None
    for pos, h in team["starters"].items():
        if h == handle:
            team["starters"][pos] = None
    lg.players[handle]["contract_years"] = 0
    lg.note(month, team["region"], "release", handle, team["name"], reason)


def swap_out(lg, team, handle, month, reason):
    """A starter swapped out: released if the team already has 7, otherwise he becomes the Sub."""
    pos = next(p for p, h in team["starters"].items() if h == handle)
    if roster_size(lg, team) >= MAX_ROSTER:
        release(lg, team, handle, month, reason + "; released (roster full)")
    else:
        team["starters"][pos] = None
        team["sub"] = handle
        lg.note(month, team["region"], "bench", handle, team["name"], reason + "; now the Sub")
    return pos


# ---------------- stand-ins ----------------
def fill_missing(lg, month, r):
    """Any time: a pro team missing a starter plays its Sub if he plays that position, else signs a stand-in."""
    for region in REGIONS:
        for t in lg.teams[region]:
            for pos in POSITIONS:
                if t["starters"].get(pos):
                    continue
                sub = t.get("sub")
                if sub and lg.players[sub]["pos"] == pos and not lg.players[sub].get("hiatus_months_left"):
                    t["starters"][pos], t["sub"] = sub, None
                    lg.note(month, region, "lineup", sub, t["name"], f"Sub steps in at {pos}")
                    continue
                if roster_size(lg, t) >= MAX_ROSTER and sub:
                    release(lg, t, sub, month, "Released to make room for a stand-in")
                h = sign(lg, t, pos, r, month, f"Stand-in at {pos}")
                if h:
                    t.setdefault("standins", {})[pos] = h


# ---------------- orgless teams ----------------
def leave_orgless(lg, team, handle, month, reason, refill=True):
    for pos, h in list(team["starters"].items()):
        if h == handle:
            team["starters"][pos] = None
    lg.note(month, team["region"], "orgless-leave", handle, team["name"], reason)
    if refill:
        lg.fill_orgless(team, team["region"], rng(lg.year, month, "orgless-refill", team["name"], handle),
                        exclude=(handle,), month=month)


def drop_orgless(lg, team, month, reason):
    lg.remember_names(team["region"])
    lg.orgless[team["region"]].remove(team)
    lg.note(month, team["region"], "orgless-apart", team["name"], team["name"], reason)


def fix_orgless_names(lg, records):
    """Once per running season (Dan, Dec 27): learn which names were used and by whom, and give a team that renamed itself
    to another squad's old name its own name back. Returns [(wrong name, own name)]."""
    if hasattr(lg, "orgless_names_used"):
        return []
    region_of = {n: reg for reg, names in ORGLESS_NAMES.items() for n in names}
    squads, back = {}, []                                    # name -> last six seen under it before the rename
    done = {e["team"] for e in lg.log if e["kind"] == "orgless-rename"}
    renamed_at = {n: max(e["month"] for e in lg.log if e["kind"] == "orgless-rename" and e["team"] == n
                         and e["year"] == lg.year) for n in done
                  if any(e["kind"] == "orgless-rename" and e["team"] == n and e["year"] == lg.year for e in lg.log)}
    for g in records:
        for side, name in (("A", g["blue"]), ("B", g["red"])):
            if name in region_of and g["ctx"].get("month", 0) <= renamed_at.get(name, 99):
                six = [x["handle"] for x in g.get("rows") or [] if x["team"] == side]
                if six:
                    squads[name] = six
    for e in [e for e in lg.log if e["kind"] == "orgless-rename"]:
        t = next((t for t in lg.orgless[e["region"]] if t["name"] == e["team"]), None)
        i = next(k for k, x in enumerate(lg.log) if x is e)
        before = any(e["team"] in (x["team"], x["who"]) and x["region"] == e["region"] for x in lg.log[:i])
        if not t or not (before or e["team"] in squads):
            continue
        own = e["who"]
        if len(set(lg.roster(t)) & set(squads.get(e["team"], ()))) >= OLD_MEMBERS \
                or any(o["name"] == own for o in lg.orgless[e["region"]]):
            continue
        for x in lg.log[i + 1:]:
            if x["region"] == e["region"]:
                x["team"] = own if x["team"] == e["team"] else x["team"]
                x["who"] = own if x["who"] == e["team"] else x["who"]
        lg.log.remove(e)
        t["name"] = own
        back.append((e["team"], own))
    used = {reg: {} for reg in REGIONS}
    seen = [n for e in lg.log if e["kind"].startswith("orgless") for n in (e["who"], e["team"])]
    for n in list(squads) + seen:
        if n in region_of:
            used[region_of[n]].setdefault(n, squads.get(n, []))
    lg.orgless_names_used = used
    for reg in REGIONS:
        lg.remember_names(reg)
    return back


def orgless_record(lg, month, events, bvt):
    """How each orgless team's month went (Dan, Dec 28): {name: "winning" / "mixed" / "winless" / None (played nothing)}.
    Winning: a BvT-TV title, a series won against a pro team at a regional event, or a top 4 there. Mixed: at least one
    BvT-TV game won. bvt: region -> its BvT-TV."""
    names = {t["name"] for r in REGIONS for t in lg.orgless[r]}
    win = {w["champion"] for b in bvt.values() for w in b.weeks if w.get("month") == month}
    for ev in events:
        win |= {t for t, p in ev["placements"].items() if p in BUYOUT_PLACES}
        win |= {s["winner"] for s in ev.get("series", []) if s["loser"] not in names}
    games = {}
    for g in lg.scores.bvt:
        if g["month"] == month:
            games.setdefault(g["team"], []).append(g["win"])
    return {n: "winning" if n in win else None if n not in games else "mixed" if any(games[n]) else "winless" for n in names}


def orgless_form(lg, month):
    """handle -> kills and assists per death over the month's BvT-TV games: who played worst when a team rebuilds."""
    t = {}
    for g in lg.scores.bvt:
        if g["month"] == month:
            k = t.setdefault(g["handle"], [0, 0])
            k[0] += g["k"] + g["a"]
            k[1] += g["d"]
    return {h: ka / max(1, d) for h, (ka, d) in t.items()}


def break_up_chance(record, lost):
    """Dan, Dec 28: a team breaks up for a reason. lost: players signed away or who walked away this month."""
    if record is None:
        return 0.0
    if record == "winning":
        return ORGLESS_GUTTED if lost >= ORGLESS_GUT else 0.0
    return min(1.0, ORGLESS_APART[record] + ORGLESS_LOST * lost)


def orgless_monthly(lg, month, events=(), bvt=None):
    """After each month's event: break up / rebuild / stay by how the month went, then new teams, never past 6, floor 3."""
    from .league import ORGLESS_MAX, ORGLESS_MIN
    record, form = orgless_record(lg, month, events, bvt or {}), orgless_form(lg, month)
    left = [e["team"] for e in lg.log if e["kind"] == "orgless-leave" and e["month"] == month and e["year"] == lg.year]
    for region in REGIONS:
        r = rng(lg.year, month, "orgless-month", region)
        for t in list(lg.orgless[region]):
            rec, lost = record[t["name"]], left.count(t["name"])
            x, apart = r.random(), break_up_chance(rec, lost)
            if x < apart:
                why = {"winning": "Broke up after losing too many players", "winless": "Broke up after a winless month",
                       "mixed": "Broke up after a poor month"}[rec]
                drop_orgless(lg, t, month, why + (f" ({lost} left)" if lost and rec != "winning" else ""))
            elif rec in ORGLESS_APART and x < apart + ORGLESS_CORE:
                keep = r.choice((2, 3, 4))
                hs = [h for h in t["starters"].values() if h]
                core = set(sorted(hs, key=lambda h: (-form.get(h, 0.0), h))[:keep])   # the worst of the month go
                gone = [h for h in hs if h not in core]
                for pos, h in list(t["starters"].items()):
                    if h and h not in core:
                        t["starters"][pos] = None
                if r.random() < CORE_RENAME:
                    old = t["name"]
                    t["name"] = lg.free_orgless_name(region, r, core)
                    lg.note(month, region, "orgless-rename", old, t["name"], "New name after losing players")
                lg.fill_orgless(t, region, r, month=month, exclude=gone)
                lg.note(month, region, "orgless-core", t["name"], t["name"],
                        f"Kept {', '.join(h for h in hs if h in core)}" + (f"; out: {', '.join(gone)}" if gone else ""))
                lg.log[-1]["players"] = lg.roster(t)
        for _ in range(roll(r, ORGLESS_NEW)):
            if len(lg.orgless[region]) < ORGLESS_MAX:
                lg.form_orgless(region, month, r)
        while len(lg.orgless[region]) < ORGLESS_MIN:
            lg.form_orgless(region, month, r)


def open_titles(lg, bvt):
    """A BvT-TV champion that no longer exists doesn't defend (Dan, Dec 28): its title is left open."""
    for region, b in bvt.items():
        c = b.champion
        if c is not None and c["kind"] == "orgless" and c["name"] not in {t["name"] for t in lg.orgless[region]}:
            b.champion, b.streak = None, 0


def bring_back(lg, region="China", name="Nerf Jungle Esports"):
    """Once per running season (Dan, Dec 28): Nerf Jungle won BvT-TV 9 and beat two pro teams, then broke up on a roll that
    ignored results. They return with the same six, if all six are still free. Returns the six, or None."""
    if getattr(lg, "brought_back", False):
        return None
    lg.brought_back = True
    e = next((e for e in reversed(lg.log) if e["kind"] == "orgless-apart" and e["team"] == name and e["region"] == region
              and (e["year"], e["month"]) == (1, 3)), None)
    six = getattr(lg, "orgless_names_used", {}).get(region, {}).get(name, [])
    free = {p["handle"] for p in lg.free(region)}
    if e is None or len(six) != 6 or not set(six) <= free or any(t["name"] == name for t in lg.orgless[region]):
        return None
    at = {lg.players[h]["pos"]: h for h in six}
    if set(at) != set(POSITIONS):
        return None
    lg.orgless[region].append({"name": name, "region": region, "kind": "orgless", "coach": None,
                               "starters": {p: at[p] for p in POSITIONS}, "sub": None, "formed": (1, 2)})
    lg.log.remove(e)
    return six


def orgless_weekly(lg, month, week_no, champions=()):
    """After each BvT-TV week: a team falls apart 1.8% (never the reigning champion); each player walks away 2.3% (the team refills); floor 3."""
    from .league import ORGLESS_MIN
    for region in REGIONS:
        r = rng(lg.year, week_no, "orgless-week", region)
        for t in list(lg.orgless[region]):
            if r.random() < ORGLESS_WEEK_APART and t["name"] not in champions:
                drop_orgless(lg, t, month, "Fell apart mid-month")
                continue
            for h in [h for h in t["starters"].values() if h]:
                if r.random() < ORGLESS_WALK:
                    leave_orgless(lg, t, h, month, "Walked away from the team")
        while len(lg.orgless[region]) < ORGLESS_MIN:
            lg.form_orgless(region, month, r)


# ---------------- after each event ----------------
def bottom_two(season, region):
    order, _ = season.standings(region)
    return {t["name"] for t in order[-2:]}


def bottom_two_twice(lg, season, region, month):
    """Orgs in the bottom two after this regional event and after the one before it, last place first. The first event of
    a year has none before it, so nobody."""
    before = [e["month"] for e in lg.history if e["year"] == lg.year and e.get("region") == region and e["month"] < month]
    if not before:
        return []
    then = {t["name"] for t in season.standings(region, (1, max(before)))[0][-2:]}
    return [t for t in reversed(season.standings(region)[0][-2:]) if t["name"] in then]


def orgless_buyout(lg, season, month, ev):
    """Dan, Dec 27: an org in the bottom two after two events in a row has a 28.6% chance to drop its whole roster and sign
    the orgless team that made the top 4 at the second one. Never off one bad result; once a year per org. The org keeps
    its name, coach and points; the released players are free agents. Returns [(org name, orgless name)]."""
    region, out = ev["region"], []
    for team in bottom_two_twice(lg, season, region, month):
        if team.get("buyout_year") == lg.year:
            continue
        up = sorted((o for o in lg.orgless[region] if ev["placements"].get(o["name"]) in BUYOUT_PLACES),
                    key=lambda o: BUYOUT_PLACES.index(ev["placements"][o["name"]]))
        if not up or rng(lg.year, month, "orgless-buyout", team["name"]).random() >= BUYOUT:
            continue
        org, old = up[0], lg.roster(team)
        for h in old:
            release(lg, team, h, month, f"Released: {team['name']} signed {org['name']}")
        for p in lg.players.values():                    # a player away on a break has no team to come back to
            if p.get("hiatus_team") == team["name"]:
                p.pop("hiatus_team")
        lg.remember_names(region)
        lg.orgless[region].remove(org)
        team["starters"], team["sub"], team["standins"] = dict(org["starters"]), None, {}
        team["buyout_year"] = lg.year
        six = lg.roster(team)
        for h in six:
            p = lg.players[h]
            p["contract_years"], p["pro_roster_this_year"], p["showcase"] = contract_years(p["overall"]), True, {}
        lg.pending_orgs = [q for q in getattr(lg, "pending_orgs", [])
                           if len(set(q["players"].values()) & set(six)) < OLD_MEMBERS]
        lg.note(month, region, "buyout", org["name"], team["name"],
                f"{org['name']} finished {ev['placements'][org['name']]} at {ev['event']}")
        lg.log[-1].update(players=six, released=old)
        out.append((team["name"], org["name"]))
    return out


def struggling_moves(lg, season, scores, month, event_name_by_region, skip=()):
    """After each regional event: bottom-two teams swap a starter 18.5% (others 4.2%), dropping the starter with
    the lowest season game score for a free agent rated higher; and bottom-two teams sign an orgless standout 12.5%."""
    for region in REGIONS:
        r = rng(lg.year, month, "struggle", region)
        bottom = bottom_two(season, region)
        for t in lg.teams[region]:
            if t["name"] in skip:                        # it just signed a whole new team
                continue
            if r.random() < (STRUGGLE_BOTTOM if t["name"] in bottom else STRUGGLE_OTHER):
                starters = [h for h in t["starters"].values() if h]
                avg = {h: scores.season_average(h) for h in starters}
                worst = min(starters, key=lambda h: (avg[h] if avg[h] is not None else 50.0, lg.players[h]["overall"]))
                pos = lg.players[worst]["pos"]
                if candidates(lg, region, pos) and any(p["overall"] > lg.players[worst]["overall"]
                                                        for p in candidates(lg, region, pos)):
                    slot = next(p for p, h in t["starters"].items() if h == worst)
                    swap_out(lg, t, worst, month, f"Struggling team swap (lowest season game score at {slot})")
                    sign(lg, t, slot, r, month, f"Struggling team signing at {slot}",
                         better_than=lg.players[worst]["overall"])
            if t["name"] in bottom and r.random() < STANDOUT and region in event_name_by_region:
                ev = event_name_by_region[region]
                org_names = {o["name"] for o in lg.orgless[region]}
                gs = [g for g in scores.event_games(ev, region) if g["team"] in org_names]
                best = {}
                for g in gs:
                    best.setdefault(g["handle"], []).append(g["score"])
                ranked = sorted(best, key=lambda h: -sum(best[h]) / len(best[h]))
                for h in ranked:
                    p = lg.players[h]
                    st = t["starters"].get(p["pos"])
                    if orgless_of(lg, h) and st and p["overall"] > lg.players[st]["overall"]:
                        swap_out(lg, t, st, month, "Replaced by an orgless standout")
                        place(lg, t, h, p["pos"], month, f"Orgless standout signed after {ev}")
                        break


def seventh_player(lg, month, holdouts):
    """Post-Masters window: a team carrying 6 signs a 7th 37.2% of the time (at its lowest-rated starter's
    position, flagged reading), then the lineup rule runs."""
    for region in REGIONS:
        r = rng(lg.year, month, "seventh", region)
        order = list(lg.teams[region])
        r.shuffle(order)                                # teams pick in a random order each window
        for t in order:
            if roster_size(lg, t) == MIN_ROSTER and r.random() < SEVENTH:
                weakest = min((h for h in t["starters"].values() if h), key=lambda h: lg.players[h]["overall"])
                sign(lg, t, lg.players[weakest]["pos"], r, month, "Post-Masters window: 7th player", holdouts)


def roll_holdouts(lg, month):
    hold = set()
    for region in REGIONS:
        r = rng(lg.year, month, "holdouts", region)
        for p in sorted(lg.unsigned(region), key=lambda p: p["handle"]):
            if HOLDOUT_RANGE[0] <= p["overall"] < HOLDOUT_RANGE[1] and r.random() < HOLDOUT:
                hold.add(p["handle"])
    return hold


def end_window(lg):
    for p in lg.players.values():
        p["showcase"] = {}


# ---------------- hiatuses ----------------
def hiatus_monthly(lg, month):
    """Each player on a pro or orgless roster: 0.05% a month to step away for 1-4 months (even odds). Returning
    players come back; a break past 3 months loses the spot (the stand-in keeps it; he returns as the Sub, or is
    released if the roster is full)."""
    from .comfort import decay
    r = rng(lg.year, month, "hiatus")
    returning = []
    for h, p in sorted(lg.players.items()):
        if p.get("hiatus_months_left"):
            p["hiatus_months_left"] -= 1
            p["hiatus_away"] = p.get("hiatus_away", 0) + 1
            if p["hiatus_months_left"] == 0:
                returning.append(h)
    for h in returning:
        p = lg.players[h]
        away = p.pop("hiatus_away", 1)
        decay(p, set(), months=away)                       # comfort rust: 1 per month away, same floors
        t = p.pop("hiatus_team", None)
        team = next((x for x in lg.teams[p["region"]] if x["name"] == t), None) if t else None
        if team is None:
            lg.note(month, p["region"], "hiatus-return", h, None, f"Back after {away} months, now a free agent")
            continue
        pos = p["pos"]
        stand = (team.get("standins") or {}).pop(pos, None)
        if away <= HIATUS_KEEP:
            cur = team["starters"].get(pos)
            team["starters"][pos] = h
            if cur and cur != h:
                if team.get("sub") is None:
                    team["sub"] = cur
                else:
                    release(lg, team, cur, month, "Stand-in released: starter back from hiatus")
            lg.note(month, p["region"], "hiatus-return", h, team["name"], f"Back after {away} months, starting")
        else:
            if team.get("sub") is None:
                team["sub"] = h
                lg.note(month, p["region"], "hiatus-return", h, team["name"], f"Back after {away} months, now the Sub")
            else:
                lg.note(month, p["region"], "hiatus-return", h, team["name"],
                        f"Back after {away} months; released (roster full)")
                p["contract_years"] = 0
    for region in REGIONS:
        for t in lg.teams[region] + lg.orgless[region]:
            for h in list(lg.roster(t)):
                if r.random() < HIATUS_MONTHLY:
                    p = lg.players[h]
                    months = r.choice(HIATUS_MONTHS)
                    p["hiatus_months_left"] = months
                    if t["kind"] == "orgless":
                        leave_orgless(lg, t, h, month, f"Stepped away for {months} months")
                    else:
                        p["hiatus_team"] = t["name"]
                        if t.get("sub") == h:
                            t["sub"] = None
                        for pos, x in t["starters"].items():
                            if x == h:
                                t["starters"][pos] = None
                        lg.note(month, region, "hiatus", h, t["name"], f"Stepped away for {months} months")


# ---------------- coaches ----------------
def hire_coach(lg, team, r, month, reason, interim=False):
    """The coach shortlist: the 5 best available coaches in the region, weighted like players."""
    used = {t["coach"] for reg in REGIONS for t in lg.teams[reg] if t.get("coach")}
    pool = sorted((c for h, c in lg.coaches.items() if h not in used and not c.get("retired")
                   and c.get("region", team["region"]) == team["region"]),
                  key=lambda c: (-c["overall"], c["handle"]))
    if not pool:
        return None
    short = pool[:SHORTLIST]
    pick = r.choices(short, weights=SHORT_W[:len(short)])[0]
    team["coach"] = pick["handle"]
    pick["contract_years"] = coach_contract_years(pick["overall"])
    pick["interim"] = interim
    lg.note(month, team["region"], "coach-hire", pick["handle"], team["name"], reason)
    return pick["handle"]


def expected_ranks(lg, scores, region):
    """Region rank of each team's average starter rating so far, weighted by games played (player-games)."""
    tot = {}
    for g in scores.games:
        if g["region"] == region or any(g["team"] == t["name"] for t in lg.teams[region]):
            if any(g["team"] == t["name"] for t in lg.teams[region]):
                s, n = tot.get(g["team"], (0.0, 0))
                tot[g["team"]] = (s + lg.players[g["handle"]]["overall"], n + 1)
    avg = {t["name"]: (tot[t["name"]][0] / tot[t["name"]][1] if t["name"] in tot else
                       sum(lg.players[h]["overall"] for h in t["starters"].values() if h) / 6.0)
           for t in lg.teams[region]}
    order = sorted(avg, key=lambda n: -avg[n])
    return {n: i + 1 for i, n in enumerate(order)}


def midseason_firing(lg, season, scores, month):
    """After Summer Masters: a bottom-two team sitting 3+ places below its expected rank fires its coach 14.7%; an
    interim coach from the pool finishes the year."""
    for region in REGIONS:
        r = rng(lg.year, month, "coach-fire-mid", region)
        order, _ = season.standings(region)
        place = {t["name"]: i + 1 for i, t in enumerate(order)}
        exp = expected_ranks(lg, scores, region)
        for t in order[-2:]:
            if place[t["name"]] - exp[t["name"]] >= 3 and r.random() < COACH_FIRE_MID:
                old = t["coach"]
                if old:
                    lg.coaches[old]["contract_years"] = 0
                t["coach"] = None
                lg.note(month, region, "coach-fire", old, t["name"],
                        f"Fired mid-season: {place[t['name']]}th, roster expected {exp[t['name']]}th")
                hire_coach(lg, t, r, month, "Interim coach for the rest of the year", interim=True)
