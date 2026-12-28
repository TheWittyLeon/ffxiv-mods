import json
sk={"color":[.8,.6,.5]};P=[]
tx=((0,"b","v01_c0101e0809_dwn_b_n_d9810bef.png"),(1,"c","v01_c0101e0809_dwn_c_n_e56c20b4.png"),(2,"d","v01_c0101e0809_dwn_d_n_5a5778f9.png"))
a="kiryu/out/flux_c1101e0809_dwn.db"
it=[{"db":a,"meshes":[i],"vflip":False,"tex":f"kiryu/tex/bake_{s}.png","normal":"kiryu/tex/"+n,"rough":.8} for i,s,n in tx]+[{"db":"body/flux_c1101e0000_top.db","meshes":[1],**sk},{"db":"body/flux_c1101e0000_sho.db",**sk}]
for v in([0,-1,.1],[-1,-.6,.1],[0,1,.1],[1,0,.05]):P.append({"items":it,"view":v,"target":[0,0,.245],"scale":.55})
for v in([0,-1,.1],[-1,-.6,.25],[0,1,.1],[.3,-1,.7]):P.append({"items":it,"view":v,"target":[0,0,.4],"scale":.31})
json.dump({"out":"kiryu/v1.png","res":[480,480],"cols":4,"panels":P},open("sk1.json","w"))
