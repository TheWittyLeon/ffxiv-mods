"""Garment refit library (run inside Blender python for BVHTree). All coords in TexTools db space (x, y up, z front)."""
import sys,os;sys.path.insert(0,os.getcwd())
from geo import *
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
def globals_(sk):
    G={}
    def g(b):
        if b in G:return G[b]
        p,m=sk[b];G[b]=(g(p)@m if p in sk else m);return G[b]
    for b in sk:g(b)
    return G
def Wmat(W,bones):
    ix={b:i for i,b in enumerate(bones)};A=np.zeros((len(W),len(bones)))
    for i,d in enumerate(W):
        for b,w in d.items():
            if b in ix:A[i,ix[b]]+=w
    return A
def bone_affines(src,dst,Gs,Gd,sks,verbose=False,ratio=None):
    """per source bone 4x4: src rest space -> dst rest space, sized from the two bodies' own cross sections"""
    M={};bs=[b for b in Gs if b in Gd];Ws=Wmat(src["W"],bs);Wd=Wmat(dst["W"],bs)
    kids={}
    for b in bs:kids.setdefault(sks[b][0],[]).append(b)
    for i,b in enumerate(bs):
        s=np.full(3,ratio or .55);off=np.zeros(3);c0=np.zeros(3)
        a=Ws[:,i]>.35;d=Wd[:,i]>.35
        k=[x for x in kids.get(b,[]) ]
        ln=[(np.linalg.norm(sks[x][1][:3,3]),x) for x in k if np.linalg.norm(sks[x][1][:3,3])>.03]
        if a.sum()>12 and d.sum()>12:
            la=(np.c_[src["P"][a],np.ones(a.sum())]@np.linalg.inv(Gs[b]).T)[:,:3];ld=(np.c_[dst["P"][d],np.ones(d.sum())]@np.linalg.inv(Gd[b]).T)[:,:3]
            qa=np.percentile(la,[10,90],0);qd=np.percentile(ld,[10,90],0)
            s=np.clip((qd[1]-qd[0])/np.maximum(qa[1]-qa[0],1e-4),.25,1.6);off=qd.mean(0);c0=qa.mean(0)
            if ln:
                x=max(ln)[1];sx=np.linalg.norm((np.linalg.inv(Gd[b])@Gd[x])[:3,3])/max(ln)[0];s[0]=sx;off[0]=c0[0]=0
        L=np.eye(4);L[:3,:3]=np.diag(s);L[:3,3]=off-s*c0
        M[b]=Gd[b]@L@np.linalg.inv(Gs[b])
        if verbose:print("  ",b,s.round(2),a.sum(),d.sum())
    def up(b):
        while b is not None and b not in M:b=sks[b][0] if b in sks else None
        return b
    for b in Gs:
        if b not in M:
            u=up(b);M[b]=M[u] if u else None
    return M
def skin(P,W,M,default):
    H=np.c_[P,np.ones(len(P))];o=np.zeros((len(P),3))
    for i,d in enumerate(W):
        T=np.zeros((4,4));t=0
        for b,w in d.items():
            m=M.get(b);T+=w*(m if m is not None else M[default]);t+=w
        o[i]=(T/max(t,1e-9)@H[i])[:3]
    return o
def weld(P,tol=5):
    _,i,inv=np.unique(np.round(P,tol),axis=0,return_index=True,return_inverse=True);return i,inv.ravel()
def edges(F):
    e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]);e=np.sort(e,1);e=e[e[:,0]!=e[:,1]];return np.unique(e,axis=0)
def vnorm(P,F):
    n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]);o=np.zeros_like(P)
    for k in range(3):np.add.at(o,F[:,k],n)
    return o/np.maximum(np.linalg.norm(o,axis=1,keepdims=True),1e-12)
class Surf:
    def __init__(s,P,F,N=None):
        i,inv=weld(P);s.P=P[i];s.F=inv[F];s.F=s.F[(s.F[:,0]!=s.F[:,1])&(s.F[:,1]!=s.F[:,2])&(s.F[:,0]!=s.F[:,2])]
        s.idx=i;s.inv=inv;s.N=vnorm(s.P,s.F);s.bvh=BVHTree.FromPolygons(s.P.tolist(),s.F.tolist());s.FN=fnorm(s.P,s.F)
        if N is not None and (s.N*N[i]).sum()<0:s.N*=-1;s.FN*=-1
    def near(s,q,n=None,cos=.2,r=.12):
        if n is None:
            h=s.bvh.find_nearest(Vector(q));return (np.array(h[0]),h[2],h[3]) if h[0] is not None else None
        h=s.bvh.find_nearest(Vector(q))
        if h[0] is not None and s.FN[h[2]]@n>cos:return np.array(h[0]),h[2],h[3]
        R=.02
        while R<=r:
            c=[x for x in s.bvh.find_nearest_range(Vector(q),R) if s.FN[x[2]]@n>cos]
            if c:x=min(c,key=lambda x:x[3]);return np.array(x[0]),x[2],x[3]
            R*=2
        return None
    def sdist(s,Q):
        """signed distance, sign by interpolated normal; returns d, normal, point"""
        d=np.empty(len(Q));N=np.empty((len(Q),3));C=np.empty((len(Q),3))
        for i,q in enumerate(Q):
            p,t,_=s.near(q);a,b,c=s.P[s.F[t]];v0,v1,v2=b-a,c-a,p-a
            d00,d01,d11,d20,d21=v0@v0,v0@v1,v1@v1,v2@v0,v2@v1;de=max(d00*d11-d01*d01,1e-18);v=(d11*d20-d01*d21)/de;w=(d00*d21-d01*d20)/de
            n=(s.N[s.F[t]]*np.array([1-v-w,v,w])[:,None]).sum(0);n/=max(np.linalg.norm(n),1e-9)
            x=q-p;l=np.linalg.norm(x);sg=np.sign(x@n) or 1
            d[i]=sg*l;N[i]=n;C[i]=p
        return d,N,C
def smooth_solve(D,w,E,lam,n,it=60,x=None):
    x=D*w[:,None] if x is None else x.copy();deg=np.zeros(n);np.add.at(deg,E[:,0],1);np.add.at(deg,E[:,1],1)
    for _ in range(it):
        s=np.zeros_like(x);np.add.at(s,E[:,0],x[E[:,1]]);np.add.at(s,E[:,1],x[E[:,0]])
        x=(w[:,None]*D+lam*s)/(w+lam*deg+1e-9)[:,None]
    return x
def register(S,T,lams=(40,30,20,12,8,5,3,2,1,.6,.4,.3),cos=.25,rmax=.12,log=True):
    """non-rigid: returns displacement per welded S vertex so that S.P+disp lies on T"""
    E=edges(S.F);d=np.zeros_like(S.P)
    for k,l in enumerate(lams):
        P=S.P+d;N=vnorm(P,S.F)
        if (N*S.N).sum()<0:N*=-1
        D=d.copy();w=np.zeros(len(P))
        for i in range(len(P)):
            h=T.near(P[i],N[i],cos,rmax)
            if h:D[i]=h[0]-S.P[i];w[i]=1
        d=smooth_solve(D,w,E,l,len(P),150,d)
    P=S.P+d;r=np.array([ (T.near(p) or (0,0,9))[2] for p in P])
    if log:print("  register: residual mm median %.2f p95 %.2f matched %.0f%%"%(np.median(r)*1000,np.percentile(r,95)*1000,w.mean()*100))
    return d
def transport(Q,S,d,sig,k=24):
    """displacement field of body surface S carried to points Q"""
    o=np.empty_like(Q)
    for s in range(0,len(Q),500):
        q=Q[s:s+500];D=np.sqrt(((q[:,None]-S.P[None])**2).sum(2));i=np.argpartition(D,k,1)[:,:k];r=np.take_along_axis(D,i,1)
        m=r.min(1,keepdims=True);w=np.exp(-((r-m)/sig)**2);w/=w.sum(1,keepdims=True);o[s:s+500]=(d[i]*w[...,None]).sum(1)
    return o
def spatial_smooth(P,X,sig,mode="max"):
    o=np.empty_like(X)
    for s in range(0,len(P),800):
        D=((P[s:s+800,None]-P[None])**2).sum(2);w=np.exp(-D/sig**2);w[D>9*sig**2]=0
        o[s:s+800]=(w@X)/w.sum(1).reshape(-1,*[1]*(X.ndim-1))
    return o
def unpenetrate(P,T,gap,sig=.012,rounds=12,maxd=.03,log=True):
    """push points out so nothing sits closer than gap to T; pushes are spread over neighbours so folds survive"""
    P=P.copy()
    for r in range(rounds):
        d,N,C=T.sdist(P);need=np.where((d<gap)&(d>-maxd),gap-d,0);
        if r==0 and log:print("  before: inside %.1f%%, under gap %.1f%%, worst %.1f mm"%((d<0).mean()*100,(d<gap).mean()*100,d.min()*1000))
        if (need>1e-5).sum()==0:break
        V=N*need[:,None];s=spatial_smooth(P,V,sig);nn=(s*N).sum(1);
        # smooth part everywhere, plus the exact remainder where still needed
        P=P+s*1.0;P+=N*np.maximum(need-np.maximum(nn,0),0)[:,None]*.6
    d,_,_=T.sdist(P)
    if log:print("  after: inside %.2f%%, worst %.2f mm, median gap %.2f mm (rounds %d)"%((d<0).mean()*100,d.min()*1000,np.median(d)*1000,r))
    return P
def renormal(P0,P1,F,N0):
    """rotate the original normals by how the surface turned. Two-sided cards (coincident front and back) cancel when
    welded, so those fall back to the vertex's own faces, and finally to the untouched normal"""
    i,inv=weld(P0);f=inv[F]
    def raw(P,F):
        n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]);o=np.zeros_like(P);m=np.zeros(len(P));l=np.linalg.norm(n,axis=1)
        for k in range(3):np.add.at(o,F[:,k],n);np.add.at(m,F[:,k],l)
        t=np.linalg.norm(o,axis=1);return o/np.maximum(t,1e-15)[:,None],t/np.maximum(m,1e-15)
    (a,ra),(b,rb)=[tuple(x[inv] for x in raw(P[i],f)) for P in(P0,P1)];(a2,ra2),(b2,rb2)=raw(P0,F),raw(P1,F)
    bad=(ra<.5)|(rb<.5);a=np.where(bad[:,None],a2,a);b=np.where(bad[:,None],b2,b);dead=bad&((ra2<.05)|(rb2<.05))
    v=np.cross(a,b);c=(a*b).sum(1);k=1/np.maximum(1+c,1e-3);x=N0
    out=x*c[:,None]+np.cross(v,x)+v*((v*x).sum(1)*k)[:,None];out[dead]=N0[dead]
    n=np.linalg.norm(out,axis=1);out[n<.5]=N0[n<.5];n=np.linalg.norm(out,axis=1)
    print("  normals: two-sided",int(bad.sum()),"kept",int(dead.sum()),"zero",int((n<.5).sum()),"turned >60deg",int(((out*N0).sum(1)/np.maximum(n,1e-9)<.5).sum()))
    return out/np.maximum(n,1e-9)[:,None]
def body_weights(Q,B,maxn=8):
    """weights of the nearest point on body B (geo dict)"""
    S=BVHTree.FromPolygons(B["P"].tolist(),B["F"].tolist());out=[]
    for q in Q:
        p,_,t,_=S.find_nearest(Vector(q));f=B["F"][t];a,b,c=B["P"][f];p=np.array(p);v0,v1,v2=b-a,c-a,p-a
        d00,d01,d11,d20,d21=v0@v0,v0@v1,v1@v1,v2@v0,v2@v1;de=max(d00*d11-d01*d01,1e-18);v=(d11*d20-d01*d21)/de;w=(d00*d21-d01*d20)/de
        bc=np.clip([1-v-w,v,w],0,1);bc/=bc.sum();d={}
        for k,x in zip(f,bc):
            for n,y in B["W"][k].items():d[n]=d.get(n,0)+x*y
        out.append(d)
    return out
def smooth_weights(P,W,F,it=2,maxn=8,lam=.5):
    bones=sorted({b for d in W for b in d});A=Wmat(W,bones);i,inv=weld(P);E=edges(inv[F]);n=len(i);X=A[i];deg=np.zeros(n);np.add.at(deg,E[:,0],1);np.add.at(deg,E[:,1],1)
    for _ in range(it):
        s=np.zeros_like(X);np.add.at(s,E[:,0],X[E[:,1]]);np.add.at(s,E[:,1],X[E[:,0]]);X=np.where(deg[:,None]>0,(1-lam)*X+lam*s/np.maximum(deg,1)[:,None],X)
    A=X[inv];return [{bones[j]:float(r[j]) for j in np.argsort(-r)[:maxn] if r[j]>.004} for r in A]
def reverse_clear(P,F,B,gap=.0008,rounds=8,sig=.006,reach=.005,log=True):
    """push the garment out where BODY vertices poke through its triangles (vertex tests miss these)"""
    P=P.copy()
    for r in range(rounds):
        i,inv=weld(P);f=inv[F];f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])];p=P[i];FN=fnorm(p,f);bv=BVHTree.FromPolygons(p.tolist(),f.tolist());V=np.zeros_like(p);c=0;worst=0
        e=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),1);u,k_=np.unique(e,axis=0,return_counts=True);border=np.zeros(len(p),bool);border[u[k_==1].ravel()]=True
        for q,n in zip(B.P,B.N):
            for h in bv.find_nearest_range(Vector(q),reach):
                if FN[h[2]]@n<.35:continue
                s=(q-np.array(h[0]))@FN[h[2]];l=h[3]
                if abs(s)<.985*l or border[f[h[2]]].any():continue          # nearest point is on a border: beside the cloth, not through it
                if s>-gap:
                    c+=1;worst=max(worst,s)
                    for k in f[h[2]]:
                        x=n*(s+gap)
                        if x@x>V[k]@V[k]:V[k]=x
        if log and r==0:print("  body verts through cloth:",c,"worst mm %.2f"%(worst*1000))
        if c==0:break
        s=spatial_smooth(p,V,sig);k_=np.linalg.norm(V,axis=1).max()/max(np.linalg.norm(s,axis=1).max(),1e-9);P=P+(s*min(k_,2.5))[inv]
    if log:print("  left:",c,"worst mm %.2f"%(worst*1000),"rounds",r)
    return P
