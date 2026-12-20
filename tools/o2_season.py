"""Run a simulated pro year week by week (Dan, Dec 20).

  python tools/o2_season.py new --tag year1                 # Year 0 setup -> out/season/year1/state.pkl
  python tools/o2_season.py week --tag year1 --workers 16   # play the next week, save, print a summary
  python tools/o2_season.py week --tag year1 --weeks 4      # play the next 4 weeks (a month), saving after each
  python tools/o2_season.py status --tag year1

Weeks 1-3 of a month are BvT-TV, week 4 is the month's event. A week that starts a patch month (January, March, May,
August, September, October) needs --changed "Hero,Hero" (or --changed "" for none): the patch's true strengths are read
from data/strength.json (Dan's balance batch for that patch). --changed none means no Heroes changed (PowerShell drops an
empty "" argument). Each week writes out/season/<tag>/week_NN.json.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from o2.league import setup_year0                     # noqa: E402
from o2.year import PATCH_MONTH, Year, load_truth     # noqa: E402


def path(tag, name="state.pkl"):
    return os.path.join(ROOT, "out", "season", tag, name)


def summary(out):
    s = {"month": out["month"], "week": out["week"], "kind": out["kind"], "games": out["games"],
         "capped": out["capped"], "patch": out["patch"]}
    if out["kind"] == "bvt":
        s["bvt"] = {w["region"]: {"champion": w["champion"], "teams": w["teams"]} for w in out["bvt"]}
    else:
        s["events"] = [{"event": e["event"], "region": e.get("region"),
                        "placements": e["placements"]} for e in out["events"]]
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("new", "week", "status"))
    ap.add_argument("--tag", default="year1")
    ap.add_argument("--weeks", type=int, default=1)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--changed", default=None, help='Heroes changed by this patch, e.g. "Allegro,Seira", or none')
    a = ap.parse_args()
    st = path(a.tag)
    if a.cmd == "new":
        if os.path.exists(st):
            sys.exit(f"{st} already exists; use another --tag")
        y = Year(setup_year0(), load_truth())
        y.save(st)
        y.close()
        print(f"new year saved: {st}")
        return
    y = Year.load(st, workers=a.workers if a.cmd == "week" else None)
    if a.cmd == "status":
        print(f"next: month {y.month}, week {y.step + 1}; weeks played {y.week_no}; games {len(y.records)}")
        for s in y.steps[-8:]:
            print("  ", s)
        y.close()
        return
    try:
        for _ in range(a.weeks):
            if y.step == 0 and y.month in PATCH_MONTH:
                if a.changed is None:
                    sys.exit(f"month {y.month} starts patch {PATCH_MONTH[y.month]}: pass --changed \"Hero,Hero\" "
                             f"(or --changed none) after updating data/strength.json")
                changed = [h.strip() for h in a.changed.split(",") if h.strip() and h.strip().lower() != "none"]
                y.patches = {PATCH_MONTH[y.month]: (load_truth(), changed)}
                a.changed = None                       # one patch per call
            t0 = time.time()
            print(f"month {y.month}, week {y.step + 1} ...", flush=True)
            out = y.run_step()
            s = summary(out)
            json.dump(s, open(path(a.tag, f"week_{y.week_no:02d}.json"), "w"), indent=1, ensure_ascii=False)
            y.save(st)
            print(f"  done in {(time.time() - t0) / 60:.1f} min: {out['games']} games, {out['capped']} capped")
            if out["kind"] == "bvt":
                print("  BvT-TV champions:", {r: v["champion"] for r, v in s["bvt"].items()})
            else:
                for e in s["events"]:
                    win = next((n for n, p in e["placements"].items() if p == "1st"), None)
                    print(f"  {e['event']}: {win}")
    finally:
        y.close()


if __name__ == "__main__":
    main()
