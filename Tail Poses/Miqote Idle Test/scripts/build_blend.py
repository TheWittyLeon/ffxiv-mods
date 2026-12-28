import bpy,sys,os,struct,numpy as np
from mathutils import Matrix
R='E:/custom14mods/Tail Poses/Miqote Idle Test/'; os.chdir(R); sys.path[:0]=[R+'scripts','E:/custom14mods/_tools/scripts']
from fk import *; from mdl_xform import Mdl
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.fps=30; sc.frame_start=0; sc.frame_end=180
b,p,ref=refpose('work/skl.xml'); RW=world(mat(ref),p); C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1.]]); mot=np.load('work/motion.npy')
b1,p1,r1=refpose('work/skl0101.xml'); W1=world(mat(r1),p1)
ad=bpy.data.armatures.new('skl_c0701b0001'); arm=bpy.data.objects.new('Miqote_M_idle',ad); sc.collection.objects.link(arm); bpy.context.view_layer.objects.active=arm
bpy.ops.object.mode_set(mode='EDIT'); eb=[]
for i,n in enumerate(b):
    e=ad.edit_bones.new(n); e.head=(0,0,0); e.tail=(0,.04,0); e.matrix=Matrix((C@RW[i]).tolist()); e.length=.04; e.use_deform=True; eb.append(e)
for i,q in enumerate(p):
    if q>=0: eb[i].parent=eb[q]
bpy.ops.object.mode_set(mode='OBJECT')
print('rest error',max(np.abs(np.array(ad.bones[n].matrix_local)-C@RW[i]).max() for i,n in enumerate(b)))
act=bpy.data.actions.new('cbnm_id0'); arm.animation_data_create().action=act
TR=set(np.load('work/idx.npy').tolist()); RL=mat(ref); basis=np.linalg.inv(RL)[None]@mat(mot)
for i,n in enumerate(b):
    if i not in TR: continue  # bones vanilla leaves alone (jaw, ears, root) stay unkeyed
    pb=arm.pose.bones[n]; pb.rotation_mode='QUATERNION'; prev=None; keys={'location':[],'rotation_quaternion':[],'scale':[]}
    for f in range(len(mot)):
        l,q,s=Matrix(basis[f,i].tolist()).decompose()
        if prev is not None and q.dot(prev)<0: q.negate()
        prev=q.copy(); keys['location'].append(l[:]); keys['rotation_quaternion'].append(q[:]); keys['scale'].append(s[:])
    pb.location=l
    for k,vals in keys.items():
        pb.keyframe_insert(k,frame=0)
cbs=act.layers[0].strips[0].channelbags[0].fcurves
import re
vals={}
for fc in cbs:
    n=re.match(r'pose\.bones\["(.*?)"\]\.(\w+)',fc.data_path); i=b.index(n.group(1)); vals.setdefault(i,None)
for i,n in enumerate(b):
    if i not in TR: continue
    loc=[];rot=[];scl=[];prev=None
    for f in range(len(mot)):
        l,q,s=Matrix(basis[f,i].tolist()).decompose()
        if prev is not None and q.dot(prev)<0: q.negate()
        prev=q.copy(); loc.append(l[:]);rot.append(q[:]);scl.append(s[:])
    D={'location':np.array(loc),'rotation_quaternion':np.array(rot),'scale':np.array(scl)}
    for k,Vv in D.items():
        for ax in range(Vv.shape[1]):
            fc=cbs.find(f'pose.bones["{n}"].{k}',index=ax); fc.keyframe_points.clear(); fc.keyframe_points.add(len(mot))
            co=np.empty(2*len(mot)); co[::2]=range(len(mot)); co[1::2]=Vv[:,ax]; fc.keyframe_points.foreach_set('co',co); fc.keyframe_points.foreach_set('interpolation',[1]*len(mot)); fc.update()
def mdl(path,name,col,body,skipmat=()):
    m=Mdl(path); d=m.data; s0,s1=m.string_block; st=bytes(d[s0:s1]); nm=lambda o: st[o:st.index(b'\0',o)].decode()
    q=m.mesh_offset+m.mesh_count*36+m.attr_count*4+m.terrain_shadow_mesh_count*20; sub=q; q+=m.submesh_count*16
    mats=[nm(o) for o in struct.unpack_from(f'<{m.mat_count2}I',d,q)]; q+=m.mat_count2*4; bones=[nm(o) for o in struct.unpack_from(f'<{m.bone_count}I',d,q)]; q+=m.bone_count*4; tabs=[]
    for i in range(m.bone_table_count):
        if m.version>=0x1000006: o,n=struct.unpack_from('<HH',d,q+i*4); tabs.append(struct.unpack_from(f'<{n}H',d,q+i*4+o*4))
        else: r=struct.unpack_from('<64HI',d,q+i*132); tabs.append(r[:r[64]])
    print(name,mats,m.version)
    for mi in range(m.lods[0][0],m.lods[0][0]+m.lods[0][1]):
        me=struct.unpack_from('<HHIHHHHI3I3B',d,m.mesh_offset+mi*36); vc,ic,mt,bt,si=me[0],me[2],me[3],me[6],me[7]; vbo=me[8:11]; sd=me[11:14]
        if any(s in mats[mt] for s in skipmat): continue
        el={u:(s,o,t) for s,o,t,u,x in m.decls[mi] if x==0}; P=np.zeros((vc,3)); wt=[]
        for v in range(vc):
            s,o,t=el[0]; P[v]=struct.unpack_from('<3f' if t in(2,3) else '<3e',d,m.vertex_offset[0]+vbo[s]+v*sd[s]+o)
            sw,ow,tw=el[1]; s2,o2,t2=el[2]; n=8 if tw in(16,17,18) else 4
            w=d[m.vertex_offset[0]+vbo[sw]+v*sd[sw]+ow:][:n] if 0 else bytes(d[m.vertex_offset[0]+vbo[sw]+v*sd[sw]+ow:m.vertex_offset[0]+vbo[sw]+v*sd[sw]+ow+n]); a=m.vertex_offset[0]+vbo[s2]+v*sd[s2]+o2; ix=bytes(d[a:a+n])
            wt.append([(bones[tabs[bt][c]],k/255) for k,c in zip(w,ix) if k])
        if body:  # refit Midlander mesh onto the Miqo'te rest skeleton
            for v in range(vc):
                ph=np.r_[P[v],1]; tot=sum(k for _,k in wt[v]); P[v]=sum(k*(RW[b.index(n)]@np.linalg.inv(W1[b1.index(n)])@ph) for n,k in wt[v])[:3]/tot
        F=np.frombuffer(bytes(d[m.index_offset[0]+si*2:m.index_offset[0]+(si+ic)*2]),'<u2').reshape(-1,3)
        me_=bpy.data.meshes.new(name); me_.from_pydata((P@C[:3,:3].T).tolist(),[],F.tolist()); me_.validate(); me_.shade_smooth(); ob=bpy.data.objects.new(f'{name}_{mi}',me_); sc.collection.objects.link(ob)
        ob.parent=arm; ob.modifiers.new('arm','ARMATURE').object=arm; g={}
        for v,ws in enumerate(wt):
            for n,k in ws:
                if n not in b: continue
                if n not in g: g[n]=ob.vertex_groups.new(name=n)
                g[n].add([v],k,'ADD')
        mm=bpy.data.materials.new(name); mm.diffuse_color=(*col,1); mm.use_nodes=True
        next(n for n in mm.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=(*col,1); me_.materials.append(mm)
S='source/'
mdl(S+'c0101e0043_top.mdl','top',(.22,.3,.42),True); mdl(S+'c0101e0043_dwn.mdl','legs',(.25,.2,.17),True); mdl(S+'c0101e0043_sho.mdl','boots',(.12,.09,.08),True); mdl(S+'c0101e0000_glv.mdl','hands',(.7,.48,.36),True)
mdl(S+'c0701f0001_fac.mdl','face',(.7,.48,.36),False,('etc','iri')); mdl(S+'c0701h0101_hir.mdl','hair',(.35,.16,.08),False); mdl(S+'c0701t0001_til.mdl','tail',(.5,.22,.1),False)
# exact read-back from Blender
sc.frame_set(0); out=np.zeros_like(mot); IC=np.linalg.inv(C)
for f in range(181):
    sc.frame_set(f); Wb=np.array([IC@np.array(arm.pose.bones[n].matrix) for n in b])
    for i,q in enumerate(p):
        L=Wb[i] if q<0 else np.linalg.inv(Wb[q])@Wb[i]; l,qq,s=Matrix(L.tolist()).decompose(); out[f,i]=[*l,qq.x,qq.y,qq.z,qq.w,*s]
np.save('work/from_blender.npy',out); print('blender readback max matrix error',np.abs(mat(out)-mat(mot)).max())
bpy.ops.wm.save_as_mainfile(filepath=R+'miqote_m_idle_tailsway.blend')

bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.gltf(filepath=R+'miqote_m_idle_tailsway.glb',export_format='GLB',use_selection=True,export_yup=True,export_animations=True,export_animation_mode='ACTIONS',export_force_sampling=False,export_optimize_animation_size=False,export_frame_range=False,export_def_bones=False,export_leaf_bone=False,export_skins=True)
