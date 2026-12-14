"""Phase 6c-3 proof: job rules vs use-everything, same six against the same six (lined up, 40 s, level 9)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fightlab import fight
SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]


def score(r):
    return (r["A"]["kills"] - r["B"]["kills"], r["A"]["hp"] - r["B"]["hp"])


def run(opener, dump, n=20):
    a = b = e = 0; K = [0, 0]
    for s in range(n):
        r, _ = fight(SIX, SIX, seed=s, opener=opener, formation=True, secs=40, dump=dump)
        K[0] += r["A"]["kills"]; K[1] += r["B"]["kills"]
        sc = score(r); a += sc > (0, 0); b += sc < (0, 0); e += sc == (0, 0)
    return a, b, e, K


if __name__ == "__main__":
    print("A job rules vs B use-everything, nobody opens: A/B/even, kills", run(None, ("B",)))
    print("A job rules vs B use-everything, A opens:      A/B/even, kills", run("A", ("B",)))
    print("A job rules vs B use-everything, B opens:      A/B/even, kills", run("B", ("B",)))
    print("both job rules, mirror, nobody opens:          A/B/even, kills", run(None, ()))
