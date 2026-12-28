import bpy,sys,numpy as np,bmesh
from mathutils import Vector
D=bpy.data.objects;A=D["Skeleton"];print("I",bpy.data.filepath)
for b in("j_kosi","j_sebo_a","j_asi_a_l","j_asi_b_l"):print("I",b,np.round(A.data.bones[b].head_local,4))
o=D["Neku Shorts"]
for n in("Neku Shorts","Neku Belt","Neku Top"):
    P=np.array([v.co for v in D[n].data.vertices]);print("I",n,len(P),P.min(0).round(3),P.max(0).round(3),[g.name for g in D[n].vertex_groups],[m.name for m in D[n].data.materials],[m.type for m in D[n].modifiers])
b=bmesh.new();b.from_mesh(o.data);b.verts.ensure_lookup_table();seen=set()
key={}
for v in b.verts:
    if v.index in seen:continue
    st=[v];c=[]
    seen.add(v.index)
    while st:
        x=st.pop();c.append(x.index)
        for e in x.link_edges:
            y=e.other_vert(x)
            if y.index not in seen:seen.add(y.index);st.append(y)
    P=np.array([b.verts[i].co for i in c]);print("I isl",len(c),P.min(0).round(3),P.max(0).round(3))
