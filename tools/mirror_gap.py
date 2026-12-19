"""Mirror check (Dec 19): the 16 mirrored laning games of
tests/test_phase6a.py::test_mirrored_laning_games_have_no_team_bias, 8 at a time, printing each game's soul
difference (A minus B) and the count of games each side led. The test (32 games, seeds 0-31, since Dec 19) fails when one side
leads in more than 10 more games than the other. Usage: python tools/mirror_gap.py [first last], e.g. 16 47 for seeds 16-47 (default 0 31)."""
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def game(seed):
    from tests.test_phase6a import _mirror_game
    return seed, _mirror_game(seed)


if __name__ == "__main__":
    lo, hi = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (0, 31)
    with Pool(8) as pool:
        res = pool.map(game, range(lo, hi + 1))
    for s, d in res:
        side = "A" if d > 1e-6 else "B" if d < -1e-6 else "even"
        print(f"seed {s:2d}  souls A-B {d:+9.0f}  {side}")
    a = sum(d > 1e-6 for _, d in res)
    b = sum(d < -1e-6 for _, d in res)
    print(f"seeds {lo}-{hi}: A ahead {a}, B ahead {b}, even {len(res) - a - b}  (gap {abs(a - b)})")
