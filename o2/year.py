"""The year loop (Dan, Dec 20 rulings): plays a pro year month by month on top of o2/season.py and o2/league.py.

Each month from January to November:
  1. If a patch lands this month, it goes in first (Design Decisions, "Patches"): 1.0 January, 1.1 March (after the
     February event), 1.2 May (after Spring Masters; the Spring Hero drop releases), 1.3 August (after Summer Masters;
     the Summer drop releases), 1.4 September, 1.5 October. Each patch gives the year a new true strength per Hero and
     a list of changed Heroes; every team's meta read restarts the catch-up on the changed ones.
  2. Three BvT-TV weeks (Dan, Dec 20: 4 weekends a month, the month's event takes one), every region.
  3. The month's event: the four regional events, a Masters or Worlds.
  4. Every team's meta read catches up once per week (4 a month), with the BvT-TV bonus for Heroes it played that week.
December has no BvT-TV and no event; the awards, the ARC and the offseason run there (later sections).

New Heroes: released in month m, legal in BvT-TV at once and in official play after the first regional event in month
m or later (o2/drafter.py legal_heroes), so the Spring drop is official from June and the Summer drop from September.

Stepping (Dan, Dec 20: week by week): run_step() plays the next week (weeks 1-3 BvT-TV, week 4 the event) and the
caller saves the year (save / load) so a season can stop after any week. run_month(m) plays a month's 4 weeks.

Speed: with workers=N, engine games run in a pool of N processes, and every series that doesn't wait on another (all
regions, every match of a round) runs at the same time; outcomes are identical to running one at a time, since each
game is seeded by its own context.

Hooks: after_week(year, month, week_no, records) and after_event(year, month, events, records) lists, for the in-season
systems that come next (comfort, orgless churn, roster moves, game scores).
"""
import json
import os
import pickle

from . import meta, season as season_mod
from .drafter import MetaRead, make_game_fn, start_read
from .season import REGIONS, BvT, Season, run_all

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCH_MONTH = {1: "1.0", 3: "1.1", 5: "1.2", 8: "1.3", 9: "1.4", 10: "1.5"}
DROPS = {5: ("Flynn", "Crucible", "Hildy"), 8: ("Vyx", "Perra", "Szaro")}      # Spring drop with 1.2, Summer with 1.3
BVT_WEEKS = 3
MONTHS = tuple(range(1, 12))
DEFAULT_DRAFTING = 64.0                     # orgless teams have no coach: average Drafting
NEW_HERO_READ = 50.0                        # a just-released Hero's read before any catch-up (flagged for Dan)


def load_truth():
    """data/strength.json -> {Hero: strength} (Dan's balance batch for the current patch)."""
    d = json.load(open(os.path.join(ROOT, "data", "strength.json")))
    return {h: v["strength"] for h, v in d.items() if isinstance(v, dict) and "strength" in v}


def draft_reset():
    """The last whole-table correction in data/strength.json (tools/o2_strength.py "reset"), or None."""
    return json.load(open(os.path.join(ROOT, "data", "strength.json"))).get("_reset")


PATCH_FRESH = 4                             # weeks
INSTALLERS = []                             # functions(year) that add hooks; run on creation and after load


class Year:
    def __init__(self, league, truth, game_fn_factory=None, patches=None, workers=None, live=None):
        """truth: {Hero: strength} at patch 1.0. patches: {"1.1": (truth, [changed Heroes]), ...} or a callable
        patch -> (truth, changed); a missing patch keeps the current truth with no changes. game_fn_factory(data,
        reads, live, record) -> game_fn; default: the real engine game (o2/drafter.py make_game_fn). workers: engine
        processes for real games (None: one game at a time, in this process)."""
        self.league = league
        self.year = league.year
        self.truth = dict(truth)
        self.patches = patches or {}
        self.patch = None
        self.data = league.data()
        self.season = Season(self.data, self.year)
        self.bvt = {r: BvT(r, self.year) for r in REGIONS}
        if live is None:
            live_file = os.path.join(ROOT, "data", "live_roster.json")
            locked = json.load(open(live_file)).get("locked", []) if os.path.exists(live_file) else []
            live = {"locked": sorted(locked), "released": {}}
        self.live = {"locked": list(live["locked"]), "released": dict(live["released"])}
        self.review = None
        self.reads = {}
        self.draft_reset = draft_reset()     # a new year starts from the table as it is now
        self.records = []
        self.week_no = 0
        self.month, self.step = 1, 0                        # next week to play: month 1-11, step 0-3 (3 = the event)
        self.month_done = 0
        self.steps = []                                     # a short summary per week played
        self.attach(game_fn_factory, workers)

    # ---------------- runtime parts (not saved) ----------------
    def attach(self, game_fn_factory=None, workers=None):
        self.before_step, self.after_week, self.after_event = [], [], []
        self._pool = None
        engine = None
        if workers:
            from concurrent.futures import ProcessPoolExecutor
            import os
            for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
                os.environ.setdefault(v, "1")        # one math thread per game process: no oversubscription
            from .gamestats import run_engine
            self._pool = ProcessPoolExecutor(max_workers=workers)
            engine = lambda job: self._pool.submit(run_engine, job).result()
        season_mod.PARALLEL = bool(workers)
        self._factory = game_fn_factory
        factory = game_fn_factory or (lambda data, reads, live, record:
                                      make_game_fn(data, reads, record=record, live=live, engine=engine))
        self.game_fn = factory(self.data, _Reads(self), lambda: self.live, self.records)
        from . import inseason  # noqa: F401  (registers the in-season systems' installer)
        for f in INSTALLERS:
            f(self)

    def close(self):
        if self._pool:
            self._pool.shutdown()
            self._pool = None

    def __getstate__(self):
        st = dict(self.__dict__)
        for k in ("game_fn", "_pool", "_factory", "before_step", "after_week", "after_event"):
            st.pop(k, None)
        return st

    def save(self, path):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            pickle.dump(self, f)
        os.replace(tmp, path)

    @staticmethod
    def load(path, game_fn_factory=None, workers=None):
        with open(path, "rb") as f:
            y = pickle.load(f)
        y.attach(game_fn_factory, workers)
        return y

    # ---------------- meta reads ----------------
    def read_for(self, team):
        """A team's MetaRead, made on first use: Year 1 starting read by its coach's Drafting (orgless: average)."""
        name = team["name"]
        if name not in self.reads:
            coach = self.data["coaches"].get(team.get("coach")) or {}
            drafting = coach.get("drafting", DEFAULT_DRAFTING)
            known = {h: t for h, t in self.truth.items() if h not in self.live["locked"]}
            self.reads[name] = MetaRead(known, drafting, start=start_read(known, drafting, name, self.year))
            for h in self.live["released"]:
                self.reads[name].read.setdefault(h, NEW_HERO_READ)
        return self.reads[name]

    def all_teams(self):
        return [t for r in REGIONS for t in self.data["teams"][r] + self.data["orgless"][r]]

    def pro_record(self, by_team=False):
        """{Hero: [games, wins]} over the last PRO_WEEKS weeks played; a patched Hero counts from that patch on.
        by_team: {team name: {Hero: [games, wins]}}."""
        out, end, n = {}, len(self.records), len(self.steps)
        since = getattr(self, "changed_step", {})
        for i in range(n - 1, max(-1, n - 1 - meta.PRO_WEEKS), -1):
            start = end - self.steps[i]["games"]
            for g in self.records[start:end]:
                for side, team in (("B", g["blue"]), ("R", g["red"])):
                    for h in g["draft"][side].values():
                        if i >= since.get(h, 0):
                            r = (out.setdefault(team, {}) if by_team else out).setdefault(h, [0, 0])
                            r[0] += 1
                            r[1] += int(team == g["winner"])
            end = start
        return out

    def team_views(self):
        """Before each week (Dan, Dec 25): every team's own view of the meta, recent pro results, its coach's trust."""
        record, own = self.pro_record(), self.pro_record(by_team=True)
        fresh = self.fresh_patch()
        since = getattr(self, "changed_step", {})
        for t in self.all_teams():
            r = self.read_for(t)
            r.own = meta.own_view(t, sorted(r.read), lambda h: f"{self.year}-{since.get(h, 0)}")
            aim = meta.pro_shift(record, own.get(t["name"]), meta.listen(t), r.read)
            r.pro, r.trust = meta.pro_step(getattr(r, "pro", {}), aim, fresh), meta.trust(t)

    def week_reads(self, played):
        """One week of catch-up for every team that exists now; played: {team name: {Heroes it played in BvT-TV}}."""
        truth = {h: t for h, t in self.truth.items() if h not in self.live["locked"]}
        for t in self.all_teams():
            self.read_for(t).week(truth, played.get(t["name"], ()), self.fresh_patch())

    def fresh_patch(self):
        """Heroes a patch changed in the last PATCH_FRESH weeks: teams may change their minds about them quickly."""
        return {h for h, i in getattr(self, "changed_step", {}).items() if len(self.steps) - i < PATCH_FRESH}

    def correct_truth(self, truth, before=None):
        """A correction of the strength table with no patch behind it: only the target changes, and teams drift there at
        the weekly pace (Dan, Dec 25). before: undo an earlier correction that moved every read at once (year1h week 5):
        each read goes back to `before` + the team's own error, then takes the one week of drift it should have had."""
        if before:
            for read in self.reads.values():
                for h, t in before.items():
                    if h in read.read:
                        read.read[h] += t - self.truth.get(h, t)
                read.week({h: t for h, t in truth.items() if h in read.read}, (), self.fresh_patch())
        self.truth.update(truth)

    # ---------------- patches ----------------
    def apply_patch(self, month):
        patch = PATCH_MONTH[month]
        got = self.patches(patch) if callable(self.patches) else self.patches.get(patch)
        truth, changed = got if got else (self.truth, [])
        self.truth = dict(truth)
        self.patch = patch
        released = []
        self.changed_step = dict(getattr(self, "changed_step", {}), **{h: len(self.steps) for h in changed})
        for h in DROPS.get(month, ()):
            if h in self.live["locked"]:
                self.live["locked"].remove(h)
                self.live["released"][h] = {"year": self.year, "month": month}
                released.append(h)
                self.truth.setdefault(h, 50.0)
        # a released Hero counts as fresh too, so teams can change their minds about him quickly (Dan, Dec 28)
        self.changed_step.update({h: len(self.steps) for h in released})
        for t in self.all_teams():                            # a team seen for the first time gets its read here
            self.read_for(t)
        for name, read in self.reads.items():
            read.patch(list(changed) + released)
            for h in list(changed) + released:
                if h in self.truth and h not in self.live["locked"]:
                    read.read[h] = meta.patch_guess(name, read.drafting, h, self.truth[h], f"{self.year}-{patch}",
                                                    h in released)
        self.league.note(month, None, "patch", patch, None,
                         f"Patch {patch}: {len(changed)} Heroes changed" + (f"; released {', '.join(released)}" if released else ""))
        return {"patch": patch, "changed": list(changed), "released": released}

    # ---------------- weeks ----------------
    def run_step(self):
        """Play the next week. Returns {"month", "week", "kind": "bvt"/"event", "patch", "bvt" or "events"}."""
        month = self.month
        if month > MONTHS[-1]:
            raise RuntimeError("the season's 11 months are done; December runs separately")
        out = {"month": month, "week": self.step + 1, "patch": None}
        if self.step == 0 and month in PATCH_MONTH:
            out["patch"] = self.apply_patch(month)
        for hook in self.before_step:
            hook(self, month)
        self.team_views()                                   # makes every read before games run in parallel
        self.week_no += 1
        start = len(self.records)
        if self.step < BVT_WEEKS:
            out["kind"] = "bvt"
            out["bvt"] = run_all([lambda r=r: self.bvt[r].week(self.week_no, self.season.standings(r)[0],
                                                                 self.data["orgless"][r], self.game_fn, month=month)
                                  for r in REGIONS])
            recs = self._sorted_since(start)
            self.week_reads(heroes_by_team(recs))
            for hook in self.after_week:
                hook(self, month, self.week_no, recs)
        else:
            out["kind"] = "event"
            out["events"] = self.season.play_month(month, self.game_fn)
            recs = self._sorted_since(start)
            self.week_reads({})
            for hook in self.after_event:
                hook(self, month, out["events"], recs)
        out["games"] = len(recs)
        out["capped"] = sum(1 for g in recs if g.get("capped"))
        self.steps.append({k: out[k] for k in ("month", "week", "kind", "games", "capped")})
        self.step += 1
        if self.step > BVT_WEEKS:
            self.step = 0
            self.month_done = month
            self.month += 1
        return out

    def run_month(self, month):
        assert month == self.month and self.step == 0, f"next is month {self.month}, week {self.step + 1}"
        return [self.run_step() for _ in range(BVT_WEEKS + 1)]

    # ---------------- December and the next year ----------------
    def run_december(self):
        """After Worlds: the awards, the ARC, December's 8 steps and the Year in Review (o2/offseason.py)."""
        from .draft import built_heroes
        from .offseason import december
        if self.month != MONTHS[-1] + 1:
            raise RuntimeError(f"December comes after November; next is month {self.month}, week {self.step + 1}")
        heroes = [h for h in built_heroes(include_locked=True) if h not in self.live["locked"]]
        self.review = december(self, heroes)
        self.month = 13
        return self.review

    def next_year(self, truth=None, game_fn_factory=None, workers=None):
        """The next year's Year on the same league: released Heroes stay released, points reset, game-score
        percentiles seeded from this year's distribution."""
        from .scores import ScoreBook
        if self.review is None:
            raise RuntimeError("run December first")
        lg = self.league
        prev = lg.scores
        lg.year = self.year + 1
        lg.scores = ScoreBook(lg.year)
        lg.scores.seed = {pos: {k: list(v) for k, v in stats.items()} for pos, stats in prev.pools.items()}
        lg.history_by_year = getattr(lg, "history_by_year", {})
        return Year(lg, truth or self.truth, game_fn_factory or self._factory, workers=workers, live=self.live)

    def _sorted_since(self, start):
        """This week's game records in a fixed order (games running in parallel finish in any order)."""
        # Dec 22: brackets in bracket order (stage by round, then bracket slot), not alphabetical, so Quarterfinal 1's
        # winner meets Quarterfinal 2's (the alphabetical order read as the wrong pairings)
        recs = sorted(self.records[start:], key=lambda g: (str(g["ctx"].get("region")),
                                                          STAGE_ORDER.get(g["ctx"].get("stage"), 9),
                                                          str(g["ctx"].get("stage")), g["ctx"].get("match") or 0,
                                                          g["blue"], g["red"], g["ctx"].get("game_no", 0)))
        self.records[start:] = recs
        return recs


STAGE_ORDER = {"Quarterfinal": 1, "Semifinal": 2, "Final": 3}


class _Reads(dict):
    """The drafter looks reads up by team name; this makes a read on first use for any team the year knows."""

    def __init__(self, year):
        super().__init__()
        self._year = year

    def _team(self, name):
        return next((t for t in self._year.all_teams() if t["name"] == name), {"name": name})

    def __contains__(self, name):
        return True

    def __getitem__(self, name):
        return self._year.read_for(self._team(name))


def heroes_by_team(records):
    """{team name: {Heroes it picked}} from game records."""
    out = {}
    for g in records:
        for side, team in (("B", g.get("blue")), ("R", g.get("red"))):
            if team:
                out.setdefault(team, set()).update(g["draft"][side].values())
    return out
