from pose import *;import json
sk={}
for s in("dwn","sho","top"):sk.update(skel(f"body/ivcs_c1101e0000_{s}.db"))
R={"j_asi_a_l":[("x",-75)],"j_asi_b_l":[("x",35)],"j_asi_c_l":[("x",55)],"j_asi_d_l":[("x",10)],"j_asi_a_r":[("x",15)],"j_asi_c_r":[("x",30)],"j_sebo_a":[("x",10)],"j_sebo_b":[("x",8),("y",15)]}
k=json.load(open("sk1.json"));it=k["panels"][0]["items"]
for a,o in(("kiryu/out/ivcs_c1101e0809_dwn.db","k"),("body/ivcs_c1101e0000_top.db","t"),("body/ivcs_c1101e0000_sho.db","s")):pose(a,f"tmp_unwrap/q{o}.db",sk,R)
I=[dict(i,db="tmp_unwrap/qk.db") for i in it[:3]]+[dict(it[3],db="tmp_unwrap/qt.db"),dict(it[4],db="tmp_unwrap/qs.db")]
V=([0,-1,.1],[-1,-.6,.15],[0,1,.1],[1,0,.1])
P=[{"items":I,"view":v,"target":[0,0,.27],"scale":.6} for v in V]
b=json.load(open("sb1.json"))["panels"][0]["items"][:3];n=json.load(open("s2.json"))["panels"][8]["items"][:2]
P+=[{"items":it[:3]+b+n,"view":v,"target":[0,0,.35],"scale":.75} for v in V]
json.dump({"out":"kiryu/pose.png","res":[480,480],"cols":4,"panels":P},open("skp.json","w"))
