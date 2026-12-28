import json,struct,numpy as np
I=json.load(open("items.json"))
def eqdp(p):
    b=open(p,"rb").read();_,bs,bc=struct.unpack_from("<3H",b,0);off=struct.unpack_from(f"<{bc}H",b,6);base=6+2*bc
    def g(s):
        k=s//bs
        if k>=bc or off[k]==0xffff:return 0
        return struct.unpack_from("<H",b,base+2*(off[k]+s%bs))[0]
    return g
E={r:eqdp(r+"_equip.eqdp") for r in("c0101","c0701","c1101")};A={r:eqdp(r+"_acc.eqdp") for r in("c0101","c0701","c1101")}
def eqp(s,b=open("eqp.bin","rb").read()):
    c=struct.unpack_from("<Q",b,0)[0]
    k=s//160
    if not c>>k&1:return None
    n=bin(c&((1<<k)-1)).count("1");return struct.unpack_from("<Q",b,8*(n*160+s%160))[0]
if __name__=="__main__":
    ex={6135,6136,6137,6124,6116,6107,6101,6102,6096,6097,6091,6017,6044,6046,6079,6118,6138,6139,6149,6157,6180,6229,809,840,50,352,140,130,6025,6003,6028,460,695,6062,26,38,200,234,239,279,5035}
    exa={1,5,10,12,31,53,58,72,98,142,145,165}
    print("own-model bits",[(s,[hex(E[r](s)) for r in E]) for s in(5035,239,279,205,1)])
    cat={34:"Head",35:"Body",36:"Legs",38:"Feet",40:"Neck",42:"Wrists"}
    # item level 1, any class any gender: glamour friendly
    for c,n in cat.items():
        o=[]
        for x in I:
            if x[6][2]!=c or not x[2]:continue
            acc=c in(40,42);s=x[2]
            if s in(exa if acc else ex) or x[4]>1 or x[5][24]!=1:continue
            t=(A if acc else E);sh={"Head":0,"Body":2,"Hands":4,"Legs":6,"Feet":8,"Neck":2,"Wrists":4}[n];b=[t[r](s)>>sh&3 for r in t];q=eqp(s) if not acc else None
            users=sum(1 for y in I if y[2]==s and y[6][2]==c);o.append((x[1],s,x[3],b,users,hex(q or 0)))
        print("==",n,len(o));[print("  ",*z) for z in o[-70:]]
