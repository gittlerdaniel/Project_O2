"""Merge out/season/<tag>/library_pro.json (tools/o2_library_pro.py) into the Hero Library's heroes.json.

    python tools/o2_library_merge.py library_pro.json heroes.json "Year 1, after the January events"
"""
import json
import sys

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def main(pro_path, lib_path, asof=None):
    pro = json.load(open(pro_path))
    lib = json.load(open(lib_path))
    if not asof:
        a = pro["asof"]
        m = min(a["month"], 13) - 1
        asof = f"Year {a['year']}, after the {MONTHS[m - 1]} events" if 1 <= m <= 12 else f"Year {a['year']}"
    done = 0
    for h in lib:
        e = pro["heroes"].get(h["name"])
        if e is None:
            continue
        h["pro"] = {"sig": e["sig"], "pool": e["pool"], "titles": e["titles"],
                    "stats": e["stats"] if e["stats"]["total"] else None,
                    "bvt": e["bvt"] if e["bvt"]["total"] else None, "asof": asof}
        done += 1
    json.dump(lib, open(lib_path, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"merged {done} Heroes into {lib_path} ({asof})")


if __name__ == "__main__":
    main(*sys.argv[1:4])
