"""tools/o2_batch.py (Dec 14): seed lists and the batch summary."""
import json
import sys

sys.path.insert(0, "tools")


def test_parse_seeds():
    import o2_batch
    assert o2_batch.parse_seeds("37-40,44,46-47") == [37, 38, 39, 40, 44, 46, 47]


def test_summary_counts_sides_and_swapped_lineups(tmp_path, monkeypatch):
    import o2_batch
    monkeypatch.setattr(o2_batch, "OUT", str(tmp_path))
    d = tmp_path / "t"
    d.mkdir()
    game = lambda win, end: {"winner": win, "end": end, "heroes": [{"k": 3}, {"k": 2}], "fights": [1, 2],
                             "ult_casts": [1]}
    json.dump(game("A", 30.0), open(d / "37.json", "w"))
    json.dump(game("A", 34.0), open(d / "37s.json", "w"))      # swapped: rolled lineup B won on side A
    json.dump(game("B", 40.0), open(d / "38.json", "w"))
    s = o2_batch.summarise("t")
    assert s["games"] == 3 and s["wins_by_side"] == {"A": 2, "B": 1}
    assert s["wins_by_rolled_lineup"] == {"A": 1, "B": 2}
    assert s["median_end_min"] == 34.0 and s["kills_per_game"] == 5 and s["ultimates_per_game"] == 1


def test_summary_reports_gank_results(tmp_path, monkeypatch):
    import o2_batch
    monkeypatch.setattr(o2_batch, "OUT", str(tmp_path))
    d = tmp_path / "g"
    d.mkdir()
    ganks = [{"result": "great: target died"}, {"result": "success: chunked"}, {"result": "failed", "jungler_died": True},
             {"result": "success: forced recall"}]
    json.dump({"winner": "A", "end": 30.0, "heroes": [], "ganks": ganks}, open(d / "37.json", "w"))
    s = o2_batch.summarise("g")
    assert s["ganks_per_game"] == 4 and s["gank_results"] == {"success": "50%", "great": "25%", "failed": "25%"}
    assert s["gank_jungler_died"] == "25%"
