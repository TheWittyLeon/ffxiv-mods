"""blender -b t_miqote.blend -P gameshape.py -- out.blend : puts the Miqo'te scene into the shape the game shows (race deformer on everything but the head pieces)"""
import bpy,sys,struct,json,numpy as np
W="E:/custom14mods/Winter Prince/_work4";b=open(W+"/game/human.pbd","rb").read();n=struct.unpack_from("<I",b,0)[0];o=next(q for q in(struct.unpack_from("<HHif",b,4+12*i) for i in range(n)) if q[0]==701)[2];c=struct.unpack_from("<I",b,o)[0];no=struct.unpack_from(f"<{c}H",b,o+4);p=4+2*c;p+=(-p)%4;M=np.frombuffer(b[o+p:o+p+48*c],"<f4").reshape(c,3,4);DF={b[o+k:b.index(b"\0",o+k)].decode():m.astype(float) for k,m in zip(no,M)}
C=np.array([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1.]]);Ci=np.linalg.inv(C);DF={k:Ci@np.vstack([m,[0,0,0,1]])@C for k,m in DF.items()};mv={}
arm=bpy.data.objects["Skeleton"].data.bones
def dm(k):
    while k not in DF:
        k=arm[k].parent.name if k in arm and arm[k].parent else None
        if k is None:return np.eye(4)
    return DF[k]
for ob in bpy.data.objects:
    if ob.type!="MESH" or not len(ob.data.vertices) or ob.name in("Face","Hair","Kitty Ears","Optional circlet","Tail guide","Tail guide core"):continue
    g=[x.name for x in ob.vertex_groups];P=[]
    for v in ob.data.vertices:
        w=sorted([(x.weight,g[x.group]) for x in v.groups if x.weight>1e-4],reverse=True)[:4];s=sum(x for x,_ in w)
        P.append((sum(x/s*dm(k) for x,k in w)@np.array([*v.co,1]))[:3] if s else v.co[:])
    P=np.array(P);Q=np.array([v.co for v in ob.data.vertices]);mv[ob.name]=np.linalg.norm(P-Q,axis=1).max()*1000;nr=[l.vector[:] for l in ob.data.corner_normals];ob.data.vertices.foreach_set("co",P.astype(np.float32).ravel());ob.data.update();ob.data.normals_split_custom_set(nr)
print("RES moved max mm",{k:round(float(v),1) for k,v in mv.items()});bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1],compress=True)
