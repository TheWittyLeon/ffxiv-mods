"""blender -b g_<who>.blend -P rigfix.py -- <who> <out.npz> [key=val..] : new weights for shorts + belt (same vertex order in every v3.1/v3.2 file), pose metrics"""
import bpy,sys,math,numpy as np,mathutils
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
a=sys.argv[sys.argv.index("--")+1:];who,out=a[:2];O=dict(wp=.34,ramp=.055,th=64,pk0=.026,pk1=.065,it=10,ft=0,s0=.02,s1=.085);O.update({k:float(v) for k,v in(x.split("=") for x in a[2:])})
la=who=="lalafell";K=.62 if la else 1.;D=bpy.data.objects;A=D["Skeleton"];J=np.array(A.data.bones["j_asi_a_l"].head_local)
sst=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def read(o):
    n=[g.name for g in o.vertex_groups];W=np.zeros((len(o.data.vertices),len(n)))
    for i,v in enumerate(o.data.vertices):
        for g in v.groups:W[i,g.group]=g.weight
    return n,W/W.sum(1,keepdims=True),np.array([v.co for v in o.data.vertices])
def islands(o):
    E=np.array([e.vertices[:] for e in o.data.edges]);l=np.arange(len(o.data.vertices))
    while True:
        m=np.minimum(l[E[:,0]],l[E[:,1]]);q=l.copy();np.minimum.at(q,E[:,0],m);np.minimum.at(q,E[:,1],m);q=q[q]
        if (q==l).all():return l
        l=q
so,be=D["Neku Shorts"],D["Neku Belt"];n,W,P=read(so);isl=islands(so);ids,cnt=np.unique(isl,return_counts=True);main=isl==ids[cnt.argmax()]
legn=[i for i,x in enumerate(n) if "asi" in x];L0=W[:,legn].sum(1);R=[i for i in legn if n[i].endswith("_r")]
pz0,pz1=(.240,.366) if la else (.755,.940);pock=np.zeros(len(P),bool)
for i in ids:
    k=isl==i;c=P[k].mean(0)
    if not main[k][0] and abs(c[0])>.13*(.7 if la else 1) and pz0-.02<c[2]<pz1+.02 and np.ptp(P[k][:,0])<.12:pock|=k
bz=.375 if la else .954;Ft=(.137 if la else .186)+O['ft']    # belt lower edge, how far forward the shirt/belt reaches
th=math.radians(O["th"]);s_,c_=math.sin(th),math.cos(th)
def front(p):
    """largest thigh share that keeps the cloth under the belt; lower down the cloth swings out in front of belt and shirt, so it may follow the thigh fully"""
    d=max(J[1]-p[1],.02);hb=J[2]-bz;f=(Ft+J[1]);hh=np.linspace(0,.6*(.6 if la else 1),400)
    w1=np.clip((hh-hb-.006*K)/(d*s_+hh*(1-c_)),0,1);y=(1-w1)*d+w1*(d*c_+hh*s_);ok=np.where(y>f+.004*K)[0];i=ok[0] if len(ok) else 399;h=J[2]-p[2]
    return float(np.interp(h,hh,w1)) if h<=hh[i] else float(w1[i]+(1-w1[i])*sst(0,O["ramp"]*K,h-hh[i]))
kd=KDTree(int(pock.sum()));[kd.insert(q,i) for i,q in enumerate(P[pock])];kd.balance();dist=np.array([kd.find(q)[2] for q in P])
f=np.array([front(q) for q in P]);dy=P[:,1]-J[1];g=f*(1-sst(-.05*K,.07*K,dy))+L0*sst(-.05*K,.07*K,dy)
cap=1-sst(bz-.012*K,bz+.012*K,P[:,2]);g=np.minimum(g,np.maximum(cap,0))
g=np.minimum(g,1);q=1-sst(O["pk0"]*K,O["pk1"]*K,dist);L=g
# smooth over the cloth
E=np.array([e.vertices[:] for e in so.data.edges if main[e.vertices[0]]]);deg=np.bincount(E.ravel(),minlength=len(P)).clip(1)
def smooth(X,it):
    for _ in range(int(it)):
        Y=np.zeros_like(X);np.add.at(Y,E[:,0],X[E[:,1]]);np.add.at(Y,E[:,1],X[E[:,0]]);X=np.where(main if X.ndim==1 else main[:,None],.5*X+.5*Y/(deg if X.ndim==1 else deg[:,None]),X)
    return X
L=smooth(L,O["it"]);L=L*(1-q)+O["wp"]*q
for _ in range(6):L=smooth(L,1);L=np.where(dist<.022*K,O["wp"],L)
L=np.minimum(L,cap)
# make the new matrix: leg part keeps its old left/right and thigh/knee proportions
sh=W[:,legn].copy();none=L0<.03
for j,i in enumerate(legn):
    if n[i].startswith("j_asi_a"):sh[none,j]=(sst(-.03*K,.03*K,P[none,0]) if n[i].endswith("_l") else 1-sst(-.03*K,.03*K,P[none,0]))
sh/=np.maximum(sh.sum(1,keepdims=True),1e-9);sh=smooth(sh,6);sh/=sh.sum(1,keepdims=True)
cr=P[:,2]<(.272 if la else .815)-.02*K
for j,i in enumerate(legn):sh[cr&((P[:,0]>0)==(n[i][-1]=="r")),j]=0
sh/=np.maximum(sh.sum(1,keepdims=True),1e-9)
N=np.zeros_like(W);N[:,legn]=sh*L[:,None];N[:,n.index("j_kosi")]=1-L
for i in ids[1:] if main[ids[0]] else ids:
    k=np.where(isl==i)[0]
    if main[k[0]]:continue
    if pock[k[0]]:N[k]=0;sd="_l" if P[k][:,0].mean()>0 else "_r";N[k,n.index("j_asi_a"+sd)]=O["wp"];N[k,n.index("j_kosi")]=1-O["wp"]
F=[tuple(q.vertices) for q in so.data.polygons];FM=[q for q in F if main[q[0]]];TM=BVHTree.FromPolygons(P.tolist(),FM)
def onto(p):
    l,_,i,_=TM.find_nearest(Vector(p));t=list(FM[i]);w=1/np.maximum(np.linalg.norm(P[t]-np.array(l),axis=1),1e-5)**2;w/=w.sum();return w@N[t]
for i in np.where(~main&~pock)[0]:N[i]=onto(P[i])
# the inner layer moves exactly like the cloth in front of it
_z=np.load(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+f"/inner_{who}.npz");mi=_z["s"];assert len(mi)==len(P) and abs(_z["P"]-P).max()<.012,abs(_z["P"]-P).max()
inn=mi&main;FO=[q for q in FM if not inn[list(q)].any()];TO=BVHTree.FromPolygons(P.tolist(),FO);NO=N.copy();miss=0
for i in np.where(inn)[0]:
    l,_,j,dd=TO.find_nearest(Vector(P[i]),.02*K)
    if j is None:miss+=1;continue
    t=list(FO[j]);w=1/np.maximum(np.linalg.norm(P[t]-np.array(l),axis=1),1e-5)**2;N[i]=(w/w.sum())@NO[t]
print("RIG inner",int(inn.sum()),"of",int(main.sum()),"unpaired",miss)
# four strongest bones only
def four(M):
    k=np.argsort(-M,1)[:,4:];M=M.copy();np.put_along_axis(M,k,0,1);M[M<1e-3]=0;return M/M.sum(1,keepdims=True)
N=four(N)
bn,BW,BP=read(be);bn2=sorted(set(bn)|{"j_asi_a_l","j_kosi"});BN=np.zeros((len(BP),len(bn2)));bi=islands(be);BN[:,bn2.index("j_kosi")]=1
tail=np.array([np.ptp(BP[bi==i][:,2])>.08*(.8 if la else 1) and BP[bi==i][:,2].min()<bz-.03*K for i in bi])
for i in np.where(tail)[0]:t=onto(BP[i]);x=min(1,t[legn].sum())*(1-sst(bz-.03*K,bz+.01*K,BP[i][2]));BN[i]=0;BN[i,bn2.index("j_asi_a_l")]=x;BN[i,bn2.index("j_kosi")]=1-x
# hidden thigh skin above the hem follows the cloth over it
bo=D["Body"];kn,KW,KP=read(bo);kn2=sorted(set(kn)|set(n));KN=np.zeros((len(KP),len(kn2)));KN[:,[kn2.index(x) for x in kn]]=KW;lg=KW[:,[i for i,x in enumerate(kn) if "asi" in x or "daitai" in x]].sum(1);hz=.159 if la else .504;ch=0
for i in np.where((lg>.5)&(KP[:,2]>hz+.02*K))[0]:
    t=sst(hz+O["s0"]*K,hz+O["s1"]*K,KP[i,2])*(1-sst(-.02*K,.03*K,KP[i,1]-J[1]));x=np.zeros(len(kn2));x[[kn2.index(b) for b in n]]=onto(KP[i]);KN[i]=KN[i]*(1-t)+x*t;ch+=1
KN=four(KN);print("RIG skin points",ch,"highest skin",round(float(KP[lg>.5][:,2].max()),3))
if len(a)>2 and "old" in O:N,BN,bn2,KN,kn2=W,BW,bn,KW,kn
np.savez(out,sn=n,sw=N,bn=bn2,bw=BN,pock=pock,L=L,kn=kn2,kw=KN)
def put(o,names,M):
    o.vertex_groups.clear()
    for j,x in enumerate(names):
        g=o.vertex_groups.new(name=x)
        for i in np.where(M[:,j]>0)[0]:g.add([int(i)],float(M[i,j]),"REPLACE")
put(so,n,N);put(be,bn2,BN);put(bo,kn2,KN);bpy.ops.wm.save_as_mainfile(filepath=out.replace(".npz",".blend"),copy=True)
print("RIG",who,"pocket verts",int(pock.sum()),"tail",int(tail.sum()),"worst change",round(float(abs(N-W).max()),2) if N.shape==W.shape else "")
