pp,PSf,_=build_shorts();print("STEP shorts",flush=True)
tp,TSf,_=build_tank(PSf);print("STEP tank",flush=True)
ch=build_chain(merge(PSf));print("STEP chain",flush=True)
cu=build_cuffs();nk=build_necklace(TSf);print("STEP small",flush=True)
ht,_=build_hat();print("STEP hat",flush=True)
sh_,_=build_hitops();print("STEP shoes",flush=True)
shorts=finish("Beat Shorts",pp,pants_fn,3);psrc=wsrc(shorts);PT_=BVHTree.FromPolygons([tuple(x) for x in psrc[0]],psrc[1])
def tank_fn(q,d):
    d=tee_fn(q,d);c=sum(x for b,x in d.items() if any(k in b for k in ARMB));k=sstep(p["tip"][2]-.030*K,p["arm"]+.035*K,q[2])*lerp(.93,.30,float(sstep(-.005*K,.055*K,q[1])))      # no sleeves: the armhole stays on the chest, only the shoulder tip follows the arm
    d=mix({b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in d.items()},{},0);d["j_sebo_c"]=d.get("j_sebo_c",0)+c*k;w0=p["waist"];h=sstep(w0+(.045 if K==1 else .090)*K,w0-(.055 if K==1 else 0)*K,q[2])      # below the waist the top moves exactly with the shorts under it
    return mix({b:x*(1-h) for b,x in d.items()},nearw(PT_,psrc[1],psrc,q),h) if h>0 else d
for o_ in tp:      # a little more room at the back of the armhole, where the arm swings to
    for v_ in o_.data.vertices:
        c=v_.co;e=((abs(c.x)-(.196 if K==1 else .091))/(.060*K**.8))**2+((c.y-(.100 if K==1 else .044))/(.055*K**.8))**2+((c.z-(1.400 if K==1 else .612))/(.090*K**.8))**2;w=math.exp(-e)*.0105*K**.6
        c.y+=w*.85;c.x+=w*.5*(1 if c.x>0 else -1)
tank=finish("Beat Tank",tp,tank_fn,5)
[nopair(o) for o in ch+cu+nk+ht+sh_]
def chainw(o,PT_=PT_,psrc=psrc):      # each link stays stiff: one weight for the whole ring
    c=np.mean([v.co for v in o.data.vertices],0);l,_,i,_=PT_.find_nearest(Vector(c));f=psrc[1][i];w=bary(psrc[0][list(f)],np.array(l));d={}
    for k,x in zip(f,w):
        for b,y in psrc[2][k].items():d[b]=d.get(b,0)+x*y
    setw(o,[d]*len(o.data.vertices))
for o in ch:chainw(o)
chain=join("Beat Chain",ch);cuffs=join("Beat Cuffs",cu)
def cuffw(q,d):sd="_l" if q[0]>0 else "_r";return {"j_te"+sd:.30,"j_ude_b"+sd:.70} if "j_te"+sd in BN else {"j_ude_b"+sd:1}
setw(cuffs,[cuffw(v.co,None) for v in cuffs.data.vertices])
pass
tsrc=wsrc(tank);TT_=BVHTree.FromPolygons([tuple(x) for x in tsrc[0]],tsrc[1])
for o in nk:chainw(o,TT_,tsrc)
pend_=[o for o in nk if min(v.co.z for v in o.data.vertices)<p['pend']-.004*K];ref=[{pend_[-1].vertex_groups[g.group].name:g.weight for g in pend_[-1].data.vertices[0].groups}]
for o in pend_:setw(o,ref*len(o.data.vertices))
neck_=join("Beat Necklace",nk);hat=join("Beat Hat",ht);rigid(hat,"j_kao")
b0=join("Beat Shoes",sh_);shoes=join("Beat Shoes",[b0,mirror(b0)])
def shoew(q,d):
    s="_l" if q[0]>0 else "_r";za=BN["j_asi_d_l"][2];k=sstep(za-.005*K,za+.080*K,q[2]);t=sstep(BN["j_asi_e_l"][1]+.030*K,BN["j_asi_e_l"][1]-.030*K,q[1])*(1-k);return {"j_asi_c"+s:k,"j_asi_d"+s:1-k-t,"j_asi_e"+s:t}
setw(shoes,[shoew(v.co,None) for v in shoes.data.vertices])
O=[tank,shorts,chain,cuffs,neck_,hat,shoes]
for o in(tank,shorts,hat):o.data.set_sharp_from_angle(angle=R(55))
NAME="Beat v8"
def keepskin(c):
    x_=abs(c.x)
    if c.z<p["crotch"]:return p["shoe"]["top"]-.05*K<c.z<p["hem"]+.13*K
    if K<1 and x_<.150 and c.z<.462:return False      # hips under the shorts
    if x_>p["tip"][0]*1.5:return True
    if x_>p["tip"][0]*.72 and c.z>p["arm"]-(.045 if K==1 else .11)*K:return True
    return c.z>p["neck"]["zf"]-.05*K
exec(open(r"E:\custom14mods\Alt Wardrobe\_texkit\rigend.py",encoding="utf8").read())
