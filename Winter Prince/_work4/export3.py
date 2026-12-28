"""blender -b "Neku v3.2 textured - X.blend" -P export3.py -- <who> : dumps every slot's meshes (positions, normals, uv, weights, parts) as npz for mkdb.py.  Old headband comes from the v2 file (same mesh, other shape)."""
import bpy,sys,os,sqlite3,numpy as np
from mathutils.kdtree import KDTree
W=os.path.dirname(os.path.abspath(__file__));who=sys.argv[-1];O=f"{W}/game/{who}";os.makedirs(O,exist_ok=True);D=bpy.data.objects;BD="E:/custom14mods/Outfit Ports/_work/body/"+("tbse_c0101" if who=="miqote" else "flux_c1101")+"e0000_"
def dump(o,faces=None,geo=None):
    me=o.data;me.calc_loop_triangles();gn=[g.name for g in o.vertex_groups];T=[t for t in me.loop_triangles if faces is None or faces[t.polygon_index]];uv=me.uv_layers.active.data;cn=me.corner_normals;gv=geo or me
    V=np.array([v.co for v in gv.vertices]);
    cn=(geo or me).corner_normals if geo is None or len(geo.loops)==len(me.loops) else cn
    key={};P=[];N=[];U=[];src=[];F=[];pi=[]
    for t in T:
        f=[]
        for l in t.loops:
            v=me.loops[l].vertex_index;u=uv[l].uv;n=cn[l].vector;k=(v,round(u[0],5),round(u[1],5),round(n[0],2),round(n[1],2),round(n[2],2))
            if k not in key:key[k]=len(P);P.append(V[v]);N.append(n[:]);U.append(u[:]);src.append(v)
            f.append(key[k])
        F.append(f);pi.append(t.polygon_index)
    w=[{gn[g.group]:g.weight for g in me.vertices[v].groups if g.weight>1e-4} for v in src]
    return dict(P=np.array(P),N=np.array(N),U=np.array(U),F=np.array(F),W=w,poly=np.array(pi),src=np.array(src))
def save(n,**k):np.savez(f"{O}/{n}.npz",**{a:np.array(b,dtype=object) if a=="W" else b for a,b in k.items()})
def merge(L):
    n=0;o=dict(P=[],N=[],U=[],F=[],W=[],poly=[],src=[])
    for d in L:
        for k in o:o[k].append(d[k]+n if k=="F" else d[k])
        n+=len(d["P"])
    return {k:(sum(v,[]) if k=="W" else np.concatenate(v)) for k,v in o.items()}
core=D["Prince Fur core"];hi=np.array([core.data.vertices[q.vertices[0]].co.z for q in core.data.polygons])>(.9 if who=="miqote" else .4)
for k,l in dict(coat=[("Prince Coat",None)],pants=[("Prince Trousers",None)],gloves=[("Prince Gloves",None)],boots=[("Prince Boots",None)],cape=[("Prince Cape",None)],circlet=[("Optional circlet",None)],bootfur=[("Prince Boots fur",None),("Prince Boots fur.001",None),("Prince Fur core",~hi)],capefur=[("Prince Cape fur",None),("Prince Cape fur low",None),("Prince Fur core",hi)]).items():
    d=merge([dump(D[n],m) for n,m in l]);save(k,**d);print("PIECE",k,len(d["P"]),"verts",len(d["F"]),"tris, most bones",max(len(w) for w in d["W"]))
# skin: remaining body faces, cut into slots and hideable parts by the source body's own parts
for on,sl in(("Body",("top","glv","dwn")),("Body feet",("sho",))):
    o=D[on];me=o.data;c=np.array([q.center for q in me.polygons]);lab=[None]*len(c);best=np.full(len(c),9.)
    if not len(c):continue
    if who=="miqote":       # exact source = the TBSE-X objects the scene was staged from
        AT={"top":["","atr_nek","atr_hij","atr_ude"],"dwn":["","atr_sne","atr_hiz"],"glv":[""],"sho":[""]}
        with bpy.data.libraries.load("E:/custom14mods/_bases/tbsex_base.blend") as (x_,y_):y_.objects=[n for n in x_.objects if "e0000_" in n and " Part 0." in n]
        for so in y_.objects:bpy.context.scene.collection.objects.link(so)
        bpy.context.view_layer.update()
        for so in y_.objects:
            s=so.name.split("e0000_")[1][:3];
            if s not in sl:continue
            at=AT[s][int(so.name.split(" Part 0.")[1][0])];X=np.array([(so.matrix_world@v.co)[:] for v in so.data.vertices]);C=np.array([X[list(q.vertices)].mean(0) for q in so.data.polygons]);k=KDTree(len(C));[k.insert(x,i) for i,x in enumerate(C)];k.balance()
            for i,x in enumerate(c):
                d=k.find(x)[2]
                if d<best[i]-1e-7:best[i]=d;lab[i]=(s,at,"mt_c0101b0001_b")
    for s in (() if who=="miqote" else sl):
        q=sqlite3.connect(f"file:{BD}{s}.db?mode=ro",uri=True)
        for m,p,at in q.execute("select mesh,part,attributes from parts").fetchall():
            R=np.array(q.execute("select position_x,position_y,position_z from vertices where mesh=? and part=? order by vertex_id",(m,p)).fetchall());F=np.array(q.execute("select vertex_id from indices where mesh=? and part=? order by index_id",(m,p)).fetchall()).reshape(-1,3)
            if not len(F):continue
            C=R[F].mean(1);C=np.stack([C[:,0],-C[:,2],C[:,1]],1);k=KDTree(len(C));[k.insert(x,i) for i,x in enumerate(C)];k.balance();mat=q.execute("select name from materials where material_id=(select material_id from meshes where mesh=?)",(m,)).fetchone()[0]
            for i,x in enumerate(c):
                d=k.find(x)[2]
                if d<best[i]-1e-7:best[i]=d;lab[i]=(s,at or "",mat)
    print("SKIN",on,len(c),"faces, matched within 0.1 mm:",int((best<1e-4).sum()),"worst mm",round(best.max()*1000,2));L={}
    for x in lab:L[x]=L.get(x,0)+1
    print("   ",L)
    for s in sl:
        k=np.array([x[0]==s for x in lab])
        if not k.any():print("   none left for",s);continue
        d=dump(o,k);at=np.array([lab[i][1] for i in d["poly"]]);mt=np.array([lab[i][2] for i in d["poly"]]);save("skin_"+s,**d,attr=at,mat=mt);print("   skin",s,len(d["F"]),"tris",sorted(set(zip(at,mt))))
print("DONE")
