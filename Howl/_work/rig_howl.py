def sleeve_part(m,sg,d,w):
    c=cen(sleeve_t(m)[1]);u=m-c;a=armw(c+u/max(np.linalg.norm(u),1e-6)*.045*K)
    if sg<0:a={(b[:-2]+{"_l":"_r","_r":"_l"}[b[-2:]] if b[-2:] in("_l","_r") else b):x for b,x in a.items()}
    return mix({b:x*(1-w) for b,x in d.items()},a,w)
def shirt_fn(tag):
    def fn(q,d):
        q=np.array(q);d=tee_fn(q,d);sg=1 if q[0]>=0 else -1;m=q*np.array([sg,1,1]);r,t=sleeve_t(m);w=sstep(.10,.24,t)*sstep(p["tip"][0]*.98,p["tip"][0]*1.12,m[0])
        if tag(q):w=max(w,sstep(p["arm"]+.01*K,p["arm"]-.07*K,q[2])*sstep(.13,.30,t))
        else:w*=sstep(p["arm"]-.02*K,p["arm"]+.05*K,q[2])
        d=sleeve_part(m,sg,d,w) if w>0 else d;k=sstep(p['waist']+.075*K,p['waist']+.022*K,q[2])*(abs(q[0])<p['tee'][0][1]*1.25 and not tag(q))      # tucked edge moves exactly with the waistband
        return mix({b:x*(1-k) for b,x in d.items()},{'j_kosi':1},k) if k>0 else d
    return fn
# ---- build
bp_,TSf,CSf,CUf=build_blouse();print("STEP shirt",flush=True)
pp,PSf,_=build_pants();print("STEP trousers",flush=True)
CSm=Surf(np.vstack([CSf.P]),CSf.F);U=merge(TSf,CSf)
cp_,KSf,CCf,HC=build_coat(U);print("STEP coat",flush=True)
sock,shoe,SHf,SKf=build_plain_shoes();print("STEP shoes",flush=True)
pend=build_necklace();print("STEP pendant",flush=True)
shirt=finish("Howl Shirt",bp_,shirt_fn(tagger(bp_[0])),18);pants=finish("Howl Trousers",pp,pants_fn,3);weights(pend,cV,cF,cW,None,it=2)
tsrc,psrc=wsrc(shirt),wsrc(pants)
ccol=next(o for o in cp_ if o.name.startswith("ccol"));hang=[o for o in cp_ if o.name.startswith("hang")]+cp_[-2:];main=[o for o in cp_ if o not in hang and o!=ccol]
tgc=tagger(cp_[0]);jf=jacket_fn(p["haori"]["rows"],1.,.0,tsrc,psrc,tgc)
def coat_fn(q,d):
    """the lower half of the armhole stays with the chest, so its edge stays an even curve when the arm is raised"""
    o=jf(q,d)
    if tgc(q) or q[2]>p["arm"]+.02*K or q[2]<p["arm"]-.20*K:return o
    k=sstep(p["arm"]+.02*K,p["arm"]-.03*K,q[2]);c=sum(x for b,x in o.items() if any(z in b for z in ARMB))
    if c*k<1e-4:return o
    o={b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in o.items()};return mix(o,{"j_sebo_c":.5,"j_sebo_b":.5},c*k)
CAP=ENV("CAP",0.)
def cap_fn(q,d):
    """near the neck the coat stays with collar bone and upper back, so the tall collar keeps its shape when the arms go up"""
    o=jf(q,d);sd="_l" if q[0]>=0 else "_r";a=p["neck"]["a"];k=sstep(p["arm"],p["arm"]+.06*K,q[2])*sstep(a*2.0,a*1.25,abs(q[0]));c=sum(x for b,x in o.items() if any(z in b for z in ARMB))
    if c*k<1e-4:return o
    o={b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in o.items()};return mix(o,{"j_sako"+sd:.4,"j_sebo_c":.6},c*k)
def calmw(o,rad,n):
    """along the lower half of the armhole the change from body to arm is spread wider: no little folds sticking out"""
    me=o.data;V=np.array([v.co for v in me.vertices]);gn=[g.name for g in o.vertex_groups];W=np.zeros((len(V),len(gn)));tg=np.array([me.materials[q.material_index].name.endswith("_s") for q in me.polygons]);a_=np.zeros(len(V),bool);b_=a_.copy()
    for q in me.polygons:(a_ if tg[q.index] else b_)[list(q.vertices)]=True
    key=np.round(V,5);u_,iv=np.unique(key,axis=0,return_inverse=True);iv=iv.ravel();A_=np.zeros(len(u_),bool);B_=A_.copy();A_[iv[a_]]=True;B_[iv[b_]]=True;E_=u_[A_&B_&(u_[:,2]<p["arm"]+.01*K)&(abs(u_[:,0])>p["tip"][0]*.7)]
    for v in me.vertices:
        for g in v.groups:W[v.index,g.group]=g.weight
    X=np.zeros((len(u_),len(gn)));np.add.at(X,iv,W);X/=np.bincount(iv)[:,None];E=np.unique(np.sort(iv[np.array([e.vertices[:] for e in me.edges])],1),axis=0);E=E[E[:,0]!=E[:,1]];dg=np.maximum(np.bincount(E.ravel(),minlength=len(u_)),1)[:,None];kt=KDTree(len(E_));[kt.insert(Vector(c),i) for i,c in enumerate(E_)];kt.balance();d=np.array([kt.find(Vector(c))[2] for c in u_]);k=.5*np.clip(1-(d/rad)**2,0,1)[:,None]
    for _ in range(n):s=np.zeros_like(X);np.add.at(s,E[:,0],X[E[:,1]]);np.add.at(s,E[:,1],X[E[:,0]]);X=X*(1-k)+k*s/dg
    rd=np.zeros(len(u_),bool);ot=rd.copy()      # the red lining moves exactly like the cloth in front of it: body lining like the body, cuff lining like the sleeve
    for q in me.polygons:(rd if "red" in me.materials[q.material_index].name else ot)[iv[list(q.vertices)]]=True
    kk=[]
    for c_ in(A_&ot,B_&ot):
        io=np.nonzero(c_)[0];kt=KDTree(len(io));[kt.insert(Vector(u_[i]),i) for i in io];kt.balance();kk.append(kt)
    red_=np.array(['red' in me.materials[q.material_index].name for q in me.polygons]);bv=[BVHTree.FromPolygons([tuple(c) for c in V],[tuple(q.vertices) for q in me.polygons if not red_[q.index] and tg[q.index]==w_]) for w_ in(True,False)];Y=X.copy()
    for i in np.nonzero(rd&~ot)[0]:
        sl=bv[0].find_nearest(Vector(u_[i]))[3]<bv[1].find_nearest(Vector(u_[i]))[3];n_=kk[0 if sl else 1].find_n(Vector(u_[i]),4);w_=np.array([1/(t[2]+1e-5) for t in n_]);w_/=w_.sum()
        if n_[0][2]<.02*K:Y[i]=sum(X[t[1]]*z for t,z in zip(n_,w_))
    X=Y
    setw(o,[{gn[j]:r[j] for j in np.nonzero(r>1e-4)[0]} for r in X[iv]]);print("CALMW",len(E_),flush=True)
from mathutils.kdtree import KDTree
coat=finish("Howl Coat",main,cap_fn,70);calmw(coat,ENV("CR",.085 if K<1 else .040)*K,int(ENV("CN",120 if K<1 else 40)));ksrc=wsrc(coat);KT=BVHTree.FromPolygons([tuple(x) for x in ksrc[0]],ksrc[1])
HA,HS,HM=ENV("HGA",.12),ENV("HGS",.30),ENV("HGM",.30)
def hang_fn(q,d):
    """the empty sleeve hangs from the shoulder: it leaves the sleeve head within a short stretch and then stays with collar bone and upper back"""
    q=np.array(q);sd="_l" if q[0]>0 else "_r";m_=np.array([abs(q[0]),q[1],q[2]]);s=float(np.argmin(np.linalg.norm(HC-m_,axis=1)))/(len(HC)-1);d=nearw(KT,ksrc[1],ksrc,q);k=sstep(.10,HS+.20,s)
    c=sum(x for b,x in d.items() if any(z in b for z in ARMB));o={b:(0 if any(z in b for z in ARMB) else x) for b,x in d.items()};mix(o,{"j_ude_a"+sd:HA,"j_sako"+sd:.53,"j_sebo_c":.35},c)      # never the lower arm
    body={"j_sako"+sd:.50*(1-.6*sstep(.3,1,s)),"j_ude_a"+sd:HA*(1-sstep(.2,.8,s))};body["j_sebo_c"]=1-sum(body.values());l=.45*sstep(.45,1.,s)
    body=mix({b:x*(1-l) for b,x in body.items()},{"j_kosi":.5,"j_sebo_b":.5},l)
    o=mix({b:x*(1-HM) for b,x in o.items()},body,HM) if False else body
    return mix({b:x*(1-k) for b,x in d.items()},o,k)
rows=p["haori"]["rows"];a_,yf_,yb_=tab(rows,p["arm"]-.15*K);NW=round(math.pi*.54*(a_+(yb_-yf_)/2)/DW)
def pat(co,c):
    x,y,z=co;sx=1 if c[0]>=0 else -1;a,yf,yb=tab(rows,min(z,p["arm"]));v=z
    if z>p["arm"]-.03*K:q_=min(1,math.hypot(x/a,(y-(yf+yb)/2)/((yb-yf)/2)));v=p["arm"]-.03*K+math.hypot(z-p["arm"]+.03*K,(1-q_)*(a+(yb-yf)/2)/2)      # over the shoulder the pattern follows the length of the cloth
    return sx*math.atan2(abs(x)/a,-(y-(yf+yb)/2)/((yb-yf)/2))/math.pi*NW*DW,v
pattern(coat,pat)
for o in hang:nopair(o);weights(o,*ksrc,hang_fn,it=10);pattern(o,lambda co,c:(0,0))
from mathutils.kdtree import KDTree
kd=KDTree(len(CBASE));[kd.insert(Vector(a_),i) for i,(a_,b_) in enumerate(CBASE)];kd.balance()
def col_fn(q,d):
    """both layers of the tall collar move with the point of the neck seam they stand on, so they can never cross"""
    b_=np.array(CBASE[kd.find(Vector((abs(q[0]),q[1],q[2])))[1]][1]);b_[0]*=1 if q[0]>=0 else -1
    if abs(b_[0])<.004*K:o=nearw(KT,ksrc[1],ksrc,np.array([.004*K,b_[1],b_[2]]));f=lambda n:n[:-2]+{"_l":"_r","_r":"_l"}[n[-2:]] if n[-2:] in("_l","_r") else n;return mix(mix({},o,.5),{f(n):x for n,x in o.items()},.5)
    return nearw(KT,ksrc[1],ksrc,b_)
nopair(ccol);weights(ccol,*ksrc,col_fn,it=0);pattern(ccol,lambda co,c:(0,0));cp0=coat.data.copy();coat=join("Howl Coat",[coat,ccol]+hang)
_a=coat.data.attributes.new("slv","INT","FACE");_a.data.foreach_set("value",[int(coat.data.materials[f.material_index].name.endswith("_s")) for f in coat.data.polygons])
under=shirt.copy();under.data=shirt.data.copy();under.name="Howl Shirt under coat";bpy.context.scene.collection.objects.link(under);CTR=BVHTree.FromPolygons([v.co for v in coat.data.vertices],[tuple(q.vertices) for q in coat.data.polygons])
def clear_sides(o,want):
    """at the sides the shirt lies well inside the coat, so it stays inside when the arm moves"""
    me=o.data;KM=BVHTree.FromPolygons([v.co for v in cp0.vertices],[tuple(q.vertices) for q in cp0.polygons]);D_=np.zeros((len(me.vertices),3));CO=np.zeros(len(me.vertices));key={}
    for v in me.vertices:
        key.setdefault(tuple(np.round(v.co,5)),[]).append(v.index);c=v.co;s=1 if c.x>0 else -1
        if abs(c.x)<p["tee"][-1][1]*.62 or not p["waist"]+.05*K<c.z<p["arm"]+.03*K:continue
        n=Vector((s*.9,.45*max(-1,min(1,(c.y-.01*K)/(.09*K))),0)).normalized();h=KM.ray_cast(c-n*.012*K,n,.05*K)
        if h[0] is None:continue
        fr=sstep(.34,.25,sleeve_t(np.array([abs(c.x),c.y,c.z]))[1]) if abs(c.x)>p['tip'][0]*1.02 else 1.
        d=h[3]-.012*K;CO[v.index]=fr*sstep(p['waist']+.05*K,p['waist']+.10*K,c.z)*sstep(-.002*K,.003*K,d);D_[v.index]=-np.array(n)*max(0,want-d)*fr*sstep(p["waist"]+.05*K,p["waist"]+.10*K,c.z)
    ids=list(key.values());gi=np.zeros(len(me.vertices),int)
    for i,l in enumerate(ids):gi[l]=i
    D_=np.c_[D_,CO];G_=np.zeros((len(ids),4));np.add.at(G_,gi,D_);G_/=np.bincount(gi)[:,None];E_=np.unique(np.sort(gi[np.array([e.vertices[:] for e in me.edges])],1),axis=0);dg=np.maximum(np.bincount(E_.ravel(),minlength=len(ids)),1)[:,None]
    for _ in range(6):S_=np.zeros_like(G_);np.add.at(S_,E_[:,0],G_[E_[:,1]]);np.add.at(S_,E_[:,1],G_[E_[:,0]]);G_=.4*G_+.6*S_/dg
    me_=[{o.vertex_groups[g.group].name:g.weight for g in v.groups} for v in me.vertices];nw=[]
    for v in me.vertices:      # what the coat covers moves exactly with the coat
        m_=np.array([abs(v.co.x),v.co.y,v.co.z]);cv=sstep(p['tip'][0]*.95,p['tip'][0]*1.05,m_[0])*sstep(-.11,-.005,cuff_t(m_));xo=np.interp(m_[2],[q[0] for q in p['haori']['xf']],[q[1] for q in p['haori']['xf']]);cv=max(cv,sstep(xo+.004*K,xo+.030*K,m_[0])*sstep(p['waist']+.05*K,p['waist']+.12*K,m_[2])*(m_[0]<p['tip'][0]*1.02));k_=max(cv,min(1,1.25*G_[gi[v.index],3]));nw.append(mix({b:x*(1-k_) for b,x in me_[v.index].items()},nearw(KT,ksrc[1],ksrc,v.co),k_) if k_>.01 else me_[v.index])
    ra=me.attributes.new('rest0','FLOAT_VECTOR','POINT');ra.data.foreach_set('vector',np.array([v.co for v in me.vertices]).ravel())
    for v in me.vertices:v.co=v.co+Vector(G_[gi[v.index],:3])
    for v in me.vertices:      # the sleeve below the coat's short sleeve belongs to the arm alone: nothing of it stays behind at the chest
        q_=np.array(v.co);sg=1 if q_[0]>=0 else -1;m_=q_*np.array([sg,1,1]);k_=sstep(.20,.33,sleeve_t(m_)[1])*sstep(.10,.03,cuff_t(m_)) if tgs(q_) else 0
        if k_>0:nw[v.index]=sleeve_part(m_,sg,nw[v.index],k_)
    setw(o,nw)
    print("CLEAR",round(np.linalg.norm(G_[:,:3],axis=1).max()*1000,1),"mm",flush=True)
def lt_(m):      # the hidden start of the shirt sleeve: just past the coat's edge under the arm, well below the coat everywhere else
    r=m-cen(sleeve_t(m)[1]);r=r/max(np.linalg.norm(r),1e-9);return lerp(p['haori']['under']+(.038 if K==1 else .040),.23 if K==1 else .27,sstep(-.85,-.25,r@v_) if K==1 else sstep(-.70,-.10,r@v_))
tgs=tagger(bp_[0]);clear_sides(under,.016*K);b=bmesh.new();b.from_mesh(under.data);hid=set()      # coat-on version: what the coat always covers is left out
for f in b.faces:      # only the front between the coat edges, the neck and the sleeves below the coat's short sleeves stay
    c=f.calc_center_median();x_=abs(c.x);m_=np.array([x_,c.y,c.z])
    if x_>p['tip'][0]*1.3 and sleeve_t(m_)[1]>.5:continue
    if K<1 and (.070 if c.y>-.03 else p['tip'][0]*1.02)<x_<.116 and .53<c.z<.590:hid.add(f);continue      # start of the sleeve deep in the armpit
    if x_>p['tip'][0]*1.02 and cuff_t(m_)<.05 and min(sleeve_t(np.array([abs(v.co.x),v.co.y,v.co.z]))[1] for v in f.verts)>lt_(m_) and all(tgs(v.co) for v in f.verts):continue
    if x_>p['tip'][0]*1.02 and (tgs(c) or c.z<p['arm']+.02*K):hid.add(f);continue
    if c.z>p["neck"]["zf"]-.02*K and x_<p["tip"][0]*.62:continue
    if c.y<.03*K and x_<np.interp(c.z,[q[0] for q in p['haori']['xf']],[q[1] for q in p['haori']['xf']])+lerp(.050 if K==1 else .055,.050 if K==1 else .036,sstep(p['arm']-.12*K,p['arm']-.04*K,c.z))*K:continue
    if c.z<p["waist"]+.03*K:continue
    hid.add(f)
hid={f for f in hid if all(g in hid for e in f.edges for g in e.link_faces)};print("UNDER",len(hid),"of",len(b.faces),flush=True);bmesh.ops.delete(b,geom=list(hid),context="FACES");b.to_mesh(under.data);b.free();shirt.hide_render=True
def footw(q,d):
    s="_l" if q[0]>0 else "_r";o={b:x for b,x in d.items() if b.endswith(s) and "asi" in b and not b.startswith("j_asi_a")};return o or {"j_asi_d"+s:1.}
[nopair(q) for q in [sock,*shoe]];socks=join("Howl Socks",[sock,mirror(sock)]);weights(socks,cV,cF,cW,footw,it=2)
sh0=join("Howl Shoes",shoe);shoes=join("Howl Shoes",[sh0,mirror(sh0)])
def shoew(q):s="_l" if q[0]>0 else "_r";t=sstep(BN["j_asi_e_l"][1]+.030*K,BN["j_asi_e_l"][1]-.030*K,q[1]);return {"j_asi_d"+s:1-t,"j_asi_e"+s:t}
setw(shoes,[shoew(v.co) for v in shoes.data.vertices])
# tail guide
(ty,td,tl,tr)=p["tail"];C=[np.array(ty)]
for i in range(1,24):t=i/23;C.append(C[-1]+np.array([0,td[1]*(1-.55*t),td[2]-.35*t+.9*max(0,t-.45)])*tl/23)
rr=np.array([tr*(.75+1.3*math.sin(math.pi*min(1,.12+.8*x))**1.2) for x in np.linspace(0,1,24)]);rr[-1]=tr*.4;C=np.array(C);g=[];T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True)
for c,t,r in zip(C,T,rr):w=np.cross(t,(1,0,0));w/=np.linalg.norm(w);g.append([c+r*(np.array([1,0,0])*math.cos(a)+w*math.sin(a)) for a in np.arange(14)*2*math.pi/14])
x=M();x.grid(np.array(g),"fx_tail",closed=True);x.add([*g[-1],C[-1]+T[-1]*tr*.5],[(i,(i+1)%14,14) for i in range(14)],"fx_tail");tail=x.weld().obj("Tail guide");rigid(tail,"j_kosi")
ear=build_earrings();rigid(ear,'j_kao');O=[shirt,under,pants,coat,socks,shoes,pend,ear]
for o in O:
    for sl_ in o.material_slots:
        if sl_.material and sl_.material.name.endswith("_s"):sl_.material=mat(sl_.material.name[5:-2])
for o in(shirt,pants,coat):o.data.set_sharp_from_angle(angle=R(55))
for o in O+[tail]:o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
tot=0
for o in O:me=o.data;me.calc_loop_triangles();tot+=len(me.loop_triangles);print(f"TRIS {who} {o.name}: {len(me.loop_triangles)} unweighted {sum(len(v.groups)==0 for v in me.vertices)}")
print("TRIS",who,"all",tot)
ZV=max(z for z,x in p['xf'] if x==0)
for n in("Body","Body feet"):       # hide skin that can never be seen: hands, lower forearm, neck and the V stay
    ob=D[n];me=ob.data;gn=[g.name for g in ob.vertex_groups];am=np.zeros(len(me.vertices));tt=np.zeros(len(me.vertices))
    for v in me.vertices:
        s=sum(g.weight for g in v.groups) or 1;am[v.index]=sum(g.weight for g in v.groups if any(t in gn[g.group] for t in ARMB))/s
        if am[v.index]>.3:tt[v.index]=sleeve_t(np.array([abs(v.co.x),v.co.y,v.co.z]))[1]
    b=bmesh.new();b.from_mesh(me);bl=[i for i,m in enumerate(me.materials) if "black" in m.name];kill=[]
    for f in b.faces:
        zz=[v.co.z for v in f.verts];i=[v.index for v in f.verts];c=f.calc_center_median()
        if f.material_index in bl:kill.append(f);continue
        if min(am[i])>.3 and max(tt[i])>p["tee_sleeve"][0]+.01:continue
        if min(zz)>p["neck"]["zf"]-.030*K and max(abs(v.co.x) for v in f.verts)<p["neck"]["a"]*1.45 and max(am[i])<.6:continue
        if c.y<0 and max(zz)>ZV-.02*K and abs(c.x)<np.interp(c.z,[q[0] for q in p["xf"]],[q[1] for q in p["xf"]])+.055*K and max(am[i])<.6:continue
        kill.append(f)
    bmesh.ops.delete(b,geom=kill,context="FACES");b.to_mesh(me);b.free();ob.parent=A
    if not ob.modifiers:ob.modifiers.new("Armature","ARMATURE").object=A
for n in("Face","Hair","Kitty Ears"):
    o=D[n]
    if not o.vertex_groups.get("j_kao"):g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE")
    o.parent=A
    if not any(m.type=="ARMATURE" for m in o.modifiers):o.modifiers.new("Armature","ARMATURE").object=A
A.hide_render=True;A.hide_set(True);nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(W),f"Howl v5 - {nm}.blend"),compress=True);print("DONE",who)
