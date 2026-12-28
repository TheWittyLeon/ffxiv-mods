"""blender -b <blockout.blend> -P check.py -- [pose]  numeric poke-through: how many skin (or inner-layer) points sit outside the cloth that should cover them.
With 'pose' the skeleton is bent first and a render sheet is written."""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
import mathutils
D=bpy.data.objects;A=D["Skeleton"];pose=sys.argv[-1]=="pose"
if pose:
    def rot(b,ax,deg):
        pb=A.pose.bones[b];m=pb.bone.matrix_local.to_3x3();q=mathutils.Quaternion(m.inverted()@Vector(ax),math.radians(deg));pb.rotation_mode="QUATERNION";pb.rotation_quaternion=q
    rot("j_asi_a_l",(1,0,0),-35);rot("j_asi_b_l",(1,0,0),20);rot("j_asi_c_l",(1,0,0),20);rot("j_asi_a_r",(1,0,0),15);rot("j_asi_c_r",(1,0,0),15);rot("j_ude_a_l",(0,1,0),35);rot("j_ude_a_r",(0,1,0),-35);rot("j_kao",(0,0,1),25);rot("j_sebo_b",(0,0,1),8)
bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
def ev(n):
    o=D[n].evaluated_get(dg);me=o.to_mesh();P=np.array([o.matrix_world@v.co for v in me.vertices]);F=[tuple(q.vertices) for q in me.polygons];return P,F
T={n:Surf(*ev(n)) for n in("Neku Top","Neku Shorts","Neku Belt","Neku Shoes","Neku Headphones","Neku Player")}
def poke(P,N,S,reach,cloth=None):
    c=[];
    for q,n in zip(P,N):
        if n@n<.5:continue
        if cloth is not None and (q[2]<cloth or q[:2]@n[:2]<=0):continue   # outer layer above the crotch only
        h=S.b.ray_cast(Vector(q),Vector(-n),reach)
        if h[0] is None or np.array(h[1])@n<.3:continue
        g=S.b.ray_cast(Vector(q),Vector(n),.3) if cloth is None else S.b.ray_cast(Vector(q),Vector(n),reach*2.5)      # still covered from outside -> only a double layer, not a poke
        if g[0] is None and (cloth is not None or not any(t.b.ray_cast(Vector(q)+Vector(n)*1e-4,Vector(n),.3)[0] is not None for t in T.values())):c.append((h[3],q))
    return c
R=.012 if max(v[2] for v in T["Neku Headphones"].P)>1.2 else .008
for a,bs in(("Body",("Neku Top","Neku Shorts","Neku Shoes")),("Body feet",("Neku Shoes",)),("Neku Shorts",("Neku Top","Neku Belt")),("Face",("Neku Top","Neku Headphones")),("Hair",("Neku Headphones","Neku Top"))):
    if a not in D or not len(D[a].data.vertices):continue
    s=Surf(*ev(a))
    for b in bs:
        c=poke(s.P,s.N,T[b],R,(T["Neku Belt"].P[:,2].max()-R*5) if a=="Neku Shorts" else None);print(f"POKE {'posed ' if pose else ''}{a} through {b}: {len(c)}"+(f" worst {max(x[0] for x in c)*1000:.1f} mm around {np.mean([x[1] for x in c],0).round(3).tolist()}" if c else ""))
if pose:bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--")+1],copy=True)
