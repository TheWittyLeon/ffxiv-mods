import json
sk={"color":[.8,.6,.5]};a="ballbusters/c0101e6003_sho.db";P=[]
it=[{"db":a,"meshes":[i],"vflip":False,"tex":f"ballbusters/tex/bake_{s}.png","normal":f"ballbusters/tex/c0101e6003_sho_{s}_n.png","alpha":True,"rough":.45} for i,s in enumerate("bcd")]
for v in([0,-1,.15],[-1,-.5,.15],[0,1,.15],[1,0,.05]):
    P.append({"items":it+[{"db":"body/tbse_c0101e0000_dwn.db",**sk}],"view":v,"target":[0,0,.17],"scale":.42})
for v in([0,-1,.15],[-1,-.5,.15],[0,1,.15],[1,0,.05]):
    P.append({"items":[{"db":"body/flux_c1101e0000_dwn.db",**sk},{"db":"body/flux_c1101e0000_sho.db",**sk}],"view":v,"target":[0,0,.12],"scale":.3})
json.dump({"out":"ballbusters/v0.png","res":[480,480],"cols":4,"panels":P},open("sb.json","w"))
