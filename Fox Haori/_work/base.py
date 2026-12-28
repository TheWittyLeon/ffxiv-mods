"""blender -b scene_<who>.blend -P build.py -- <who> : Fox Haori shape model -> ../Fox Haori v1 - <Who>.blend"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from wlib import *;from fparams import P
MATS.update(fx_black=((.055,.055,.064),.8,0),fx_trouser=((.085,.088,.105),.85,0),fx_lining=((.075,.070,.080),.85,0),fx_haori=((.040,.035,.048),.7,0),fx_band=((.085,.075,.095),.7,0),fx_hem=((.56,.075,.11),.7,0),fx_hem2=((.20,.035,.055),.7,0),
 fx_shirt=((.76,.60,.52),.8,0),fx_shirt2=((.68,.52,.45),.8,0),fx_button=((.45,.33,.28),.4,0),fx_sock=((.82,.82,.83),.9,0),fx_shoe=((.030,.029,.031),.38,0),fx_sole=((.018,.018,.02),.6,0),fx_lace=((.075,.075,.08),.7,0),fx_silver=((.72,.73,.76),.3,.35),fx_haori_s=((.040,.035,.048),.7,0),fx_shirt_s=((.76,.60,.52),.8,0),fx_tail=((.20,.115,.065),.9,0))
who=sys.argv[-1];p=P[who];K=p["K"];TH=p["th"];GAP=p["gap"];D=bpy.data.objects;A=D["Skeleton"];BN=add_skirt_bones(A,who)
# ---------------------------------------------------------------- body surfaces and weights
def weldVF(V,F,tol=1e-4):
    k,i,inv=np.unique(np.round(V/tol).astype(np.int64),axis=0,return_index=True,return_inverse=True);inv=inv.ravel();G=[tuple(dict.fromkeys(int(inv[x]) for x in f)) for f in F];return V[i],[g for g in G if len(g)>2],i
aV=[];aF=[];aS=[];aW=[]
for n in("Body","Body feet"):
    o=D[n];gn=[g.name for g in o.vertex_groups];b0=len(aV);aV+=[v.co[:] for v in o.data.vertices];sk=[i for i,m in enumerate(o.data.materials) if "skin" in m.name]
    for v in o.data.vertices:
        s=sum(g.weight for g in v.groups) or 1;aW.append({gn[g.group]:g.weight/s for g in v.groups})
    for q in o.data.polygons:aF.append(tuple(i+b0 for i in q.vertices));aS.append(q.material_index in sk)
aV=np.array(aV);cV,cF,ci=weldVF(aV,aF);cW=[aW[i] for i in ci]
sV,sF,si=weldVF(aV,[f for f,s in zip(aF,aS) if s]);sW=[aW[i] for i in si]
ARMB=("ude","te_","hkata","hhiji","hte","hito","ko_a","ko_b","kusu","naka","oya");arm=np.array([sum(w for b,w in d.items() if any(t in b for t in ARMB)) for d in sW]);leg=np.array([sum(w for b,w in d.items() if "asi" in b) for d in sW])
pick=lambda fn:Surf(sV,[f for f in sF if fn(f)])
BODY=Surf(sV,sF);ARM=pick(lambda f:arm[list(f)].min()>.35 and sV[f[0]][0]>0);LEGL=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]+.02*K and leg[list(f)].min()>.4)
LEGS=pick(lambda f:max(sV[i][2] for i in f)<p["crotch"]+.02*K and leg[list(f)].min()>.4);TORSO=pick(lambda f:min(sV[i][2] for i in f)>p["waist"]-.05*K and arm[list(f)].max()<.98)
MIR=np.array([-1,1,1])
def both(m,G,mat_,**k):
    m.grid(G,mat_,**k);m.grid(np.asarray(G)*MIR,mat_,**k)
def clean(m):m.v=[(0. if abs(v[0])<1e-7 else v[0],v[1],v[2]) for v in m.v];return m.weld()
def border(out,inset):
    """open-edge chains of a cloth's outside, moved in from the edge along the cloth"""
    V,F=out["V"],out["F"];c={}
    for f in F:
        for a,b in zip(f,f[1:]+f[:1]):c.setdefault((min(a,b),max(a,b)),[]).append(f)
    bd=[e for e,f in c.items() if len(f)==1];I=np.zeros_like(V);nb={}
    for a,b in bd:
        f=c[(a,b)][0];t=V[b]-V[a];t/=max(np.linalg.norm(t),1e-9);d=V[list(f)].mean(0)-(V[a]+V[b])/2;d-=t*(d@t);d/=max(np.linalg.norm(d),1e-9);I[a]+=d;I[b]+=d;nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
    L=np.linalg.norm(I,axis=1);I/=np.maximum(L,1e-9)[:,None];O=[];seen=set()
    for s in nb:
        if s in seen:continue
        ch=[s];seen.add(s)
        while True:
            q=[x for x in nb[ch[-1]] if x not in seen]
            if not q:break
            ch.append(q[0]);seen.add(q[0])
        O.append((V[ch]+I[ch]*inset,V[ch]))
    return O
