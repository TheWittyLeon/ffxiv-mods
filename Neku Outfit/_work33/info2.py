import bpy,numpy as np,bmesh
D=bpy.data.objects;o=D["Neku Belt"];b=bmesh.new();b.from_mesh(o.data);b.verts.ensure_lookup_table();seen=set()
for v in b.verts:
    if v.index in seen:continue
    st=[v];c=[];seen.add(v.index)
    while st:
        x=st.pop();c.append(x.index)
        for e in x.link_edges:
            y=e.other_vert(x)
            if y.index not in seen:seen.add(y.index);st.append(y)
    P=np.array([b.verts[i].co for i in c]);print("I belt isl",c[0],len(c),P.min(0).round(3),P.max(0).round(3))
P=np.array([v.co for v in D["Neku Shorts"].data.vertices]);print("I shorts",P.min(0).round(3),P.max(0).round(3));P=np.array([v.co for v in D["Neku Top"].data.vertices]);print("I top",P.min(0).round(3))
