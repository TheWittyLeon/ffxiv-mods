import json
sk={"color":[.8,.6,.5]};F=[0,-1,.05];P=[]
for item,t in(("e6025","c0201e6025_top_b"),("e0130","c0101e0130_top_b")):
  for code in("c1101","c1201"):
    for v in(F,[-1,-.6,.05],[0,1,.05],[1,-.3,.3]):
      db=f"nevermore/out/flux_{code}{item}_top.db"
      P.append({"items":[{"db":db,"meshes":[0],**sk},{"db":db,"meshes":[1],"vflip":False,"tex":f"nevermore/tex/{t}_d.png","normal":f"nevermore/tex/{t}_n.png"},{"db":f"body/flux_{code}e0000_dwn.db","meshes":[0],"color":[.3,.3,.35]},{"db":f"body/flux_{code}e0000_dwn.db","meshes":[1],**sk}],"view":v,"target":[0,0,.55],"scale":.4})
json.dump({"out":"nevermore/v2.png","res":[480,480],"cols":4,"panels":P},open("s2.json","w"))
