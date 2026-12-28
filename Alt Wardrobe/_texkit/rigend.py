# shared end of every rig script: tail guide, armature, hidden skin, save. needs O, NAME, keepskin(face centre), and the kit's names
(ty,td,tl,tr)=p["tail"];C=[np.array(ty)]
for i in range(1,24):t=i/23;C.append(C[-1]+np.array([0,td[1]*(1-.55*t),td[2]-.35*t+.9*max(0,t-.45)])*tl/23)
rr=np.array([tr*(.75+1.3*math.sin(math.pi*min(1,.12+.8*x))**1.2) for x in np.linspace(0,1,24)]);rr[-1]=tr*.4;C=np.array(C);g=[];T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True)
for c,t,r in zip(C,T,rr):w=np.cross(t,(1,0,0));w/=np.linalg.norm(w);g.append([c+r*(np.array([1,0,0])*math.cos(a)+w*math.sin(a)) for a in np.arange(14)*2*math.pi/14])
x=M();x.grid(np.array(g),"fx_tail",closed=True);x.add([*g[-1],C[-1]+T[-1]*tr*.5],[(i,(i+1)%14,14) for i in range(14)],"fx_tail");tail=x.weld().obj("Tail guide");rigid(tail,"j_kosi")
for o in O:
    for sl_ in o.material_slots:
        if sl_.material and sl_.material.name.endswith("_s"):sl_.material=mat(sl_.material.name[5:-2])
for o in O+[tail]:o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
tot=0
for o in O:me=o.data;me.calc_loop_triangles();tot+=len(me.loop_triangles);print(f"TRIS {who} {o.name}: {len(me.loop_triangles)} unweighted {sum(len(v.groups)==0 for v in me.vertices)}")
print("TRIS",who,"all",tot)
for n in("Body","Body feet"):
    ob=D[n];me=ob.data;b=bmesh.new();b.from_mesh(me);bmesh.ops.delete(b,geom=[f for f in b.faces if not keepskin(f.calc_center_median())],context="FACES");b.to_mesh(me);b.free();ob.parent=A
    if not ob.modifiers:ob.modifiers.new("Armature","ARMATURE").object=A
for n in("Face","Hair","Kitty Ears"):
    o=D[n]
    if not o.vertex_groups.get("j_kao"):g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE")
    o.parent=A
    if not any(m.type=="ARMATURE" for m in o.modifiers):o.modifiers.new("Armature","ARMATURE").object=A
A.hide_render=True;A.hide_set(True);nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(W),f"{NAME} - {nm}.blend"),compress=True);print("DONE",who)
