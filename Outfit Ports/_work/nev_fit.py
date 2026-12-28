import sys,os;sys.path.insert(0,os.getcwd())
from fit import *
import pickle,time
t0=time.time()
def keyed(g,A):return {k:A[i] for i,k in enumerate(g["K"])}
mid=join(*[load(f"body/tbse_c0101e0000_{s}.db") for s in("top","dwn")])
sks={**skel("body/tbse_c0101e0000_top.db"),**skel("body/tbse_c0101e0000_dwn.db"),**skel("body/tbse_c0101e0000_glv.db"),**skel("nevermore/c0101e0130_top.db")}
Gs=globals_(sks)
for sex,code in(("m","c1101"),("f","c1201")):
    dst=join(load(f"body/flux_{code}e0000_top.db",[1]),load(f"body/flux_{code}e0000_dwn.db",[0,1]))
    T=Surf(dst["P"],dst["F"],dst["N"])
    # racerback: ReLala -> Flux
    g=load("nevermore/c1101e6025_top.db",[1]);b=load("nevermore/c1101e6025_top.db",[0])
    S=Surf(b["P"],b["F"],b["N"]);print(sex,"racerback");d=register(S,T,lams=(10,5,3,2,1,.5),rmax=.03)
    P=g["P"]+transport(g["P"],S,d,.01);P=unpenetrate(P,T,.0016)
    N=renormal(g["P"],P,g["F"],g["N"]);pickle.dump((keyed(g,P),keyed(g,N)),open(f"nevermore/fit_racer_{sex}.pkl","wb"))
    # men's cut: TBSE Midlander -> Flux
    skd={**skel(f"body/flux_{code}e0000_top.db"),**skel(f"body/flux_{code}e0000_dwn.db"),**skel(f"body/flux_{code}e0000_glv.db")};Gd=globals_(skd)
    g=load("nevermore/c0101e0130_top.db",[1]);M=bone_affines(mid,dst,Gs,Gd,sks,verbose=sex=="m")
    bp=skin(mid["P"],mid["W"],M,"j_kosi");gp=skin(g["P"],g["W"],M,"j_kosi")
    S=Surf(bp,mid["F"],None)
    S0=Surf(mid["P"],mid["F"],mid["N"])
    if (S.N*mid["N"][S.idx]).sum()<0:S.N*=-1;S.FN*=-1
    print(sex,"mens");d=register(S,T)
    P=gp+transport(gp,S,d,.012);pickle.dump(keyed(g,P),open(f"nevermore/raw_mens_{sex}.pkl","wb"));P=unpenetrate(P,T,.0016)
    N=renormal(g["P"],P,g["F"],g["N"]);pickle.dump((keyed(g,P),keyed(g,N)),open(f"nevermore/fit_mens_{sex}.pkl","wb"))
    print("t",time.time()-t0)
