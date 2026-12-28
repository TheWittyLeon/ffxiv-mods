import json
sk={"color":[.8,.6,.5]};P=[]
for code in("c1101",):
  a=f"ballbusters/out/flux_{code}e6003_sho.db"
  it=[{"db":a,"meshes":[i],"vflip":False,"tex":f"ballbusters/tex/bake_{s}.png","normal":f"ballbusters/tex/c0101e6003_sho_{s}_n.png","alpha":True,"rough":.45} for i,s in enumerate("bcd")]
  for v in([0,-1,.15],[-1,-.5,.15],[0,1,.15],[1,0,.05]):
    P.append({"items":it+[{"db":f"body/flux_{code}e0000_dwn.db","meshes":[1],**sk}],"view":v,"target":[0,0,.09],"scale":.23})
  for v in([-.3,-1,.5],[.8,-.8,.3],[-1,.6,.3],[0.2,-1,-.6]):
    P.append({"items":it+[{"db":f"body/flux_{code}e0000_dwn.db","meshes":[1],**sk}],"view":v,"target":[0.067 if v[0]>0 else -.067,0,.08],"scale":.19})
json.dump({"out":"ballbusters/v1.png","res":[480,480],"cols":4,"panels":P},open("sb1.json","w"))
