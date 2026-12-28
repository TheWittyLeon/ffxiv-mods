import bpy,sys,numpy as np
o=bpy.data.objects["Neku Shorts"];d=[i for i,m in enumerate(o.data.materials) if m.name.startswith("neku_lavender_dark")];s=np.zeros(len(o.data.vertices),bool);n=0
for q in o.data.polygons:
    if q.material_index in d:s[list(q.vertices)]=1;n+=1
np.savez(sys.argv[-1],s=s,P=np.array([v.co for v in o.data.vertices]),F=np.array([len(o.data.polygons)]));print("INNER",n,s.sum(),len(s),[(m.name,sum(q.material_index==i for q in o.data.polygons)) for i,m in enumerate(o.data.materials)])
