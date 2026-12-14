"""Phase 6c-2 measurement script (kept for re-running the numbers in PROJECT_LOG)."""
import sys, json; sys.path.insert(0,'tools'); sys.path.insert(0,'.')
from collections import Counter
import o2.vision as V
sf=Counter()
orig=V.VisionMixin.sight_factor
def wrap(self,*a,**k):
    r=orig(self,*a,**k); sf[r]+=1; return r
V.VisionMixin.sight_factor=wrap
from phase6a import run_laning
seed=int(sys.argv[1])
souls15={}
def on_tick(w,b):
    if abs(w.t-900)<0.05:
        for t in "AB": souls15[t]=sum(u.souls_earned for u in w.units.values() if u.kind=="hero" and u.team==t)
SW=sys.argv[2] if len(sys.argv)>2 else "B"
w,b,x=run_laning(seed,minutes=30,jungle=True,swap_b=SW=="B",swap_a=SW=="A",on_tick=on_tick)
L=w.log
souls30={t:sum(u.souls_earned for u in w.units.values() if u.kind=="hero" and u.team==t) for t in "AB"}
objs=[]
for e in L:
    if e['e'] in ("manticore_down","tarrasque_down"):
        calls={c['team'] for c in L if c['e']=='team_call' and e['t']-60<=c['t']<=e['t'] and e['e'].split('_')[0] in c['objective'].lower()}
        deaths=Counter(d['team'] for d in L if d['e']=='hero_death' and e['t']-60<=d['t']<=e['t'])
        objs.append(dict(o=e['e'].split('_')[0],t=round(e['t']/60,1),by=e.get('team'),contested=len(calls)==2,deaths=dict(deaths)))
dodges=Counter(d.get('team') for d in L if d['e']=='dodge')
rs=[e for e in L if e['e']=='roam_start']; re_=[e for e in L if e['e']=='roam_end']
kills={t:sum(1 for d in L if d['e']=='hero_death' and d.get('team')!=t) for t in "AB"}
print(json.dumps(dict(seed=seed,souls15=souls15,souls30=souls30,objs=objs,roams=len(rs),roam_hits=sum(1 for e in re_ if e['kills']+e['assists']>0),
 roam_secs=round(sum(e['secs'] for e in re_)),sight={str(k):v for k,v in sf.items()},dodges=sum(dodges.values()),kills=kills)))
