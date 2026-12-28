import sys,struct,re,glob,os,collections
import numpy as np
sys.path.insert(0,'E:/custom14mods/_tools/scripts'); from mdl_xform import Mdl
sys.stdout.reconfigure(encoding='utf-8')
def load(p):
    m=Mdl(p); d=m.data; L=m.lods[0]
    # names
    s0,s1=m.string_block; st=bytes(d[s0:s1])
    # locate offsets: follow header sizes after meshes
    return m,d,st
def anal(p):
    m,d,st=load(p); h=m
    q=m.mesh_offset+m.mesh_count*36
    q+=m.attr_count*4; q+=m.terrain_shadow_mesh_count*20; q+=m.submesh_count*16
    # terrain shadow submesh count sits in header; 0 for these
    q+=m.mat_count2*4
    bones=[st[o:st.index(b'\0',o)].decode() for o in struct.unpack_from(f'<{m.bone_count}I',d,q)]; q+=m.bone_count*4
    tabs=[]
    if m.version>=0x1000006:
        for i in range(m.bone_table_count):
            o,n=struct.unpack_from('<HH',d,q+i*4); tabs.append(struct.unpack_from(f'<{n}H',d,q+i*4+o*4))
    else:
        for i in range(m.bone_table_count):
            r=struct.unpack_from('<64HI',d,q+i*132); tabs.append(r[:r[64]])
    P=[];D=[];W=collections.Counter()
    lod=m.lods[0]; first,cnt=lod[0],lod[1]
    for mi in range(first,first+cnt):
        me=struct.unpack_from('<HHIHHHHI3I3B',d,m.mesh_offset+mi*36); vc=me[0]; bt=me[6]; vbo=me[8:11]; sd=me[11:14]
        el={u:(s,o,t) for s,o,t,u,x in m.decls[mi] if x==0}
        if 1 not in el or bt==255: continue
        s,o,t=el[0]; b=m.vertex_offset[0]+vbo[s]
        for v in range(vc):
            x=b+v*sd[s]+o; pos=struct.unpack_from('<3f' if t in(2,3) else '<3e',d,x)
            sw,ow,tw=el[1]; si,oi,ti=el[2]; n=8 if tw in(16,17,18) else 4
            xw=m.vertex_offset[0]+vbo[sw]+v*sd[sw]+ow; xi=m.vertex_offset[0]+vbo[si]+v*sd[si]+oi
            w=d[xw:xw+n]; ix=d[xi:xi+n]
            if n==8: w=[w[i] for i in(0,2,4,6,1,3,5,7)];ix=[ix[i] for i in(0,2,4,6,1,3,5,7)]
            best=max(range(n),key=lambda i:w[i]); P.append(pos); D.append(bones[tabs[bt][ix[best]]])
            for a,c in zip(w,ix):
                if a: W[bones[tabs[bt][c]]]+=1
    P=np.array(P);D=np.array(D)
    print(' ',p[14:][-105:],'ver',hex(m.version),'verts',len(P)); print('    influenced verts',dict(W))
    for b in 'abcde':
        k=D=='n_sippo_'+b
        if k.any(): print(f'    n_sippo_{b}: dominant {k.sum()}, x {P[k,0].min():.3f}..{P[k,0].max():.3f}, y {P[k,1].min():.3f}..{P[k,1].max():.3f}, z {P[k,2].min():.3f}..{P[k,2].max():.3f}')
R='F:/dpenumbra/'
g=lambda s:sorted(glob.glob(R+s,recursive=True))
def one(l): return l[:1]
fs=one(g('Furrine Tail/female*/**/*.mdl'))+one(g('Furrine Tail - FluxHD2 Lalafell (2)/**/c1201a0053_ear.mdl'))+one(g('Gentle Tail/**/c0801*.mdl'))+['mdl/tailsway_starter_c1101a0001_ear.mdl']+one(g('toshio*/**/c1101e5035_met.mdl'))+[one(g(f'[[]Lunarosa*/{d}/**/*.mdl'))[0] for d in('AuRa','Miqote','Hrothgar') if g(f'[[]Lunarosa*/{d}/**/*.mdl')]
fs+=one(g('[[]MP*/**/c0801*til.mdl'))+one(g('[[]MP*/**/c0101a0145_nek.mdl'))+one(g('[[]MP*/**/c1401*til.mdl'))
for f in fs:
    try: anal(f)
    except Exception as e: print('  FAIL',f,repr(e))
