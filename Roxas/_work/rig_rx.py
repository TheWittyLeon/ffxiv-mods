sh_,SHs,_=build_shoes2();print('STEP shoes',flush=True)
pp,PSf,_=build_two(SHs);print("STEP trousers",flush=True)
tp,TSf,_=build_top(PSf);print("STEP top",flush=True)
jp,JSf,_=build_jacket(merge(TSf),TSf);print("STEP jacket",flush=True)
wb_,rg=build_hand();print("STEP small",flush=True)
pants=finish("Roxas Trousers",pp,pants_fn,3);psrc=wsrc(pants);PT_=BVHTree.FromPolygons([tuple(x) for x in psrc[0]],psrc[1])
def top_fn(q,d):
    d=tee_fn(q,d);w0=p["waist"];h=sstep(w0+(.035 if K==1 else .080)*K,w0-(.030 if K==1 else 0)*K,q[2])
    return mix({b:x*(1-h) for b,x in d.items()},nearw(PT_,psrc[1],psrc,q),h) if h>0 else d
top=finish("Roxas Top",tp,top_fn,6);tsrc=wsrc(top)
def calm_arm(o,Q,it=60,rad=.150):
    """round the lower armhole the change from chest to arm is spread wider: the checker strip and the cloth under the arm stretch evenly"""
    V=np.array([v.co for v in o.data.vertices]);gn=[g.name for g in o.vertex_groups];W_=np.zeros((len(V),len(gn)))
    for v in o.data.vertices:
        for g in v.groups:W_[v.index,g.group]=g.weight
    pr=np.arange(len(V),dtype=np.int32);a=o.data.attributes.get("pair")
    if a:a.data.foreach_get("value",pr)
    E=np.unique(np.sort(pr[np.array([e.vertices for e in o.data.edges])],1),axis=0);E=E[E[:,0]!=E[:,1]];dg=np.zeros(len(V));np.add.at(dg,E.ravel(),1);C=Q[Q[:,2]<p["arm"]+(.075 if K==1 else .035)*K];C=np.vstack([C,[C[0]*.5+C[-1]*.5-np.array([0,0,.02*K])]]);A=V*np.array([1,1,1]);A[:,0]=abs(A[:,0]);d=np.min([np.linalg.norm(A-c,axis=1) for c in C],0);k=.62*np.clip(1-(d/(rad*K**.85))**2,0,1)[:,None];t_=np.clip((A[:,0]-p['neck']['a']*1.45)/(p['tip'][0]*1.0-p['neck']['a']*1.45),0,1);t_=np.where(V[:,2]>p['arm']+.02*K,t_,1);k=k*t_[:,None]*(1 if K==1 else np.clip((p['arm']+.115*K-V[:,2])/(.05*K),0,1)[:,None])
    for _ in range(it):
        s=np.zeros_like(W_);np.add.at(s,E[:,0],W_[E[:,1]]);np.add.at(s,E[:,1],W_[E[:,0]]);W_=W_*(1-k)+k*s/np.maximum(dg,1)[:,None]
    W_=W_[pr];setw(o,[{gn[j]:r[j] for j in np.nonzero(r>1e-4)[0]} for r in W_]);print("CALM",int((k>0).sum()))
_w0=weights
def weights(o,*a,**k):      # finish() weights the jacket cloth first, everything sewn on copies it afterwards
    _w0(o,*a,**k)
    if o is jp[0]:calm_arm(o,CURV["armhole"])
jack=finish("Roxas Jacket",jp,jacket_fn(p["haori"]["rows"],1.,.0,tsrc,psrc,tagger(jp[0])),8)
weights=_w0
def trimmed(o,name,drop):
    n=o.copy();n.data=o.data.copy();n.name=name;bpy.context.scene.collection.objects.link(n);b=bmesh.new();b.from_mesh(n.data);bmesh.ops.delete(b,geom=[f for f in b.faces if drop(f.calc_center_median())],context="FACES");b.to_mesh(n.data);b.free();return n
def hid(c):      # what the jacket always covers
    x_=abs(c.x);z0=p["haori"]["rows"][0][0]
    if c.z<z0+.040*K:return False
    if c.z>p["neck"]["zf"]-.02*K and x_<p["tip"][0]*.62:return False
    if K<1 and c.z>p['arm']-.075*K and x_>.080:return True      # front of the armpit
    return not (c.y<.01*K and x_<np.interp(c.z,[r[0] for r in p["haori"]["xf"]],[r[1] for r in p["haori"]["xf"]])+(.040 if K==1 else .058+.050*sstep(-.012,-.045,c.y))*K)
utop=trimmed(top,"Roxas Top under jacket",hid)
for o in[wb_]+[r for r,_ in rg]+sh_:nopair(o)
rigid(wb_,"j_te_l");setw(wb_,[{"j_te_l":.35,"j_ude_b_l":.65}]*len(wb_.data.vertices))
for o,b in rg:rigid(o,b)
band=join("Roxas Wristband",[wb_]);rings=join("Roxas Rings",[r for r,_ in rg]);b0=join("Roxas Shoes",sh_);shoes=join("Roxas Shoes",[b0,mirror(b0)])
def shoew(q,d):
    s="_l" if q[0]>0 else "_r";za=BN["j_asi_d_l"][2];k=sstep(za-.005*K,za+.080*K,q[2]);t=sstep(BN["j_asi_e_l"][1]+.030*K,BN["j_asi_e_l"][1]-.030*K,q[1])*(1-k);return {"j_asi_c"+s:k,"j_asi_d"+s:1-k-t,"j_asi_e"+s:t}
setw(shoes,[shoew(v.co,None) for v in shoes.data.vertices])
O=[top,utop,pants,jack,band,rings,shoes];top.hide_render=True
for o in(top,utop,pants,jack):o.data.set_sharp_from_angle(angle=R(55))
def soft_arm(o,mats):      # the cloth folded under the arm at rest is smooth when the arm goes up: no hard edges there
    me=o.data;mn=[m.name.split("neku_")[-1] in mats for m in me.materials];ec={}
    for q in me.polygons:
        for k in q.edge_keys:ec.setdefault(k,[]).append(mn[q.material_index])
    a=me.attributes.get("sharp_edge");n=0;ro=list(range(len(me.vertices)))      # only the cloth itself, not what is sewn on: those edges stay crisp all along
    def fi(i):
        while ro[i]!=i:ro[i]=ro[ro[i]];i=ro[i]
        return i
    for e in me.edges:ro[fi(e.vertices[0])]=fi(e.vertices[1])
    rt=np.array([fi(i) for i in range(len(ro))]);main=np.bincount(rt).argmax()
    for e in me.edges:
        c=(me.vertices[e.vertices[0]].co+me.vertices[e.vertices[1]].co)/2
        if a and a.data[e.index].value and rt[e.vertices[0]]==main and all(ec.get(e.key,[False])) and abs(c.x)>p["tip"][0]*.55 and p["arm"]-.30*K<c.z<p["arm"]+.12*K:a.data[e.index].value=False;n+=1
    print("SOFT",n)
soft_arm(jack,("rx_white","rx_white_s"))
NAME="Roxas v8"
def keepskin(c):
    x_=abs(c.x)
    if x_>p["tip"][0]*1.02 and c.z<p["tip"][2]:r_,t_=sleeve_t(np.array([x_,c.y,c.z]));return t_>(.255 if K==1 else .245) and (r_<.095*K or x_>wr[0]-.02*K)
    return c.z>p["neck"]["zf"]-.035*K and x_<p["neck"]["a"]*1.35
exec(open(r"E:\custom14mods\Alt Wardrobe\_texkit\rigend.py",encoding="utf8").read())
