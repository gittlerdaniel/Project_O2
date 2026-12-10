"""Which skill makes the better team fall behind? Team A rated 85 (one skill optionally set back to 65), Team B 65.
python3 tools/phase6d_skills.py SEED [SKILL_EQUAL]  -> JSON: souls and kills at 15 minutes."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from o2.world import World, SKILLS
seed = int(sys.argv[1]); eq = sys.argv[2] if len(sys.argv) > 2 else None
_add = World.add_hero
def add_hero(self, team, name, pos=None, slot=0, rating=75, skills=None):
    sk = {k: rating for k in SKILLS}
    if team == "A" and eq in sk:
        sk[eq] = 65
    return _add(self, team, name, pos=pos, slot=slot, rating=rating, skills=sk)
World.add_hero = add_hero
from phase6a import run_laning
w, b, x = run_laning(seed, 85, 65, minutes=15, jungle=True)
hs = [u for u in w.units.values() if u.kind == "hero"]
print(json.dumps({"eq": eq, "seed": seed,
                  **{t: {"souls": round(sum(u.souls_earned for u in hs if u.team == t)),
                         "kills": sum(u.kills for u in hs if u.team == t),
                         "lh": sum(u.last_hits for u in hs if u.team == t)} for t in "AB"}}))
