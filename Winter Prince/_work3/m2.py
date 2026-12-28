import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *
who=sys.argv[-1];o=bpy.data.objects["Body"];k=[i for i,m in enumerate(o.data.materials) if "black" in m.name];P=np.array([o.data.vertices[i].co[:] for i in {i for q in o.data.polygons if q.material_index in k for i in q.vertices}])
for z in np.linspace(P[:,2].min(),P[:,2].max(),9):
    q=P[abs(P[:,2]-z)<(.015 if who=="miqote" else .009)];s=q[abs(q[:,0])>(.05 if who=="miqote" else .035)]
    if len(s):print(who,round(z,3),"x",q[:,0].max().round(3),"y",q[:,1].min().round(3),q[:,1].max().round(3),"side y",s[:,1].min().round(3),s[:,1].max().round(3))
f=bpy.data.objects["Face"];V=np.array([v.co for v in f.data.vertices])
for z in np.linspace(V[:,2].min(),V[:,2].min()+(.12 if who=="miqote" else .08),7):
    q=V[abs(V[:,2]-z)<.008];print(who,"face",z.round(3),q.min(0).round(3),q.max(0).round(3)) if len(q) else 0
