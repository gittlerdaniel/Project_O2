"""League state across seasons (Dan, Dec 20 engine spec "Season and offseason systems"; sources of truth: Dragnarok:
Design Decisions and Dragnarok: Pro Play as of Dec 20, which win over the spec if they ever disagree).

This module holds everything that changes over a year and between years: the player and coach records (mutable
copies), pro rosters, orgless teams, the unsigned pool, contracts, and the season log. o2/season.py keeps running the
events; it reads the league through the same {"teams", "orgless", "players", "coaches"} shape load_year0 returns.

Section 1 (Year 0 setup), with Dan's Dec 20 rulings:
  * The 32 Year 0 rosters and coaches are kept as they are (no re-run of Year 0 free agency). The 48 players added
    Dec 19 join the unsigned pool with everyone else who has no pro roster.
  * Each region rolls 3, 4 or 5 orgless teams (26.3% / 47.4% / 26.3%), formed one at a time: every position a random
    pick among the 3 best unsigned players left there, 6 players, no Sub, a free name from the region's list.
  * Contracts by rating: 85+ three years, 70-84 two, under 70 one. Coaches: 2 years, 3 if rated 80+.
  * Potential ceilings for 17-21 year olds: overall + tier allowance x (22 - age) / 5, capped at 99.
  * Every roster, coach and team move writes a one-line reason to the season log.
All rolls go through seeded RNGs keyed by (year, purpose, ...), so a year replays exactly.
"""
import copy
import json
import os
import random

from .season import POSITIONS, REGIONS, load_year0

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------- numbers (Design Decisions / Pro Play, Dec 20) ----------------
ORGLESS_COUNT = ((3, 0.263), (4, 0.474), (5, 0.263))          # Year 0 and December step 8
ORGLESS_MIN, ORGLESS_MAX = 3, 6                                # standing orgless teams per region during the season
PICK_AMONG = 3                                                 # an orgless spot: random pick among the 3 best left
CEILING_ALLOWANCE = {"Low": 6.4, "Medium": 12.7, "High": 19.3, "Elite": 26.1}
CEILING_CAP = 99.0
NO_TIER_CEILING = 2.5                                          # Year 0 players aged 22-23 with no tier


def contract_years(rating):
    """Players, at any signing or re-signing (Year 0 included): 85+ three years, 70-84 two, under 70 one."""
    return 3 if rating >= 85 else 2 if rating >= 70 else 1


def coach_contract_years(rating):
    """Coaches: 2 years, 3 if rated 80+."""
    return 3 if rating >= 80 else 2


def ceiling_for(player):
    """Hidden potential ceiling (overall). 17-21 with a tier: overall + allowance x (22 - age) / 5, capped at 99
    (Year 0 potential was rolled apart from rating, so the ceiling is relative). 22-23 with no tier: overall + 2.5.
    Anyone else: no growth room (None)."""
    tier, age, ov = player.get("potential"), player["age"], player["overall"]
    if tier in CEILING_ALLOWANCE and age <= 21:
        return round(min(CEILING_CAP, ov + CEILING_ALLOWANCE[tier] * (22 - age) / 5.0), 1)
    if age in (22, 23):
        return round(min(CEILING_CAP, ov + NO_TIER_CEILING), 1)
    return None


# Orgless team names, 47 per region (Pro Play, "Orgless team names"; Dan, Dec 14-15, 27, 30 and Jan 2)
OLD_MEMBERS = 2                                               # of the old six, to take a used name back
ORGLESS_NAMES = {
    "Korea": ["Dragon Boys", "Hungry", "Chicken Fingers", "Penguins", "Mystery Meat", "Kimchi King", "baegopa",
              "Shotcallers", "Minus", "Geniuses", "Moby Dick", "Team Basketball", "Team Bahamut", "Chaebol Chaebol",
              "Lucky Men", "Quality", "6 Angry Horses", "past your bedtime", "No More Questions", "1000 Ping",
              "Be Kind!", "Team Monkey Ball", "6 Dog Squad", "Dragnarok Kingzzz", "Goats of Goats",   # Dan, Dec 27
              "Scouts", "Spaghetti Ghost", "Santa Claus", "Never Fear", "TEAM BIG", "Burning Fires",
              "Team Rabies", "Mindless", "Cowboys", "Big Spoons", "Iljin", "Fat Cats", "Team LULU", "Hexblade",
              "Team Exile",
              "Team TTS", "Team CUTE!", "Stretchers", "Big Feet", "jajangmyeon",
              "Plastic Bones", "Team Hokage"],
    "China": ["PIGZ", "All The Best", "ABCDEFG", "XYZ team", "Rice Heaven", "Voodoo", "Priority", "Mailmen",
              "Team Washing Machine", "Peanut Butter", "Win Lose Game", "Dorla Fan Club", "Nerf Jungle Esports",
              "Rangers", "Big Fat Mama", "WATCH OUT!", "Hunting for Money", "Team Sign Us", "Team Woo!", "Century Egg",
              "MoMo", "Team McDonalds", "Wolfgang", "We <3 Mizuki", "Hyper Happy",   # Dan, Dec 27
              "Gold Rush", "XLB Alliance", "Helicopters", "The Dragon Zoo", "Echo Squad", "Team IMP", "Sunshine Team",
              "Cranky Mornings", "Rabid Dolphins", "Flying Frogs", "Alien Warriors", "RXC", "Graverobbers",
              "Mountain Goats", "6 Dragons",
              "Jellyfish Salad", "We LOVE You", "6Squad", "Ice Cream Enjoyers", "Team Peacock",
              "Seahorses", "TGN"],
    "Europe": ["No Flex Please", "Big Towel", "Jumbo Shrimps", "Elephants", "Melee Troopers", "Team Basilisk",
               "Great Power", "Sinners", "Terrible at Dragnarok", "Team Smile", "Tyrannosaurus Rex", "Team Yummy",
               "Snake Oil Salesmen", "LANimals", "Loan Sharks", "We Are Really Good", "contractual", "Fundamentals",
               "Win Lane Win Game", "Smoothie Drinkers", "Hunger Pangs", "Empire of Z", "Bulbasaurs",
               "Central East West", "Incognito",   # Dan, Dec 27
               "Cute Clowns", "F.A.C.T.", "Mischievous", "Crazy Hamburger", "The Collectors", "Trash Can",
               "Lock & Key", "International Thieves", "Infesting Pests", "Smoked Fish", "Dragon Academy",
               "Skyward", "Smurfing on Pros", "Captains", "Bunny Rabbits",
               "Nasty", "Freak Show", "Little Lambs", "Ormund's Disciples", "Balanced Game",
               "V0RT3X", "MOBA Akatsuki"],
    "Americas": ["Burger Boyz", "I <3 Dragnarok", "Developers Hate Us", "Passionfruit", "Orgless Kittens",
                 "Match Made", "Circus Freaks", "Bubble Gum", "Team Dumpling", "Reign of W", "Double Trouble",
                 "Light Show", "Nightmare on Main Street", "Pick and Choose", "Keyboard Crashout", "Magicians",
                 "God Dog", "Bandits", "Dream Team", "Meme Team", "Chads or Chuds", "Trained 2 Game",
                 "Your Least Favorite Team", "Mighty Mice", "Slap My Face",   # Dan, Dec 27
                 "Dreamer Nation", "Grandma's Little Guys", "Team Kissyface Emoji", "Los Hermanos", "Ruthless",
                 "MOBA Machines", "Z-Tier Heroes", "Low Battery", "Wheel and Deal", "Pogging Hamsters",
                 "Steel Stomachs", "Purgatory", "Team Hotheads", "LOUDMOUFZ", "Multiply Gamers",
                 "Suspiciously Good", "Beach Umbrellas", "Antelopes", "Will We Troll?", "Domain Expansion",
                 "Come2TheLight", "Dragnarok is Mid"],
}

# Org name bank for new orgs and rebrands (Pro Play, "Org name bank", first draft Dec 20), used in list order
ORG_NAMES = {
    "Korea": ["Haneul Esports", "GN Hwarang", "Moonrise Gaming", "JX Typhoon", "Bora Kings", "Sp4rk"],
    "China": ["Jade Lantern Esports", "Longmen Gaming", "Huoshan", "RX Pixiu", "Lucky Dumpling", "Zhuque Esports"],
    "Europe": ["Vanguardia", "Fjord Raiders", "Kessel", "Team Bastion", "Volt Ostrava", "Les Corsaires"],
    "Americas": ["Blue Ridge", "Coyote Kings", "Northstar", "Lakeshore", "Team Tumbleweed", "Ironclad Esports"],
}
COACH_REGION = {"Korean": "Korea", "Chinese": "China", "American": "Americas", "Canadian": "Americas",
                "Brazilian": "Americas", "Argentine": "Americas"}          # every other nationality: Europe
REGION_TAG = {"Korea": "KR", "China": "CN", "Europe": "EU", "Americas": "AM"}


def rng(*key):
    return random.Random(json.dumps([str(k) for k in key]))


def roll(r, table):
    """table: ((value, chance), ...) summing to 1."""
    x, acc = r.random(), 0.0
    for v, p in table:
        acc += p
        if x < acc:
            return v
    return table[-1][0]


class League:
    """The mutable league: players, coaches, rosters, orgless teams, unsigned pool, season log."""

    def __init__(self, data, year=1):
        self.year = year
        self.players = data["players"]                 # handle -> record (mutable copies)
        self.coaches = data["coaches"]
        self.teams = data["teams"]                     # region -> [pro team]
        self.orgless = {r: [] for r in REGIONS}         # region -> [orgless team]
        self.log = []                                  # {"year", "month", "region", "kind", "who", "team", "reason"}
        self.org_names_used = {r: 0 for r in REGIONS}
        self.handles = None

    # ---------------- views ----------------
    def data(self):
        """The shape o2/season.py reads."""
        return {"players": self.players, "coaches": self.coaches, "teams": self.teams, "orgless": self.orgless}

    def roster(self, team):
        """Every handle on a team: starters, then the Sub if any."""
        out = [h for h in team["starters"].values() if h]
        if team.get("sub"):
            out.append(team["sub"])
        return out

    def on_pro_roster(self, region):
        return {h for t in self.teams[region] for h in self.roster(t)}

    def on_orgless(self, region):
        return {h for t in self.orgless[region] for h in self.roster(t)}

    def unsigned(self, region):
        """Players in the region with no pro roster (orgless players count as unsigned)."""
        pro = self.on_pro_roster(region)
        return [p for h, p in self.players.items() if p["region"] == region and h not in pro and not p.get("retired")]

    def free(self, region):
        """Unsigned players not on an orgless team either: who an orgless spot or a signing can draw from."""
        taken = self.on_pro_roster(region) | self.on_orgless(region)
        return [p for h, p in self.players.items()
                if p["region"] == region and h not in taken and not p.get("retired") and not p.get("hiatus_months_left")]

    def note(self, month, region, kind, who, team, reason):
        self.log.append({"year": self.year, "month": month, "region": region, "kind": kind, "who": who,
                         "team": team, "reason": reason})

    # ---------------- orgless teams ----------------
    def remember_names(self, region):
        """Every orgless name used so far -> the last six who played under it (longest unused first)."""
        if not hasattr(self, "orgless_names_used"):
            self.orgless_names_used = {}
        used = self.orgless_names_used.setdefault(region, {})
        for t in self.orgless[region]:
            used.pop(t["name"], None)
            used[t["name"]] = [h for h in t["starters"].values() if h]
        return used

    def free_orgless_name(self, region, r, six=()):
        """A name no other team has had (Dan, Dec 27: Passionfruit must not become Nightmare on Main Street). A name comes
        back only for a team with OLD_MEMBERS or more of the six who last had it, or, once every name has been used,
        the one unused the longest."""
        used = self.remember_names(region)
        active = {t["name"] for t in self.orgless[region]}
        left = [n for n in ORGLESS_NAMES[region] if n not in active]
        names = [n for n in left if n not in used or len(set(six) & set(used[n])) >= OLD_MEMBERS]
        if names:
            return r.choice(names)
        old = [n for n in used if n in left]
        return old[0] if old else f"{REGION_TAG[region]}-Orgless-{len(active) + 1:02d}"

    def fill_orgless(self, team, region, r, exclude=(), month=None, had=(), when=None):
        """Fill every open position: a random pick among the 3 best free players left at that position. month: log each
        player who joins (Dan, Dec 27: the news said who left but not who replaced him). had: players the team
        already had, let go and picked again: not news. when: the month, if it isn't logged. A player dropped for struggling
        this month is passed over unless nobody else is free there (Dan, Dec 28)."""
        now = (self.year, when or month)
        dropped = {e["who"] for e in self.log if e["kind"] == "orgless-leave" and (e["year"], e["month"]) == now
                   and e["reason"].startswith("Dropped")}
        for pos in POSITIONS:
            if team["starters"].get(pos):
                continue
            left = sorted((p for p in self.free(region) if p["pos"] == pos and p["handle"] not in exclude),
                          key=lambda p: -p["overall"])
            left = [p for p in left if p["handle"] not in dropped] or left
            if not left:
                team["starters"][pos] = None
                continue
            team["starters"][pos] = r.choice(left[:PICK_AMONG])["handle"]
            if month is not None and team["starters"][pos] not in had:
                self.note(month, region, "orgless-join", team["starters"][pos], team["name"], f"Joined at {pos}")
        return team

    def form_orgless(self, region, month, r, core=None):
        team = {"name": None, "region": region, "kind": "orgless", "coach": None,
                "starters": dict(core or {}), "sub": None, "formed": (self.year, month)}
        self.fill_orgless(team, region, r, when=month)
        team["name"] = self.free_orgless_name(region, r, [h for h in team["starters"].values() if h])
        self.orgless[region].append(team)
        self.note(month, region, "orgless", team["name"], team["name"], "Formed from the unsigned pool")
        self.log[-1]["players"] = [h for h in team["starters"].values() if h]
        return team

    def roll_orgless(self, month, purpose):
        """Year 0 and December step 8: each region rolls 3, 4 or 5 orgless teams, formed one at a time."""
        for region in REGIONS:
            r = rng(self.year, purpose, region)
            for _ in range(roll(r, ORGLESS_COUNT)):
                self.form_orgless(region, month, r)

    # ---------------- org names ----------------
    def next_org_name(self, region):
        k = self.org_names_used[region]
        self.org_names_used[region] += 1
        bank = ORG_NAMES[region]
        return bank[k] if k < len(bank) else f"{REGION_TAG[region]}-Org-{k - len(bank) + 1:02d}"

    # ---------------- handle bank ----------------
    def load_handles(self, path=None):
        """data/rookie_handles_year1.json (Dan): per region, player and coach handles drawn in list order; unused
        ones carry over. Missing file or an empty list: placeholders (KR-Rookie-07, EU-Coach-02)."""
        p = path or os.path.join(ROOT, "data", f"rookie_handles_year{self.year}.json")
        self.handles = json.load(open(p)) if os.path.exists(p) else {}
        self.placeholder_n = {}

    def next_handle(self, region, kind):
        """kind: "players" or "coaches". Returns (handle, country or None)."""
        if self.handles is None:
            self.load_handles()
        bank = (self.handles.get(region) or {}).get(kind) or []
        taken = set(self.players) | set(self.coaches)
        while bank:
            item = bank.pop(0)
            h, country = (item["handle"], item.get("country")) if isinstance(item, dict) else (item, None)
            if h not in taken:
                return h, country
        key = (region, kind)
        n = self.placeholder_n.get(key, 0)
        while True:
            n += 1
            h = f"{REGION_TAG[region]}-{'Rookie' if kind == 'players' else 'Coach'}-{n:02d}"
            if h not in taken:
                self.placeholder_n[key] = n
                return h, None


def setup_year0(year=1, pool_path=None, rosters_path=None):
    """Year 0 league for the first simulated year (section 1 with Dan's Dec 20 rulings)."""
    raw = load_year0(pool_path, rosters_path)
    data = {"players": copy.deepcopy(raw["players"]), "coaches": copy.deepcopy(raw["coaches"]),
            "teams": copy.deepcopy(raw["teams"])}
    lg = League(data, year)
    for p in lg.players.values():                      # new fields (section 1)
        p.setdefault("contract_years", 0)
        p["pro_roster_this_year"] = False
        p["ceiling"] = ceiling_for(p)
        p["hiatus_months_left"] = 0
        p.setdefault("scores", [])
    for c in lg.coaches.values():
        c.setdefault("contract_years", 0)
        c["interim"] = False
        c.setdefault("region", COACH_REGION.get(c.get("nationality"), "Europe"))
    for region in REGIONS:
        for t in lg.teams[region]:
            t["founded_year"] = 0
            t["names"] = [t["name"]]
            for h in lg.roster(t):
                p = lg.players[h]
                p["contract_years"] = contract_years(p["overall"])
                p["pro_roster_this_year"] = True
            c = lg.coaches.get(t["coach"])
            if c:
                c["contract_years"] = coach_contract_years(c["overall"])
    lg.roll_orgless(0, "year0-orgless")
    from .meta import fix_signatures
    fix_signatures(lg)
    return lg
