import json
sk={"color":[.8,.6,.5]};a="kiryu/c0101e0809_dwn.db";P=[]
it=[{"db":a,"meshes":[i],"vflip":False,"tex":f"kiryu/tex/bake_{s}.png","normal":"kiryu/tex/"+n,"rough":.8} for i,s,n in((1,"b","v01_c0101e0809_dwn_b_n_d9810bef.png"),(2,"c","v01_c0101e0809_dwn_c_n_e56c20b4.png"),(3,"d","v01_c0101e0809_dwn_d_n_5a5778f9.png"))]+[{"db":a,"meshes":[0],**sk}]
for v in([0,-1,.1],[-1,-.6,.1],[0,1,.1],[1,0,.05]):P.append({"items":it,"view":v,"target":[0,0,.57],"scale":1.15})
for v in([0,-1,.1],[-1,-.6,.1],[0,1,.1],[0,-1,1]):P.append({"items":it,"view":v,"target":[0,0,1.0],"scale":.42})
json.dump({"out":"kiryu/v0.png","res":[480,480],"cols":4,"panels":P},open("sk0.json","w"))
