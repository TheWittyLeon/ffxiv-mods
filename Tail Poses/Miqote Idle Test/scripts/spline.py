"""Decode / encode the data block of hkaSplineCompressedAnimation (single or multi block, no float tracks)."""
import struct, collections
import numpy as np
F40,F48=0.000345436,0.000043161
class R:
    def __init__(s,d,p): s.d=d;s.p=p
    def get(s,f):
        v=struct.unpack_from('<'+f,s.d,s.p); s.p+=struct.calcsize('<'+f); return v
    def al(s,n): s.p=(s.p+n-1)//n*n
def three(vals,shift,sign):
    w=np.sqrt(max(0,1-sum(v*v for v in vals))); w=-w if sign else w
    v=list(vals); v.insert(shift,w); return v
def quat(r,q):
    if q==0:
        c,=r.get('I'); RR=((c>>18)&1023)/1023; RR=1-RR*RR; pt=c&0x3ffff; ph=np.floor(np.sqrt(pt)); th=0
        if ph>0: th=np.pi/4*(pt-ph*ph)/ph; ph=np.pi/2/511*ph
        m=np.sqrt(max(0,1-RR*RR)); v=[np.sin(ph)*np.cos(th)*m,np.sin(ph)*np.sin(th)*m,np.cos(ph)*m,RR]
        return [-v[i] if c>>(28+i)&1 else v[i] for i in range(4)]
    if q==1:
        v=int.from_bytes(r.d[r.p:r.p+5],'little'); r.p+=5
        return three([((v>>s&0xfff)-2047)*F40 for s in(0,12,24)],v>>36&3,v>>38&1)
    if q==2:
        x,y,z=r.get('3H'); return three([((k&0x7fff)-16383)*F48 for k in(x,y,z)],(y>>14&2)|(x>>15&1),z>>15)
    if q==5: return list(r.get('4f'))
    raise ValueError(('quat type',q))
QA={0:4,1:1,2:2,5:4}
def span(k,n,p,t):
    if t>=k[n+1]: 
        i=n
        while k[i]==k[i+1]: i-=1
        return i
    i=p
    while not(k[i]<=t<k[i+1]): i+=1
    return i
def bs(k,cp,p,t):
    n=len(cp)-1; i=span(k,n,p,t); d=[np.array(cp[j+i-p],float) for j in range(p+1)]
    for r in range(1,p+1):
        for j in range(p,r-1,-1):
            den=k[j+1+i-r]-k[j+i-p]; a=(t-k[j+i-p])/den if den else 0; d[j]=(1-a)*d[j-1]+a*d[j]
    return d[p]
STAT=collections.Counter()
def vec(r,mask,q,default,ts):
    out=np.full((len(ts),3),float(default))
    if mask&0xf0:
        n,deg=r.get('HB'); k=list(r.d[r.p:r.p+n+deg+2]); r.p+=n+deg+2; r.al(4); mm={}
        STAT['vec deg',deg]+=1
        for a in range(3):
            if mask>>(4+a)&1: mm[a]=r.get('2f')
            elif mask>>a&1: out[:,a]=r.get('f')[0]
        raw=[[r.get('H' if q else 'B')[0] for _ in mm] for _ in range(n+1)]
        for j,a in enumerate(mm):
            lo,hi=mm[a]; cp=[lo+(hi-lo)*x[j]/(65535 if q else 255) for x in raw]
            out[:,a]=[bs(k,cp,deg,t) for t in ts]
    else:
        for a in range(3):
            if mask>>a&1: out[:,a]=r.get('f')[0]
    r.al(4); return out
def rot(r,mask,q,ts):
    if mask&0xf0:
        n,deg=r.get('HB'); k=list(r.d[r.p:r.p+n+deg+2]); r.p+=n+deg+2; r.al(QA[q]); STAT['rot deg',deg,'q',q,'per',round(len(ts)/(n+1),1)]+=1
        cp=np.array([quat(r,q) for _ in range(n+1)]); o=np.array([bs(k,cp,deg,t) for t in ts])
    elif mask&0xf: r.al(QA[q]); STAT['rot static q',q]+=1; o=np.array([quat(r,q)]*len(ts))
    else: o=np.array([[0,0,0,1.]]*len(ts))
    r.al(4); return o/np.linalg.norm(o,axis=1)[:,None]
def decode_block(d,off,nt,ts):
    """returns frames x tracks x 10 and end position"""
    r=R(d,off+(nt*4+3)//4*4); out=np.zeros((len(ts),nt,10))
    for t in range(nt):
        q,pm,rm,sm=d[off+t*4:off+t*4+4]
        out[:,t,:3]=vec(r,pm,q&3,0,ts); out[:,t,3:7]=rot(r,rm,q>>2&15,ts); out[:,t,7:]=vec(r,sm,q>>6,1,ts)
    return out,r.p
# --- encoder: pos 16 bit, rot 48 bit, degree 3 clamped B-spline
def enc48(q):
    q=np.asarray(q,float)/np.linalg.norm(q); i=int(abs(q).argmax()); s=q[i]<0
    v=[int(round(x/F48))+16383 for j,x in enumerate(q) if j!=i]; assert all(0<=x<32768 for x in v)
    return struct.pack('<3H',v[0]|(i&1)<<15,v[1]|(i>>1)<<15,v[2]|(int(s)<<15))
def knots(N,step,p=3):
    seg=max(1,round((N-1)/step)); inner=[round((N-1)*i/seg) for i in range(1,seg)]; return [0]*(p+1)+inner+[N-1]*(p+1)
def fit(k,y,p=3):
    N=len(y); n=len(k)-p-1; A=np.array([bs(k,np.eye(n),p,t) for t in range(N)])
    # pin the two end control points to the exact end frames so the loop closes exactly
    c=np.zeros((n,y.shape[1])); c[0]=y[0]; c[-1]=y[-1]; rhs=y-A[:,[0]]*y[0]-A[:,[-1]]*y[-1]
    c[1:-1]=np.linalg.lstsq(A[:,1:-1],rhs,rcond=None)[0]; return c
def encode(a,step=3,eps_p=2e-6,eps_r=2e-6):
    N,nt,_=a.shape; assert N<=256; mask=bytearray(); body=bytearray(); base=nt*4
    k=knots(N,step); n=len(k)-3-1-1
    def al(m):
        while (base+len(body))%m: body.append(0)
    def V(y,default):
        dyn=[np.ptp(y[:,i])>eps_p for i in range(3)]; st=[not dyn[i] and abs(y[0,i]-default)>1e-7 for i in range(3)]; m=0
        for i in range(3): m|=(dyn[i]<<(4+i))|(st[i]<<i)
        if any(dyn):
            body.extend(struct.pack('<HB',n,3)+bytes(k)); al(4); cs=[]
            c=fit(k,y)
            for i in range(3):
                if dyn[i]: lo,hi=c[:,i].min(),c[:,i].max(); body.extend(struct.pack('<2f',lo,hi)); cs.append(np.round((c[:,i]-lo)/(hi-lo)*65535).astype(int))
                elif st[i]: body.extend(struct.pack('<f',y[0,i]))
            for j in range(n+1):
                for x in cs: body.extend(struct.pack('<H',x[j]))
        else:
            for i in range(3):
                if st[i]: body.extend(struct.pack('<f',y[0,i]))
        al(4); return m
    for t in range(nt):
        pm=V(a[:,t,:3],0); q=a[:,t,3:7].copy()
        for f in range(1,N):
            if q[f]@q[f-1]<0: q[f]*=-1
        if np.ptp(q,axis=0).max()>eps_r:
            rm=0xf0; body.extend(struct.pack('<HB',n,3)+bytes(k)); al(2)
            for c in fit(k,q): body.extend(enc48(c))
        elif abs(abs(q[0,3])-1)<1e-9: rm=0
        else: rm=0x0f; al(2); body.extend(enc48(q[0]))
        al(4); sm=V(a[:,t,7:],1); mask+=bytes([1|2<<2|1<<6,pm,rm,sm])
    al(16); return bytes(mask+body)
