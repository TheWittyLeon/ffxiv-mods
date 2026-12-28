"""blender -b <blend> -P poses.py -- <who> <outdir> <pose> : pose, measure layers showing through each other, save a posed copy"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
import mathutils
who,out,nm=sys.argv[-3:];D=bpy.data.objects;A=D["Skeleton"];X=(1,0,0);Y=(0,1,0);Z=(0,0,1);la=who=="lalafell";ad=22 if la else 25
def leg(s,h,k,o=0):return [("j_asi_a"+s,X,-h),("j_asi_b"+s,X,k*.5),("j_asi_c"+s,X,k*.5),("j_asi_a"+s,Y,o*(-1 if s=="_l" else 1))]
def arms(l,r=None):return [("j_ude_a_l",Y,l),("j_ude_a_r",Y,-(l if r is None else r))]
POSE=dict(rest=[],idle=arms(ad-7)+[("j_ude_b_l",X,-18),("j_ude_b_r",X,-18),("j_kao",Z,8)],armsdown=arms(ad+(4 if la else 7)),
 legup=arms(ad-6)+leg("_l",60,65)+[("j_sebo_b",X,3)],sitting=arms(ad-8)+[("j_ude_b_l",X,-25),("j_ude_b_r",X,-25)]+leg("_l",80,80,6)+leg("_r",80,80,6),
 running=arms(ad-6)+[("j_ude_a_l",X,35),("j_ude_a_r",X,-35),("j_ude_b_l",X,-55),("j_ude_b_r",X,-60),("j_sebo_a",X,8),("j_sebo_b",Z,8)]+leg("_l",48,45)+leg("_r",-28,55))
for pb in A.pose.bones:pb.rotation_mode="QUATERNION";pb.rotation_quaternion=(1,0,0,0)
acc={}
H={"_l":0,"_r":0}
for b,ax,deg in POSE[nm]:
    if b[:-2]=="j_asi_a" and ax==X:H[b[-2:]]=-deg
def follow(s,h):
    """stand-in for the game's own skirt animation: front panels ride on a lifted thigh, back panels on a thigh swung back"""
    f=h*(.96 if h>0 else .30);b_=h*(.12 if h>0 else 1.02);d=h*(.52 if h>0 else .72);o=1 if s=="_l" else -1;return [("j_sk_f_a"+s,X,-f),("j_sk_f_b"+s,X,max(0,h)*.16),("j_sk_b_a"+s,X,-b_),("j_sk_s_a"+s,X,-d),("j_sk_s_a"+s,Y,-o*abs(h)*.05)]
SK=follow("_l",H["_l"])+follow("_r",H["_r"])
for b,ax,deg in POSE[nm]+SK:
    pb=A.pose.bones[b];m=pb.bone.matrix_local.to_3x3();acc[b]=acc.get(b,mathutils.Quaternion())@mathutils.Quaternion(m.inverted()@Vector(ax),math.radians(deg));pb.rotation_quaternion=acc[b]
bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
def ev(n):
    o=D[n].evaluated_get(dg);me=o.to_mesh();return Surf([o.matrix_world@v.co for v in me.vertices],[tuple(q.vertices) for q in me.polygons])
T={n:ev(n) for n in("Prince Coat","Prince Trousers","Prince Boots","Prince Gloves","Prince Cape")};Rr=.008 if la else .012
for a,b in(("Prince Trousers","Prince Coat"),("Prince Trousers","Prince Boots"),("Prince Coat","Prince Cape"),("Prince Boots","Prince Coat"),("Prince Gloves","Prince Coat"),("Prince Boots","Prince Cape")):
    c=[]
    for v_,(q,n) in enumerate(zip(T[a].P,T[a].N)):
        if a=="Prince Trousers" and D[a].data.vertices[v_].co.z>(.44 if la else 1.05):continue
        h=T[b].b.ray_cast(Vector(q),Vector(-n),Rr)
        if h[0] is None or np.array(h[1])@n<.3:continue
        if any(t.b.ray_cast(Vector(q)+Vector(n)*2e-4,Vector(n),.3)[0] is not None for t in T.values()):continue
        c.append((h[3],q))
    print(f"POKE {who} {nm}: {a[7:]} through {b[7:]}: {len(c)}"+(f" worst {max(x[0] for x in c)*1000:.1f} mm around {np.mean([x[1] for x in c],0).round(3).tolist()}" if c else ""))
for a,b in(("Prince Boots fur","Prince Coat"),("Prince Boots fur.001","Prince Coat"),("Prince Coat tails","Prince Coat")):
    if a not in D:continue
    f=ev(a);n=0
    for q in f.P:
        for d in((.6,-.7,.2),(-.6,-.7,.2),(1,0,.1),(-1,0,.1)):
            d=np.array(d)/np.linalg.norm(d)
            if T[b].b.ray_cast(Vector(q-d*.03),Vector(d),.03)[0] is not None and T[b].b.ray_cast(Vector(q+d*1e-4),Vector(d),.4)[0] is None:n+=1;break
    print(f"FURPOKE {who} {nm}: {a[7:]} through {b[7:]}: {n}")
wa=.46 if la else 1.10;cf=[f for f in T["Prince Coat"].F if max(T["Prince Coat"].P[i][2] for i in f)<wa and max(abs(T["Prince Coat"].P[i][0]) for i in f)<(.16 if la else .27)];sk=Surf(T["Prince Coat"].P,cf)
for a in("Prince Gloves","Prince Cape"):print(f"CROSS {who} {nm}: {a[7:]} x coat skirt {len(T[a].b.overlap(sk.b))} pairs")
print("CHECKED",who,nm);bpy.ops.wm.save_as_mainfile(filepath=f"{out}/v_{who}_{nm}.blend",copy=True)
