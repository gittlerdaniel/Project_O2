"""Phase 6c-2 measurement script (kept for re-running the numbers in PROJECT_LOG)."""
import sys; sys.path.insert(0,'tools'); sys.path.insert(0,'.')
from collections import Counter
from o2.world import World
taken=Counter(); wins=Counter()
orig=World._resolve
def rec(self, hit_ok):
    for e in self.dmg_q:
        v=e["tgt"]
        if v.kind=="hero" and e["src"] is not None and e["src"].kind=="hero": taken[v.name]+=e["amt"]
    return orig(self, hit_ok)
World._resolve=rec
from fightlab import fight
six=["Warden","Firefighter","Captain","Diplomat","Sunshine","Peace"]
dead=Counter()
for s in range(20):
    r,w=fight(six,six,seed=s,formation=True); dead.update(e['name'] for e in w.log if e['e']=='hero_death'); wins[r.get('winner') if isinstance(r,dict) else r]+=1
tot=sum(taken.values())
for n in six: print("%-7s %5.1f%% taken, %2d deaths"%(n,100*taken[n]/tot,dead[n]))
print(wins)
