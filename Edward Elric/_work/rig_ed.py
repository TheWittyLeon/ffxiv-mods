def sleeve_part(m,sg,d,w):
    c=cen(sleeve_t(m)[1]);u=m-c;a=armw(c+u/max(np.linalg.norm(u),1e-6)*.045*K)
    if sg<0:a={(b[:-2]+{"_l":"_r","_r":"_l"}[b[-2:]] if b[-2:] in("_l","_r") else b):x for b,x in a.items()}
    return mix({b:x*(1-w) for b,x in d.items()},a,w)
def shirt_fn(tag):
    def fn(q,d):
        q=np.array(q);d=tee_fn(q,d);sg=1 if q[0]>=0 else -1;m=q*np.array([sg,1,1]);r,t=sleeve_t(m);w=sstep(.10,.24,t)*sstep(p["tip"][0]*.98,p["tip"][0]*1.12,m[0])
        if tag(q):w=max(w,sstep(p["arm"]+.01*K,p["arm"]-.07*K,q[2])*sstep(.13,.30,t))
        else:w*=sstep(p["arm"]-.02*K,p["arm"]+.05*K,q[2])
        return sleeve_part(m,sg,d,w) if w>0 else d
    return fn
# ---- build
tp,TSf,_=build_tee();print("STEP top",flush=True)
pp,PSf,_=build_pants();print("STEP trousers",flush=True)
jp,JSf,_=build_jacket(TSf);print("STEP jacket",flush=True)
U=merge(TSf,JSf);cp_,KSf,_=build_coat(U,JSf);print("STEP coat",flush=True)
bl=build_belt(PSf);print("STEP belt",flush=True)
gl,cuffs=build_gloves();bo,_=build_boots(PSf);print("STEP boots",flush=True)
top=finish("Edward Top",tp,shirt_fn(tagger(tp[0])) if False else tee_fn,6);pants=finish("Edward Trousers",pp,pants_fn,3);p["tee"]=p["jacket"]["rows"]
jack=finish("Edward Jacket",jp,shirt_fn(tagger(jp[0])),14);tsrc,psrc=wsrc(jack),wsrc(pants)
coat=finish("Edward Coat",cp_,jacket_fn(p["haori"]["rows"],1.,.0,tsrc,psrc,tagger(cp_[0])),12)
under=jack.copy();under.data=jack.data.copy();under.name="Edward Jacket under coat";bpy.context.scene.collection.objects.link(under);b=bmesh.new();b.from_mesh(under.data);kl=[]      # coat-on version: only what the coat leaves visible
for f in b.faces:
    c=f.calc_center_median();x_=abs(c.x);t_=sleeve_t(np.array([x_,c.y,c.z]))
    if c.z>p["neck"]["zf"]-.02*K and x_<p["tip"][0]*.62:continue
    # the sleeve end is left out: only the glove shows inside the red cuff
    if x_<(np.interp(c.z,[r[0] for r in p["haori"]["xf"]],[r[1] for r in p["haori"]["xf"]])+.030*K if c.y<.01*K else p["tip"][0]*.70):continue
    kl.append(f)
bmesh.ops.delete(b,geom=kl,context="FACES");b.to_mesh(under.data);b.free()
utop=top.copy();utop.data=top.data.copy();utop.name="Edward Top under coat";bpy.context.scene.collection.objects.link(utop);b=bmesh.new();b.from_mesh(utop.data);kl=[]      # same for the top: the front between the coat edges, and the neck
for f in b.faces:
    c=f.calc_center_median();x_=abs(c.x)
    if c.z>p["neck"]["zf"]-.02*K and x_<p["tip"][0]*.62:continue
    if c.y<.01*K and x_<np.interp(c.z,[r[0] for r in p["haori"]["xf"]],[r[1] for r in p["haori"]["xf"]])+.030*K:continue
    kl.append(f)
bmesh.ops.delete(b,geom=kl,context="FACES");b.to_mesh(utop.data);b.free()
[nopair(o) for o in bl+[gl]+bo];belt=join("Edward Belt",bl);weights(belt,*psrc,lambda q,d:mix({b:x*.35 for b,x in d.items()},{"j_kosi":1},.65) if q[2]>p["waist"]-p["belt"]*1.2 else d,it=2)
gloves=gl;weights(gloves,cV,cF,cW,None,it=1)
if who=="miqote":
    from tips import tips;tips(gloves,A)      # rounded fingertips
[nopair(o) for o in cuffs];cf=join("cuffs",cuffs);cf=join("cuffs",[cf,mirror(cf)]);weights(cf,cV,cF,cW,None,it=1);gloves=join("Edward Gloves",[gloves,cf])
b0=join("Edward Boots",bo);boots=join("Edward Boots",[b0,mirror(b0)])
def bootw(q,d):
    """shaft follows the shin, foot bends softly at the toes"""
    s="_l" if q[0]>0 else "_r";za=BN["j_asi_d_l"][2];k=sstep(za-.010*K,za+.075*K,q[2]);t=sstep(BN["j_asi_e_l"][1]+.030*K,BN["j_asi_e_l"][1]-.030*K,q[1])*(1-k);return {"j_asi_c"+s:k,"j_asi_d"+s:1-k-t,"j_asi_e"+s:t}
setw(boots,[bootw(v.co,None) for v in boots.data.vertices])
# tail guide
(ty,td,tl,tr)=p["tail"];C=[np.array(ty)]
for i in range(1,24):t=i/23;C.append(C[-1]+np.array([0,td[1]*(1-.55*t),td[2]-.35*t+.9*max(0,t-.45)])*tl/23)
rr=np.array([tr*(.75+1.3*math.sin(math.pi*min(1,.12+.8*x))**1.2) for x in np.linspace(0,1,24)]);rr[-1]=tr*.4;C=np.array(C);g=[];T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True)
for c,t,r in zip(C,T,rr):w=np.cross(t,(1,0,0));w/=np.linalg.norm(w);g.append([c+r*(np.array([1,0,0])*math.cos(a)+w*math.sin(a)) for a in np.arange(14)*2*math.pi/14])
x=M();x.grid(np.array(g),"fx_tail",closed=True);x.add([*g[-1],C[-1]+T[-1]*tr*.5],[(i,(i+1)%14,14) for i in range(14)],"fx_tail");tail=x.weld().obj("Tail guide");rigid(tail,"j_kosi")
O=[top,utop,pants,jack,under,coat,belt,gloves,boots]
for o in O:
    for sl_ in o.material_slots:
        if sl_.material and sl_.material.name.endswith("_s"):sl_.material=mat(sl_.material.name[5:-2])
for o in(top,pants,jack,coat):o.data.set_sharp_from_angle(angle=R(55))
for o in O+[tail]:o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
jack.hide_render=top.hide_render=True
tot=0
for o in O:me=o.data;me.calc_loop_triangles();tot+=len(me.loop_triangles);print(f"TRIS {who} {o.name}: {len(me.loop_triangles)} unweighted {sum(len(v.groups)==0 for v in me.vertices)}")
print("TRIS",who,"all",tot)
for n in("Body","Body feet"):       # only the neck can be seen
    ob=D[n];me=ob.data;b=bmesh.new();b.from_mesh(me);bmesh.ops.delete(b,geom=[f for f in b.faces if min(v.co.z for v in f.verts)<p["neck"]["zf"]-.035*K or max(abs(v.co.x) for v in f.verts)>p["neck"]["a"]*1.35],context="FACES");b.to_mesh(me);b.free();ob.parent=A
    if not ob.modifiers:ob.modifiers.new("Armature","ARMATURE").object=A
for n in("Face","Hair","Kitty Ears"):
    o=D[n]
    if not o.vertex_groups.get("j_kao"):g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE")
    o.parent=A
    if not any(m.type=="ARMATURE" for m in o.modifiers):o.modifiers.new("Armature","ARMATURE").object=A
A.hide_render=True;A.hide_set(True);nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(W),f"Edward v5 - {nm}.blend"),compress=True);print("DONE",who)
