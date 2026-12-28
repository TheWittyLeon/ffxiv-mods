import sys,os;sys.path.insert(0,os.getcwd())
from fit import *
from outdb import *
import pickle
os.makedirs("nevermore/out",exist_ok=True)
for v in("flux","ivcs"):
    for sex,code,sk in(("m","c1101","male"),("f","c1201","female")):
        B=join(load(f"body/{v}_{code}e0000_top.db",[1]),load(f"body/{v}_{code}e0000_dwn.db",[0,1]))
        for cut,src,item,mat in(("racer","nevermore/c1101e6025_top.db","e6025","/mt_c0201e6025_top_b.mtrl"),("mens","nevermore/c0101e0130_top.db","e0130","/mt_c0101e0130_top_b.mtrl")):
            P,N=pickle.load(open(f"nevermore/fit_{cut}_{sex}.pkl","rb"));g=load(src,[1])
            Q=np.array([P[k] for k in g["K"]]);W=smooth_weights(Q,body_weights(Q,B),g["F"],3)
            assemble(f"body/{v}_{code}e0000_top.db",f"nevermore/out/{v}_{code}{item}_top.db",[
              dict(src=f"body/{v}_{code}e0000_top.db",mesh=1,material=f"/mt_c1101b0001_fluxhd_{sk}.mtrl"),
              dict(src=src,mesh=1,material=mat,P=P,N=N,W={k:W[i] for i,k in enumerate(g["K"])})])
            print(v,code,cut,"bones",len({b for d in W for b in d}))
