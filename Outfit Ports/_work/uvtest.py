from geo import *
import numpy as np
r=load("nevermore/c1101e6025_top.db",[0]);f=load("body/flux_c1101e0000_top.db")
p,t,b,d=closest(f["P"][::2],r["P"],r["F"]);print("flux->relala surface dist mm: median %.2f p95 %.2f max %.2f"%tuple(np.percentile(d,[50,95,100])*1000))
for s in("top","dwn","sho"):
    a=load(f"body/tbse_c0101e0000_{s}.db");g=load(f"body/flux_c1101e0000_{s}.db")
    print(s,"tbse uv",a["UV"].min(0),a["UV"].max(0),"flux uv",g["UV"].min(0),g["UV"].max(0))
    ua=np.c_[a["UV"],0*a["UV"][:,0]];ug=np.c_[g["UV"],0*g["UV"][:,0]]
    p,t,b,d=closest(ua,ug,g["F"]);q=(g["P"][g["F"][t]]*b[...,None]).sum(1)
    ok=d<.01;print("  uv matched",ok.mean())
    # normals agree?
    n=(g["N"][g["F"][t]]*b[...,None]).sum(1);print("  normal dot median/p10",np.percentile((n*a["N"]).sum(1)[ok],[50,10]))
    for k in range(0,len(q),len(q)//6): print("   ",a["P"][k].round(3),"->",q[k].round(3),d[k].round(4))
