import json
sk={"color":[.8,.6,.5]}
F=[0,-1,.05];B=[0,1,.05]
def tank(db,m,t,n): return {"db":db,"meshes":m,"tex":t,"normal":n}
a="nevermore/c0101e0130_top.db";l="nevermore/c1101e6025_top.db"
P=[]
for v in(F,[-1,-.6,.05],B):
    P.append({"items":[{"db":a,"meshes":[0],**sk},tank(a,[1],"nevermore/tex/c0101e0130_top_b_d.png","nevermore/tex/c0101e0130_top_b_n.png")],"view":v,"target":[0,0,1.28],"scale":.75})
for v in(F,[-1,-.6,.05],B):
    P.append({"items":[{"db":l,"meshes":[0],**sk},tank(l,[1],"nevermore/tex/c0201e6025_top_b_d.png","nevermore/tex/c0201e6025_top_b_n.png")],"view":v,"target":[0,0,.56],"scale":.4})
for v in(F,[-1,-.6,.05],B):
    P.append({"items":[{"db":"body/flux_c1101e0000_top.db",**sk},{"db":"body/flux_c1101e0000_dwn.db","meshes":[0],"color":[.3,.3,.35]},{"db":"body/flux_c1101e0000_dwn.db","meshes":[1],**sk}],"view":v,"target":[0,0,.56],"scale":.4})
json.dump({"out":"nevermore/v1.png","res":[500,500],"cols":3,"panels":P},open("s.json","w"))
