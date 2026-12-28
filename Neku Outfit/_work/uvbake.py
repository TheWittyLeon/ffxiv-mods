"""blender -b "Neku v3 - X.blend" -P uvbake.py -- <who> : unwraps every piece (saved to "Neku v3 textured - X.blend"), bakes normal + AO, dumps geometry for paint.py"""
import sys,os,time;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *;from params3 import P
ONLY=os.environ.get("ONLY","").split(",") if os.environ.get("ONLY") else None;who=sys.argv[-1];p=P[who];K=p["k"];D=bpy.data.objects;nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];O_=f"{W}/tex/{who}";os.makedirs(O_,exist_ok=True)
PC={"Neku Top":("top",2048),"Neku Shorts":("shorts",2048),"Neku Belt":("belt",512),"Neku Shoes":("shoes",2048),"Neku Headphones":("phones",1024),"Neku Player":("player",512),"Neku Wristband":("band",512)}
def comps(me):
    par=list(range(len(me.vertices)))
    def f(a):
        while par[a]!=a:par[a]=par[par[a]];a=par[a]
        return a
    for e in me.edges:
        a,b=f(e.vertices[0]),f(e.vertices[1])
        if a!=b:par[a]=b
    return np.array([f(q.vertices[0]) for q in me.polygons])
def edit(o):
    for x in bpy.context.view_layer.objects:x.select_set(False)
    o.hide_set(False);o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_mode(type="FACE")
def unwrap(o,key):
    me=o.data;n=len(me.polygons);C=comps(me);mt=np.array([me.materials[q.material_index].name[5:] for q in me.polygons]);c=np.array([q.center for q in me.polygons]);u,cnt=np.unique(C,return_counts=True);main=u[np.argsort(-cnt)[:1]] if key!="shoes" else [];lab=np.full(n,-1);dens=np.ones(n)
    lin={"top":"navy_dark","shorts":"lavender_dark"}.get(key)
    if key in("top","shorts"):
        m=C==main[0];inn=m&(mt==lin);x,y,z=c.T
        if key=="top":
            t=p["top"];zz=np.array([r[0] for r in t]);mid=np.interp(z,zz,[(r[2]+r[3])/2 for r in t]);nk=p["neck"];fr=np.clip((y-nk["yf"])/(nk["yb"]-nk["yf"]),0,1);cow=z>nk["zf"]+(nk["zb"]-nk["zf"])*fr+.004*K
            tip=p["sh_tip"];mid=np.where(z>zz[-1],mid[-1]*0+tip[1]*sstep(zz[-1],tip[2],z)+(1-sstep(zz[-1],tip[2],z))*(t[-1][2]+t[-1][3])/2,mid)
            lab[m]=(cow*2+((y>np.where(cow,(p["cowl"][-1][2]+p["cowl"][-1][3])/2,mid)))*1)[m]
        else:
            h=p["hips"];zz=np.array([r[0] for r in h][::-1]);mid=np.interp(z,zz,[(r[2]+r[3])/2 for r in h][::-1]);sa,sb=dict(miqote=(-.002,0),lalafell=(.004,.006))[who];mid=mid+K*(sa+sb*np.clip((p["crotch"]-z)/(p["crotch"]-p["hemz"]),0,1))*(abs(x)>p["leg"]["cx"]*.95)      # keeps the side seam in one column of the cloth grid
            lab[m]=((x>0)*2+(y>mid))[m]
            # side seam: follow one straight column of the cloth grid instead of a height rule
            vf={};ve={};co=np.array([v.co for v in me.vertices]);out_=set(np.nonzero(m&~inn)[0].tolist());ed={}
            for i in out_:
                for e in me.polygons[i].edge_keys:ed.setdefault(e,set()).add(i)
            for e in ed:
                for v in e:ve.setdefault(v,[]).append(e)
            bar={e for e in ed if abs(co[e[0]][0])<1e-5 and abs(co[e[1]][0])<1e-5};lab0=lab.copy();bar|={e for e in ed if len({int(lab0[i]) for i in ed[e]})>1 and co[e[0]][2]<p["crotch"]+.02*K and abs(co[e[0]][0])<p["leg"]["cx"]}
            for sg in(1,-1):
                zt=p["crotch"]+.02*K;s0=max(ve,key=lambda v:sg*co[v][0]-8*abs(co[v][2]-zt)-.3*abs(co[v][1]-p["leg"]["cy"]));up=sorted(ve[s0],key=lambda e:-abs(co[e[0]][2]-co[e[1]][2]))[:2]
                for e in up:
                    v=s0
                    for _ in range(400):
                        bar.add(e);v=e[0] if e[1]==v else e[1]
                        nx=[g for g in ve[v] if not(ed[g]&ed[e]) and g!=e]
                        if len(nx)!=1 or len(ve[v])!=4:break
                        e=nx[0]
            left=set(out_);k_=0
            while left:
                st=[left.pop()];g=list(st)
                while st:
                    i=st.pop()
                    for e in me.polygons[i].edge_keys:
                        if e in bar:continue
                        for j in ed[e]:
                            if j in left:left.discard(j);st.append(j);g.append(j)
                cc=c[g].mean(0);k_+=1
                lab[g]=(cc[0]>0)*2+(cc[1]>np.mean([p["hips"][-1][2],p["hips"][-1][3]]))
            if k_!=4 or min((lab==i).sum() for i in range(4))<400:lab[:]=lab0
            print("SHORTS panels",k_,[int((lab==i).sum()) for i in range(4)])
        lab[inn]+=10;dens[inn]=.45
    if key=="belt":
        m=C==main[0];lab[m]=((c[:,0]>0)*2+(c[:,1]>0))[m]
    half=None
    if key=="shoes":
        L=c[:,0]>0;kd={tuple(np.round((-a[0],a[1],a[2]),4)):i for i,a in enumerate(c) if a[0]>0};rp=np.nonzero(L)[0];pr=[kd.get(tuple(np.round(a,4))) for a in c];pr=[k if k is not None or L[i] else int(rp[np.argmin(((c[rp]-c[i]*np.array([-1,1,1]))**2).sum(1))]) for i,k in enumerate(pr)]
        half=[i for i in range(n) if not L[i]];ok=sum(pr[i] is not None for i in half);print("SHOE mirror",ok,"of",len(half))
        if ok<len(half):half=None
        big=[k for k in u[np.argsort(-cnt)] if (C==k).sum()>400]
        for k in big:
            m=C==k;cx=c[m][:,0].mean();lab[m]=(c[m][:,0]>cx)*1;dk=m&(mt=="navy_dark")
            if 0<dk.sum()<m.sum()*.9:lab[dk]+=10;dens[dk]=.5
    for l in list(me.uv_layers):me.uv_layers.remove(l)
    me.uv_layers.new(name="UVMap")
    # small parts: projected; large cloth: cut only along garment seams
    ef={}
    for q in me.polygons:
        for e in q.edge_keys:ef.setdefault(e,[]).append(q.index)
    for e in me.edges:
        f=ef.get(tuple(sorted(e.vertices)),[]);e.use_seam=bool(len(f)!=2 or lab[f[0]]!=lab[f[1]] or C[f[0]]!=C[f[1]])
    small=lab<0
    edit(o);bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table()
    def sel(mask):
        bm.faces.ensure_lookup_table()
        for f in bm.faces:f.select_set(False)
        for f in bm.faces:
            if mask[f.index]:f.select_set(True)
        bmesh.update_edit_mesh(me)
    if (~small).any():sel(~small);bpy.ops.uv.unwrap(method="ANGLE_BASED",margin=.001)
    if small.any():sel(small);bpy.ops.uv.smart_project(angle_limit=math.radians(62),island_margin=.0,area_weight=0,correct_aspect=True)
    H=np.ones(n,bool)
    if half:H[half]=False
    if half:
        bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table()
        for f in bm.faces:f.hide_set(not H[f.index])
        bmesh.update_edit_mesh(me)
    else:sel(H)
    bpy.ops.mesh.select_all(action="SELECT");bpy.ops.uv.select_all(action="SELECT");bpy.ops.uv.average_islands_scale();bm=bmesh.from_edit_mesh(me);bm.faces.ensure_lookup_table();uv=bm.loops.layers.uv.active
    for f in bm.faces:
        if dens[f.index]!=1:
            for l in f.loops:l[uv].uv*=float(dens[f.index])
    bmesh.update_edit_mesh(me);sz=PC[o.name][1];bpy.ops.uv.pack_islands(rotate=True,scale=True,margin_method="FRACTION",margin=5/sz,shape_method="CONCAVE")
    bpy.ops.mesh.reveal(select=False);bpy.ops.object.mode_set(mode="OBJECT")
    if half:
        U=me.uv_layers.active.data;cl=np.array([v.co for v in me.vertices])
        for i in half:
            s=me.polygons[pr[i]];w=[(cl[me.loops[l].vertex_index],U[l].uv.copy()) for l in s.loop_indices]
            for l in me.polygons[i].loop_indices:
                q=cl[me.loops[l].vertex_index]*np.array([-1,1,1]);U[l].uv=min(w,key=lambda t:((t[0]-q)**2).sum())[1]
    # stretch and density report
    me.calc_loop_triangles();U=np.empty(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get("uv",U);U=U.reshape(-1,2);V=np.array([v.co for v in me.vertices]);T=np.array([t.loops for t in me.loop_triangles]);lv=np.array([l.vertex_index for l in me.loops]);tp=np.array([t.polygon_index for t in me.loop_triangles])
    a3=np.linalg.norm(np.cross(V[lv[T[:,1]]]-V[lv[T[:,0]]],V[lv[T[:,2]]]-V[lv[T[:,0]]]),axis=1)/2;e1,e2=U[T[:,1]]-U[T[:,0]],U[T[:,2]]-U[T[:,0]];a2=np.abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])/2;r=np.sqrt(a2/np.maximum(a3,1e-12))*sz/1000;k=(dens[tp]==1)&(a3>1e-9)
    print(f"UV {who} {key}: {sz}px, texels per mm p5/50/95 {np.percentile(r[k],[5,50,95]).round(2).tolist()}, used {a2[H[tp]].sum()*100:.0f}%, range {U.min():.3f}..{U.max():.3f}")
    N=np.empty(len(me.loops)*3,np.float32);me.corner_normals.foreach_get("vector",N)
    np.savez(f"{O_}/{key}.npz",V=V,T=T,lv=lv,U=U,N=N.reshape(-1,3),tp=tp,mat=mt,lab=lab,C=C,half=~H,FV=np.array([list(q.vertices)+[-1]*(4-len(q.vertices)) for q in me.polygons if 1])[:, :4])
t0=time.time()
if not ONLY:
  for n,(k,s) in PC.items():unwrap(D[n],k)
  bpy.ops.wm.save_as_mainfile(filepath=f"{os.path.dirname(W)}/Neku v3 textured - {nm}.blend",compress=True,copy=True);print("UVTIME",round(time.time()-t0))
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
with bpy.data.libraries.load(f"{os.path.dirname(W)}/Neku v3 sculpt source - {nm}.blend") as (a,b):b.objects=[x for x in a.objects if x.startswith("Sculpt")]
SC={o.name.split()[1].split(".")[0]:o for o in b.objects}
for o in SC.values():
    sc.collection.objects.link(o);o.hide_render=True
    if "Shoe" in o.name:
        for v in o.data.vertices:v.co.x+=p["shoe"]["cx"]      # sculpted at the origin
        o.data.update()
def image(name,s,col=(0,0,0,1)):
    im=bpy.data.images.new(name,s,s,float_buffer=True);im.colorspace_settings.name="Non-Color";im.generated_color=col;return im
def bake(o,im,kind,**k):
    for m in o.data.materials:
        nt=m.node_tree;t=nt.nodes.new("ShaderNodeTexImage");t.image=im;t.select=True;nt.nodes.active=t
    bpy.ops.object.bake(type=kind,use_clear=True,margin=6,margin_type="EXTEND",**k);a=np.empty(im.size[0]*im.size[1]*4,np.float32);im.pixels.foreach_get(a);return a.reshape(im.size[1],im.size[0],4)
def only(o):
    for x in bpy.context.view_layer.objects:x.select_set(False)
    o.hide_set(False);o.select_set(True);bpy.context.view_layer.objects.active=o
for o in D:
    for m in o.modifiers:
        if m.type=="ARMATURE":m.show_render=m.show_viewport=False
sc.world=sc.world or bpy.data.worlds.new("w");sc.world.light_settings.distance=.12*K
for n,(k,s) in PC.items():
    if ONLY and k not in ONLY:continue
    o=D[n];o.hide_render=False;only(o);sc.cycles.samples=160
    for x in D:      # separate mod pieces must not leave shadows on each other
        if x.type=="MESH" and x not in SC.values():x.hide_render=x.name in(("Neku Player","Neku Headphones","Neku Wristband","Hair","Face","Kitty Ears") if k=="top" else ("Neku Player","Neku Headphones","Neku Wristband")) and x is not o
    if k in("phones","player","band"):
        for x in D:
            if x.type=="MESH" and x is not o:x.hide_render=x.name not in("Neku Headphones","Neku Player","Neku Wristband")
    a=bake(o,image("ao_"+k,min(s,1024)),"AO");np.save(f"{O_}/{k}_ao.npy",a[...,0].astype(np.float32))
    for x in D:
        if x.type=="MESH":x.hide_render=x in SC.values()
    src={"top":"Top","shorts":"Shorts","shoes":"Shoe"}.get(k)
    if src:
        d=np.load(f"{O_}/{k}.npz",allow_pickle=True);c=o.copy();c.data=o.data.copy();sc.collection.objects.link(c);b=bmesh.new();b.from_mesh(c.data);b.faces.ensure_lookup_table();lo={"top":(0,1,2,3),"shorts":(0,1,2,3),"shoes":(0,1)}[k];bigC=None
        S=Surf.of(SC[src]);kill=[]
        for f in b.faces:
            q=S.near(np.array(f.calc_center_median()));bad=d["lab"][f.index] not in lo or d["half"][f.index] or q[3]>.004*K+.002 or np.array(f.normal)@q[1]<.5
            if bad:kill.append(f)
        print("BAKE",k,len(b.faces)-len(kill),"of",len(b.faces),"faces from sculpt");bmesh.ops.delete(b,geom=kill,context="FACES");b.to_mesh(c.data);b.free();only(c);SC[src].hide_render=False;SC[src].select_set(True);sc.cycles.samples=4
        for x in D:
            if x.type=="MESH":x.hide_render=x not in(c,SC[src])
        a=bake(c,image("n_"+k,s,(.5,.5,1,0)),"NORMAL",use_selected_to_active=True,cage_extrusion=.012*K,max_ray_distance=.03*K,normal_space="TANGENT");np.save(f"{O_}/{k}_n.npy",a[...,:3].astype(np.float16));SC[src].hide_render=True;bpy.data.objects.remove(c)
        for x in D:
            if x.type=="MESH":x.hide_render=x in SC.values()
print("DONE",round(time.time()-t0))
