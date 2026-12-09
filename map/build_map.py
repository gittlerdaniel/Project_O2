import math,json
K=1.1
def s(p): return (round(p[0]*K,1),round(p[1]*K,1))
W,H=round(320*K),round(400*K)   # 352 x 440
rot=lambda p:(round(W-p[0],1),round(H-p[1],1))
LX=[s((40,0))[0],s((160,0))[0],s((280,0))[0]]
pil=[s(p) for p in [(40,150),(160,150),(280,150)]]
bas=[s(p) for p in [(40,95),(160,95),(280,95)]]
bat=[s(p) for p in [(125,50),(195,50)]]
mf=s((160,20)); RIV=H/2
zones={'West':(60,70,140,185),'East':(180,70,260,185)}
zs={k:tuple(round(v*K,1) for v in z) for k,z in zones.items()}
camps={'West':{'Small':[(75,95),(125,95)],'Medium':[(75,135),(125,135)],'Large':[(80,172),(120,172)]},
       'East':{'Small':[(195,95),(245,95)],'Medium':[(195,135),(245,135)],'Large':[(220,172)]}}
camps={a:{t:[s(p) for p in v] for t,v in d.items()} for a,d in camps.items()}
dens=[s(p) for p in [(40,185),(40,215),(280,185),(280,215)]]; centre=s((160,200)); beh=s((90,200)); cache=s((230,200))
# walls (unscaled), gaps given as (start,end) along the edge
def edge_segs(a,b,axis,const,gap):
    if axis=='y': return [((const,a),(const,gap[0])),((const,gap[1]),(const,b))]
    return [((a,const),(gap[0],const)),((gap[1],const),(b,const))]
walls_u=[]
x0,y0,x1,y1=zones['West']
walls_u+=edge_segs(y0,y1,'y',x0,(110,130))+edge_segs(y0,y1,'y',x1,(140,160))+edge_segs(x0,x1,'x',y1,(88,112))+edge_segs(x0,x1,'x',y0,(90,110))
x0,y0,x1,y1=zones['East']
walls_u+=edge_segs(y0,y1,'y',x0,(140,160))+edge_segs(y0,y1,'y',x1,(110,130))+edge_segs(x0,x1,'x',y1,(208,232))+edge_segs(x0,x1,'x',y0,(210,230))
wallsA=[(s(a),s(b)) for a,b in walls_u]; walls=wallsA+[(rot(a),rot(b)) for a,b in wallsA]
lanes=[[s(p) for p in l] for l in [[(40,60),(40,340)],[(160,40),(160,360)],[(280,60),(280,340)],[(40,60),(125,50)],[(280,60),(195,50)],[(280,340),(195,350)],[(40,340),(125,350)],[(125,50),(160,20)],[(195,50),(160,20)],[(125,350),(160,380)],[(195,350),(160,380)]]]
json.dump(dict(W=W,H=H,pil=pil,bas=bas,bat=bat,mf=mf,zs=zs,camps=camps,dens=dens,centre=centre,beh=beh,cache=cache,walls=walls,lanes=lanes),open('map.json','w'))
print(W,H,pil,bas,bat,mf,zs,camps,dens,centre,beh,cache,sep='\n')
# distances
d=math.dist
R=[("Mainframe to own mid Pillar (along mid lane)",pil[1][1]-mf[1]),
("Mainframe to own side-lane Pillar (along the lane)",d(mf,bat[0])+d(bat[0],s((40,60)))+(pil[0][1]-s((40,60))[1])),
("Mainframe to river centre",RIV-mf[1]),
("Mainframe to Behemoth or Data Cache",d(mf,beh)),
("Own mid Pillar to enemy mid Pillar",H-2*pil[1][1]),
("Side lane to mid lane (across)",LX[1]-LX[0]),
("Left lane to right lane (across)",LX[2]-LX[0]),
("Mainframe to enemy Mainframe (along mid lane)",H-2*mf[1])]
rows=[(k,round(v),*[round(v/sp) for sp in (6.4,7.0,7.6,8.9)]) for k,v in R]
json.dump(rows,open('distances.json','w')); [print(r) for r in rows]
# camp souls: keep souls per minute per type equal to OVERDRIVE (8/7/6 camps -> 4/4/3)
old={'Small':(8,3,44,0.53,2),'Medium':(7,2,88,1.06,4),'Large':(6,1,220,2.64,6)}; new={'Small':4,'Medium':4,'Large':3}
for t,(n,st,sv,gr,ev) in old.items():
    f=n/new[t]; print(t,'x',round(f,3),'per stray',round(sv*f),'+',round(gr*f,2),'souls/min team', round(n*st*sv/ev), round(new[t]*st*round(sv*f)/ev))
