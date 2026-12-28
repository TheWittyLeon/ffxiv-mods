import bpy,sys,os,sqlite3,math,numpy as np
W=os.path.dirname(os.path.abspath(__file__));a=sys.argv[sys.argv.index("--")+1:];slot,out=a[:2]
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
F=sorted(f for f in os.listdir(W+"/m") if f.endswith(slot+".db"));N=10 if slot=="top" else 11;dx=1.15 if slot=="top" else .75;dz=1.45 if slot=="top" else 1.25
m=bpy.data.materials.new("g");m.use_nodes=True;m.use_backface_culling=False
pal=[(.55,.6,.7),(.75,.55,.4),(.45,.65,.5),(.65,.45,.6),(.7,.68,.4)]
ms=[]
for c in pal:
    q=bpy.data.materials.new("c");q.use_nodes=True;b=next(n for n in q.node_tree.nodes if n.type=="BSDF_PRINCIPLED");b.inputs["Base Color"].default_value=(*c,1);b.inputs["Roughness"].default_value=.7;ms.append(q)
for i,f in enumerate(F):
    c=sqlite3.connect(f"file:{W}/m/{f}?mode=ro",uri=True);X=(i%N)*dx;row=i//N
    for k,(me,p,at) in enumerate(c.execute("select mesh,part,attributes from parts order by 1,2").fetchall()):
        R=np.array(c.execute("select position_x,position_y,position_z from vertices where mesh=? and part=? order by vertex_id",(me,p)).fetchall());T=np.array(c.execute("select vertex_id from indices where mesh=? and part=? order by index_id",(me,p)).fetchall()).reshape(-1,3)
        if not len(R):continue
        for bk in(0,1):
            s=-1 if bk else 1;V=np.stack([R[:,0]*s+X,-R[:,2]*s,R[:,1]-row*2*dz-bk*dz],1);d=bpy.data.meshes.new("x");d.from_pydata(V.tolist(),[],T.tolist());d.materials.append(ms[me%5]);d.polygons.foreach_set("use_smooth",[True]*len(T));o=bpy.data.objects.new("x",d);sc.collection.objects.link(o)
    t=bpy.data.curves.new("t","FONT");t.body=f[1:5];t.size=.12;o=bpy.data.objects.new("t",t);o.rotation_euler=(math.pi/2,0,0);z0=1.6 if slot=="top" else 1.1;o.location=(X-.5*dx+.05,-1,z0-row*2*dz);sc.collection.objects.link(o)
w=bpy.data.worlds.new("w");sc.world=w;w.use_nodes=True;b=next(n for n in w.node_tree.nodes if n.type=="BACKGROUND");b.inputs[0].default_value=(.8,.8,.85,1);b.inputs[1].default_value=.45
for r,e in(((50,0,35),2.5),((60,0,-60),.8)):
    l=bpy.data.objects.new("l",bpy.data.lights.new("l","SUN"));l.data.energy=e;l.rotation_euler=[math.radians(x) for x in r];sc.collection.objects.link(l)
rows=math.ceil(len(F)/N);ww=N*dx;hh=rows*2*dz;c=bpy.data.objects.new("c",bpy.data.cameras.new("c"));c.data.type="ORTHO";c.data.ortho_scale=max(ww,hh);sc.collection.objects.link(c);sc.camera=c;c.rotation_euler=(math.pi/2,0,0);top=(1.75 if slot=="top" else 1.2);c.location=(ww/2-dx/2,-20,top-hh/2);c.data.clip_end=100
try:sc.render.engine="BLENDER_EEVEE"
except TypeError:sc.render.engine="BLENDER_EEVEE_NEXT"
sc.view_settings.view_transform="Standard";sc.render.resolution_x=2400;sc.render.resolution_y=int(2400*hh/ww);sc.render.filepath=out;bpy.ops.render.render(write_still=True)
