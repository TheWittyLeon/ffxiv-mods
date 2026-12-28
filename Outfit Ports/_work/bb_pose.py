from pose import *;import json
sk={}
for s in("dwn","sho"):sk.update(skel(f"body/ivcs_c1101e0000_{s}.db"))
R={"j_asi_a_l":[("x",-75)],"j_asi_b_l":[("x",35)],"j_asi_c_l":[("x",55)],"j_asi_d_l":[("x",15)],"j_asi_a_r":[("x",15)],"j_asi_c_r":[("x",30)],"j_asi_d_r":[("x",10)],"j_asi_e_r":[("x",-25)]}
pose("body/ivcs_c1101e0000_dwn.db","tmp_unwrap/pd.db",sk,R);pose("ballbusters/out/ivcs_c1101e6003_sho.db","tmp_unwrap/pb.db",sk,R)
it=[{"db":"tmp_unwrap/pb.db","meshes":[i],"vflip":False,"tex":f"ballbusters/tex/bake_{s}.png","normal":f"ballbusters/tex/c0101e6003_sho_{s}_n.png","alpha":True,"rough":.45} for i,s in enumerate("bcd")]
json.dump({"out":"ballbusters/pose.png","res":[480,480],"cols":4,"panels":[{"items":it+[{"db":"tmp_unwrap/pd.db","meshes":[1],"color":[.8,.6,.5]}],"view":v,"target":[0,0,.2],"scale":.5} for v in([0,-1,.05],[-1,-.5,.15],[1,0,.1],[1,1,.2])]},open("sbp.json","w"))
