import bpy,numpy as np
from collections import Counter
for o in bpy.data.objects:
    if o.name.startswith("Prince") or "circlet" in o.name:
        me=o.data;c=Counter(me.materials[p.material_index].name for p in me.polygons);par=list(range(len(me.vertices)))
        def f(a):
            while par[a]!=a:par[a]=par[par[a]];a=par[a]
            return a
        for e in me.edges:
            a,b=f(e.vertices[0]),f(e.vertices[1])
            if a!=b:par[a]=b
        C=Counter(f(p.vertices[0]) for p in me.polygons);z=[v.co.z for v in me.vertices];print("INFO",o.name,len(me.vertices),dict(c),"comps",len(C),C.most_common(5),"z",round(min(z),2),round(max(z),2))
