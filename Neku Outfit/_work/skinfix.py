"""blender -b "Neku v3 - X.blend" -P skinfix.py -- <who> : puts back the skin that can be seen through the collar and arm holes, tucked in a little under the cloth; updates the v3 and the textured blend"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *
import params3,bpy,bmesh,math,numpy as np
from mathutils import Vector
who=sys.argv[-1];D=bpy.data.objects;la=who=="lalafell";K=.62 if la else 1.
nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];root=os.path.dirname(W)
old=D["Body"];gn=[g.name for g in old.vertex_groups]
with bpy.data.libraries.load(f"{W}/stage_{who}.blend") as (a,b):b.objects=["Body"]
full=b.objects[0];bpy.context.scene.collection.objects.link(full);assert [g.name for g in full.vertex_groups]==gn,"group order differs"
T=[Surf.of(D[n]) for n in("Neku Top","Neku Shorts","Neku Belt","Neku Shoes")];top=T[0]
me0=full.data;b=bmesh.new();b.from_mesh(me0);b.faces.ensure_lookup_table()
oc={tuple(np.round(q.center,4)) for q in old.data.polygons}
zc=float(sys.argv[-2]) if sys.argv[-2].replace(".","").isdigit() else (.585 if la else 1.30)      # everything lower than this keeps the previous cut
zf=.60 if la else 1.352;xs=.096 if la else .186      # chest: cut higher, the shirt always covers it
dirs=[Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e))) for e in(-.6,-.2,.2,.55,.85,1.1,1.35) for a in np.arange(16)*math.pi/8]
hd=[Surf.of(D[n]) for n in("Face","Hair") if n in D]
kill=[];vis=set();und=[i for i,m in enumerate(me0.materials) if m.name.startswith("neku_black")]
for f in b.faces:
    c=f.calc_center_median();was=tuple(np.round(c,4)) in oc
    if f.material_index in und:kill.append(f);continue
    if was and not(zc-.12*K<c.z<zf and c.y<.02*K and abs(c.x)<.75*xs):continue
    if c.z<(zf if c.y<.02*K and abs(c.x)<.75*xs else zc):kill.append(f);continue
    n=f.normal;q=c+n*.0008;v=False
    for d in dirs:
        if d@n<=.03:continue
        if not any(t.b.ray_cast(q,d,3)[0] is not None for t in T):v=True;break
    if v:vis.add(f)
    else:kill.append(f)
ks=set(kill)
for _ in range(2):      # margin of two faces around everything visible
    g={f for f in ks if not(f.calc_center_median().z<zf and f.calc_center_median().y<.02*K and abs(f.calc_center_median().x)<.75*xs) and f.calc_center_median().z>zc-.02*K and f.material_index not in und and any(h not in ks and h.calc_center_median().z>zc-.02*K for e in f.edges for h in e.link_faces)};ks-=g
bmesh.ops.delete(b,geom=list(ks),context="FACES");b.verts.ensure_lookup_table();b.verts.index_update();b.normal_update()
P=np.array([v.co for v in b.verts]);N=np.array([v.normal for v in b.verts]);need=.006*K;push=np.zeros(len(P));cov=np.zeros(len(P),bool)
for i,(q,n) in enumerate(zip(P,N)):
    if q[2]<zc-.03*K:continue
    best=None
    for s in(1,-1):
        h=top.b.ray_cast(Vector(q)+Vector(n)*1e-5*s,Vector(n)*s,.03*K)
        if h[0] is not None and (best is None or h[3]*1<abs(best)):best=h[3]*s
    if best is not None:cov[i]=True;push[i]=max(0,need-best) if best>0 else need-best if -best<.012*K else 0
nb=[[e.other_vert(v).index for e in v.link_edges] for v in b.verts];s=push.copy()
key={};[key.setdefault(tuple(np.round(q*5000).astype(int).tolist()),[]).append(i) for i,q in enumerate(P)];tw=[k for k in key.values() if len(k)>1]      # points shared by two skin parts must move together
NN=N.copy()
for k in tw:m=N[k].sum(0);NN[k]=m/max(np.linalg.norm(m),1e-9);push[k]=push[k].max();cov[k]=cov[k].any()
for _ in range(6):s=np.array([max(push[i],(s[i]+sum(s[j] for j in nb[i]))/(1+len(nb[i]))) if cov[i] else .5*sum(s[j] for j in nb[i])/max(len(nb[i]),1) for i in range(len(P))])
for k in tw:s[k]=s[k].mean()
s=np.minimum(s,.014*K)
s[P[:,2]<zc-.03*K]=0
for v,x,n in zip(b.verts,s,NN):v.co=v.co-Vector(n)*float(x)
Q=np.array([v.co for v in b.verts]);print("SEAMS worst gap mm",round(max(np.ptp(Q[k],axis=0).max() for k in tw)*1000,3),"over",len(tw),"shared points; neck top / wrist moved mm",round(float(s[P[:,2]>P[:,2].max()-.02*K].max()*1000),3))
print("SKIN",who,"faces",len(old.data.polygons),"->",len(b.faces),"new visible",len(vis),"tucked verts",int((s>1e-4).sum()),"max mm",round(s.max()*1000,1))
nme=bpy.data.meshes.new("Body skin");b.to_mesh(nme);b.free()
for m in old.data.materials:nme.materials.append(m)
for q in nme.polygons:q.use_smooth=True;q.material_index=next(i for i,m in enumerate(nme.materials) if "skin" in m.name)
old.data=nme;
if not len(old.vertex_groups):[old.vertex_groups.new(name=g) for g in gn]
assert [g.name for g in old.vertex_groups]==gn;print("unweighted",sum(1 for v in nme.vertices if not v.groups))
bpy.data.objects.remove(full);out=f"{root}/Neku v3 - {nm}.blend";bpy.ops.wm.save_as_mainfile(filepath=out,compress=True)
tx=f"{root}/Neku v3 textured - {nm}.blend";bpy.ops.wm.open_mainfile(filepath=tx)
with bpy.data.libraries.load(out) as (a,b):b.objects=["Body"]
D=bpy.data.objects;o=D["Body"];n=b.objects[0];assert [g.name for g in o.vertex_groups]==[g.name for g in n.vertex_groups];mats=list(o.data.materials);o.data=n.data;o.data.materials.clear();[o.data.materials.append(m) for m in mats];k_=next(i for i,m in enumerate(o.data.materials) if 'skin' in m.name);[setattr(q,'material_index',k_) for q in o.data.polygons];bpy.data.objects.remove(n);bpy.ops.wm.save_as_mainfile(filepath=tx,compress=True);print("DONE")
