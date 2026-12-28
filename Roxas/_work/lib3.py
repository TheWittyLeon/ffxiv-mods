"""Version 2 additions: single-sided game cloth with lining only where it can be seen, directed folds, flat tapes, light rounded parts."""
from lib import *
MATS.update(navy=((.046,.055,.135),.82,0),navy_dark=((.017,.020,.050),.88,0),bluepurple=((.128,.115,.390),.75,0),purple_dark=((.055,.050,.17),.8,0),tape=((.86,.50,.022),.55,0),
 lavender=((.60,.60,.735),.82,0),lavender_dark=((.27,.27,.36),.85,0),offwhite=((.78,.78,.82),.7,0),buckle=((.62,.62,.58),.4,.2),darkgrey=((.045,.047,.055),.5,.1),silverwhite=((.64,.66,.71),.35,.15))
CUR={}
def bez(A,B,C=None,n=9):
    A,B=np.array(A,float),np.array(B,float);C=(A+B)/2 if C is None else np.array(C,float);t=np.linspace(0,1,n)[:,None];return (1-t)**2*A+2*t*(1-t)*C+t*t*B
def fold_field(V,N,folds):
    """each fold: (polyline, width0, width1, height, fade_in, fade_out). Rounded ridge with a tighter valley beside it, measured across the line; returns outward displacement"""
    D=np.zeros(len(V))
    for L,w0,w1,h,fi,fo in folds:
        L=np.array(L);d=np.full(len(V),9.);T=np.zeros(len(V));S=np.zeros(len(V));n=len(L)-1
        for i in range(n):
            a,b=L[i],L[i+1];e=b-a;t=np.clip(((V-a)@e)/max(e@e,1e-12),0,1);q=a+t[:,None]*e;r=np.linalg.norm(V-q,axis=1);sd=np.einsum("ij,ij->i",np.cross(np.tile(e/np.linalg.norm(e),(len(V),1)),V-q),N)
            m=r<d;d[m]=r[m];T[m]=(i+t[m])/n;S[m]=sd[m]
        w=w0+(w1-w0)*T;u=np.where(S<0,-d,d)/w;end=np.exp(-np.maximum(0,0)*u)
        fade=sstep(0,max(fi,1e-3),T)*(1-sstep(1-max(fo,1e-3),1,T)) if fo>0 else sstep(0,max(fi,1e-3),T)
        D+=h*fade*(np.exp(-u**2)-.62*np.exp(-((u-1.55)/.8)**2)-.25*np.exp(-((u+1.7)/1.)**2))
    return D
def vnormals(V,F):
    N=np.zeros_like(V)
    for f in F:
        a=V[f[2 if len(f)>2 else 1]]-V[f[0]];b=V[f[3 if len(f)>3 else 2]]-V[f[1]];n=np.cross(a,b)
        for i in f:N[i]+=n
    return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
def cloth(m,name,th,lining,keep,folds=None,body=None,gap=0,rings=2,centre=None,levels=1,fine=None,post=None,extra=()):
    """cage -> smooth -> folds -> off the skin -> thickness. keep(co)->bool chooses extra lining, `rings` rows are always lined at open edges.
    returns (object, Surf of the outside, dict(V,F,mats) of the outer skin for the sculpt copy)"""
    o=m.obj(name);outward(o,centre);o=subsurf(o,levels);me=o.data;V=np.array([v.co for v in me.vertices]);F=[tuple(p.vertices) for p in me.polygons];mt=[me.materials[p.material_index].name[5:] for p in me.polygons];bpy.data.objects.remove(o)
    V[abs(V[:,0])<1e-6,0]=0
    if folds:
        N=vnormals(V,F);CUR["F"]=F;d=folds(V,N);E=np.array(sorted({(min(a,b),max(a,b)) for f in F for a,b in zip(f,f[1:]+f[:1])}));dg=np.zeros(len(V));np.add.at(dg,E.ravel(),1)
        for _ in range(2):    # keep folds as wide as the mesh can carry
            s=np.zeros(len(V));np.add.at(s,E[:,0],d[E[:,1]]);np.add.at(s,E[:,1],d[E[:,0]]);d=.5*d+.5*s/np.maximum(dg,1)
        V=V+N*d[:,None]*1.25
    if post:V=post(V)
    Eg=np.array(sorted({(min(a,b),max(a,b)) for f in F for a,b in zip(f,f[1:]+f[:1])}));dgg=np.zeros(len(V));np.add.at(dgg,Eg.ravel(),1);dgg=np.maximum(dgg,1)
    def sm(A,it,k=.5):
        for _ in range(it):
            s=np.zeros_like(A);np.add.at(s,Eg[:,0],A[Eg[:,1]]);np.add.at(s,Eg[:,1],A[Eg[:,0]]);A=(1-k)*A+k*s/(dgg[:,None] if A.ndim>1 else dgg)
        return A
    def push(V,B,g):
        V=V.copy()
        for _ in range(4):
            k=0
            for i in range(len(V)):
                l,n,_,d=B.near(V[i])
                if d<.05:
                    s=(V[i]-l)@n
                    if s<g:V[i]+=n*(g-s);k+=1
            if not k:break
        return V
    LS=([(body,gap)] if body is not None else [])+list(extra)
    for r_ in range(3 if LS else 0):     # spread every push over its neighbours so the cloth stays smooth
        P=V.copy()
        for B,g in LS:V=push(V,B,g)
        if r_<2:
            d=V-P;m_=np.linalg.norm(d,axis=1);V=P+sm(d,5);t=np.clip(sm((m_>1e-5).astype(float),3),0,1)[:,None];V=V*(1-.6*t)+sm(V,2)*.6*t
    if post:V=post(V)
    N=vnormals(V,F);cnt={}
    for f in F:
        for a,b in zip(f,f[1:]+f[:1]):cnt.setdefault((min(a,b),max(a,b)),[]).append((a,b))
    bd=[e[0] for e in cnt.values() if len(e)==1];dist=np.full(len(V),99);fr={x for e in bd for x in e}
    nb=[[] for _ in V]
    for a,b in cnt:nb[a].append(b);nb[b].append(a)
    for i in fr:dist[i]=0
    k=0
    while fr and k<rings:
        k+=1;fr={y for x in fr for y in nb[x] if dist[y]>k}
        for y in fr:dist[y]=k
    kp=np.array([dist[i]<=rings if (r:=keep(V[i])) is None else bool(r) for i in range(len(V))])
    Ns=sm(N,3);Ns/=np.maximum(np.linalg.norm(Ns,axis=1,keepdims=True),1e-9);O=V+Ns*th;n=len(V);X=M();allV=[tuple(x) for x in O]+[tuple(x) for x in V];Fs=list(F);ms=list(mt)
    for f in F:
        if all(kp[i] for i in f):Fs.append(tuple(i+n for i in (f[0],*f[:0:-1])));ms.append(lining)      # same diagonal split as the outside, or the lining cuts through
    # rounded edge: a middle loop pushed slightly past the opening
    out=np.zeros_like(V);c=np.zeros(len(V))
    for a,b in bd:
        t=V[b]-V[a];x=np.cross(t,N[a]+N[b]);x/=max(np.linalg.norm(x),1e-9);out[a]+=x;out[b]+=x
    mid={}
    def mi(i):
        if i not in mid:
            x=out[i]/max(np.linalg.norm(out[i]),1e-9);mid[i]=len(allV);allV.append(tuple(V[i]+N[i]*th*.5+x*th*.55))
        return mid[i]
    em={}
    for f,mm in zip(F,mt):
        for a,b in zip(f,f[1:]+f[:1]):em[(a,b)]=mm
    for a,b in bd:
        if kp[a] and kp[b]:
            Fs.append((b,a,mi(a),mi(b)));ms.append(em[(a,b)]);Fs.append((mi(b),mi(a),a+n,b+n));ms.append(em[(a,b)])
    X.v=allV;X.f=Fs;X.m=ms;X.v=np.array(allV);u=sorted({i for f in Fs for i in f});re={v:i for i,v in enumerate(u)};X.v=X.v[u];X.f=[tuple(re[i] for i in f) for f in Fs]
    ob=X.obj(name,orient=False);assert len(ob.data.vertices)==len(u);_ro={v:i for i,v in enumerate(u)};_mi={v:k for k,v in mid.items()};ob.data.attributes.new("pair","INT","POINT").data.foreach_set("value",[_ro[i if i<n else i-n if i<2*n else _mi[i]] for i in u]);return ob,Surf(O,F),dict(V=O,F=F,m=mt)
def tape(S,C,w,m,n=60,lift=.0011,closed=False,it=1,widths=None,fade=None):
    """flat sewn-on tape: raised middle, edges sunk to the cloth"""
    C=smoothline(resample(C,n,closed),it,closed);P=[S.near(q)[:2] for q in C];L=np.array([a for a,_ in P]);N=np.array([b for _,b in P]);T=(np.roll(L,-1,0)-np.roll(L,1,0)) if closed else np.gradient(L,axis=0);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9);G=[]
    for i in range(len(L)):
        b=np.cross(N[i],T[i]);b/=max(np.linalg.norm(b),1e-9);r=[];W=w if widths is None else widths[i]
        for u,h in((-.5,-.5),(-.46,1),(0,1.1),(.46,1),(.5,-.5)):
            q,nn=S.near(L[i]+b*W*u)[:2];r.append(q+nn*lift*h*(1 if fade is None else fade(i/(len(L)-1))))
        G.append(r)
    x=M()
    if closed:G.append(G[0])
    x.grid(G,m);x.weld(1e-7);o=x.obj("tape",orient=False)
    c=np.mean([np.array(p.normal)@S.near(p.center)[1] for p in list(o.data.polygons)[1::4]])
    if c<0:o.data.flip_normals()
    return o
def patch(S,G,m,lift,edge=None,fade=None):
    """panel that lies on S with a clean upright edge"""
    G=np.array(G);G=np.concatenate([G[:1],G,G[-1:]],0);G=np.concatenate([G[:,:1],G,G[:,-1:]],1);R,C=G.shape[:2];O=[]
    for r in range(R):
        row=[]
        for c in range(C):
            q,n=S.near(G[r,c])[:2];row.append(q+n*(lift if 0<r<R-1 and 0<c<C-1 else -lift*.8)*(1 if fade is None else fade(c/(C-1))))
        O.append(row)
    O=np.array(O)
    for _ in range(2):      # even out bumps from the surface below
        I=O[1:-1,1:-1];J=I.copy();J[1:-1]=.5*I[1:-1]+.25*(I[:-2]+I[2:]);I=J.copy();J[:,1:-1]=.5*I[:,1:-1]+.25*(I[:,:-2]+I[:,2:]);O[1:-1,1:-1]=J
    x=M();x.grid(O,m);o=x.obj("patch",orient=False);f=o.data.polygons[len(o.data.polygons)//2]
    if np.array(f.normal)@S.near(f.center)[1]<0:o.data.flip_normals()
    return o
def rbox(c,X,Y,Z,h,m,e=.3):
    """light rounded box"""
    X,Y,Z=[np.array(a,float)/np.linalg.norm(a) for a in(X,Y,Z)];h=np.array(h,float);r=min(h)*e;s=M();L=[(-1,0),(-1,1),(1,1),(1,0)]
    for ax in range(3):
        for sg in(-1,1):
            G=[]
            for a,ai in L:
                R=[]
                for b,bi in L:
                    q=np.zeros(3);q[ax]=sg*h[ax];i,j=(ax+1)%3,(ax+2)%3;q[i]=a*(h[i]-r*ai);q[j]=b*(h[j]-r*bi);k=np.sign(q)*np.minimum(abs(q),h-r);v=q-k;l=np.linalg.norm(v);q=k+(v/l*r if l>1e-9 else v);R.append(np.array(c)+X*q[0]+Y*q[1]+Z*q[2])
                G.append(R)
            s.grid(G,m)
    return s.weld(1e-6).obj("box")
def button(c,n,r,m="tape",seg=20):
    """big flat button with a raised rim"""
    h=r*.30;return lathe([(r*.96,-h*1.5),(r,h*.1),(r*.95,h*.75),(r*.80,h),(r*.72,h*.72),(r*.40,h*.78),(1e-7,h*.80)],c,n,m,n=seg)
