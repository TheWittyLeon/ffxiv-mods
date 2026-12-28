import sys,os;sys.path.insert(0,os.getcwd())
from fit import *
import pickle
def keyed(g,A):return {k:A[i] for i,k in enumerate(g["K"])}
mid=join(*[load(f"body/tbse_c0101e0000_{s}.db") for s in("top","dwn")])
sks={**skel("body/tbse_c0101e0000_top.db"),**skel("body/tbse_c0101e0000_dwn.db"),**skel("body/tbse_c0101e0000_glv.db"),**skel("nevermore/c0101e0130_top.db")};Gs=globals_(sks)
S0=Surf(mid["P"],mid["F"],mid["N"])
for sex,code in(("m","c1101"),("f","c1201")):
    dst=join(load(f"body/flux_{code}e0000_top.db",[1]),load(f"body/flux_{code}e0000_dwn.db",[0,1]))
    smo=join(load(f"body/flux_c1201e0000_top.db",[1]),load(f"body/flux_c1201e0000_dwn.db",[0,1]))
    T=Surf(dst["P"],dst["F"],dst["N"]);R=Surf(smo["P"],smo["F"],smo["N"])
    skd={**skel(f"body/flux_{code}e0000_top.db"),**skel(f"body/flux_{code}e0000_dwn.db"),**skel(f"body/flux_{code}e0000_glv.db")};Gd=globals_(skd)
    g=load("nevermore/c0101e0130_top.db",[1])
    M=bone_affines(mid,dst,Gs,Gd,sks)
    # torso bones share one averaged size so the shirt has no steps between spine bones
    bp=skin(mid["P"],mid["W"],M,"j_kosi");gp=skin(g["P"],g["W"],M,"j_kosi")
    S=Surf(bp,mid["F"],None)
    if (S.N*mid["N"][S.idx]).sum()<0:S.N*=-1;S.FN*=-1
    d=register(S,R,lams=(60,50,40,30,25,20,15,12,10,8,6))
    f=transport(gp,S,d,.03,60);P=gp+f
    # keep the cloth's own folds but relax low-frequency lumps: compare with a heavily smoothed map of the original shirt
    D=P-g["P"]*.55;Ds=D
    for _ in range(3):Ds=spatial_smooth(g["P"],Ds,.045)
    P=g["P"]*.55+Ds
    P=unpenetrate(P,T,.0016,sig=.02,rounds=16)
    P2=P
    # second light relax of the whole field, then clear again
    D=P-g["P"]*.55;D=spatial_smooth(g["P"],D,.02);P=unpenetrate(g["P"]*.55+D,T,.0016,sig=.012)
    N=renormal(g["P"],P,g["F"],g["N"]);pickle.dump((keyed(g,P),keyed(g,N)),open(f"nevermore/fit_mens_{sex}.pkl","wb"))
