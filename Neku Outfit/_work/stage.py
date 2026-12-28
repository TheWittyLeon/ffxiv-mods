"""blender -b --factory-startup -P stage.py : body + head + hair + one merged armature -> _work/stage_<who>.blend (reads the bases, never writes them)"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
def dbmesh(db,skip,material):
    c=sqlite3.connect(f"file:{db}?mode=ro",uri=True);out=[]
    for m,p,a in c.execute("select mesh,part,attributes from parts order by 1,2").fetchall():
        if skip(m,p,a or ""):continue
        R=np.array(c.execute("select position_x,position_y,position_z,uv_1_u,uv_1_v from vertices where mesh=? and part=? order by vertex_id",(m,p)).fetchall());F=np.array(c.execute("select vertex_id from indices where mesh=? and part=? order by index_id",(m,p)).fetchall()).reshape(-1,3)
        if not len(R):continue
        me=bpy.data.meshes.new("h");me.from_pydata(np.stack([R[:,0],-R[:,2],R[:,1]],1).tolist(),[],F.tolist());uv=me.uv_layers.new();li=np.array([l.vertex_index for l in me.loops]);uv.data.foreach_set("uv",np.stack([R[li,3],1-R[li,4]],1).astype(np.float32).ravel())
        for q in me.polygons:q.use_smooth=True
        me.materials.append(material(m,p));o=bpy.data.objects.new("h",me);bpy.context.scene.collection.objects.link(o);out.append(o)
    return out
def alphamat(name,col,png):
    m=mat(col).copy();m.name="neku_"+name;nt=m.node_tree;t=nt.nodes.new("ShaderNodeTexImage");im=bpy.data.images.load(png);im.colorspace_settings.name="Non-Color";im.alpha_mode="CHANNEL_PACKED";t.image=im
    b=next(x for x in nt.nodes if x.type=="BSDF_PRINCIPLED");g=nt.nodes.new("ShaderNodeMath");g.operation="GREATER_THAN";g.inputs[1].default_value=.45;nt.links.new(t.outputs["Alpha"],g.inputs[0]);nt.links.new(g.outputs[0],b.inputs["Alpha"]);return m
for who,base,fac,hir in(("miqote","tbsex_base","c0701f0001_fac","c0701h0001_hir"),("lalafell","flux_base","c1101f0001_fac","c1101h0001_hir")):
    bpy.ops.wm.open_mainfile(filepath=f"E:/custom14mods/_bases/{base}.blend")
    keep=[];bones={}
    for o in list(bpy.data.objects):
        if o.type=="ARMATURE":
            bpy.context.view_layer.objects.active=o;mw=o.matrix_world
            for b in o.data.bones:
                if b.name.startswith("iv_") or b.name in bones:continue
                bones[b.name]=(mw@b.matrix_local,b.parent.name if b.parent else None)
    for o in list(bpy.data.objects):
        if o.type!="MESH":continue
        if not o.data.vertices or any("top_e" in m.name for m in o.data.materials if m):continue
        me=o.data.copy();me.transform(o.matrix_world);n=bpy.data.objects.new("body",me);n["src"]=o.name;bpy.context.scene.collection.objects.link(n)
        und="dwn" in o.name and any("e0000_dwn" in m.name for m in me.materials if m)
        def base(b):   # IVCS-only bones fold back into the vanilla bone they hang from
            if not b.startswith("iv_"):return b
            sd=b[-2:] if b[-2:] in("_l","_r") else "_l"
            if b.startswith("iv_asi_"):return "j_asi_e"+sd
            for f in("hito","naka","kusu","ko","oya"):
                if b.startswith(f"iv_{f}_"):return f"j_{f}_b"+sd
            return {"iv_daitai_phys":"j_asi_a"+sd,"iv_shiri":"j_kosi","iv_kuritto":"j_kosi","iv_fukubu_phys":"j_sebo_a","iv_kyokin_phys":"j_sebo_c","iv_nitoukin":"j_ude_a"+sd}.get(b[:-2] if b[-2:] in("_l","_r") else b,"j_kosi")
        old=[g.name for g in o.vertex_groups];acc={}
        for v in me.vertices:
            for g in v.groups:acc.setdefault(base(old[g.group]),{}).setdefault(v.index,0);acc[base(old[g.group])][v.index]+=g.weight
        n.vertex_groups.clear()
        for b_,d_ in acc.items():
            g=n.vertex_groups.new(name=b_)
            for i_,w_ in d_.items():g.add([i_],w_,"REPLACE")
        me.materials.clear();me.materials.append(mat("black" if und else "skin"))
        for q in me.polygons:q.material_index=0;q.use_smooth=True
        keep.append(n)
    for o in list(bpy.data.objects):
        if o not in keep:bpy.data.objects.remove(o,do_unlink=True)
    for o in keep:
        for sl in ("shape_keys",):
            if o.data.shape_keys:o.shape_key_clear()
    foot=[o for o in keep if "_sho" in o["src"]];rest=[o for o in keep if o not in foot]
    B=join("Body",rest);
    if foot:FT=join("Body feet",foot)
    H=os.path.join(W,"heads")
    f=join("Face",dbmesh(f"{H}/{fac}/{fac}.db",lambda m,p,a:"atr_fv_b" in a or "atr_fv_c" in a or "atr_mim" in a or (m in(1,2,) and who=="miqote" and a!="") or "atr_hig" in a or (who=="lalafell" and m in(1,2,4)),lambda m,p:mat("eye") if (who=="miqote" and m==4) or (who=="lalafell" and m==5) else alphamat("brow","hair",f"{H}/{fac}/mt_{fac[:10]}_etc_a_n.png") if (who=="miqote" and m==2) or (who=="lalafell" and m in(3,)) else mat("eye") if m in(4,) else mat("skin")))
    hm=alphamat("hair_alpha","hair",f"{H}/{hir}/mt_{hir}_a_n.png")
    h=join("Hair",dbmesh(f"{H}/{hir}/{hir}.db",lambda m,p,a:False,lambda m,p:hm))
    c=sqlite3.connect(f"file:{H}/{fac}/{fac}.db?mode=ro",uri=True);sk={r[0]:(r[1],np.array(r[2:],float).reshape(4,4)) for r in c.execute("select * from skeleton")}
    def glob(b):
        p,m=sk[b];return glob(p)@m if p in sk else m
    kao=glob("j_kao")[:3,3];kao=Vector((kao[0],-kao[2],kao[1]));print(who,"j_kao",kao,{b:glob(b)[:3,3].round(3).tolist() for b in sk if "mimi" in b or b=="j_ago"})
    ad=bpy.data.armatures.new("Skeleton");A=bpy.data.objects.new("Skeleton",ad);bpy.context.scene.collection.objects.link(A);bpy.ops.object.select_all(action="DESELECT");bpy.context.view_layer.objects.active=A;A.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
    if "j_kao" not in bones:
        k=bones["j_kubi"][0].copy();k.translation=kao;bones["j_kao"]=(k,"j_kubi")
    for n,(m,p) in bones.items():
        e=ad.edit_bones.new(n);e.head=(0,0,0);e.tail=(0,.03,0);e.matrix=m
    for n,(m,p) in bones.items():
        if p in bones:ad.edit_bones[n].parent=ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.data.objects:print("  ",o.name,o.type,len(o.data.vertices) if o.type=="MESH" else len(o.data.bones))
    bpy.ops.wm.save_as_mainfile(filepath=f"{W}/stage_{who}.blend",compress=True)
