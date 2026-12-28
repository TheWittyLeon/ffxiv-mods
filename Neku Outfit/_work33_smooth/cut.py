"""blender -b p_x.blend -P cut.py : face pairs where the shorts cut through the belt or shirt, and shorts surface in front of/behind it"""
import bpy,numpy as np
from mathutils.bvhtree import BVHTree
D=bpy.data.objects;dg=bpy.context.evaluated_depsgraph_get();S={}
for n in("Neku Shorts","Neku Belt","Neku Top","Body","Neku Shoes"):
    o=D[n].evaluated_get(dg);m=o.to_mesh();S[n]=BVHTree.FromPolygons([o.matrix_world@v.co for v in m.vertices],[tuple(q.vertices) for q in m.polygons])
import os;print("CUT",os.path.basename(bpy.data.filepath)[2:-6],{n[-5:].strip():len({a for a,_ in S["Neku Shorts"].overlap(S[n])}) for n in S if n!="Neku Shorts"})
