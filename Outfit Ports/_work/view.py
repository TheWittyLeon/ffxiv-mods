"""blender -b --factory-startup -P view.py -- spec.json
spec: {out, res:[w,h], rows? , panels:[{items:[{db, meshes:[..]|null, parts:null, tex|color, shape?:name}], view:[x,y,z], target:[x,y,z], scale}]}
Each panel rendered on its own then tiled by numpy."""
import bpy,sys,json,sqlite3,math,os,tempfile
import numpy as np
from mathutils import Vector
S=json.load(open(sys.argv[-1],encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
for e in("BLENDER_EEVEE_NEXT","BLENDER_EEVEE"):
    try: sc.render.engine=e;break
    except TypeError: pass
sc.view_settings.view_transform="Standard"
w=bpy.data.worlds.new("w");sc.world=w;w.use_nodes=True
bg=next(n for n in w.node_tree.nodes if n.type=="BACKGROUND");bg.inputs[0].default_value=(.55,.57,.62,1);bg.inputs[1].default_value=.45
rig=bpy.data.objects.new("rig",None);sc.collection.objects.link(rig)
for rot,en in(((50,0,35),1.9),((65,0,-60),.7),((-60,0,180),.5)):
    l=bpy.data.objects.new("l",bpy.data.lights.new("l","SUN"));sc.collection.objects.link(l);l.parent=rig
    l.rotation_euler=[math.radians(x) for x in rot];l.data.energy=en;l.data.angle=.1;l.data.use_shadow=(en>1.5)
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c"));sc.collection.objects.link(cam);sc.camera=cam;cam.data.type="ORTHO"
def material(it):
    m=bpy.data.materials.new("m");m.use_nodes=True;nt=m.node_tree
    b=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED");b.inputs["Roughness"].default_value=it.get("rough",.7);b.inputs["Metallic"].default_value=it.get("metal",0)
    if it.get("tex"):
        t=nt.nodes.new("ShaderNodeTexImage");t.image=bpy.data.images.load(os.path.abspath(it["tex"]))
        if it.get("tint"):
            t2=nt.nodes.new("ShaderNodeMix");t2.data_type="RGBA";t2.blend_type="MULTIPLY";t2.inputs[0].default_value=1
            nt.links.new(t.outputs[0],t2.inputs[6]);t2.inputs[7].default_value=(*it["tint"],1);nt.links.new(t2.outputs[2],b.inputs["Base Color"])
        else: nt.links.new(t.outputs[0],b.inputs["Base Color"])
        if it.get("alpha",False): 
            nt.links.new(t.outputs[1],b.inputs["Alpha"])
    else: b.inputs["Base Color"].default_value=(*it.get("color",(.8,.62,.52)),1)
    if it.get("normal"):
        t=nt.nodes.new("ShaderNodeTexImage");im=bpy.data.images.load(os.path.abspath(it["normal"]));im.colorspace_settings.name="Non-Color";im.alpha_mode="CHANNEL_PACKED";t.image=im
        sp=nt.nodes.new("ShaderNodeSeparateColor");cb=nt.nodes.new("ShaderNodeCombineColor");cb.inputs[2].default_value=1
        nt.links.new(t.outputs[0],sp.inputs[0]);nt.links.new(sp.outputs[0],cb.inputs[0]);nt.links.new(sp.outputs[1],cb.inputs[1])
        n=nt.nodes.new("ShaderNodeNormalMap");nt.links.new(cb.outputs[0],n.inputs["Color"]);nt.links.new(n.outputs[0],b.inputs["Normal"])
    return m
def build(it):
    c=sqlite3.connect(it["db"]);out=[]
    for mesh,part in c.execute("select mesh,part from parts order by 1,2").fetchall():
        if it.get("meshes") is not None and mesh not in it["meshes"]: continue
        if it.get("parts") is not None and part not in it["parts"]: continue
        R=np.array(c.execute("select position_x,position_y,position_z,normal_x,normal_y,normal_z,uv_1_u,uv_1_v from vertices where mesh=? and part=? order by vertex_id",(mesh,part)).fetchall())
        F=np.array(c.execute("select vertex_id from indices where mesh=? and part=? order by index_id",(mesh,part)).fetchall()).reshape(-1,3)
        if not len(R): continue
        P=np.stack([R[:,0],-R[:,2],R[:,1]],1)+np.array(it.get("offset",(0,0,0)));N=np.stack([R[:,3],-R[:,5],R[:,4]],1)
        me=bpy.data.meshes.new("m");me.from_pydata(P.tolist(),[],F.tolist())
        uv=me.uv_layers.new();li=np.array([l.vertex_index for l in me.loops]);U=np.stack([R[li,6],1+0*R[li,7]-R[li,7]],1) if it.get("vflip",True) else R[li,6:8]
        uv.data.foreach_set("uv",U.astype(np.float32).ravel())
        for p in me.polygons:p.use_smooth=True
        if len(me.loops)==len(F)*3: me.normals_split_custom_set_from_vertices(N.tolist())
        o=bpy.data.objects.new("o",me);sc.collection.objects.link(o);o.data.materials.append(material(it));out.append(o)
    return out
W,H=S["res"];tiles=[];tmp=tempfile.mkdtemp()
sc.render.resolution_x,sc.render.resolution_y=W,H
cache={}
for i,p in enumerate(S["panels"]):
    for o in [o for o in bpy.data.objects if o.type=="MESH"]: o.hide_render=True
    for it in p["items"]:
        k=json.dumps(it)
        if k not in cache: cache[k]=build(it)
        for o in cache[k]: o.hide_render=False
    d=Vector(p["view"]).normalized();cam.location=Vector(p["target"])+d*5;cam.rotation_euler=d.to_track_quat("Z","Y").to_euler();cam.data.ortho_scale=p["scale"]
    rig.rotation_euler=(0,0,math.atan2(d.x,-d.y))
    sc.render.filepath=os.path.join(tmp,f"{i}.png");bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(sc.render.filepath);a=np.empty(W*H*4,np.float32);im.pixels.foreach_get(a);tiles.append(a.reshape(H,W,4))
n=S.get("cols",len(tiles));rows=[]
for r in range(0,len(tiles),n):
    t=tiles[r:r+n];t+=[np.ones_like(tiles[0])]*(n-len(t));rows.append(np.concatenate(t,1))
A=np.concatenate(rows[::-1],0)
im=bpy.data.images.new("o",A.shape[1],A.shape[0]);im.pixels.foreach_set(A.ravel());im.filepath_raw=os.path.abspath(S["out"]);im.file_format="PNG";im.save();print("SAVED",S["out"])
