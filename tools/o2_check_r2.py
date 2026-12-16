"""Before/after check for the Dec 16 second-round balance (Dan, Dec 16): the two full-game tests that failed after it,
printed game by game instead of pass/fail, so the old and new engine can be compared.

  python tools/o2_check_r2.py              # this checkout
  python tools/o2_check_r2.py ..\\O2_old    # another checkout (e.g. a git worktree of the commit before the round)

1. test_skill_80_beats_70_on_average: 16 laning games (seeds 1-16), 80-rated team A vs 70-rated team B; per seed the
   last-hit and soul difference (A - B). The test wants A ahead on souls in at least 9 of 16.
2. test_standoffs_end: one 30-minute game (seed 61); seconds each team's jungler spent standing at a contested
   objective. The test wants at most 120 s.
"""
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _setup():
    os.chdir(ROOT)
    for p in (ROOT, os.path.join(ROOT, "tools")):
        if p not in sys.path:
            sys.path.insert(0, p)


def skill_game(seed):
    _setup()
    from phase6a import run_laning
    w, b, extra = run_laning(seed=seed, rating_a=80, rating_b=70)
    tot = {t: [0, 0.0] for t in "AB"}
    for uid in b.lanes:
        h = w.units[uid]
        tot[h.team][0] += h.last_hits
        tot[h.team][1] += h.souls_earned
    return seed, tot["A"][0] - tot["B"][0], tot["A"][1] - tot["B"][1], sum(extra["tower_ticks"].values())


def standoff_game(_=None):
    _setup()
    from phase6a import run_laning
    standing = {"A": 0.0, "B": 0.0}

    def on_tick(w, b):
        if int(round(w.t * 10)) % 5:
            return
        for uid, lane in b.lanes.items():
            u, st = w.units[uid], b.state[uid]
            t = st.get("task")
            if lane == "jungle" and u.alive and t and not st.get("fight") and b.contested(u.team, t["pos"]):
                standing[u.team] += 0.5
    run_laning(61, minutes=30, jungle=True, swap_b=True, on_tick=on_tick)
    return standing


if __name__ == "__main__":
    _setup()
    t0 = time.time()
    print(f"engine: {ROOT}")
    with Pool(min(17, os.cpu_count() or 2)) as pool:
        stand = pool.apply_async(standoff_game)
        res = sorted(pool.map(skill_game, range(1, 17)))
        stand = stand.get()
    print("\n1. Skill test (A = 80, B = 70), per seed: last hits A-B, souls A-B")
    for s, lh, souls, towers in res:
        print(f"   seed {s:2}: last hits {lh:+4}   souls {souls:+9.0f}   {'A ahead' if souls > 0 else 'B ahead'}")
    ahead = sum(r[2] > 0 for r in res)
    print(f"   A ahead on souls in {ahead} of 16 (test wants 9+); totals: last hits {sum(r[1] for r in res):+}, "
          f"souls {sum(r[2] for r in res):+.0f}")
    print(f"\n2. Standoffs (seed 61, 30 min): jungler standing at contested objectives A {stand['A']:.1f} s, "
          f"B {stand['B']:.1f} s (test wants 120 s or less)")
    print(f"\ndone in {time.time() - t0:.0f} s")
