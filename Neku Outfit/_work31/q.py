import bpy,numpy as np
for o in bpy.data.objects:
    if "Shoe" in o.name:
        V=np.array([v.co for v in o.data.vertices]);print("Q",o.name,V.min(0),V.max(0),len(V),V[V[:,0]>0].min(0) if (V[:,0]>0).any() else "")
