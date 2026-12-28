"""blender -b <v2.blend> -P poses.py -- <who> <outdir> <pose,pose..> : pose, count poke-through, render front + 3/4 of each"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
import mathutils
who,out,names=sys.argv[-3:];D=bpy.data.objects;A=D["Skeleton"];X=(1,0,0);Y=(0,1,0);Z=(0,0,1);la=who=="lalafell"
ad=22 if la else 25
def leg(s,h,k,out_=0):return [("j_asi_a"+s,X,-h),("j_asi_b"+s,X,k*.5),("j_asi_c"+s,X,k*.5),("j_asi_a"+s,Y,out_*(-1 if s=="_l" else 1))]
def arms(l,r=None):return [("j_ude_a_l",Y,l),("j_ude_a_r",Y,-(l if r is None else r))]
POSE=dict(idle=arms(ad-7)+[("j_ude_b_l",X,-18),("j_ude_b_r",X,-18),("j_kao",Z,8)],
 armsdown=arms(ad+(4 if la else 7)),
 legup=arms(ad-6)+leg("_l",60,65)+[("j_sebo_b",X,3)],
 sitting=arms(ad-8)+[("j_ude_b_l",X,-25),("j_ude_b_r",X,-25)]+leg("_l",80,80,6)+leg("_r",80,80,6),
 running=arms(ad-6)+[("j_ude_a_l",X,35),("j_ude_a_r",X,-35),("j_ude_b_l",X,-55),("j_ude_b_r",X,-60),("j_sebo_a",X,8),("j_sebo_b",Z,8)]+leg("_l",48,45)+leg("_r",-28,55))
bpy.context.scene.render.film_transparent=False
def poke(P,N,S,reach,all_):
    c=[]
    for q,n in zip(P,N):
        if n@n<.5:continue
        h=S.b.ray_cast(Vector(q),Vector(-n),reach)
        if h[0] is None or np.array(h[1])@n<.3:continue
        if any(t.b.ray_cast(Vector(q)+Vector(n)*1e-4,Vector(n),.3)[0] is not None for t in all_):continue
        c.append((h[3],q))
    return c
for nm in names.split(","):
    if nm.startswith("a="):POSE[nm]=arms(float(nm[2:]))
    for pb in A.pose.bones:pb.rotation_mode="QUATERNION";pb.rotation_quaternion=(1,0,0,0)
    acc={}
    for b,ax,deg in POSE.get(nm,[]):
        pb=A.pose.bones[b];m=pb.bone.matrix_local.to_3x3();acc[b]=acc.get(b,mathutils.Quaternion())@mathutils.Quaternion(m.inverted()@Vector(ax),math.radians(deg));pb.rotation_quaternion=acc[b]
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    def ev(n):
        o=D[n].evaluated_get(dg);me=o.to_mesh();return Surf([o.matrix_world@v.co for v in me.vertices],[tuple(q.vertices) for q in me.polygons])
    T={n:ev(n) for n in("Neku Top","Neku Shorts","Neku Belt","Neku Shoes","Neku Headphones","Neku Player","Neku Wristband")};Rr=.008 if la else .012
    for a,bs in tuple(x for x in(("Body",("Neku Top","Neku Shorts","Neku Shoes","Neku Wristband")),("Body feet",("Neku Shoes",)),("Neku Shorts",("Neku Top",)),("Hair",("Neku Headphones","Neku Top")),("Kitty Ears",("Neku Headphones",)),("Face",("Neku Top",))) if x[0] in D):
        s=T.get(a) or ev(a)
        for b in bs:
            if a=="Neku Shorts":
                k=[i for i in range(len(s.P)) if s.P[i][2]>T["Neku Belt"].P[:,2].max()-.005 and s.P[i][:2]@s.N[i][:2]>0];P_,N_=s.P[k],s.N[k]
            else:P_,N_=s.P,s.N
            c=poke(P_,N_,T[b],Rr,T.values())
            if c:print(f"POKE {who} {nm}: {a} through {b}: {len(c)} worst {max(x[0] for x in c)*1000:.1f} mm around {np.mean([x[1] for x in c],0).round(3).tolist()}")
    print("CHECKED",who,nm);nm.startswith("a=") or bpy.ops.wm.save_as_mainfile(filepath=f"{out}/p_{who}_{nm}.blend",copy=True)
