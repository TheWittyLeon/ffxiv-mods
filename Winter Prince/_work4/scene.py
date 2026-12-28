"""blender -b stage_<who>.blend -P scene.py -- <who> : swap in cat-ear heads, save scene_<who>.blend, print measurements"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *
who=sys.argv[-1];D=bpy.data.objects
for n_ in("Face","Hair"):bpy.data.objects.remove(D[n_],do_unlink=True)
es=open(W+"/earscene.py").read();es=es[es.index("src=open"):es.index("def S(o):")].replace('who,hair,size,out=sys.argv[-4:]','hair,size="0107","normal"').replace('for n in("Face","Hair"):bpy.data.objects.remove(D[n],do_unlink=True)','')
exec(es)
bpy.ops.wm.save_as_mainfile(filepath=f"{W}/scene_{who}.blend",compress=True)
A=D["Skeleton"]
for b in A.data.bones:
    if b.name.endswith("_r") or "_f_" in b.name:continue
    print("BONE",who,b.name,[round(x,3) for x in b.head_local],b.parent.name if b.parent else None)
for o in D:
    if o.type=="MESH":
        P=np.array([v.co for v in o.data.vertices]);print("OBJ",who,o.name,len(P),P.min(0).round(3),P.max(0).round(3),[m.name for m in o.data.materials])
