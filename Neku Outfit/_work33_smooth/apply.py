"""blender -b src.blend -P apply.py -- <rig.npz> <out.blend> : puts the new weights on shorts, belt and hidden thigh skin; shape untouched"""
import bpy,sys,numpy as np
r,out=sys.argv[-2:];Z=np.load(r,allow_pickle=True);D=bpy.data.objects
for o,n,w in(("Neku Shorts","sn","sw"),("Neku Belt","bn","bw"),("Body","kn","kw")):
    o=D[o];M=Z[w];assert len(M)==len(o.data.vertices),(o.name,len(M),len(o.data.vertices));P0=np.array([v.co for v in o.data.vertices]);o.vertex_groups.clear()
    for j,x in enumerate(Z[n]):
        g=o.vertex_groups.new(name=str(x))
        for i in np.where(M[:,j]>0)[0]:g.add([int(i)],float(M[i,j]),"REPLACE")
    assert (P0==np.array([v.co for v in o.data.vertices])).all();print("APPLY",o.name,"unweighted",sum(not v.groups for v in o.data.vertices),"max bones",max(len(v.groups) for v in o.data.vertices))
bpy.ops.wm.save_as_mainfile(filepath=out,compress=True)
