"""Phase 6c-2 measurement script (kept for re-running the numbers in PROJECT_LOG)."""
import sys; sys.path.insert(0,'tools'); sys.path.insert(0,'.')
from fightlab import fight
six=["Warden","Firefighter","Captain","Diplomat","Sunshine","Peace"]; five=six[:5]
def run(a,b,opener,n=20):
    res=[];K=[0,0]
    for s in range(n):
        r,_=fight(a,b,seed=s,opener=opener,formation=True,secs=40)
        K[0]+=r['A']['kills'];K[1]+=r['B']['kills']
        sc=(r['A']['kills']-r['B']['kills'], r['A']['hp']-r['B']['hp'])
        res.append('A' if sc>(0,0) else 'B' if sc<(0,0) else '=')
    return res.count('A'),res.count('B'),res.count('='),K
print("6v6 mirror, no opener  A/B/even, kills:",run(six,six,None))
print("6v6 mirror, A opens    A/B/even, kills:",run(six,six,"A"))
print("6v5 (A has 6), B opens A/B/even, kills:",run(six,five,"B"))
print("5v5 mirror, no opener  A/B/even, kills:",run(five,five,None))
