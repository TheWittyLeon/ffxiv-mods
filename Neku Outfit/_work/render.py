"""blender -b file.blend -P render.py -- out.png WxH views target_z scale [hide,comma] [tx,ty]
views: front,back,left,right,q (3/4 front), q2 (other 3/4 front), qb (3/4 back), top. Same light rig as Outfit Ports/_work/view.py"""
import bpy,sys,math,os,tempfile,numpy as np
from mathutils import Vector
a=sys.argv[sys.argv.index("--")+1:];out,res,views,tz,scale=a[:5];W,H=map(int,res.split("x"));hide=a[5].split(",") if len(a)>5 else [];tx,ty=map(float,a[6].split(",")) if len(a)>6 else (0,0)
sc=bpy.context.scene
for o in list(bpy.data.objects):
    if o.type in("LIGHT","CAMERA"):bpy.data.objects.remove(o)
    elif o.name in hide:o.hide_render=True
    elif "+"+o.name in hide:o.hide_render=False   # "show=": +name turns a hidden piece on
for e in("BLENDER_EEVEE_NEXT","BLENDER_EEVEE"):
    try:sc.render.engine=e;break
    except TypeError:pass
sc.view_settings.view_transform="Standard";w=bpy.data.worlds.new("w");sc.world=w;w.use_nodes=True
bg=next(n for n in w.node_tree.nodes if n.type=="BACKGROUND");bg.inputs[0].default_value=(.55,.57,.62,1);bg.inputs[1].default_value=.5
rig=bpy.data.objects.new("rig",None);sc.collection.objects.link(rig)
for rot,en in(((50,0,35),2.1),((65,0,-60),.8),((-60,0,180),.5)):
    l=bpy.data.objects.new("l",bpy.data.lights.new("l","SUN"));sc.collection.objects.link(l);l.parent=rig;l.rotation_euler=[math.radians(x) for x in rot];l.data.energy=en;l.data.angle=.1;l.data.use_shadow=en>1.5
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c"));sc.collection.objects.link(cam);sc.camera=cam;cam.data.type="ORTHO";cam.data.ortho_scale=float(scale)
sc.render.resolution_x,sc.render.resolution_y=W,H;sc.render.resolution_percentage=100
V=dict(front=(0,-1,0),back=(0,1,0),left=(1,0,0),right=(-1,0,0),q=(-.75,-1,.18),q2=(.75,-1,.18),qb=(.8,1,.2),top=(0,-.5,1),low=(-.4,-1,-.35))
T=[];tmp=tempfile.mkdtemp()
for i,v in enumerate(views.split(",")):
    d=Vector(V[v]).normalized();cam.location=Vector((tx,ty,float(tz)))+d*5;cam.rotation_euler=d.to_track_quat("Z","Y").to_euler();rig.rotation_euler=(0,0,math.atan2(d.x,-d.y))
    sc.render.filepath=os.path.join(tmp,f"{i}.png");bpy.ops.render.render(write_still=True);im=bpy.data.images.load(sc.render.filepath);p=np.empty(W*H*4,np.float32);im.pixels.foreach_get(p);T.append(p.reshape(H,W,4))
A=np.concatenate(T,1);im=bpy.data.images.new("o",A.shape[1],A.shape[0]);im.pixels.foreach_set(A.ravel());im.filepath_raw=os.path.abspath(out);im.file_format="PNG";im.save();print("SAVED",out)
