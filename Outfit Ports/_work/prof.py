from geo import *
from pose import globs
np.set_printoptions(precision=3,suppress=True)
s=join(load("body/tbse_c0101e0000_dwn.db"),load("body/tbse_c0101e0000_sho.db"));t=join(load("body/flux_c1101e0000_dwn.db",[1]),load("body/flux_c1101e0000_sho.db"));b=load("ballbusters/c0101e6003_sho.db")
def prof(g,ys,h):
    P=g["P"][g["P"][:,0]>0]
    for y in ys:
        q=P[abs(P[:,1]-y)<h]
        if len(q)>3:print("  y %.3f n%4d x %.3f..%.3f (c %.3f w %.3f) z %.3f..%.3f (c %.3f w %.3f)"%(y,len(q),q[:,0].min(),q[:,0].max(),(q[:,0].min()+q[:,0].max())/2,np.ptp(q[:,0]),q[:,2].min(),q[:,2].max(),(q[:,2].min()+q[:,2].max())/2,np.ptp(q[:,2])))
print("SRC body");prof(s,[.02,.04,.06,.08,.1,.12,.15,.18,.21,.24,.27,.3,.35,.4,.5],.012)
print("BOOT");prof(b,[0,.02,.04,.06,.08,.1,.12,.15,.18,.21,.24,.27,.29],.006)
print("LALA");prof(t,[0,.01,.02,.03,.04,.05,.06,.08,.1,.12,.14,.16,.2],.006)
for n,f in(("s","body/tbse_c0101e0000_sho.db"),("t","body/flux_c1101e0000_sho.db"),("bb","ballbusters/c0101e6003_sho.db")):
    G=globs(skel(f));print(n,{k:v[:3,3].round(3) for k,v in G.items() if "asi" in k and k.endswith("_l")and not k.startswith("iv")})
# boot islands
import collections
i=np.unique(np.round(b["P"],5),axis=0,return_inverse=True)[1].ravel();par=list(range(i.max()+1))
def fd(x):
    while par[x]!=x:par[x]=par[par[x]];x=par[x]
    return x
for f in i[b["F"]]:
    par[fd(f[0])]=fd(f[1]);par[fd(f[1])]=fd(f[2])
lab=np.array([fd(x) for x in i]);
for l,c in collections.Counter(lab[b["P"][:,0]>0]).most_common():
    q=b["P"][lab==l];k=b["K"][np.where(lab==l)[0][0]];print(k[:2],c,"min",q.min(0),"size",np.ptp(q,0))
