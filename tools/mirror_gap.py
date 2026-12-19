"""Mirror check (Dec 19): the 16 mirrored laning games of
tests/test_phase6a.py::test_mirrored_laning_games_have_no_team_bias, 8 at a time, printing each game's soul
difference (A minus B) and the count of games each side led. The test fails when one side leads in more than 6 more
games than the other. Usage: python tools/mirror_gap.py"""
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def game(seed):
    from tests.test_phase6a import _mirror_game
    return seed, _mirror_game(seed)


if __name__ == "__main__":
    with Pool(8) as pool:
        res = pool.map(game, range(16))
    for s, d in res:
        side = "A" if d > 1e-6 else "B" if d < -1e-6 else "even"
        print(f"seed {s:2d}  souls A-B {d:+9.0f}  {side}")
    a = sum(d > 1e-6 for _, d in res)
    b = sum(d < -1e-6 for _, d in res)
    print(f"A ahead {a}, B ahead {b}, even {16 - a - b}  (gap {abs(a - b)}; the test allows 6)")
