import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *
who=sys.argv[-1];D=bpy.data.objects;H=1.65 if who=="miqote" else .77
print("UND",[ (o.name,len(o.data.polygons)) for o in D if o.type=="MESH"])
P=[];
for n in("Body","Body feet"):
    o=D[n];sk=[i for i,m in enumerate(o.data.materials) if "skin" in m.name];gn=[g.name for g in o.vertex_groups]
    arm=set()
    for v in o.data.vertices:
        w=sum(g.weight for g in v.groups if any(t in gn[g.group] for t in("ude","te_","hkata","hhiji","hte","hito","ko_a","ko_b","kusu","naka","oya")))
        if w>.5:arm.add(v.index)
    vs={i for q in o.data.polygons if q.material_index in sk for i in q.vertices}-arm
    P+=[o.data.vertices[i].co[:] for i in vs]
P=np.array(P)
for z in np.linspace(0,H,34):
    q=P[abs(P[:,2]-z)<H/60]
    if len(q)<4:continue
    # x half width of all, yf,yb near centre and leg extents
    r=q[q[:,0]>0];print(who,f"z{z:.3f} xmax{r[:,0].max():.3f} xmin{r[:,0].min():.3f} yf{q[:,1].min():.3f} yb{q[:,1].max():.3f} x@yf{abs(q[q[:,1].argmin(),0]):.3f} x@yb{abs(q[q[:,1].argmax(),0]):.3f}")
