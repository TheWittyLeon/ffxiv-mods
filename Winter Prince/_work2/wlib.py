"""Winter Prince helpers on top of lib3: measured envelopes, fur tufts, snowflakes"""
from lib3 import *
MATS.update(wp_white=((.80,.81,.84),.75,0),wp_ice=((.33,.55,.76),.55,0),wp_ice_dark=((.16,.31,.50),.6,0),wp_lining=((.36,.57,.77),.6,0),wp_silver=((.74,.77,.82),.30,.30),wp_gem=((.25,.62,.92),.12,.1),
 wp_fur=((.86,.87,.90),.9,0),wp_trouser=((.70,.72,.77),.8,0),wp_glove=((.78,.80,.84),.55,0),wp_boot=((.76,.78,.83),.45,0),wp_sole=((.20,.26,.36),.6,0),wp_tail=((.23,.125,.07),.9,0))
def add_skirt_bones(A,who):
    """the preview skeleton lacks the game's j_sk_ bones: add them at the positions of the game skeleton"""
    import json
    J=[json.loads(l) for l in open(rf"E:\custom14mods\_tools\TexTools\Skeletons\{'c1101' if who=='lalafell' else 'c0101'}b0001.skel",encoding="utf8") if l.strip()];num={j["BoneNumber"]:j["BoneName"] for j in J};bpy.context.view_layer.objects.active=A;A.hide_set(False);bpy.ops.object.mode_set(mode="EDIT");E=A.data.edit_bones
    for j in J:
        n=j["BoneName"]
        if "j_sk_" not in n or n in E:continue
        M=np.linalg.inv(np.array(j["InversePoseMatrix"],float).reshape(4,4));g=lambda v:Vector((v[0],-v[2],v[1]));b=E.new(n);b.head=g(M[3,:3]);b.tail=b.head+g(M[0,:3])*(.03 if who=="lalafell" else .05);b.parent=E[num[j["BoneParent"]]]
    bpy.ops.object.mode_set(mode="OBJECT");return {b.name:np.array(b.head_local) for b in A.data.bones}
SE=2/2.45;R=math.radians
def ring(a,yf,yb,phi,e=SE):
    s,c=math.sin(R(phi)),math.cos(R(phi));m=(yf+yb)/2;h=(yb-yf)/2;return np.array([a*spow(s,e),m-h*spow(c,e)])
def rim(t,ph):
    a,yf,yb,zf,zs,zb=t;x,y=ring(a,yf,yb,ph);q=ph/90;return np.array([x,y,lerp(zf,zs,sstep(0,1,q)) if q<1 else lerp(zs,zb,sstep(0,1,q-1))])
def envelope(S,o,D,far,fill=None,it=3):
    """outermost distance from o along each direction (periodic list), gaps filled from the neighbours, softened but never below 97 % of the measurement"""
    r=[]
    for d in D:
        h=S.ray(np.array(o)+d*far,-d);v=None if h is None else (h-o)@d;r.append(np.nan if v is None or v<=0 else v)
    r=np.array(r);k=np.nonzero(~np.isnan(r))[0]
    if not len(k):return np.full(len(D),fill)
    n=len(r);r=np.interp(np.arange(n),np.r_[k-n,k,k+n],np.r_[r[k],r[k],r[k]]);q=r
    for _ in range(it):q=.25*np.roll(q,1)+.5*q+.25*np.roll(q,-1)
    return np.maximum(q,r*.97)
def flake(c,n,up,r,gem=True,th=None,detail=2):
    """six-armed snowflake brooch: faceted arms with branches, optional gem"""
    n=np.array(n,float);n/=np.linalg.norm(n);up=np.array(up,float);up-=n*(up@n);up/=np.linalg.norm(up);X=np.cross(up,n);th=th or r*.11;x=M()
    def bar(p,q,w,m="wp_silver"):
        p,q=np.array(p,float),np.array(q,float);t=(q-p)/np.linalg.norm(q-p);s=np.array([-t[1],t[0]]);P3=lambda a,h:np.array(c)+X*a[0]+up*a[1]+n*h;m1=p+(q-p)*.12;m2=p+(q-p)*.80
        V=[P3(p,0),P3(m1+s*w,0),P3(m2+s*w*.8,0),P3(q,0),P3(m2-s*w*.8,0),P3(m1-s*w,0),P3(m1,th),P3(m2,th)]
        x.add(V,[(0,6,1),(1,6,7,2),(2,7,3),(3,7,4),(4,7,6,5),(5,6,0)],m)
    for k in range(6):
        a=k*math.pi/3;u=np.array([math.sin(a),math.cos(a)]);e=lambda b:np.array([math.sin(a+b),math.cos(a+b)]);bar(u*r*.12,u*r,r*.060)
        for f,l in(((.40,.30),(.64,.25)) if detail>1 else ((.55,.30),)):
            for s in(1,-1):bar(u*r*f,u*r*f+e(s*R(55))*r*l,r*.042)
    if gem:
        hx=lambda q,h:[np.array(c)+X*q*math.sin(k*math.pi/3+math.pi/6)+up*q*math.cos(k*math.pi/3+math.pi/6)+n*h for k in range(6)]
        x.grid([hx(r*.27,0),hx(r*.27,th*1.1),hx(r*.21,th*1.5)],"wp_silver",closed=True);x.grid([hx(r*.21,th*1.3),hx(r*.13,th*2.4)],"wp_gem",closed=True);x.add([*hx(r*.13,th*2.4),np.array(c)+n*th*2.7],[(i,(i+1)%6,6) for i in range(6)],"wp_gem")
    o=x.obj("flake",smooth=False,orient=False)
    k=np.mean([np.array(p.normal)@n for p in o.data.polygons])
    if k<0:o.data.flip_normals()
    return o
def tufts(P,N,F,L,W_,m,seed=0,sweep=.55,curl=.5,seg=3,down=.25):
    """fur made of real tapered locks. P roots, N outward, F flow direction, L length, W_ width. Returns (object, base normals)"""
    r=np.random.RandomState(seed);V=[];Fs=[];BN=[]
    for p,n,f,l,w in zip(P,N,F,L,W_):
        j=r.normal(size=3);f=f+j*.24;f=f-n*(f@n);f/=max(np.linalg.norm(f),1e-6);s=np.cross(n,f);l=l*r.uniform(.72,1.28);sw=sweep*r.uniform(.6,1.4);d=n+f*sw;d/=np.linalg.norm(d);tw=r.uniform(-.5,.5);b=len(V);wd=w*r.uniform(.8,1.25)
        for i in range(seg):
            t=i/seg;q=p-n*w*.35+d*l*t+(f*curl+np.array([0,0,-down])+s*tw*.35)*l*t*t;g=d+(f*curl+np.array([0,0,-down]))*2*t;g/=np.linalg.norm(g);u=np.cross(g,n) if abs(g@n)<.98 else s;u/=np.linalg.norm(u);v=np.cross(u,g);k=wd*((.80,1.,.66) if seg==3 else (.9,.95))[i]
            for a in range(3):
                an=a*2*math.pi/3+math.pi/2;V.append(q+u*k*math.cos(an)+v*k*.55*math.sin(an));o=u*math.cos(an)+v*math.sin(an);BN.append(n*1.15+o*.5+np.array([0,0,.15])*t)
        V.append(p+d*l+(f*curl+np.array([0,0,-down])+s*tw*.35)*l);BN.append(n*1.15+d*.35)
        for i in range(seg-1):
            for a in range(3):Fs.append((b+i*3+a,b+i*3+(a+1)%3,b+i*3+3+(a+1)%3,b+i*3+3+a))
        e=b+(seg-1)*3
        for a in range(3):Fs.append((e+a,e+(a+1)%3,b+seg*3))
    x=M();x.add(V,Fs,m);o=x.obj("fur",orient=True);BN=np.array(BN);BN/=np.linalg.norm(BN,axis=1,keepdims=True);o.data.normals_split_custom_set_from_vertices(BN.tolist());return o
def furtube(C,N,r,ln,count,m,name,closed=False,a0=-150,a1=150,seed=1,flow=None,squash=.75,sweep=.55,down=.25,wk=.23,curl=.5,seg=3,short=None,only=None,K=8):
    """roll of fur along C (N points away from the body): smooth core + tufts spread evenly over its outside"""
    C,N=np.array(C,float),np.array(N,float);n=len(C);T=(np.roll(C,-1,0)-np.roll(C,1,0)) if closed else np.gradient(C,axis=0);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9);N=N-T*(N*T).sum(1)[:,None];N/=np.linalg.norm(N,axis=1,keepdims=True);B=np.cross(T,N);r=np.broadcast_to(r,(n,)).astype(float);ln=np.broadcast_to(ln,(n,)).astype(float)
    def at(s,a):
        i=s*(n if closed else n-1);i0=int(i)%n;i1=(i0+1)%n if closed else min(i0+1,n-1);f=i-int(i);l=lambda A:A[i0]*(1-f)+A[i1]*f;d=l(N)*math.cos(a)*squash+l(B)*math.sin(a);nn=l(N)*math.cos(a)/squash+l(B)*math.sin(a);nn/=np.linalg.norm(nn);return l(C)+d*l(r),nn,l(T),l(ln),l(r)
    x=M();G=[[at(i/(n if closed else n-1) if not(closed and i==n) else 0,a*2*math.pi/K)[0] for a in range(K)] for i in range(n)]
    if closed:G.append(G[0])
    x.grid(G,m,closed=True)
    if not closed:
        for g in(G[0],G[-1]):x.add([*g,np.mean(g,0)],[(i,(i+1)%K,K) for i in range(K)],m)
    core=x.weld().obj("core");rg=np.random.RandomState(seed);ds=np.linalg.norm(np.diff(np.vstack([C,C[:1]]) if closed else C,axis=0),axis=1)*(r if closed else (r[1:]+r[:-1])/2);cu=np.r_[0,np.cumsum(ds)];cu/=cu[-1];Ps=[];Ns=[];Fl=[];Ls=[];Ws=[];g=1.32471795724
    for k in range(count):      # low discrepancy scatter: no bald spots, no rows
        u=(.5+k/g)%1;v=(.5+k/g/g)%1
        if only and not only(lerp(a0,a1,v)):continue
        s=float(np.interp(u,cu,np.linspace(0,1,len(cu))));q,nn,t,l,rr=at(min(s,.99999),R(lerp(a0,a1,v)));Ps.append(q);Ns.append(nn);f=flow(q,nn,t) if flow else t
        if short and nn[:2]@(q[:2]/max(np.linalg.norm(q[:2]),1e-6))<short[0]:l=l*short[1]
        Fl.append(f);Ls.append(l);Ws.append(max(l*wk,.0015))
    fu=tufts(Ps,Ns,Fl,Ls,Ws,m,seed,sweep=sweep,down=down,curl=curl,seg=seg);fu.name=name;core.name=name+" core";return core,fu
