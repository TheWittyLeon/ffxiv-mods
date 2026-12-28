from pose import *;import glob,json
sk={}
for s in("top","dwn","glv","sho"):
    for f in glob.glob(f"body/ivcs_c1101e0000_{s}.db"):sk.update(skel(f))
R={"j_sebo_a":[("x",12)],"j_sebo_b":[("x",12),("y",15)],"j_sebo_c":[("x",5),("y",10)],"j_ude_a_l":[("z",55)],"j_ude_a_r":[("z",35),("y",40)],"j_asi_a_l":[("x",-60)],"j_asi_a_r":[("x",10)]}
P=[];V=([0,-1,.05],[-1,-.6,.05],[0,1,.05],[1,-.3,.3])
pose("body/ivcs_c1101e0000_dwn.db","tmp_unwrap/p_dwn.db",sk,R)
for it,t in(("e6025","c0201e6025_top_b"),("e0130","c0101e0130_top_b")):
    o=f"tmp_unwrap/p_{it}.db";pose(f"nevermore/out/ivcs_c1101{it}_top.db",o,sk,R)
    for v in V:P.append({"items":[{"db":o,"meshes":[0],"color":[.8,.6,.5]},{"db":o,"meshes":[1],"vflip":False,"tex":f"nevermore/tex/{t}_d.png","normal":f"nevermore/tex/{t}_n.png"},{"db":"tmp_unwrap/p_dwn.db","meshes":[0],"color":[.3,.3,.35]},{"db":"tmp_unwrap/p_dwn.db","meshes":[1],"color":[.8,.6,.5]}],"view":v,"target":[0,0,.5],"scale":.62})
json.dump({"out":"nevermore/pose.png","res":[480,480],"cols":4,"panels":P},open("sp.json","w"))
