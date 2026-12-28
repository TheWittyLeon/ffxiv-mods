from mathutils.kdtree import KDTree
def kd_(P_):
    k=KDTree(len(P_));[k.insert(c,i) for i,c in enumerate(P_)];k.balance();return k
def tagger(o):
    """sleeve or body cloth. Inner cloth takes the label of the outer cloth it backs (facing the other way), not of whatever hangs close by"""
    me=o.data;P_=[];S_=[];N_=[];L=np.zeros(len(me.vertices),int)
    for q in me.polygons:
        n=me.materials[q.material_index].name
        if n.endswith("lining") or n.endswith("white2"):continue
        for i in q.vertices:L[i]=max(L[i],2 if n.endswith("_s") else 1)
    for v in me.vertices:
        if L[v.index]:P_.append(v.co.copy());S_.append(L[v.index]==2);N_.append(np.array(v.normal))
    kd=kd_(P_);A=[]
    for v in me.vertices:
        if L[v.index]:A.append(L[v.index]==2);continue
        n=np.array(v.normal);c=kd.find_n(v.co,24);A.append(S_[min(c,key=lambda h:h[2]+(.03*K if N_[h[1]]@n>-.3 else 0))[1]])
    ka=kd_([v.co for v in me.vertices]);return lambda q:A[ka.find(Vector(q))[1]]
pp,PSf,_=build_gathered();print("STEP trousers",flush=True)
uo,USf,_=build_under();print("STEP under",flush=True)
tp,TSf,TOUT=build_top(PSf,USf);print("STEP top",flush=True)
pn_,PNf=build_panels(PSf);print("STEP panels",flush=True)
sp,_=build_sash(TSf,PSf,PNf);print("STEP sash",flush=True)
sd_=build_sandals();print("STEP sandals",flush=True)
pants=finish("Haku Trousers",pp,pants_fn,3);psrc=wsrc(pants);PT_=BVHTree.FromPolygons([tuple(x) for x in psrc[0]],psrc[1])
def under_keep(q):      # blue shirt: the part behind the opening, on the Miqo'te also its whole sleeve (closes the view into the wide sleeve)
    m_=np.array([abs(q[0]),q[1],q[2]]);t_=sleeve_t(m_)[1];d_=m_-cen(t_);a_=math.degrees(math.atan2(d_@v_,d_@u_))%360
    if K==1 and (t_>.345 or 206<a_<316):return False      # nothing blue in the armpit fold itself
    if K==1 and sleeve_t(np.array([abs(q[0]),q[1],q[2]]))[1]>.235 and abs(q[0])>p["tip"][0]*1.08:return True
    if K==1 and t_<.22 and p['tip'][0]*.86<m_[0] and ((a_+70)%360)<275:return True      # far enough towards the neck: no gap along the top edge
    if K<1 and sleeve_t(np.array([abs(q[0]),q[1],q[2]]))[1]>.312:return False      # would come through the sleeve with the arms up
    if K<1 and 206<a_<300:return False
    if K<1 and q[2]<.599 and q[1]>.043:return False      # came through beside the opening when the arm swings back
    return slit(q,.62 if K==1 else .75,1.2 if K==1 else .42)
def calmw(o):
    """round the lower end of the shoulder opening the change from body to arm is spread wider: no pucker, no sharp point"""
    C=[c for q,c in EDGE if q.name.startswith("slit")];E_=[h[np.argmin(h[:,2])] for c in C for h in(c[c[:,1]<c[:,1].mean()],c[c[:,1]>=c[:,1].mean()])];E_+=[np.array([s_*.094,y_,.572]) for s_ in(1,-1) for y_ in(-.02,.02)] if K<1 else [];V=np.array([v.co for v in o.data.vertices]);gn=[g.name for g in o.vertex_groups];W=np.zeros((len(V),len(gn)))
    for v in o.data.vertices:
        for g in v.groups:W[v.index,g.group]=g.weight
    E=np.array([e.vertices for e in o.data.edges]);dg=np.zeros(len(V));np.add.at(dg,E.ravel(),1);d=np.min([np.linalg.norm(V-e,axis=1) for e in E_],0);k=.5*np.clip(1-(d/((.120 if K==1 else .150)*K**.85))**2,0,1)[:,None]
    for _ in range(44 if K==1 else 80):
        s=np.zeros_like(W);np.add.at(s,E[:,0],W[E[:,1]]);np.add.at(s,E[:,1],W[E[:,0]]);W=W*(1-k)+k*s/np.maximum(dg,1)[:,None]
    setw(o,[{gn[j]:r[j] for j in np.nonzero(r>1e-4)[0]} for r in W]);print("CALMW",len(C),(d<.095*K**.85).sum())
def softslv(o):
    """the wide sleeve bends over its whole length: no steps at the elbow or along the lower edge"""
    V=np.array([v.co for v in o.data.vertices]);gn=[g.name for g in o.vertex_groups];W=np.zeros((len(V),len(gn)))
    for v in o.data.vertices:
        for g in v.groups:W[v.index,g.group]=g.weight
    k=np.zeros(len(V))
    for i,q in enumerate(V):
        if stag(q):r,t=sleeve_t(np.array([abs(q[0]),q[1],q[2]]));k[i]=.6*sstep(.36,.50,t)
    E=np.array([e.vertices for e in o.data.edges]);dg=np.zeros(len(V));np.add.at(dg,E.ravel(),1);k=k[:,None]
    for _ in range(70 if K<1 else 24):
        s=np.zeros_like(W);np.add.at(s,E[:,0],W[E[:,1]]);np.add.at(s,E[:,1],W[E[:,0]]);W=W*(1-k)+k*s/np.maximum(dg,1)[:,None]
    setw(o,[{gn[j]:r[j] for j in np.nonzero(r>1e-4)[0]} for r in W])
under=finish("Haku Under",[uo],tee_fn,6);tsrc=wsrc(under);W0=p["waist"];stag=tagger(tp[0]);jf=jacket_fn(HR,1.,.22 if K==1 else .10,tsrc,psrc,stag)
def top_fn(q,d):
    q=np.array(q)
    if stag(q):return jf(q,d)      # the low edge of a wide sleeve belongs to the arm, not to the hips
    d=jf(np.array([q[0],q[1],max(q[2],W0+.05*K)]),d);h=sstep(W0+(.050 if K==1 else .075)*K,W0-(.030 if K==1 else .010)*K,q[2])
    return mix({b:x*(1-h) for b,x in d.items()},nearw(PT_,psrc[1],psrc,q),h) if h>0 else d
ed_={q.name:C for q,C in EDGE};weights(tp[0],cV,cF,cW,top_fn,it=6);calmw(tp[0]);softslv(tp[0]);cs_=wsrc(tp[0]);ct_=BVHTree.FromPolygons([tuple(x) for x in cs_[0]],cs_[1])
for q in tp:nopair(q)
for q in tp[1:]:      # edging moves exactly like the spot of the edge it is sewn on
    if q.name in ed_:
        C=resample(ed_[q.name],240,True);W_=[nearw(ct_,cs_[1],cs_,c) for c in C];ke=kd_(C);setw(q,[W_[ke.find(v.co)[1]] for v in q.data.vertices])
    else:weights(q,*cs_,None,it=0)
wsr=wsrc(tp[0])
def hangw(q,d):
    """front panel like the game's own long fronts: turns right under the sash, everything below hangs on the front skirt bones only"""
    q=np.array(q);zs=p["sash"][0];k=sstep(zs+.004*K,zs-(.060 if K==1 else .020)*K,q[2]);lb=.034*K**.8;L=sstep(-lb,lb,q[0]);zb=BN["j_sk_f_b_l"][2];u=sstep(zb+.05*K,zb-.05*K,q[2]);o={}
    for s_,l in(("_l",L),("_r",1-L)):o["j_sk_f_a"+s_]=(1-u)*l;o["j_sk_f_b"+s_]=u*l
    return mix({b:x*(1-k) for b,x in nearw(PT_,psrc[1],psrc,np.array([q[0],q[1],max(q[2],zs)])).items()},{b:x for b,x in o.items() if x>1e-4},k)
def panelw(q,d):      # the middle hangs between both thighs instead of following the crotch
    q=np.array(q);c=.034*K
    if abs(q[0])>=c or q[1]>0:return nearw(PT_,psrc[1],psrc,q)
    k=(q[0]/c+1)/2;a=nearw(PT_,psrc[1],psrc,np.array([-c,q[1],q[2]]));return mix({b:x*(1-k) for b,x in a.items()},nearw(PT_,psrc[1],psrc,np.array([c,q[1],q[2]])),k)
for q in pn_:nopair(q)
for i,q in enumerate(pn_):
    if q.name.startswith("p") and not q.name.startswith("panelhem"):
        fr_=q.name.startswith("pfront");weights(q,*psrc,hangw if fr_ else None,it=1 if fr_ else 8);cs2=wsrc(q)
    else:weights(q,*cs2,None,it=0)
top=join("Haku Top",tp+pn_);wpn=wsrc(top);pt2=BVHTree.FromPolygons([tuple(x) for x in wpn[0]],wpn[1])
[nopair(o) for o in sp+sd_]
_sv=[stag(np.array(x)) for x in wsr[0]];wbf=[f for f in wsr[1] if not any(_sv[i] for i in f)];wt=BVHTree.FromPolygons([tuple(x) for x in wsr[0]],wbf)      # body cloth only
def sash_fn(q,d):      # the band moves with the top below it, the ends lie on the trousers
    q=np.array(q);h=sstep(p["sash"][0]+.002*K,p["sash"][0]-.050*K,q[2]);a=nearw(wt,wbf,wsr,q);return mix({b:x*(1-h) for b,x in a.items()},nearw(pt2,wpn[1],wpn,q),h)
for o in sp:setw(o,[sash_fn(v.co,None) for v in o.data.vertices])
sash=join("Haku Sash",sp)
_t=[tuple(x) for x in TSf.P];_n=0      # the blue shirt always stays below the white cloth
for v in under.data.vertices:
    q=np.array(v.co);l,n=TSf.near(q)[:2];d_=q-l;hgt=d_@n
    if hgt>-(TH+.0022*K) and np.linalg.norm(d_-n*hgt)<.0015*K and np.linalg.norm(d_)<.030*K:v.co=q+n*(-(TH+.0022*K)-hgt);_n+=1
print("TUCK",_n)
b=bmesh.new();b.from_mesh(under.data);bmesh.ops.delete(b,geom=[f for f in b.faces if not under_keep(np.array(f.calc_center_median()))],context="FACES");b.to_mesh(under.data);b.free()
def shoew(q,d):
    s="_l" if q[0]>0 else "_r";t=sstep(BN["j_asi_e_l"][1]+.030*K,BN["j_asi_e_l"][1]-.030*K,q[1]);return {"j_asi_d"+s:1-t,"j_asi_e"+s:t}
setw(sd_[0],[shoew(v.co,None) for v in sd_[0].data.vertices])
for o in sd_[1:]:weights(o,cV,cF,cW,None,it=1)
b0=join("Haku Sandals",sd_);sandals=join("Haku Sandals",[b0,mirror(b0)])
gn_=[g.name for g in sandals.vertex_groups];sw=lambda b,x:(b[:-2]+("_l" if x>0 else "_r")) if b[-2:] in("_l","_r") else b
setw(sandals,[{sw(gn_[g.group],v.co.x):g.weight for g in v.groups} for v in sandals.data.vertices])      # each sandal follows its own foot
O=[under,top,sash,pants,sandals]
_a=top.data.attributes.new("slv","INT","FACE");_a.data.foreach_set("value",[int(top.data.materials[f.material_index].name.endswith("_s")) for f in top.data.polygons])      # sleeve faces, for the texture layout
for o in(under,top,pants):o.data.set_sharp_from_angle(angle=R(55))
def soft_arm(o,mats):      # the cloth folded under the arm at rest is smooth when the arm goes up: no hard edges there
    me=o.data;mn=[m.name.split("neku_")[-1] in mats for m in me.materials];ec={}
    for q in me.polygons:
        for k in q.edge_keys:ec.setdefault(k,[]).append(mn[q.material_index])
    a=me.attributes.get("sharp_edge");n=0
    for e in me.edges:
        c=(me.vertices[e.vertices[0]].co+me.vertices[e.vertices[1]].co)/2
        if a and a.data[e.index].value and all(ec.get(e.key,[False])) and abs(c.x)>p["tip"][0]*.55 and p["arm"]-.30*K<c.z<p["arm"]+.12*K:a.data[e.index].value=False;n+=1
    print("SOFT",n)
soft_arm(top,("hk_white","hk_white_s"))
NAME="Haku v7"
def keepskin(c):
    x_=abs(c.x)
    if c.z<p["crotch"]*.8 and x_<.2*K+.05:return c.z<p["hem"]+.045*K
    if K==1 and x_>p["tip"][0]*.70 and p["arm"]-.075*K<c.z<p["tip"][2]+.01*K and x_<p["tip"][0]*1.5:return True      # shoulder and side of the chest: with the arms up you look into the wide sleeve
    if x_>p["tip"][0]*1.02 and c.z<p["tip"][2]:r_,t_=sleeve_t(np.array([x_,c.y,c.z]));return t_>(.25 if K==1 else .40) and (r_<.095*K or x_>wr[0]-.02*K)
    return c.z>p["neck"]["zf"]-.035*K and x_<p["neck"]["a"]*1.35
exec(open(r"E:\custom14mods\Alt Wardrobe\_texkit\rigend.py",encoding="utf8").read())
