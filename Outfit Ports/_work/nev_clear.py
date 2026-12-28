import sys,os;sys.path.insert(0,os.getcwd())
from fit import *
import pickle
for sex,code in(("m","c1101"),("f","c1201")):
    dst=join(load(f"body/flux_{code}e0000_top.db",[1]),load(f"body/flux_{code}e0000_dwn.db",[0,1]));T=Surf(dst["P"],dst["F"],dst["N"])
    for cut,src in(("racer","nevermore/c1101e6025_top.db"),):
        g=load(src,[1]);P,N=pickle.load(open(f"nevermore/fit_{cut}_{sex}.pkl","rb"));Q=np.array([P[k] for k in g["K"]]);print(sex,cut)
        Q=reverse_clear(Q,g["F"],T);Q=unpenetrate(Q,T,.0014,sig=.006);N=renormal(g["P"],Q,g["F"],g["N"])
        pickle.dump(({k:Q[i] for i,k in enumerate(g["K"])},{k:N[i] for i,k in enumerate(g["K"])}),open(f"nevermore/fit_{cut}_{sex}.pkl","wb"))
