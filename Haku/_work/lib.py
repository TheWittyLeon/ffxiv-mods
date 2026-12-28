"""Helpers for the Neku outfit builder (Blender 5.2 headless). Z up, front = -Y, wearer's left = +X."""
import bpy,bmesh,numpy as np,sqlite3,math
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
MATS={ # name:(linear rgb, roughness, metallic)
 "charcoal":((.062,.062,.088),.8,0),"charcoal_dark":((.022,.022,.032),.85,0),"purple":((.205,.150,.50),.75,0),"purple_dark":((.10,.07,.27),.8,0),
 "yellow":((.80,.66,.17),.5,0),"white":((.80,.80,.82),.8,0),"black":((.012,.012,.016),.75,0),"silver":((.66,.66,.65),.35,.25),
 "grey":((.27,.27,.31),.5,.1),"sole":((.085,.078,.125),.7,0),"player":((.84,.84,.86),.3,0),"skin":((.80,.56,.45),.65,0),"hair":((.20,.115,.065),.7,0),"eye":((.05,.12,.2),.3,0)}
def mat(n):
    m=bpy.data.materials.get("neku_"+n)
    if m:return m
    m=bpy.data.materials.new("neku_"+n);m.use_nodes=True;c,r,me=MATS[n]
    b=next(x for x in m.node_tree.nodes if x.type=="BSDF_PRINCIPLED");b.inputs["Base Color"].default_value=(*c,1);b.inputs["Roughness"].default_value=r;b.inputs["Metallic"].default_value=me
    m.diffuse_color=(*c,1);return m
def lerp(a,b,t):return a+(b-a)*t
def sstep(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def tab(rows,x):
    """smooth (monotone-ish cubic) interpolation in a table [(x,v1,v2..)]"""
    A=np.array(sorted(rows),float);X=A[:,0];Y=A[:,1:];x=float(np.clip(x,X[0],X[-1]));i=min(max(np.searchsorted(X,x)-1,0),len(X)-2)
    d=np.diff(Y,axis=0)/np.diff(X)[:,None];m=np.zeros_like(Y);m[0]=d[0];m[-1]=d[-1]
    if len(X)>2:
        a,b=d[:-1],d[1:];m[1:-1]=np.where(a*b>0,2*a*b/np.where(abs(a+b)<1e-12,1e-12,a+b),0)
    h=X[i+1]-X[i];t=(x-X[i])/h
    return (2*t**3-3*t**2+1)*Y[i]+(t**3-2*t**2+t)*h*m[i]+(-2*t**3+3*t**2)*Y[i+1]+(t**3-t**2)*h*m[i+1]
def spow(v,p):return math.copysign(abs(v)**p,v)
class M:
    """polygon soup with material names, welded on demand"""
    def __init__(s):s.v=[];s.f=[];s.m=[]
    def add(s,V,F,m):
        o=len(s.v);s.v+=[tuple(map(float,x)) for x in V];s.f+=[tuple(i+o for i in f) for f in F];s.m+=[m]*len(F) if isinstance(m,str) else list(m)
    def grid(s,G,m,closed=False,skip=None):
        G=np.asarray(G);R,C=G.shape[:2];F=[];ms=[]
        for r in range(R-1):
            for c in range(C if closed else C-1):
                if skip and skip(r,c):continue
                d=(c+1)%C;F.append((r*C+c,r*C+d,(r+1)*C+d,(r+1)*C+c));ms.append(m if isinstance(m,str) else m(r,c))
        s.add(G.reshape(-1,3),F,ms)
    def weld(s,tol=1e-5):
        P=np.array(s.v);k,i,inv=np.unique(np.round(P/tol).astype(np.int64),axis=0,return_index=True,return_inverse=True);inv=inv.ravel()
        F=[];m=[]
        for f,mm in zip(s.f,s.m):
            g=[]
            for x in f:
                if inv[x] not in g:g.append(int(inv[x]))
            if len(g)>2:F.append(tuple(g));m.append(mm)
        u=np.unique([x for f in F for x in f]);re=-np.ones(len(i),int);re[u]=range(len(u));s.v=P[i][u];s.f=[tuple(int(re[x]) for x in f) for f in F];s.m=m;return s
    def edges(s):
        d={}
        for f in s.f:
            for a,b in zip(f,f[1:]+f[:1]):d[(min(a,b),max(a,b))]=d.get((min(a,b),max(a,b)),0)+1
        return np.array(list(d)),np.array(list(d.values()))
    def obj(s,name,smooth=True,orient=True):
        me=bpy.data.meshes.new(name);me.from_pydata([tuple(x) for x in s.v],[],s.f);names=list(dict.fromkeys(s.m))
        for n in names:me.materials.append(mat(n))
        for p,m in zip(me.polygons,s.m):p.material_index=names.index(m);p.use_smooth=smooth
        if orient:
            b=bmesh.new();b.from_mesh(me);bmesh.ops.recalc_face_normals(b,faces=b.faces);b.to_mesh(me);b.free()
        me.update();o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o);return o
def outward(o,centre=None):
    """flip an open shell if most of its normals face its own middle axis"""
    me=o.data;c=np.array([p.center for p in me.polygons]);n=np.array([p.normal for p in me.polygons]);a=np.array([p.area for p in me.polygons]);m=c.mean(0) if centre is None else np.array(centre)
    d=c-m;d[:,2]=0
    if ((d*n).sum(1)*a).sum()<0:me.flip_normals()
def apply(o):
    dg=bpy.context.evaluated_depsgraph_get();dg.update();me=bpy.data.meshes.new_from_object(o.evaluated_get(dg));o.modifiers.clear();old=o.data;o.data=me;bpy.data.meshes.remove(old);return o
OUT={}
def shell(o,th,sub=1,offset=1,rim=None,inner=None):
    """thicken outwards + subdivide; OUT[o] keeps the outer side alone so trims never land on the lining"""
    n0=len(o.data.polygons);N0=np.array([p.normal for p in o.data.polygons]);C0=np.array([p.center for p in o.data.polygons]);nf=n0
    corners=sum(len(p.vertices) for p in o.data.polygons);nm=o.name
    if inner:
        o.data.materials.append(mat(inner));ii=len(o.data.materials)-1
    m=o.modifiers.new("s","SOLIDIFY");m.thickness=th;m.offset=offset;m.use_even_offset=False;m.use_quality_normals=True
    if inner:
        m.material_offset=50;m.material_offset_rim=0
        # inner faces clamp to the last slot
    if sub:
        n=o.modifiers.new("u","SUBSURF");n.levels=n.render_levels=sub;n.boundary_smooth="ALL"
    apply(o);k=corners*4**(sub-1) if sub else n0;P=o.data.polygons;V=[v.co for v in o.data.vertices];rep=corners//n0
    def sc(a):
        idx=range(a,a+k,max(1,k//400));t=0
        for i in idx:
            j=int(np.argmin(((C0-np.array(P[i].center))**2).sum(1)));t+=(np.array(P[i].center)-C0[j])@N0[j]
        return t
    a=0 if sc(0)>sc(k) else k;OUT[o]=Surf(V,[tuple(p.vertices) for p in list(P)[a:a+k]]);return o
def subsurf(o,l=1):
    n=o.modifiers.new("u","SUBSURF");n.levels=n.render_levels=l;n.boundary_smooth=bpy.app.driver_namespace.get("corner","ALL");return apply(o)
def join(name,obs):
    obs=[o for o in obs if o];bpy.ops.object.select_all(action="DESELECT")
    for o in obs:o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0];bpy.ops.object.join();o=obs[0];o.name=o.data.name=name;return o
class Surf:
    def __init__(s,P,F):
        s.P=np.array(P,float);s.F=F;s.b=BVHTree.FromPolygons([tuple(x) for x in s.P],[tuple(f) for f in F])
        N=np.zeros_like(s.P)
        for f in F:
            n=np.cross(s.P[f[1]]-s.P[f[0]],s.P[f[2]]-s.P[f[0]])
            for i in f:N[i]+=n
        s.N=N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
    @classmethod
    def of(c,o):return c([v.co for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
    def near(s,q):
        l,n,i,d=s.b.find_nearest(Vector(q));f=s.F[i];w=1/np.maximum(np.linalg.norm(s.P[list(f)]-np.array(l),axis=1),1e-6);m=(s.N[list(f)]*w[:,None]).sum(0);m/=max(np.linalg.norm(m),1e-9);return np.array(l),m,i,d
    def ray(s,o,d):
        h=s.b.ray_cast(Vector(o),Vector(d));return None if h[0] is None else np.array(h[0])
def relax(m,B,gap,it=30,lam=.5,pin=None,axis=None,far=.05,rounds_end=6,keep=0.0):
    """Laplacian smoothing alternating with pushing out of the body. pin: per-vertex 0..1 stiffness, borders smooth along the border only"""
    P=np.array(m.v,float);P0=P.copy();E,c=m.edges();n=len(P);bd=np.zeros(n,bool);bd[E[c==1].ravel()]=True
    def adj(E):
        d=np.zeros(n);np.add.at(d,E[:,0],1);np.add.at(d,E[:,1],1);return d
    Eb=E[c==1];d=adj(E);db=adj(Eb) if len(Eb) else np.zeros(n);pin=np.zeros(n) if pin is None else pin
    mid=abs(P[:,0])<1e-6
    def lap(P):
        s=np.zeros_like(P);np.add.at(s,E[:,0],P[E[:,1]]);np.add.at(s,E[:,1],P[E[:,0]]);L=s/np.maximum(d,1)[:,None]-P
        if len(Eb):
            s=np.zeros_like(P);np.add.at(s,Eb[:,0],P[Eb[:,1]]);np.add.at(s,Eb[:,1],P[Eb[:,0]]);L[bd]=(s/np.maximum(db,1)[:,None]-P)[bd]
        return L
    g=np.full(n,gap) if np.isscalar(gap) else gap
    def push(P):
        k=0
        for i in range(n):
            l,nn,_,dist=B.near(P[i])
            if dist>far:continue
            s=(P[i]-l)@nn
            if s<g[i]:P[i]+=nn*(g[i]-s);k+=1
        return k
    for r in range(it):
        P+=lam*(1-pin)[:,None]*lap(P)+keep*(P0-P);P[mid,0]=0
        if r%2==1:push(P)
    for r in range(rounds_end):
        k=push(P);P[mid,0]=0
        if k==0:break
    m.v=P;return m
def frames(C,up=None):
    C=np.array(C,float);T=np.gradient(C,axis=0);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9)
    return C,T
def tube(C,r,m,closed=False,n=8,N=None,flat=1.0):
    """round tube along polyline C"""
    C=np.array(C,float);k=len(C)
    T=(np.roll(C,-1,0)-np.roll(C,1,0)) if closed else np.gradient(C,axis=0);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9)
    u=np.array(N[0] if N is not None else ((0,0,1) if abs(T[0][2])<.9 else (0,1,0)),float);G=[]
    for i in range(k):
        if N is not None:u=np.array(N[i],float)
        u=u-T[i]*(u@T[i]);u/=max(np.linalg.norm(u),1e-9);w=np.cross(T[i],u);G.append([C[i]+r*(math.cos(a)*u*flat+math.sin(a)*w) for a in np.arange(n)*2*math.pi/n])
    x=M()
    if closed:G.append(G[0])
    x.grid(G,m,closed=True)
    if not closed:
        for e,s in((0,1),(-1,-1)):
            c=C[e];tip=c-(T[e]*r*.7)*s;x.add([*G[e],tip],[(i,(i+1)%n,n) for i in range(n)],m)
    return x.weld().obj("tube")
def resample(C,n,closed=False):
    C=np.array(C,float)
    if closed:C=np.vstack([C,C[:1]])
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))];t=np.linspace(0,d[-1],n+1 if closed else n)
    o=np.stack([np.interp(t,d,C[:,i]) for i in range(3)],1);return o[:-1] if closed else o
def smoothline(C,it=3,closed=False):
    C=np.array(C,float)
    for _ in range(it):
        D=.25*np.roll(C,1,0)+.5*C+.25*np.roll(C,-1,0)
        if not closed:D[0],D[-1]=C[0],C[-1]
        C=D
    return C
def pipe_on(S,C,r,m,n=120,closed=False,lift=.45,it=2):
    """piping that lies on surface S along polyline C"""
    C=resample(C,n,closed);L=[];N=[]
    for q in C:
        l,nn,_,_=S.near(q);L.append(l+nn*r*lift);N.append(nn)
    return tube(smoothline(L,it,closed),r,m,closed,N=smoothline(N,3,closed))
def ribbon(C,N,w,th,m,nw=4,ends=True,widths=None,round_=.35):
    """strap with rounded edges. C centre line, N outward normal, w width, th thickness"""
    C=np.array(C,float);N=np.array(N,float);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);G=[]
    for i in range(len(C)):
        nn=N[i]-T[i]*(N[i]@T[i]);nn/=np.linalg.norm(nn);b=np.cross(T[i],nn);W=(widths[i] if widths is not None else w)/2;e=min(th*round_,W*.3)
        prof=[(-W+e,0),(-W/2,0),(0,0),(W/2,0),(W-e,0),(W,e),(W,th-e),(W-e,th),(W/2,th),(0,th),(-W/2,th),(-W+e,th),(-W,th-e),(-W,e)]
        G.append([C[i]+b*p+nn*q for p,q in prof])
    x=M();x.grid(G,m,closed=True);n=len(G[0])
    for g in(G[0],G[-1]):
        # quad ladder caps: bottom row 0..4 against top row 11..7
        x.add(g,[(0,1,10,11),(1,2,9,10),(2,3,8,9),(3,4,7,8),(4,5,6,7),(11,12,13,0)],m)
    return x.weld().obj("ribbon")
def lathe(prof,c,ax,mats,n=28,sx=1,up=None):
    """revolve [(radius,height)] round axis ax at c; mats per profile segment"""
    ax=np.array(ax,float);ax/=np.linalg.norm(ax);u=np.array(up if up is not None else((0,0,1) if abs(ax[2])<.9 else(1,0,0)),float);u-=ax*(u@ax);u/=np.linalg.norm(u);w=np.cross(ax,u)
    G=[[np.array(c)+ax*h+r*(math.cos(a)*u+math.sin(a)*w*sx) for a in np.arange(n)*2*math.pi/n] for r,h in prof];x=M();x.grid(G,lambda r,q:mats[r] if not isinstance(mats,str) else mats,closed=True)
    return x.weld(1e-6).obj("lathe")
def stud(c,n,r,centre="purple"):
    """round button: raised yellow rim, inset centre, small yellow boss"""
    h=r*.42
    return lathe([(1e-7,-h*.8),(r*.8,-h*.8),(r*.95,-h*.3),(r,h*.15),(r*.95,h*.65),(r*.82,h*.85),(r*.68,h*.7),(r*.62,h*.4),(r*.5,h*.38),(r*.36,h*.4),(r*.3,h*.7),(r*.18,h*.85),(1e-7,h*.88)],c,n,["yellow"]*7+[centre]*2+["yellow"]*3)
def bbox_part(c,X,Y,Z,h,m,e=.25,sub=2):
    """rounded box: centre, unit axes, half sizes"""
    X,Y,Z=[np.array(a,float)/np.linalg.norm(a) for a in(X,Y,Z)];s=M();L=[-1,-1+e,0,1-e,1]
    for ax in range(3):
        for sg in(-1,1):
            G=[]
            for a in L:
                R=[]
                for b in L:
                    q=[0,0,0];q[ax]=sg;q[(ax+1)%3]=a;q[(ax+2)%3]=b;R.append(np.array(c)+X*q[0]*h[0]+Y*q[1]*h[1]+Z*q[2]*h[2])
                G.append(R)
            s.grid(G,m)
    return subsurf(s.weld(1e-6).obj("box"),sub-1 if sub>1 else 1)
def bary(P,l):
    """true position weights inside a polygon (split into a fan), so values change evenly across a face"""
    best=(-9,None)
    for i in range(1,len(P)-1):
        a,b,c=P[0],P[i],P[i+1];u,v,w=b-a,c-a,l-a;d00,d01,d11,d20,d21=u@u,u@v,v@v,w@u,w@v;den=d00*d11-d01*d01
        if den<1e-20:continue
        y=(d11*d20-d01*d21)/den;z=(d00*d21-d01*d20)/den;x=1-y-z;m=min(x,y,z)
        if m>best[0]:
            r=np.zeros(len(P));r[0]=x;r[i]=y;r[i+1]=z;best=(m,r)
    if best[1] is None:return np.ones(len(P))/len(P)
    r=np.clip(best[1],0,1);return r/r.sum()
def weights(o,src_P,src_F,src_W,fn=None,it=4,maxn=4):
    """nearest-surface transfer from dict weights, smoothed over the mesh; fn(co,d)->d edits a vertex"""
    B=BVHTree.FromPolygons([tuple(p) for p in src_P],src_F);vs=np.array([v.co for v in o.data.vertices]);D=[]
    for q in vs:
        l,_,i,_=B.find_nearest(Vector(q));f=src_F[i];w=bary(np.asarray(src_P)[list(f)],np.array(l));d={}
        for k,x in zip(f,w):
            for b,y in src_W[k].items():d[b]=d.get(b,0)+x*y
        D.append(d)
    setw(o,D,fn,it,maxn)
def setw(o,D,fn=None,it=0,maxn=4):
    vs=np.array([v.co for v in o.data.vertices])
    if fn:D=[fn(q,d) for q,d in zip(vs,D)]
    names=sorted({b for d in D for b in d});ix={b:i for i,b in enumerate(names)};A=np.zeros((len(vs),len(names)))
    for i,d in enumerate(D):
        for b,x in d.items():A[i,ix[b]]=x
    E=np.array([e.vertices for e in o.data.edges]);pr=o.data.attributes.get("pair")
    if pr:      # inside and rim of a cloth always move exactly with its outside
        q=np.zeros(len(vs),np.int32);pr.data.foreach_get("value",q);pr=q;E=np.unique(np.sort(pr[E],1),axis=0);E=E[E[:,0]!=E[:,1]];A=A[pr]
    deg=np.zeros(len(vs));np.add.at(deg,E.ravel(),1)
    for _ in range(it):
        s=np.zeros_like(A);np.add.at(s,E[:,0],A[E[:,1]]);np.add.at(s,E[:,1],A[E[:,0]]);A=.5*A+.5*s/np.maximum(deg,1)[:,None]
    if pr is not None:A=A[pr]
    if A.shape[1]>maxn:
        t=np.sort(A,1)[:,-maxn-1][:,None];A=np.maximum(A-t,0)      # fades the dropped bones out, so neighbours never jump
    A/=np.maximum(A.sum(1,keepdims=True),1e-9);o.vertex_groups.clear()
    for j,b in enumerate(names):
        g=o.vertex_groups.new(name=b)
        for i in np.nonzero(A[:,j]>.004)[0]:g.add([int(i)],float(A[i,j]),"REPLACE")
