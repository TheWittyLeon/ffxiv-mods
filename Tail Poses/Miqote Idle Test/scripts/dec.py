import sys,re; sys.path.insert(0,'scripts'); import numpy as np; from spline import *
def ints(s): return [int(x) for x in s.split()]
t=open('work/idle.xml').read(); objs={m.group(1):m.group(0) for m in re.finditer(r'<hkobject name="(#\d+)".*?\n\t\t</hkobject>',t,re.S)}
def anim(oid):
    s=objs[oid]; g=lambda k: re.search(r'name="%s"[^>]*>([^<]*)'%k,s).group(1); return bytes(ints(g('data'))),int(g('numberOfTransformTracks')),int(g('numFrames')),ints(g('blockOffsets')),ints(g('floatBlockOffsets')),float(g('duration'))
if __name__=='__main__':
    for o in('#0047','#0049'):
        d,nt,nf,bo,fo,du=anim(o); a,e=decode_block(d,bo[0],nt,range(min(nf,20 if len(bo)>1 else nf))); print(o,len(d),nt,nf,bo,fo,'consumed to',e,'expected',bo[0]+fo[0]); print(STAT); STAT.clear()
        if o=='#0047':
            np.save('work/idle.npy',a); L=np.linalg.norm(a[0]-a[-1],axis=1); print('loop gap max',L.max(),'scales dev',abs(a[...,7:]-1).max())
            idx=ints(re.findall(r'transformTrackToBoneIndices[^>]*>([^<]*)',t)[0]); np.save('work/idx.npy',idx)
