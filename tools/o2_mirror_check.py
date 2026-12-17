"""Mirror side-bias check (Dan, Dec 17, option A): the test's mirrored laning game over more seeds.

Both teams play the same six Heroes on mirrored sides; each game reports team A's souls minus team B's.
Usage:  python tools/o2_mirror_check.py [seeds, default 16] [jobs, default 2]
Seeds run 0..N-1, so the first 8 are the same games the test plays."""
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.phase6a import run_laning  # noqa: E402


def one(seed):
    w, b, extra = run_laning(seed=seed)
    a = sum(u.souls_earned for u in w.units.values() if u.kind == "hero" and u.team == "A")
    o = sum(u.souls_earned for u in w.units.values() if u.kind == "hero" and u.team == "B")
    return seed, a - o


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    jobs = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    t0 = time.time()
    print(f"{n} mirrored laning games, {jobs} at a time", flush=True)
    with Pool(jobs) as pool:
        res = sorted(pool.map(one, range(n)))
    for s, d in res:
        print(f"  seed {s:2d}: A minus B souls {d:+9.1f}  ({'A ahead' if d > 1e-6 else 'B ahead' if d < -1e-6 else 'even'})")
    a = sum(d > 1e-6 for _, d in res)
    b = sum(d < -1e-6 for _, d in res)
    print(f"A ahead {a}, B ahead {b}, even {n - a - b}  ({time.time() - t0:.0f} s)")
