"""Skill gap check (Dan, Dec 18): the 16 laning games of tests/test_phase6a.py::test_skill_80_beats_70_on_average
(team A rated 80, team B 70), printing each game's last-hit and soul difference (A minus B) and the totals.
Engine switches come from the environment as usual, e.g. O2_STEP4=0. Usage: python tools/skill_gap.py"""
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def game(seed):
    from tests.test_phase6a import _skill_game
    return seed, _skill_game(seed)


if __name__ == "__main__":
    env = " ".join(f"{k}={v}" for k, v in sorted(os.environ.items()) if k.startswith("O2_STEP"))
    with Pool(8) as pool:                        # 8 at a time (the test uses 2)
        res = pool.map(game, range(1, 17))
    for s, (lh, souls, tt) in res:
        print(f"seed {s:2d}  last hits {lh:+4d}  souls {souls:+8.0f}")
    print(f"TOTAL ({env or 'defaults'})  last hits {sum(r[1][0] for r in res):+d}  souls {sum(r[1][1] for r in res):+.0f}")
