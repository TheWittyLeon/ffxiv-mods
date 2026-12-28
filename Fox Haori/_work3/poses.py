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
T={n:ev(n) for n in("Fox Tee","Fox Trousers","Fox Haori","Fox Shirt","Fox Socks","Fox Shoes","Body")};Rr=.010 if la else .016
def poke(a,bs,cov,flt=None):
    c=[]
    for v_,(q,n) in enumerate(zip(T[a].P,T[a].N)):
        if flt and not flt(D[a].data.vertices[v_].co):continue
        for b in bs:
            h=T[b].b.ray_cast(Vector(q),Vector(-n),Rr)
            if h[0] is None or np.array(h[1])@n<.3:continue
            if any(T[t].b.ray_cast(Vector(q)+Vector(n)*2e-4,Vector(n),1.2)[0] is not None for t in cov):continue
            c.append((h[3],q,D[a].data.vertices[v_].co[:]));break
    print(f"POKE {who} {nm}: {a[4:] if a[0]=='F' else a} through {'/'.join(x[4:] for x in bs)}: {len(c)}"+(f" worst {max(x[0] for x in c)*1000:.1f} mm around {np.mean([x[1] for x in c],0).round(3).tolist()} rest min {np.min([np.abs(x[2]) for x in c],0).round(3).tolist()} max {np.max([np.abs(x[2]) for x in c],0).round(3).tolist()} y {min(x[2][1] for x in c):.3f}..{max(x[2][1] for x in c):.3f}" if c else ""))
base=["Fox Tee","Fox Trousers","Fox Socks","Fox Shoes"]
for L in("Fox Haori","Fox Shirt"):
    cv=base+[L]
    for a in("Fox Trousers","Fox Tee","Body"):poke(a,[L],cv)
    P0=np.array([v.co for v in D[L].data.vertices]);sl=(abs(P0[:,0])>(.125 if la else .245))&(P0[:,2]>(.40 if la else .98));F=T[L].F;s1=Surf(T[L].P,[f for f in F if sl[list(f)].all()]);lo=~sl&(P0[:,2]<(.53 if la else 1.24));s2=Surf(T[L].P,[f for f in F if lo[list(f)].all()]);n=s1.b.overlap(s2.b);print(f"CROSS {who} {nm}: sleeve x body of {L[4:]} {len(n)} pairs")
for n in("Fox Tee","Fox Trousers","Fox Haori","Fox Shirt","Fox Socks","Fox Shoes"):      # cloth pulled out between two parts of the body
    E_=np.array([e.vertices for e in D[n].data.edges]);P0=np.array([v.co for v in D[n].data.vertices]);l0=np.linalg.norm(P0[E_[:,0]]-P0[E_[:,1]],axis=1);l1=np.linalg.norm(T[n].P[E_[:,0]]-T[n].P[E_[:,1]],axis=1);k=(l1-l0)>(.022 if la else .036)
    if k.any():print(f"STRETCH {who} {nm}: {n} {k.sum()} edges worst +{(l1-l0).max()*1000:.0f} mm around {P0[E_[k][:,0]].mean(0).round(3).tolist()}")
for L in("Fox Haori","Fox Shirt"):      # how deep the jacket is sunk into the trousers, any depth
    dd=[];tr=T["Fox Trousers"]
    for q in T[L].P:
        l,n,i,ds=tr.b.find_nearest(Vector(q))
        if ds<.12 and (Vector(q)-l).dot(n)<-.0015 and abs((Vector(q)-l).normalized().dot(n))>.6:dd.append((ds,q))
    print(f"BURY {who} {nm}: {L[4:]} in trousers {len(dd)}"+(f" worst {max(d for d,_ in dd)*1000:.0f} mm around {np.mean([q for _,q in dd],0).round(3).tolist()}" if dd else ""))
poke("Fox Trousers",["Fox Tee"],base);poke("Fox Socks",["Fox Trousers"],base);poke("Fox Shoes",["Fox Trousers"],base);poke("Body",["Fox Trousers","Fox Tee"],base+["Fox Socks"])
print("CHECKED",who,nm);bpy.ops.wm.save_as_mainfile(filepath=f"{out}/v_{who}_{nm}.blend",copy=True)
