wsrc=lambda o:(np.array([v.co for v in o.data.vertices]),[tuple(q.vertices) for q in o.data.polygons],[{o.vertex_groups[g.group].name:g.weight for g in v.groups} for v in o.data.vertices])
ENV=lambda k,d:float(os.environ.get(k,d))
def skirt(q,R_):
    """weights like the game's coats: hip at the waist, skirt bones below it"""
    x,y,z=q;a,yf,yb=tab(R_,z);an=math.degrees(math.atan2(abs(x)/a,-(y-(yf+yb)/2)/((yb-yf)/2)));f=sstep(94,54,an) if an<94 else 0.;b=sstep(98,138,an);s_=max(0.,1-f-b);w0=p["waist"]
    kt=.030*K;k=sstep(w0+kt,w0-(ENV("KF",.24 if who=="lalafell" else .165) if y<0 else .15)*K,z) if z<w0+kt else 0.;o={"j_kosi":1-k};L=sstep(-.02*K,.02*K,x)
    for n,w in(("f",f),("s",s_),("b",b)):
        zb,zc=BN[f"j_sk_{n}_b_l"][2],BN[f"j_sk_{n}_c_l"][2];r=min(.07*K,(zb-zc)*.55);u=sstep(zb+r,zb-r,z);v=sstep(zc+r,zc-r,z)
        for c,t in(("a",1-u),("b",u*(1-v)),("c",u*v)):
            for sd,h in(("_l",L),("_r",1-L)):
                g=k*w*t*h
                if g>1e-3:o[f"j_sk_{n}_{c}{sd}"]=o.get(f"j_sk_{n}_{c}{sd}",0)+g
    return o
ARMT=BVHTree.FromPolygons([tuple(x) for x in ARM.P],ARM.F)
def armw(q):
    l,_,i,_=ARMT.find_nearest(Vector(q));f=ARM.F[i];w=bary(sV[list(f)],np.array(l));d={}
    for k,x in zip(f,w):
        for b,y in sW[k].items():d[b]=d.get(b,0)+x*y
    return d
def nearw(T_,F_,src,q):
    """weights of a finished piece at the point nearest to q"""
    l,_,i,_=T_.find_nearest(Vector(q));f=F_[i];w=bary(src[0][list(f)],np.array(l));d={}
    for k,x in zip(f,w):
        for b,y in src[2][k].items():d[b]=d.get(b,0)+x*y
    return d
def rho(q,R_):
    a,yf,yb=tab(R_,q[2]);return (abs(q[0])/a)**(2/SE)+(abs(q[1]-(yf+yb)/2)/((yb-yf)/2))**(2/SE)
def mix(o,d,k):
    for b,x in d.items():o[b]=o.get(b,0)+x*k
    return o
def tagger(o):
    """sleeve or body panel: read from the sleeve material the pattern was built with"""
    from mathutils.kdtree import KDTree
    me=o.data;P_=[];S_=[]
    for q in me.polygons:
        n=me.materials[q.material_index].name
        if n.endswith("lining") or n.endswith("shirt2"):continue
        for i in q.vertices:P_.append(me.vertices[i].co);S_.append(n.endswith("_s"))
    kd=KDTree(len(P_));[kd.insert(c,i) for i,c in enumerate(P_)];kd.balance();return lambda q:S_[kd.find(Vector(q))[1]]
def jacket_fn(R_,fore,lag,tsrc,psrc,tag):
    """chest and back move exactly like the tee below, the skirt part mostly like the trousers below it, the rest hangs on the game's skirt bones"""
    tF=[f for f in tsrc[1] if max(rho(tsrc[0][i],p["tee"]) for i in f)<1.4 or min(tsrc[0][i][2] for i in f)>p["arm"]];TT=BVHTree.FromPolygons([tuple(x) for x in tsrc[0]],tF);PT=BVHTree.FromPolygons([tuple(x) for x in psrc[0]],psrc[1])
    th0=ENV("TH",p.get("ride_haori",p["ride"][0])) if R_ is p["haori"]["rows"] else ENV("TS",p["ride"][0])
    def fn(q,d):
        q=np.array(q);sg=1 if q[0]>=0 else -1;m=q*np.array([sg,1,1]);r,t=sleeve_t(m);slv=tag(q);torso=not slv and q[2]<p["arm"];wt=p["waist"]
        d=nearw(TT,tF,tsrc,q)
        if q[2]<p["arm"]-.07*K:          # below the armpit the panel never follows the arm
            c=sum(x for b,x in d.items() if any(k in b for k in ARMB));k=sstep(p["arm"]-.07*K,p["arm"]-.16*K,q[2]);d={b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in d.items()};d["j_sebo_b"]=d.get("j_sebo_b",0)+c*k
        if torso:
            h=sstep(wt+ENV('HA',0. if who=='lalafell' else .035)*K,wt-ENV('HB',.13 if who=='lalafell' else .03)*K,q[2])
            if h>0:
                an=math.degrees(math.atan2(abs(q[0])/tab(R_,q[2])[0],-q[1]/.17/K));r0,r1=ENV("R0",p["ride"][3]),ENV("R1",p["ride"][4]);th=th0*sstep(wt-r0*K,wt-r1*K,q[2])*sstep(125,88,an)*sstep(ENV('FA',.010)*K,ENV('FB',.045)*K,abs(q[0]));o={};lp=ENV("LP",p.get("lap",0));mix(o,skirt(q,R_),1-th);mix(o,{"j_asi_a"+("_l" if sg>0 else "_r"):1},th*(1-lp));mix(o,nearw(PT,psrc[1],psrc,q),th*lp)
                d=mix({b:x*(1-h) for b,x in d.items()},o,h)
            return d
        w=sstep(.10,.24,t)*sstep(p["tip"][0]*.98,p["tip"][0]*1.12,m[0])
        if slv:w=max(w,sstep(p["arm"]+.01*K,p["arm"]-.07*K,q[2])*sstep(.13,.30,t))
        if not slv:w*=sstep(p["arm"]-.02*K,p["arm"]+.05*K,q[2])
        if w>0:
            c=cen(t);u=m-c;n=np.linalg.norm(u);a=armw(c+u/max(n,1e-6)*.045*K)
            if sg<0:a={(b[:-2]+{"_l":"_r","_r":"_l"}[b[-2:]] if b[-2:] in("_l","_r") else b):x for b,x in a.items()}
            sd="_l" if sg>0 else "_r";o={}
            for b,x in a.items():
                if any(k in b for k in("ude_b","hhiji","te_","hte")):mix(o,{b:fore,"j_ude_a"+sd:1-fore},x)
                else:mix(o,{b:1},x)
            lo=lag*sstep(.02*K,-.09*K,float(u@v_));o={b:x*(1-lo) for b,x in o.items()};mix(o,{"j_sebo_c":.6,"j_sebo_b":.4},lo);d=mix({b:x*(1-w) for b,x in d.items()},o,w)
        return d
    return fn
def tee_fn(q,d):
    if rho(q,p["tee"])<1.45 and q[2]<p["arm"]:      # side panels stay with the chest when the arm moves
        c=sum(x for b,x in d.items() if any(k in b for k in ARMB));k=sstep(p["arm"]-.01*K,p["arm"]-.10*K,q[2]);d={b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in d.items()};d["j_sebo_c"]=d.get("j_sebo_c",0)+c*k*.5;d["j_sebo_b"]=d.get("j_sebo_b",0)+c*k*.5
    o={b:x for b,x in d.items() if "asi" not in b};a=1-sum(o.values());o["j_kosi"]=o.get("j_kosi",0)+max(a,0);return o
def pants_fn(q,d):
    """hip to thigh from the body; the wide leg bends gently over a long stretch around the knee"""
    q=np.array(q);sd="_l" if q[0]>0 else "_r";leg_=sum(x for b,x in d.items() if "asi" in b);cr=p["crotch"];z=q[2]
    g=sstep(p["waist"]-.03*K,cr-.03*K,z+(.05*K*sstep(-.02*K,.09*K,q[1])));g=min(1,.5*g+.5*max(g,leg_)) if z>cr else 1.
    if z>cr-.02*K:g=g*(1-ENV("PG",p["ride"][2])*sstep(cr,cr+.12*K,z)*sstep(.05*K,-.03*K,q[1]))
    kz=JB[2]+ENV('KS',0.)*K*sstep(0,.09*K,q[1]);kn=sstep(kz+ENV("KA",.075)*K,kz-ENV("KB",.095)*K,z)*ENV("KN",p["knee"]);L=sstep(-.030*K,.030*K,q[0]) if z>cr-.03*K else float(q[0]>0);o={"j_kosi":1-g}
    for s_,h in(("_l",L),("_r",1-L)):
        if h>0:o["j_asi_a"+s_]=g*h*(1-kn);cs=lerp(.5,ENV("CS",1.),sstep(JB[2]+.01*K,p["sock"][1]+.02*K,z));o["j_asi_b"+s_]=g*h*kn*(1-cs);o["j_asi_c"+s_]=g*h*kn*cs      # at the hem the leg moves exactly with the calf and sock
    return o
JB=BN["j_asi_b_l"]
def rigid(o,b):setw(o,[{b:1.}]*len(o.data.vertices))
def mirror(o):
    r=o.copy();r.data=o.data.copy();bpy.context.scene.collection.objects.link(r);r.data.transform(Matrix.Scale(-1,4,(1,0,0)));r.data.flip_normals();return r
def nopair(o):
    a=o.data.attributes.get('pair')
    if a:o.data.attributes.remove(a)
    return o
def finish(name,parts,fn,it):
    """main cloth gets transferred weights, everything sewn on follows the cloth exactly"""
    weights(parts[0],cV,cF,cW,fn,it=it);src=wsrc(parts[0])
    for q in parts:nopair(q)
    for q in parts[1:]:
        f=src[1]
        if q.name.startswith("roll"):tg=tagger(parts[0]);ok=np.array([sleeve_t(v*np.array([np.sign(v[0]) or 1,1,1]))[1]>.42 and tg(v) for v in src[0]]);f=[g for g in f if ok[list(g)].all()]
        weights(q,src[0],f,src[2],None,it=0)
    return join(name,parts)
tp,TSf,_=build_tee();print("STEP tee",flush=True)
pp,PSf,_=build_pants();print("STEP trousers",flush=True)
hp_,HSf,_=build_haori(TSf);print("STEP haori",flush=True)
sp_,SSf,_=build_shirt(TSf);print("STEP shirt",flush=True)
sock,shoe,SHf,SKf=build_shoes();print("STEP shoes",flush=True)
pend=build_pendant(TSf);print("STEP pendant",flush=True)
tee=finish("Fox Tee",tp,tee_fn,6);pants=finish("Fox Trousers",pp,pants_fn,3)
weights(pend,*wsrc(tee),None,it=2)
tsrc,psrc=wsrc(tee),wsrc(pants)
haori=finish("Fox Haori",hp_,jacket_fn(p["haori"]["rows"],ENV("FORE",.60),ENV("LAG",.25),tsrc,psrc,tagger(hp_[0])),int(ENV("IT",36)))
shirt=finish("Fox Shirt",sp_,jacket_fn(p["shirt"]["rows"],1.,.0,tsrc,psrc,tagger(sp_[0])),int(ENV("IT",36)))
# tee worn under a jacket: the armpit patch that no opening can show is left out. the whole tee stays for a tee-only option
full=tee.copy();full.data=tee.data.copy();full.name="Fox Tee full";bpy.context.scene.collection.objects.link(full)
def hid(c):
    m=np.array([abs(c[0]),c[1],c[2]]);a,yf,yb=tab(p["tee"],min(m[2],p["arm"]));e=min(sleeve_t(m)[1],9)
    if m[0]>p["tip"][0]*(1.04 if who=="lalafell" else 1.0) and m[2]>p["arm"]-.45*K and (who=="lalafell" or (e>.23 and rho(m,p["tee"])>1.3)):return True      # the end of the tee sleeve never shows below a jacket
    return p["arm"]-(.20 if who=="lalafell" else .15)*K<m[2]<p["arm"]+.085*K and m[0]>a*(.84 if who=="lalafell" else .70) and e<p["tee_sleeve"][0]-.05
b=bmesh.new();b.from_mesh(tee.data);n0=len(b.faces);bmesh.ops.delete(b,geom=[f for f in b.faces if hid(f.calc_center_median())],context="FACES");print("TEE cut",n0,len(b.faces));b.to_mesh(tee.data);b.free()
def footw(q,d):
    s="_l" if q[0]>0 else "_r";o={b:x for b,x in d.items() if b.endswith(s) and "asi" in b and not b.startswith("j_asi_a")};return o or {"j_asi_d"+s:1.}
[nopair(q) for q in [sock,*shoe]];socks=join("Fox Socks",[sock,mirror(sock)]);weights(socks,cV,cF,cW,footw,it=2)
sh0=join("Fox Shoes",shoe);shoes=join("Fox Shoes",[sh0,mirror(sh0)])
def shoew(q,d):
    """stiff shoe: foot bone, soft bend at the toes, sole and upper always move together"""
    s="_l" if q[0]>0 else "_r";t=sstep(BN["j_asi_e_l"][1]+.030*K,BN["j_asi_e_l"][1]-.030*K,q[1]);return {"j_asi_d"+s:1-t,"j_asi_e"+s:t}
setw(shoes,[shoew(v.co,None) for v in shoes.data.vertices])
# tail guide: only shows where a tail comes out, never part of the outfit
(ty,td,tl,tr)=p["tail"];C=[np.array(ty)]
for i in range(1,24):t=i/23;C.append(C[-1]+np.array([0,td[1]*(1-.55*t),td[2]-.35*t+.9*max(0,t-.45)])*tl/23)
rr=np.array([tr*(.75+1.3*math.sin(math.pi*min(1,.12+.8*x))**1.2) for x in np.linspace(0,1,24)]);rr[-1]=tr*.4;tail=tube(C,1,"fx_tail",n=10);co=np.array([v.co for v in tail.data.vertices]);C=np.array(C)
for v in tail.data.vertices:
    c=np.array(v.co);i=int(np.argmin(((C-c)**2).sum(1)*0+abs(np.linalg.norm(C-c,axis=1)-1)));i=int(np.argmin(np.linalg.norm(C-c,axis=1)));pass
bpy.data.objects.remove(tail)
g=[];T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True)
for c,t,r in zip(C,T,rr):w=np.cross(t,(1,0,0));w/=np.linalg.norm(w);g.append([c+r*(np.array([1,0,0])*math.cos(a)+w*math.sin(a)) for a in np.arange(14)*2*math.pi/14])
x=M();x.grid(np.array(g),"fx_tail",closed=True);x.add([*g[-1],C[-1]+T[-1]*tr*.5],[(i,(i+1)%14,14) for i in range(14)],"fx_tail");tail=x.weld().obj("Tail guide");rigid(tail,"j_kosi")
O=[tee,pants,haori,shirt,socks,shoes,pend]
for o in(haori,shirt):      # remember which faces are sleeve (used when the pattern is painted)
    t_=tagger(o);at=o.data.attributes.new("slv","INT","FACE");at.data.foreach_set("value",[int(o.data.materials[q.material_index].name.endswith("_s") or ((o.data.materials[q.material_index].name.endswith("lining") or o.data.materials[q.material_index].name.endswith("shirt2")) and t_(q.center))) for q in o.data.polygons])
for o in O:
    for sl_ in o.material_slots:
        if sl_.material and sl_.material.name.endswith("_s"):sl_.material=mat(sl_.material.name[5:-2])
for o in(haori,shirt,tee,full,pants):o.data.set_sharp_from_angle(angle=R(52))      # crisp hems and edges
for o in O+[tail,full]:o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
N_={}
for o in O:me=o.data;me.calc_loop_triangles();N_[o.name]=len(me.loop_triangles);print(f"TRIS {who} {o.name}: {N_[o.name]} unweighted {sum(len(v.groups)==0 for v in me.vertices)}")
base=sum(v for k,v in N_.items() if k not in("Fox Haori","Fox Shirt"));print("TRIS",who,"with haori",base+N_["Fox Haori"],"with shirt",base+N_["Fox Shirt"])
# hide the skin that can never be seen
skn=0
for n in("Body","Body feet"):
    ob=D[n];me=ob.data;gn=[g.name for g in ob.vertex_groups];am=np.zeros(len(me.vertices));tt=np.zeros(len(me.vertices))
    for v in me.vertices:
        s=sum(g.weight for g in v.groups) or 1;am[v.index]=sum(g.weight for g in v.groups if any(t in gn[g.group] for t in ARMB))/s
        if am[v.index]>.3:tt[v.index]=sleeve_t(np.abs(np.array(v.co))*np.array([1,0,1])+np.array([0,v.co.y,0]))[1]
    b=bmesh.new();b.from_mesh(me);bl=[i for i,m in enumerate(me.materials) if "black" in m.name];kill=[]
    for f in b.faces:
        zz=[v.co.z for v in f.verts];i=[v.index for v in f.verts]
        if f.material_index in bl:kill.append(f);continue
        if min(am[i])>.3 and max(tt[i])>p["tee_sleeve"][0]-.17:continue
        if min(zz)>p["neck"]["zf"]-.030*K and max(abs(v.co.x) for v in f.verts)<p["neck"]["a"]*1.15:continue
        zk=min(JB[2]+.03*K,p["hem"]+.15*K)
        if max(zz)<zk and min(zz)>p["sock"][1]-.030*K and max(am[i])<.1:continue
        kill.append(f)
    bmesh.ops.delete(b,geom=kill,context="FACES");b.to_mesh(me);b.free();ob.parent=A;me.calc_loop_triangles();skn+=len(me.loop_triangles)
    if not ob.modifiers:ob.modifiers.new("Armature","ARMATURE").object=A
print("TRIS",who,"visible skin kept",skn)
for n in("Face","Hair","Kitty Ears"):
    o=D[n]
    if not o.vertex_groups.get("j_kao"):g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE")
    o.parent=A
    if not any(m.type=="ARMATURE" for m in o.modifiers):o.modifiers.new("Armature","ARMATURE").object=A
for nm_,L_ in(("Shared base",[tee,pants,socks,shoes,pend]),("Layer A - haori",[haori]),("Layer B - shirt",[shirt]),("Tee without a layer",[full]),("Guide",[tail])):
    col=bpy.data.collections.new(nm_);bpy.context.scene.collection.children.link(col)
    for o in L_:
        for c in list(o.users_collection):c.objects.unlink(o)
        col.objects.link(o)
full.hide_render=True;full.hide_set(True);shirt.hide_render=True;shirt.hide_set(True);A.hide_render=True;A.hide_set(True);nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];out_=os.environ.get("OUTB") or os.path.join(os.path.dirname(W),f"Grunge Flannel v1 - {nm}.blend");bpy.ops.wm.save_as_mainfile(filepath=out_,compress=True);print("DONE",who)
