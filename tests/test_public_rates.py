"""Public win rates from pro data (Dan, Dec 16; Design Decisions "Public win rates")."""
from o2 import public_rates as P


def big(wr, n=4000):
    return {"games": n, "wins": int(n * wr), "k": 9000, "d": 9000, "a": 14000}


def test_difficulty_moves_strong_and_weak_heroes_the_right_way():
    meta = P._meta()
    pro = {n: big(0.5) for n in meta}
    pro.update(Mara=big(0.55), Zhari=big(0.55), Nia=big(0.45), Allegro=big(0.45))
    out = P.week(pro, {}, {}, 1, 1)
    assert out["Mara"]["win_rate"] > 55.0                      # strong and Very easy: higher than pro
    assert out["Zhari"]["win_rate"] < 50.0                     # strong but Very hard: under 50
    assert out["Nia"]["win_rate"] < 43.0                       # weak and Very hard: even worse
    assert 48.0 < out["Allegro"]["win_rate"] < 52.0            # weak but Very easy: about 5 better than pro


def test_rates_add_up():
    out = P.week({}, {}, {}, 1, 2)
    assert abs(sum(v["pick_rate"] for v in out.values()) - 1200.0) < 1.0        # 12 picks a game
    avg = sum(v["win_rate"] * v["pick_rate"] for v in out.values()) / sum(v["pick_rate"] for v in out.values())
    assert abs(avg - 50.0) < 0.05


def test_small_samples_are_pulled_to_50_and_new_heroes_learn():
    assert 55.0 < P.pro_rate({"games": 12, "wins": 9}) < 62.0
    pro = {}
    w0 = P.week(pro, {"Syrelle": 0}, {}, 1, 1)["Syrelle"]
    w3 = P.week(pro, {"Syrelle": 3}, {}, 1, 1)["Syrelle"]
    assert w0["win_rate"] < w3["win_rate"] and w0["pick_rate"] > w3["pick_rate"]
