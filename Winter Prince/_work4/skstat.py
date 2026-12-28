import sqlite3,sys,numpy as np,glob,os,struct
np.set_printoptions(precision=3,suppress=True,linewidth=200)
S=sys.argv[1]
for f in sorted(glob.glob(S+"/ex3/*_top.db")):
    c=sqlite3.connect(f);bn={(m,i):n for m,i,n in c.execute("select mesh,bone_id,name from bones")};col=[r[1] for r in c.execute("pragma table_info(vertices)")];R=c.execute("select * from vertices").fetchall();ix={k:i for i,k in enumerate(col)};rows=[]
    for r in R:
        w={}
        for q in range(1,9):
            b=r[ix[f"bone_{q}_id"]]
            if b is not None and r[ix[f"bone_{q}_weight"]]:w[bn[(r[ix["mesh"]],b)]]=w.get(bn[(r[ix["mesh"]],b)],0)+r[ix[f"bone_{q}_weight"]]
        rows.append((np.array([r[ix["position_x"]],-r[ix["position_z"]],r[ix["position_y"]]]),w))
    print("##",os.path.basename(f),"z",min(p[2] for p,_ in rows),"has sk",sum(any("sk_" in b for b in w) for _,w in rows),"of",len(rows))
    zz=np.linspace(min(p[2] for p,_ in rows),1.12 if "c0101" in f else .48,8)
    for a,b in zip(zz[:-1],zz[1:]):
        for nm,test in(("front",lambda p:p[1]<-.04),("side",lambda p:abs(p[1])<=.04),("back",lambda p:p[1]>.04)):
            q=[w for p,w in rows if a<=p[2]<b and abs(p[0])<.3 and test(p) and p[0]>=0]
            if len(q)<4:continue
            T={}
            for w in q:
                for k,v in w.items():T[k]=T.get(k,0)+v/len(q)
            print(f"  z{a:.2f}-{b:.2f} {nm:5}",{k.replace('j_',''):round(v,2) for k,v in sorted(T.items(),key=lambda t:-t[1])[:6]})
import json
for c in("c0101","c1101"):
    print(c)
    for l in open(rf"E:\custom14mods\_tools\TexTools\Skeletons\{c}b0001.skel",encoding="utf8"):
        if l.strip():
            j=json.loads(l)
            if ("j_sk" in j["BoneName"] and j["BoneName"].endswith("_l")) or j["BoneName"] in("j_kosi","j_asi_a_l","j_asi_b_l"):
                M=np.linalg.inv(np.array(j["InversePoseMatrix"]).reshape(4,4));print(j["BoneName"],M[3,:3].round(3),M[0,:3].round(2),end="; ")
    print()
def eqdp(p,sid):
    b=open(p,"rb").read();_,bs,bc=struct.unpack_from("<HHH",b,0);o=struct.unpack_from("<H",b,6+2*(sid//bs))[0]
    return None if o==0xffff else struct.unpack_from("<H",b,6+2*bc+2*(o+sid%bs))[0]
for r in("c0101","c0701","c1101"):
    a,b_=eqdp(f"{S}/ex3/equipmentdeformerparameter_{r}.eqdp",6040),eqdp(f"{S}/ex3/accessorydeformerparameter_{r}.eqdp",171);print(r,"e6040",a if a is None else bin(a),"a0171",b_ if b_ is None else bin(b_))
b=open(S+"/ex3/chara_xls_equipmentparameter_equipmentparameter.eqp","rb").read();mask=struct.unpack_from("<Q",b,0)[0]
def eqp(s):
    k=s//160
    if not mask>>k&1:return 1
    i=bin(mask&((1<<k)-1)).count("1");return struct.unpack_from("<Q",b,(i*160+s%160)*8)[0]
for s in(6040,6268,6222):
    e=eqp(s);print("EQP",s,hex(e),"body",hex(e&0xffff),"legs",hex(e>>16&0xff),"hands",hex(e>>24&0xff),"feet",hex(e>>32&0xff),"head",hex(e>>40))
for n in("chara_equipment_e6040_e6040","chara_accessory_a0171_a0171"):
    b=open(f"{S}/ex3/{n}.imc","rb").read();print(n,b.hex())
import collections
for est in("extra_met","extra_top"):
    b=open(f"{S}/ex3/{est}.est","rb").read();n=struct.unpack_from("<I",b,0)[0];L=[struct.unpack_from("<HH",b,4+4*i) for i in range(n)];V=struct.unpack_from(f"<{n}H",b,4+4*n);print(est,[(q,v) for q,v in zip(L,V) if q[0] in(6040,)])
