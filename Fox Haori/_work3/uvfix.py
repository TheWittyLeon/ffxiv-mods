"""gives the Lalafell haori of v3 the texture layout of v2 (same shape), so the v0.1 painting fits exactly"""
import bpy,numpy as np
R="E:/custom14mods/Fox Haori/Fox Haori %s - Lalafell FluxHD2.blend"
def rd():
    m=bpy.data.objects["Fox Haori"].data;li=np.zeros(len(m.loops),int);m.loops.foreach_get("vertex_index",li);U={}
    for u in m.uv_layers:a=np.zeros(len(m.loops)*2,np.float32);u.data.foreach_get("uv",a);U[u.name]=a
    return np.array([v.co for v in m.vertices]),li,[p.material_index for p in m.polygons],[x.name for x in m.materials],U,m
bpy.ops.wm.open_mainfile(filepath=R%"v2 textured");P,L,M,N,U,_=rd()
bpy.ops.wm.open_mainfile(filepath=R%"v3 textured");p,l,m_,n,u,me=rd()
assert np.abs(P-p).max()<1e-7 and (L==l).all() and M==m_ and N==n and set(U)==set(u),(np.abs(P-p).max(),(L==l).all(),M==m_,N,n,list(U),list(u))
for k in U:me.uv_layers[k].data.foreach_set("uv",U[k])
me.update();bpy.ops.wm.save_mainfile();print("UVFIX ok",list(U))
