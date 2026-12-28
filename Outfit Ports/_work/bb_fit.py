import sys,os;sys.path.insert(0,os.getcwd())
from fit import *
from outdb import *
import collections
SRC="ballbusters/c0101e6003_sho.db";g=load(SRC);P0=g["P"];Y=np.linspace(-.02,.32,341)
def curve(pts,s=.012):
    x,y=zip(*pts);v=np.interp(Y,x,y);k=np.exp(-((np.arange(-40,41)*.001)/s)**2);k/=k.sum();return np.convolve(np.pad(v,40,mode="edge"),k,"valid")
sx=curve([(0,.57),(.06,.57),(.10,.68),(.15,.77),(.20,.81),(.27,.87),(.30,.88)])
az=curve([(0,.457),(.05,.457),(.10,.52),(.15,.62),(.20,.69),(.27,.765),(.30,.77)])
bz=curve([(0,-.0237),(.05,-.0237),(.10,-.021),(.15,-.0195),(.20,-.0155),(.27,-.0089),(.30,-.0075)])
SY=.475
def warp(P):
    y=P[:,1];s=np.where(P[:,0]>=0,1,-1);i=lambda c:np.interp(y,Y,c)
    return np.c_[s*(.067+i(sx)*(np.abs(P[:,0])-.093)),-.002+SY*(y+.001),i(az)*P[:,2]+i(bz)]
P=warp(P0)
leg=join(load("body/flux_c1101e0000_dwn.db",[1]));T=Surf(leg["P"],leg["F"],leg["N"])
P=unpenetrate(P,T,.0018,sig=.01,rounds=14,maxd=.02)
# decorations keep their own proportions: best similarity transform per small island
_,inv=np.unique(np.round(P0,5),axis=0,return_inverse=True);inv=inv.ravel();par=list(range(inv.max()+1))
def fd(x):
    while par[x]!=x:par[x]=par[par[x]];x=par[x]
    return x
for f in inv[g["F"]]:par[fd(f[0])]=fd(f[1]);par[fd(f[1])]=fd(f[2])
lab=np.array([fd(x) for x in inv]);mesh=np.array([k[0] for k in g["K"]])
for l in np.unique(lab):
    m=lab==l;q=P0[m];sz=np.ptp(q,0);kind=None
    if mesh[m][0]==1 and sz.max()<.06:kind="metal"
    if mesh[m][0]==0 and m.sum() in(80,67,54,53):kind="tag/bow"
    if not kind:continue
    p=P[m];a=q-q.mean(0);b=p-p.mean(0);U,S,Vt=np.linalg.svd(a.T@b);R=(U@np.diag([1,1,np.sign(np.linalg.det(U@Vt))])@Vt)
    sc=(np.ptp(p,0).max()/sz.max()*np.median(np.sort(np.ptp(p,0)/np.maximum(sz,1e-6))))**.5 if sz.max()>.03 else np.clip(np.linalg.norm(b)/np.linalg.norm(a),.5,.75)
    P[m]=a@R*sc+p.mean(0);print(kind,m.sum(),sz.round(3),"scale %.2f"%sc)
P=unpenetrate(P,T,.0012,sig=.006,rounds=10,maxd=.02);P=reverse_clear(P,g["F"],T)
N=renormal(P0,P,g["F"],g["N"])
import pickle;pickle.dump((P,N),open("ballbusters/fit.pkl","wb"))
os.makedirs("ballbusters/out",exist_ok=True)
for v in("flux","ivcs"):
    for code in("c1101","c1201"):
        B=load(f"body/{v}_{code}e0000_dwn.db",[1]);bw=body_weights(P,B);W=[]
        for i,d in enumerate(g["W"]):
            t=np.clip((P[i,1]-.075)/.04,0,1);o={b:w*(1-t) for b,w in d.items()}
            for b,w in bw[i].items():o[b]=o.get(b,0)+w*t
            W.append(o)
        k={x:i for i,x in enumerate(g["K"])}
        assemble(SRC,f"ballbusters/out/{v}_{code}e6003_sho.db",[dict(src=SRC,mesh=m,material=f"/mt_c0101e6003_sho_{s}.mtrl",P={x:P[i] for x,i in k.items()},N={x:N[i] for x,i in k.items()},W={x:W[i] for x,i in k.items()},attrs={0:"heels_offset=0.0020"} if m==0 else {}) for m,s in enumerate("bcd")])
