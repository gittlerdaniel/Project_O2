"""Fight check (Dec 14, after the OVERDRIVE rename): the two fight tests from tests/test_phase6c1.py with more
samples. 1) Focus vs spread: mirrored 6v6 fights of the six test dummies at 15:00; Team B's kill margin when both
focus, and when Team B spreads its damage. 2) Retreating: Captain + Firefighter against Warden, Sunshine and
Diplomat (Team B opens); Team A's deaths when it may retreat and when it may not.
Usage: python tools/o2_fight_check.py [fights per case, default 120] [jobs, default 12]"""
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.fightlab import fight  # noqa: E402

SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]
BEATEN = (["Captain", "Firefighter"], ["Warden", "Sunshine", "Diplomat"])


def one(job):
    case, s = job
    if case in ("focus", "spread"):
        r = fight(SIX, SIX, seed=s, opener=None, formation=True, secs=40, spread=None if case == "focus" else "B",
                  start=900.0)[0]
        return case, s, r["B"]["kills"] - r["A"]["kills"]
    kw = {} if case == "retreat" else {"no_retreat": "A"}
    r = fight(*BEATEN, seed=s, opener="B", **kw)[0]
    return case, s, r["A"]["deaths"]


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    jobs = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    work = [(c, s) for c in ("focus", "spread", "retreat", "stay") for s in range(n)]
    with Pool(jobs) as pool:
        res = pool.map(one, work)
    tot = {c: [v for cc, s, v in res if cc == c] for c in ("focus", "spread", "retreat", "stay")}
    for c in ("focus", "spread"):
        first = sum(tot[c][:40])
        print("%-7s Team B kill margin: %d over %d fights (first 40: %d; per 40: %.1f)" %
              (c, sum(tot[c]), n, first, sum(tot[c]) / n * 40))
    for c, label in (("retreat", "may retreat"), ("stay", "no retreat")):
        print("Team A deaths, %-11s: %d over %d fights (first 40: %d; per 40: %.1f)" %
              (label, sum(tot[c]), n, sum(tot[c][:40]), sum(tot[c]) / n * 40))
