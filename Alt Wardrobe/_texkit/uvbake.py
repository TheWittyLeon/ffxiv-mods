"""blender -b "<outfit> - X.blend" -P uvbake.py -- <project _work> <who> : unwraps every piece, bakes soft shading, dumps geometry for paint.py, saves "<outfit> textured - X.blend" """
import sys,os,time,math,collections,bpy,bmesh,numpy as np,mathutils,mathutils.kdtree
PW,who=sys.argv[-2:];sys.path.insert(0,PW);import outfit as C_;t0=time.time()
K={"miqote":1.,"lalafell":.60}[who];D=bpy.data.objects;nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];O_=f"{PW}/tex/{who}";os.makedirs(O_,exist_ok=True)
BN={b.name:np.array(b.head_local) for b in D["Skeleton"].data.bones};AX0,AX1=BN["j_ude_a_l"],BN["j_te_l"];AV=(AX1-AX0)/np.linalg.norm(AX1-AX0);AL=np.linalg.norm(AX1-AX0)
def comps(me):
    par=list(range(len(me.vertices)))
    def f(a):
        while par[a]!=a:par[a]=par[par[a]];a=par[a]
        return a
    for e in me.edges:
        a,b=f(e.vertices[0]),f(e.vertices[1])
        if a!=b:par[a]=b
    return np.array([f(q.vertices[0]) for q in me.polygons])
def only(o):
    for x in bpy.context.view_layer.objects:x.select_set(False)
    o.hide_set(False);o.hide_render=False;o.select_set(True);bpy.context.view_layer.objects.active=o
def gridwalk(me,ix,ef,V):
    """strips, tubes and sleeves: every quad gets a row and a column, so the picture runs straight along the piece. None when it is no grid"""
    S=set(ix)
    if any(len(me.polygons[i].vertices)!=4 for i in ix):return None
    co={};st=ix[0];co[st]=(0,0,0);q=collections.deque([st])      # (i,j,r): corner r of the face is the lower left one
    while q:
        f=q.popleft();i,j,r=co[f];vs=list(me.polygons[f].vertices)
        for s,(di,dj) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
            a,b=vs[(r+s)%4],vs[(r+s+1)%4];o=[x for x in ef.get((min(a,b),max(a,b)),[]) if x!=f and x in S]
            if len(o)!=1 or o[0] in co:continue
            w=list(me.polygons[o[0]].vertices);ia,ib=w.index(a),w.index(b)
            if (ib+1)%4!=ia:return None      # neighbour is turned over
            # the shared edge is side (s+2) of the neighbour, starting at b
            co[o[0]]=(i+di,j+dj,(ib-(s+2))%4);q.append(o[0])
    if len(co)<len(ix) or len({c[:2] for c in co.values()})<len(ix):return None
    I=np.array([[*co[f]] for f in ix]);ln=lambda f,r,s:np.linalg.norm(V[me.polygons[f].vertices[(r+s)%4]]-V[me.polygons[f].vertices[(r+s+1)%4]]);i0,j0=I[:,0].min(),I[:,1].min();ni,nj=np.ptp(I[:,0])+1,np.ptp(I[:,1])+1;A=np.zeros(ni);B=np.zeros(nj);na=np.zeros(ni);nb=np.zeros(nj)
    for f,(i,j,r) in zip(ix,I):A[i-i0]+=ln(f,r,0)+ln(f,r,2);na[i-i0]+=2;B[j-j0]+=ln(f,r,1)+ln(f,r,3);nb[j-j0]+=2
    return I-[i0,j0,0],np.r_[0,np.cumsum(A/np.maximum(na,1))],np.r_[0,np.cumsum(B/np.maximum(nb,1))]
def mids(c,area,z0,z1,n=14):
    """depth of the side line at every height"""
    zs=np.linspace(z0,z1,n);r=[]
    for a in zs:
        q=c[abs(c[:,2]-a)<max(.02*K,(z1-z0)/n)];r.append((q[:,1].min()+q[:,1].max())/2 if len(q) else np.nan)
    r=np.array(r);k=~np.isnan(r);return zs,np.interp(zs,zs[k],r[k])
def unwrap(o,key,size,kind):
    me=o.data;n=len(me.polygons);V=np.array([v.co for v in me.vertices]);C=comps(me);mt=np.array([me.materials[q.material_index].name[5:].split(".")[0] for q in me.polygons]);c=np.array([q.center for q in me.polygons]);nr=np.array([q.normal for q in me.polygons]);ar=np.array([q.area for q in me.polygons]);x,y,z=c.T;lab=np.full(n,-1);dens=np.ones(n)
    u=np.unique(C);A={k:ar[C==k].sum() for k in u};main=max(u,key=lambda k:A[k]) ;INN=set(C_.INNER);inner=np.array([m in INN for m in mt]);ef={}
    for q in me.polygons:
        for e in q.edge_keys:ef.setdefault(e,[]).append(q.index)
    grid={};big=[]
    for k in u:
        ix=np.nonzero(C==k)[0].tolist()
        if len(ix)>=6 and not(k==main and kind in("top","legs","cape")) and not(kind=="boots" and A[k]>.25*A[main]) and kind!="glove":
            g=gridwalk(me,ix,ef,V)
            if g:grid[k]=(ix,*g);continue
        if k==main or A[k]>.10*A[main]:big.append(k)
    for n_,k in enumerate(big):
        m=C==k
        if kind=="top":
            t=((np.stack([abs(x),y,z],1)-AX0)@AV)/AL;d=np.linalg.norm(np.stack([abs(x),y,z],1)-AX0-np.outer(np.clip(t,0,1.2)*AL,AV),axis=1);sl=(t>.16)&(d<.16*max(K,.7)) if k==main and C_.SLEEVES.get(key,True) else np.zeros(n,bool);sl=np.where(inner,sl,np.array([d.value for d in me.attributes['slv'].data])>0) if 'slv' in me.attributes and getattr(C_,'SLEEVESEAM',False) else sl;b=m&~sl;zs,yy=mids(c[b],ar[b],z[b].min(),z[b].max());lab[m]=np.where(sl,4+(x>0)*2+(y>np.interp(np.clip(t,0,1),[0,1],[AX0[1],AX1[1]])),np.where(y>np.interp(z,zs,yy),2,(x>0)*(0 if key in getattr(C_,'FRONTONE',()) else 1)))[m]
        elif kind=="legs":zs,yy=mids(c[m],ar[m],z[m].min(),z[m].max());lab[m]=((x>0)*2+(y>np.interp(z,zs,yy)))[m]
        elif kind=="boots":cx=np.median(abs(x[m]));lab[m]=(abs(x)>cx)[m]*1+2*(x>0)[m]
        elif kind=="glove":
            P=np.stack([abs(x),y,z],1);up=np.cross(AV,[0,1.,0]);up*=np.sign(up[2]);lab[m]=((nr*np.where(x>0,1,-1)[:,None]**0*np.stack([np.where(x>0,1,-1),np.ones(n),np.ones(n)],1))@up>0)[m]*1+2*(x>0)[m]
        else:lab[m]=0
        lab[m]+=100*n_;lab[m&inner]+=10;dens[inner&m]=.5
    for _ in range(6):      # calm single faces along the borders
        new=lab.copy()
        for q in me.polygons:
            if lab[q.index]<0:continue
            c_=collections.Counter(int(lab[j]) for e in q.edge_keys for j in ef[e] if j!=q.index and lab[j]>=0)
            if c_:
                a,b=c_.most_common(1)[0]
                if b>=3 and a!=lab[q.index] and a//10==lab[q.index]//10:new[q.index]=a
        lab[:]=new
    if "pat" in me.uv_layers:      # smooth the pattern so its lines run clean over the shoulders
        pu=np.empty(len(me.loops)*2,np.float32);me.uv_layers["pat"].data.foreach_get("uv",pu);pu=pu.reshape(-1,2).astype(float);lv=np.array([l.vertex_index for l in me.loops]);outm=np.isin(mt,C_.PATTERN)&(C==main);F=np.nonzero(outm)[0];vp=np.zeros((len(V),2));vn=np.zeros(len(V))
        lf=np.repeat(np.arange(n),[len(q.vertices) for q in me.polygons]);k=outm[lf]&(x[lf]>0);np.add.at(vp,lv[k],pu[k]);np.add.at(vn,lv[k],1);vp/=np.maximum(vn,1)[:,None];E=np.array([e for f in F if x[f]>0 for e in me.polygons[f].edge_keys]);E=np.unique(E,axis=0);E=E[(vn[E]>0).all(1)];deg=np.bincount(E.ravel(),minlength=len(V));fc=collections.Counter(e for f in F if x[f]>0 for e in map(tuple,map(sorted,me.polygons[f].edge_keys)));rim=np.zeros(len(V),bool)
        for e,w in fc.items():
            if w==1:rim[list(e)]=True
        for _ in range(C_.PATSMOOTH):
            s=np.zeros_like(vp);np.add.at(s,E[:,0],vp[E[:,1]]);np.add.at(s,E[:,1],vp[E[:,0]]);k2=(deg>1)&~rim;vp[k2]=.4*vp[k2]+.6*s[k2]/deg[k2][:,None]
        pu[k]=vp[lv[k]]
        # other half is the mirror picture
        kd=mathutils.kdtree.KDTree(int((vn>0).sum()));[kd.insert(V[i],int(i)) for i in np.nonzero(vn>0)[0]];kd.balance();k=outm[lf]&(x[lf]<=0);a500=500.001
        for li in np.nonzero(k)[0]:
            j=kd.find(V[lv[li]]*np.array([-1,1,1]))[1];a,b=vp[j]-a500;pu[li]=(-b+a500,-a+a500)
    else:pu=None
    for l in list(me.uv_layers):me.uv_layers.remove(l)
    me.uv_layers.new(name="UVMap");gf=np.zeros(n,bool)
    for g in grid.values():gf[g[0]]=True
    for e in me.edges:
        f=ef.get(tuple(sorted(e.vertices)),[]);e.use_seam=bool(len(f)!=2 or lab[f[0]]!=lab[f[1]])
    small=(lab<0)&~gf;only(o);bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_mode(type="FACE")
    def sel(mask):
        bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table()
        for f in bm.faces:f.select_set(False)
        for f in bm.faces:
            if mask[f.index]:f.select_set(True)
        bmesh.update_edit_mesh(me)
    def folded():
        """parts whose layout lies over itself after unwrapping"""
        bpy.ops.object.mode_set(mode="OBJECT");me.calc_loop_triangles();U=np.empty(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get("uv",U);U=U.reshape(-1,2);bad=0
        for L_ in np.unique(lab[lab>=0]):
            tr=[t for t in me.loop_triangles if lab[t.polygon_index]==L_];Q=np.array([U[list(t.loops)] for t in tr]);sp=max(np.ptp(Q[...,0]),np.ptp(Q[...,1]),1e-9);Q=(Q-Q.min((0,1)))/sp*700;A_=np.abs((Q[:,1,0]-Q[:,0,0])*(Q[:,2,1]-Q[:,0,1])-(Q[:,1,1]-Q[:,0,1])*(Q[:,2,0]-Q[:,0,0]));own={}
            for t,q,a_ in zip(tr,Q.mean(1),A_):
                if a_<1.5:continue
                k_=(int(q[0]),int(q[1]));c_=c[t.polygon_index]
                if k_ in own and np.linalg.norm(own[k_]-c_)>.012:bad+=1
                own[k_]=c_
        bpy.ops.object.mode_set(mode="EDIT");return bad
    if (lab>=0).any():
        for mt_ in("ANGLE_BASED","CONFORMAL","MINIMUM_STRETCH","ANGLE_BASED"):
            sel(lab>=0);bpy.ops.uv.unwrap(method=mt_,margin=.001);nf=folded();print("UNWRAP",who,key,mt_,"folded",nf,flush=True)
            if nf<3:break
    if small.any():sel(small);bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=.0,area_weight=0,correct_aspect=True)
    bpy.ops.object.mode_set(mode="OBJECT");Ud=me.uv_layers.active.data;off=10.
    ch=C_.CHUNK*K
    for ix,I,LA,LB in grid.values():
        if LA[-1]<LB[-1]:I=I.copy();sw=True
        else:sw=False
        for f,(i,j,r) in zip(ix,I):
            L_=LB if sw else LA;ii=j if sw else i;b=int(((L_[ii]+L_[ii+1])/2)//ch);g=max(1e-4,(LA if sw else LB)[-1]*.5)
            for s,(di,dj) in enumerate(((0,0),(1,0),(1,1),(0,1))):
                l=me.polygons[f].loop_indices[(r+s)%4];U=[LA[i+di],LB[j+dj]];U[1 if sw else 0]+=b*.01*K;Ud[l].uv=(U[0]+off,U[1]+off)
        off+=max(LA[-1],LB[-1])*1.3+1
    bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT");bpy.ops.uv.select_all(action="SELECT");bpy.ops.uv.average_islands_scale();bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table();uv=bm.loops.layers.uv.active
    for f in bm.faces:
        d_=dens[f.index]*C_.DENS.get(mt[f.index],1)
        if d_!=1:
            for l in f.loops:l[uv].uv*=float(d_)
    bmesh.update_edit_mesh(me);bpy.ops.object.mode_set(mode="OBJECT")
    for try_,(mg_,sh_) in enumerate(((1,"CONCAVE"),(1.6,"CONCAVE"),(2.3,"CONCAVE"),(1,"CONVEX"))):      # the packer sometimes lays two parts over each other: check, pack again
        bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT");bpy.ops.uv.select_all(action="SELECT");bpy.ops.uv.pack_islands(rotate=True,scale=True,margin_method="FRACTION",margin=C_.MARGIN*mg_/size,shape_method=sh_);bpy.ops.object.mode_set(mode="OBJECT")
        me.calc_loop_triangles();U=np.empty(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get("uv",U);U=U.reshape(-1,2);own={};nb=0
        for t in me.loop_triangles:
            u=U[list(t.loops)].mean(0);k_=(int(u[0]*1024),int(u[1]*1024));e1,e2=U[t.loops[1]]-U[t.loops[0]],U[t.loops[2]]-U[t.loops[0]]
            if abs(e1[0]*e2[1]-e1[1]*e2[0])*1024**2<1.5:continue
            c_=c[t.polygon_index]
            if k_ in own and np.linalg.norm(own[k_]-c_)>.012:nb+=1
            own[k_]=c_
        print("PACK",who,key,sh_,mg_,"overlaps",nb,flush=True)
        if nb<3:break
    me.calc_loop_triangles();U=np.empty(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get("uv",U);U=U.reshape(-1,2);T=np.array([t.loops for t in me.loop_triangles]);lv=np.array([l.vertex_index for l in me.loops]);tp=np.array([t.polygon_index for t in me.loop_triangles])
    a3=np.linalg.norm(np.cross(V[lv[T[:,1]]]-V[lv[T[:,0]]],V[lv[T[:,2]]]-V[lv[T[:,0]]]),axis=1)/2;e1,e2=U[T[:,1]]-U[T[:,0]],U[T[:,2]]-U[T[:,0]];a2=np.abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])/2;r=np.sqrt(a2/np.maximum(a3,1e-12))*size/1000;k=(dens[tp]==1)&(a3>1e-9)
    print(f"UV {who} {key}: {size}px, texels per mm p5/50/95 {np.percentile(r[k],[5,50,95]).round(2).tolist()}, used {a2.sum()*100:.0f}%, range {U.min():.3f}..{U.max():.3f}, strips {len(grid)}, large {len(big)}, loose faces {int(small.sum())}",flush=True)
    N=np.empty(len(me.loops)*3,np.float32);me.corner_normals.foreach_get("vector",N)
    np.savez(f"{O_}/{key}.npz",V=V,T=T,lv=lv,U=U,N=N.reshape(-1,3),tp=tp,mat=mt,lab=lab,C=C,main=main,ax=np.array([AX0,AX1]),pat=pu if pu is not None else np.zeros((0,2)))
def face_out(o):
    """loose strips must face away from the cloth they lie on, or the game lights them from behind"""
    me=o.data;C=comps(me);u=np.unique(C);V=np.array([v.co for v in me.vertices]);A={k:sum(me.polygons[i].area for i in np.nonzero(C==k)[0]) for k in u};main=max(u,key=lambda k:A[k]);from mathutils.bvhtree import BVHTree
    mt=[me.materials[q.material_index].name[5:].split(".")[0] for q in me.polygons];T=BVHTree.FromPolygons([tuple(v) for v in V],[tuple(me.polygons[i].vertices) for i in np.nonzero(C==main)[0] if mt[i] not in C_.INNER]);bad=[]
    for k in u:
        if k==main:continue
        ix=np.nonzero(C==k)[0];E=collections.Counter(e for i in ix for e in me.polygons[i].edge_keys)
        if sum(v==1 for v in E.values())<4:      # closed bodies: outside must be outside
            vol=sum(np.dot(V[p.vertices[0]],np.cross(V[p.vertices[a]],V[p.vertices[a+1]])) for i in ix for p in(me.polygons[i],) for a in range(1,len(p.vertices)-1))
            if vol<0:bad+=ix.tolist()
            continue
        d=0
        for i in ix:
            h=T.find_nearest(me.polygons[i].center)
            if h[0] is not None:d+=me.polygons[i].normal.dot(h[1])*me.polygons[i].area
        if d<0 and len(ix)>3 and A[k]<.10*A[main]:bad+=ix.tolist()
    if bad:
        b=bmesh.new();b.from_mesh(me);b.faces.ensure_lookup_table();bmesh.ops.reverse_faces(b,faces=[b.faces[i] for i in bad]);b.to_mesh(me);b.free();print("TURNED",o.name,len(bad),"faces")
def share(f_,t_):
    """a trimmed version uses the picture of the whole piece"""
    kd=mathutils.kdtree.KDTree(len(f_.polygons));[kd.insert(q.center,q.index) for q in f_.polygons];kd.balance()
    for l in list(t_.uv_layers):t_.uv_layers.remove(l)
    U=t_.uv_layers.new(name="UVMap").data;Uf=f_.uv_layers.active.data;flip=[]
    r0=t_.attributes.get('rest0');VC=np.array([a.vector for a in r0.data]) if r0 else np.array([v.co for v in t_.vertices])      # rest0: where the points were before this version was reshaped
    for q in t_.polygons:
        qc=mathutils.Vector(VC[list(q.vertices)].mean(0)) if r0 else q.center.copy();i=next((i for _,i,d in kd.find_n(qc,12) if d<1e-4 and (q.area<1e-9 or np.dot(f_.polygons[i].normal,q.normal)>.5)),None);
        if i is None:      # strip that was turned round on the whole piece: turn it here too
            c_=qc;i=next((i for _,i,d in kd.find_n(c_,12) if d<1e-4),None);assert i is not None,"no twin face";flip.append(q.index)
        s=f_.polygons[i];w=[(np.array(f_.vertices[f_.loops[l].vertex_index].co),Uf[l].uv.copy()) for l in s.loop_indices]
        for l in q.loop_indices:p=VC[t_.loops[l].vertex_index];a=min(w,key=lambda t:((t[0]-p)**2).sum());U[l].uv=a[1]
    if flip:b=bmesh.new();b.from_mesh(t_);b.faces.ensure_lookup_table();bmesh.ops.reverse_faces(b,faces=[b.faces[i] for i in flip]);b.to_mesh(t_);b.free();print("TWIN TURNED",len(flip))
for n in C_.PC:
    if not getattr(C_,'NOTURN',False):face_out(D[n])
for n,(k,s,kd) in C_.PC.items():unwrap(D[n],k,s,kd)
for a,b in C_.UNDER.items():share(D[b].data,D[a].data)
for b in C_.UNDER.values():D[b].hide_render=True      # pictures show the coat-on version unless asked
bpy.ops.wm.save_as_mainfile(filepath=f"{os.path.dirname(PW)}/{C_.NAME} textured - {nm}.blend",compress=True,copy=True);print("UVTIME",round(time.time()-t0),flush=True)
sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.use_denoising=False
pr=bpy.context.preferences.addons["cycles"].preferences
for t in("OPTIX","CUDA"):
    try:
        pr.compute_device_type=t;pr.get_devices()
        if any(d.type==t for d in pr.devices):
            for d in pr.devices:d.use=d.type==t
            sc.cycles.device="GPU";print("GPU",t);break
    except TypeError:pass
for o in D:
    for m in o.modifiers:
        if m.type=="ARMATURE":m.show_render=m.show_viewport=False
sc.world=sc.world or bpy.data.worlds.new("w");sc.world.light_settings.distance=.10*K;MO=[o for o in D if o.type=="MESH"]
for n,(k,s,kd) in C_.PC.items():
    o=D[n];only(o);im=bpy.data.images.new("ao_"+k,min(s,2048),min(s,2048),float_buffer=True);im.colorspace_settings.name="Non-Color";hid=C_.HIDE.get(k,[])+list(C_.UNDER)+["Hair","Kitty Ears"]
    for x in MO:x.hide_render=x is not o and (x.name in hid or "Tail" in x.name);x.hide_set(False)
    for m in o.data.materials:
        nt=m.node_tree;t=nt.nodes.new("ShaderNodeTexImage");t.image=im;t.select=True;nt.nodes.active=t
    sc.cycles.samples=128;bpy.ops.object.bake(type="AO",use_clear=True,margin=6,margin_type="EXTEND");a=np.empty(im.size[0]*im.size[1]*4,np.float32);im.pixels.foreach_get(a);np.save(f"{O_}/{k}_ao.npy",a.reshape(im.size[1],im.size[0],4)[...,0])
print("DONE",round(time.time()-t0))
