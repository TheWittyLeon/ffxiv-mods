"""blender -b <blend> -P poses.py -- <who> <outdir> <pose> : pose, measure layers showing through each other, save a posed copy"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
import mathutils
who,out,nm=sys.argv[-3:];D=bpy.data.objects;A=D["Skeleton"];X=(1,0,0);Y=(0,1,0);Z=(0,0,1);la=who=="lalafell";ad=22 if la else 25
def leg(s,h,k,o=0):return [("j_asi_a"+s,X,-h),("j_asi_b"+s,X,k*.5),("j_asi_c"+s,X,k*.5),("j_asi_a"+s,Y,o*(-1 if s=="_l" else 1))]
def arms(l,r=None):return [("j_ude_a_l",Y,l),("j_ude_a_r",Y,-(l if r is None else r))]
POSE=dict(rest=[],idle=arms(ad-7)+[("j_ude_b_l",X,-18),("j_ude_b_r",X,-18),("j_kao",Z,8)],armsdown=arms(ad+(4 if la else 7)),
 legup=arms(ad-6)+leg("_l",60,65)+[("j_sebo_b",X,3)],sitting=arms(ad-8)+[("j_ude_b_l",X,-25),("j_ude_b_r",X,-25)]+leg("_l",80,80,6)+leg("_r",80,80,6),
 armsup=arms(-75)+[('j_ude_b_l',X,-20),('j_ude_b_r',X,-20)],
 running=arms(ad-6)+[("j_ude_a_l",X,35),("j_ude_a_r",X,-35),("j_ude_b_l",X,-55),("j_ude_b_r",X,-60),("j_sebo_a",X,8),("j_sebo_b",Z,8)]+leg("_l",48,45)+leg("_r",-28,55))
for pb in A.pose.bones:pb.rotation_mode="QUATERNION";pb.rotation_quaternion=(1,0,0,0)
acc={}
H={"_l":0,"_r":0}
for b,ax,deg in POSE[nm]:
    if b[:-2]=="j_asi_a" and ax==X:H[b[-2:]]=-deg
def follow(s,h):
    """stand-in for the game's own skirt animation: front panels ride on a lifted thigh, back panels on a thigh swung back"""
    f=h*(.96 if h>0 else .30);b_=h*(.12 if h>0 else 1.02);d=h*(.52 if h>0 else .72);o=1 if s=="_l" else -1;return [("j_sk_f_a"+s,X,-f),("j_sk_f_b"+s,X,max(0,h)*.50),("j_sk_b_a"+s,X,-b_),("j_sk_s_a"+s,X,-d),("j_sk_s_a"+s,Y,-o*abs(h)*.05)]
SK=follow("_l",H["_l"])+follow("_r",H["_r"])
for b,ax,deg in POSE[nm]+SK:
    pb=A.pose.bones[b];m=pb.bone.matrix_local.to_3x3();acc[b]=acc.get(b,mathutils.Quaternion())@mathutils.Quaternion(m.inverted()@Vector(ax),math.radians(deg));pb.rotation_quaternion=acc[b]
bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
def ev(n):
    o=D[n].evaluated_get(dg);me=o.to_mesh();return Surf([o.matrix_world@v.co for v in me.vertices],[tuple(q.vertices) for q in me.polygons])
T={n:ev(n) for n in("Edward Top","Edward Top under coat","Edward Jacket","Edward Jacket under coat","Edward Coat","Edward Trousers","Edward Belt","Edward Gloves","Edward Boots","Body")};Rr=.010 if la else .016
def poke(a,bs,cov):
    c=[]
    for v_,(q,n) in enumerate(zip(T[a].P,T[a].N)):
        for b in bs:
            h=T[b].b.ray_cast(Vector(q),Vector(-n),Rr)
            if h[0] is None or np.array(h[1])@n<.3:continue
            if any(T[t].b.ray_cast(Vector(q)+Vector(n)*2e-4,Vector(n),1.2)[0] is not None for t in cov):continue
            c.append((h[3],q,D[a].data.vertices[v_].co[:]));break
    if c:print(f"POKE {who} {nm}: {a} through {'/'.join(bs)}: {len(c)} worst {max(x[0] for x in c)*1000:.1f} mm around {np.mean([x[1] for x in c],0).round(3).tolist()} rest min {np.min([np.abs(x[2]) for x in c],0).round(3).tolist()} max {np.max([np.abs(x[2]) for x in c],0).round(3).tolist()}")
base=["Edward Top under coat","Edward Jacket under coat","Edward Trousers","Edward Belt","Edward Gloves","Edward Boots"];al=base+["Edward Coat"]
for a in("Edward Top under coat","Edward Jacket under coat","Edward Trousers","Edward Belt","Edward Boots","Edward Gloves"):poke(a,["Edward Coat"],al)
off=["Edward Top","Edward Jacket","Edward Trousers","Edward Belt","Edward Gloves","Edward Boots"];poke("Edward Top under coat",["Edward Jacket under coat"],base);poke("Edward Top",["Edward Jacket"],off);poke("Edward Top",["Edward Trousers"],off);poke("Edward Jacket",["Edward Gloves"],off);poke("Edward Trousers",["Edward Boots"],base);poke("Edward Jacket under coat",["Edward Gloves"],base);poke("Body",["Edward Trousers","Edward Top under coat","Edward Jacket under coat","Edward Coat"],al);poke("Body",["Edward Trousers","Edward Top","Edward Jacket"],off)
for n in al:
    E_=np.array([e.vertices for e in D[n].data.edges]);P0=np.array([v.co for v in D[n].data.vertices]);l0=np.linalg.norm(P0[E_[:,0]]-P0[E_[:,1]],axis=1);l1=np.linalg.norm(T[n].P[E_[:,0]]-T[n].P[E_[:,1]],axis=1);k=(l1-l0)>(.022 if la else .036)
    if k.any():print(f"STRETCH {who} {nm}: {n} {k.sum()} edges worst +{(l1-l0).max()*1000:.0f} mm around {P0[E_[k][:,0]].mean(0).round(3).tolist()}")
print("CHECKED",who,nm);bpy.ops.wm.save_as_mainfile(filepath=f"{out}/v_{who}_{nm}.blend",copy=True)
