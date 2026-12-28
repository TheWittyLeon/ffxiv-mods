import sys,json; sys.path.insert(0,'scripts'); from papio import *; from fk import *; import spline,check
b,p,ref=refpose('work/skl.xml'); mot=np.load('work/motion.npy'); idx=np.load('work/idx.npy')
def cmpm(x,label):
    W=world(mat(x),p); V=world(mat(mot),p); e=1000*np.linalg.norm(W[...,:3,3]-V[...,:3,3],axis=-1); print(label,'max bone position error %.3f mm at %s'%(e.max(),b[int(e.max(0).argmax())]))
print('### PAP read back'); d,na,mid,inf,hk,ft=split('miqote_m_idle_tailsway.pap'); t=toxml(d[hk:ft],'work/readback'); t0=open('work/idle.xml').read()
print('model',mid,'anims',[(d[inf+40*i:inf+40*i+32].split(b'\0')[0].decode(),struct.unpack_from('<hhI',d,inf+40*i+32)) for i in range(na)])
import re
def ob(t,o): return re.search(r'<hkobject name="%s".*?\n\t\t</hkobject>'%o,t,re.S).group(0)
for o in('#0045','#0046','#0048','#0049','#0050'): print(' ',o,'unchanged' if ob(t,o)==ob(t0,o) else 'CHANGED')
s=ob(t,'#0047'); g=lambda k: re.search(r'name="%s"[^>]*>([^<]*)'%k,s).group(1).strip()
print({k:g(k) for k in('duration','numberOfTransformTracks','numFrames','numBlocks','maxFramesPerBlock','blockDuration','frameDuration','blockOffsets','floatBlockOffsets')})
dat=bytes(int(x) for x in g('data').split()); nf=int(g('numFrames')); a,e=spline.decode_block(dat,0,97,range(nf)); print('decoder consumed',e,'of',g('floatBlockOffsets'))
full=np.repeat(ref[None],nf,0); full[:,idx]=a; cmpm(full,'pap vs design:'); check.report(full,'PAP')
f=d[ft:]; print('timeline',struct.unpack_from('<H',f,f.rindex(b'TMDH')+12),struct.unpack_from('<hhiii',f,f.rindex(b'C009')+8))
print('### GLB'); g=open('miqote_m_idle_tailsway.glb','rb').read(); n=struct.unpack_from('<I',g,12)[0]; j=json.loads(g[20:20+n]); bn=g[28+n:]
nodes=j['nodes']; name={x.get('name'):i for i,x in enumerate(nodes)}; print('nodes',len(nodes),'missing',[x for x in b if x not in name],'extra',[x for x in name if x not in b],'anims',[x['name'] for x in j['animations']],'skins',len(j.get('skins',[])))
par={c:i for i,x in enumerate(nodes) for c in x.get('children',[])}
R=np.array([[*nodes[name[x]].get('translation',[0,0,0]),*nodes[name[x]].get('rotation',[0,0,0,1]),*nodes[name[x]].get('scale',[1,1,1])] for x in b]); print('rest local matrix max diff',np.abs(mat(R)-mat(ref)).max(),'parents ok',all((nodes[par[name[x]]]['name']==b[p[i]]) for i,x in enumerate(b) if p[i]>=0),'root parent',nodes[par[name['n_root']]].get('name') if name['n_root'] in par else None,{k:v for k,v in nodes[par[name['n_root']]].items() if k!='children'} if name['n_root'] in par else '')
def acc(i):
    A=j['accessors'][i]; v=j['bufferViews'][A['bufferView']]; c={'SCALAR':1,'VEC3':3,'VEC4':4}[A['type']]; assert A['componentType']==5126; return np.frombuffer(bn,'<f4',A['count']*c,v.get('byteOffset',0)+A.get('byteOffset',0)).reshape(-1,c)
an=j['animations'][0]; G=np.repeat(R[None],181,0); tm=set(); ch=set()
for c in an['channels']:
    s=an['samplers'][c['sampler']]; T=acc(s['input'])[:,0]; V=acc(s['output']); k=b.index(nodes[c['target']['node']]['name']); sl={'translation':slice(0,3),'rotation':slice(3,7),'scale':slice(7,10)}[c['target']['path']]; ch.add(k); tm.add((len(T),round(float(T[0]),4),round(float(T[-1]),4),s.get('interpolation')))
    for q in range(181): i=int(abs(T-q/30).argmin()); assert abs(T[i]-q/30)<1e-3 or len(T)<181; G[q,k,sl]=V[i]
print('key sets',tm,'animated bones',len(ch),'untracked animated',[b[i] for i in ch if i not in idx]); cmpm(G,'glb vs design:')
