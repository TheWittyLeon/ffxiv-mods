"""blender -b "Winter Prince v3 - X.blend" -P uvbake.py -- <who> : unwraps every piece, bakes soft shading, dumps geometry for paint.py, saves "Winter Prince v3 textured - X.blend" """
import sys,os,time;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *
import wlib,mathutils,mathutils.kdtree
who=sys.argv[-1];K={"miqote":1.,"lalafell":.62}[who];D=bpy.data.objects;nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];O_=f"{W}/tex/{who}";os.makedirs(O_,exist_ok=True);t0=time.time()
PC={"Prince Coat":("coat",2048),"Prince Trousers":("pants",1024),"Prince Gloves":("gloves",1024),"Prince Boots":("boots",2048),"Prince Cape":("cape",2048),"Optional circlet":("circlet",512)}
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
def unwrap(o,key):
    me=o.data;n=len(me.polygons);C=comps(me);mt=np.array([me.materials[q.material_index].name[5:] for q in me.polygons]);c=np.array([q.center for q in me.polygons]);nr=np.array([q.normal for q in me.polygons]);u,cnt=np.unique(C,return_counts=True);main=u[np.argmax(cnt)];lab=np.full(n,-1);dens=np.ones(n);x,y,z=c.T
    inner=mt=="wp_lining"
    # every sheet of cloth gets a label: body panels, sleeves, inside, each trim colour
    if key=="coat":
        m=C==main;sl=abs(x)>np.interp(z,[.62*K if K==1 else .2,.98*K if K==1 else .42,1.30 if K==1 else .56,1.45 if K==1 else .655],[9,9,.205,.165] if K==1 else [9,9,.110,.088]);yc=np.median(y[m&(z>z[m].mean())])
        mid=np.interp(z,*MIDY);back=y>mid;lab[m]=(np.where(sl,4+(x>0)*2+back,(x>0)*2+back))[m];lab[m&inner]+=10;tr=m&~inner&(mt!="wp_white");lab[tr]+=20
        dens[inner]=.5
    if key=="pants":lab[:]=(x>0)*2+(y>np.interp(z,*MIDL))
    if key=="gloves":pass      # projected in patches: fingers stretch otherwise
    if key=="boots":
        for k in u:
            m=C==k
            if m.sum()>500:lab[m]=((c[m][:,0]>c[m][:,0].mean())*1);lab[m&(mt=="wp_lining")]+=10;lab[m&(mt=="wp_sole")]+=20;lab[m&(mt=="wp_ice")]+=30
        dens[inner]=.5
    if key=="cape":
        m=C==main;lab[m]=np.where(mt[m]=="wp_white",10,np.where(mt[m]=="wp_ice",0,20));dens[m&(mt=="wp_white")]=.5
    half=None
    if key in("boots","gloves"):
        L=x>0;rp=np.nonzero(L)[0];q=c*np.array([-1,1,1]);kd=mathutils.kdtree.KDTree(len(rp));[kd.insert(c[i],int(i)) for i in rp];kd.balance();pr=[int(i) if L[i] else kd.find(q[i])[1] for i in range(n)];dd=[kd.find(q[i])[2] for i in range(n) if not L[i]];print("MIRROR",key,"worst mm",round(max(dd)*1000,2))
        if max(dd)<.0008 and all(len(me.polygons[i].vertices)==len(me.polygons[pr[i]].vertices) for i in range(n)):half=[i for i in range(n) if not L[i]]
    for l in list(me.uv_layers):me.uv_layers.remove(l)
    me.uv_layers.new(name="UVMap");ef={}
    for q in me.polygons:
        for e in q.edge_keys:ef.setdefault(e,[]).append(q.index)
    for e in me.edges:
        f=ef.get(tuple(sorted(e.vertices)),[]);e.use_seam=bool(len(f)!=2 or lab[f[0]]!=lab[f[1]])
    small=lab<0;only(o);bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_mode(type="FACE")
    def sel(mask):
        bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table()
        for f in bm.faces:f.select_set(False)
        for f in bm.faces:
            if mask[f.index]:f.select_set(True)
        bmesh.update_edit_mesh(me)
    if (~small).any():sel(~small);bpy.ops.uv.unwrap(method="ANGLE_BASED",margin=.001)
    if small.any():sel(small);bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=.0,area_weight=0,correct_aspect=True)
    H=np.ones(n,bool)
    if half:H[half]=False
    bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table()
    for f in bm.faces:f.hide_set(not H[f.index])
    bmesh.update_edit_mesh(me);bpy.ops.mesh.select_all(action="SELECT");bpy.ops.uv.select_all(action="SELECT");bpy.ops.uv.average_islands_scale();bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table();uv=bm.loops.layers.uv.active
    for f in bm.faces:
        if dens[f.index]!=1:
            for l in f.loops:l[uv].uv*=float(dens[f.index])
    bmesh.update_edit_mesh(me);sz=PC[o.name][1];bpy.ops.uv.pack_islands(rotate=True,scale=True,margin_method="FRACTION",margin=5/sz,shape_method="CONCAVE");bpy.ops.mesh.reveal(select=False);bpy.ops.object.mode_set(mode="OBJECT")
    if half:
        U=me.uv_layers.active.data;cl=np.array([v.co for v in me.vertices])
        for i in half:
            s=me.polygons[pr[i]];w=[(cl[me.loops[l].vertex_index],U[l].uv.copy()) for l in s.loop_indices]
            for l in me.polygons[i].loop_indices:
                q=cl[me.loops[l].vertex_index]*np.array([-1,1,1]);U[l].uv=min(w,key=lambda t:((t[0]-q)**2).sum())[1]
    me.calc_loop_triangles();U=np.empty(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get("uv",U);U=U.reshape(-1,2);V=np.array([v.co for v in me.vertices]);T=np.array([t.loops for t in me.loop_triangles]);lv=np.array([l.vertex_index for l in me.loops]);tp=np.array([t.polygon_index for t in me.loop_triangles])
    a3=np.linalg.norm(np.cross(V[lv[T[:,1]]]-V[lv[T[:,0]]],V[lv[T[:,2]]]-V[lv[T[:,0]]]),axis=1)/2;e1,e2=U[T[:,1]]-U[T[:,0]],U[T[:,2]]-U[T[:,0]];a2=np.abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])/2;r=np.sqrt(a2/np.maximum(a3,1e-12))*sz/1000;k=(dens[tp]==1)&(a3>1e-9)
    print(f"UV {who} {key}: {sz}px, texels per mm p5/50/95 {np.percentile(r[k],[5,50,95]).round(2).tolist()}, used {a2[H[tp]].sum()*100:.0f}%, range {U.min():.3f}..{U.max():.3f} labels {len(set(lab))}")
    N=np.empty(len(me.loops)*3,np.float32);me.corner_normals.foreach_get("vector",N)
    np.savez(f"{O_}/{key}.npz",V=V,T=T,lv=lv,U=U,N=N.reshape(-1,3),tp=tp,mat=mt,lab=lab,C=C,half=~H)
def mids(o,zs,lim):
    P=np.array([v.co for v in o.data.vertices]);r=[]
    for a in zs:
        q=P[(abs(P[:,2]-a)<.02*K)&(abs(P[:,0])<lim)];r.append((q[:,1].min()+q[:,1].max())/2)
    return zs,r
cz=[v.co.z for v in D["Prince Coat"].data.vertices];pz=[v.co.z for v in D["Prince Trousers"].data.vertices];MIDY=mids(D["Prince Coat"],np.linspace(min(cz)+.03*K,max(cz)-.10*K,12),.5*K);MIDL=mids(D["Prince Trousers"],np.linspace(min(pz)+.01*K,max(pz)-.01*K,10),9)
# sleeves hang at another depth than the chest: measure the arm itself
def face_out(o):
    """open strips (sash ends, front strip, bands) must face away from the coat, or the game lights them from behind"""
    me=o.data;C=comps(me);u,c=np.unique(C,return_counts=True);main=u[np.argmax(c)];V=np.array([v.co for v in me.vertices]);F=[tuple(q.vertices) for q in me.polygons];S=Surf(V,[F[i] for i in np.nonzero((C==main)&np.array([me.materials[q.material_index].name[5:]!="wp_lining" for q in me.polygons]))[0]]);bad=[]
    for k in u:
        if k==main:continue
        ix=np.nonzero(C==k)[0];E={}
        for i in ix:
            for e in me.polygons[i].edge_keys:E[e]=E.get(e,0)+1
        if sum(v==1 for v in E.values())<4:continue
        d=[np.array(me.polygons[i].normal)@S.near(np.array(me.polygons[i].center))[1]*me.polygons[i].area for i in ix];
        if sum(d)<0:bad+=ix.tolist()
        print("STRIP",len(ix),"facing",round(sum(d)/sum(me.polygons[i].area for i in ix),2))
    if bad:
        b=bmesh.new();b.from_mesh(me);b.faces.ensure_lookup_table();bmesh.ops.reverse_faces(b,faces=[b.faces[i] for i in bad]);b.to_mesh(me);b.free()
face_out(D["Prince Coat"])
for n,(k,s) in PC.items():unwrap(D[n],k)
D["Optional circlet"].hide_render=True
# fur: every lock uses one of eight painted columns, root at the bottom and tip at the top; the rolls below use the root colour
rg=np.random.RandomState(3)
for o in [x for x in D if x.type=="MESH" and x.name.startswith("Prince") and ("fur" in x.name)]:
    me=o.data;C=comps(me)
    for l in list(me.uv_layers):me.uv_layers.remove(l)
    U=me.uv_layers.new(name="UVMap").data;vs={}
    for q,k in zip(me.polygons,C):vs.setdefault(k,set()).update(q.vertices)
    cor={}
    for k,s in vs.items():
        s=sorted(s);assert s==list(range(s[0],s[0]+len(s))) and len(s) in(7,10),(o.name,len(s));col=rg.randint(8);seg=len(s)//3
        for i,v in enumerate(s):cor[v]=(col,i%3 if i<len(s)-1 else -1,(i//3)/seg,s[0])
    for q in me.polygons:
        a=[cor[me.loops[l].vertex_index] for l in q.loop_indices];ks=[x[1] for x in a if x[1]>=0];wrap=0 in ks and 2 in ks
        for l,(col,i,t,_) in zip(q.loop_indices,a):
            if i<0:u=(sum((3 if (wrap and w==0) else w) for w in ks)/len(ks))
            else:u=3 if (wrap and i==0) else i
            U[l].uv=((col+.06+.88*u/3)/8,.10+.88*t)
o=D["Prince Fur core"];me=o.data
for l in list(me.uv_layers):me.uv_layers.remove(l)
U=me.uv_layers.new(name="UVMap").data
for q in me.polygons:
    for j,l in enumerate(q.loop_indices):U[l].uv=((.1+.8*(j in(1,2))),(.015+.05*(j in(2,3))))
bpy.ops.wm.save_as_mainfile(filepath=f"{os.path.dirname(W)}/Winter Prince v3 textured - {nm}.blend",compress=True,copy=True);print("UVTIME",round(time.time()-t0))
sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.use_denoising=False
try:
    pr=bpy.context.preferences.addons["cycles"].preferences
    for t in("OPTIX","CUDA","HIP"):
        try:
            pr.compute_device_type=t;pr.get_devices()
            if any(d.type==t for d in pr.devices):
                for d in pr.devices:d.use=d.type==t
                sc.cycles.device="GPU";print("GPU",t);break
        except TypeError:pass
except Exception as e:print("cpu",e)
for o in D:
    for m in o.modifiers:
        if m.type=="ARMATURE":m.show_render=m.show_viewport=False
sc.world=sc.world or bpy.data.worlds.new("w");sc.world.light_settings.distance=.10*K
MO=[o for o in D if o.type=="MESH"];CAPE=[o.name for o in MO if "Cape" in o.name or "core" in o.name];BF=[o.name for o in MO if "Boots fur" in o.name]
for n,(k,s) in PC.items():
    o=D[n];only(o);im=bpy.data.images.new("ao_"+k,min(s,1024),min(s,1024),float_buffer=True);im.colorspace_settings.name="Non-Color"
    hid={"coat":["Prince Cape","Hair","Tail guide","Tail guide core"],"pants":BF+["Prince Coat"],"boots":BF+["Prince Coat","Prince Cape"],"gloves":["Prince Cape","Prince Coat"],"cape":["Tail guide","Tail guide core","Hair"],"circlet":["Hair"]}[k]
    for x in MO:x.hide_render=x is not o and (x.name in hid or x.name=="Optional circlet" or "Tail" in x.name)
    for m in o.data.materials:
        nt=m.node_tree;t=nt.nodes.new("ShaderNodeTexImage");t.image=im;t.select=True;nt.nodes.active=t
    sc.cycles.samples=160;bpy.ops.object.bake(type="AO",use_clear=True,margin=6,margin_type="EXTEND");a=np.empty(im.size[0]*im.size[1]*4,np.float32);im.pixels.foreach_get(a);np.save(f"{O_}/{k}_ao.npy",a.reshape(im.size[1],im.size[0],4)[...,0])
print("DONE",round(time.time()-t0))
