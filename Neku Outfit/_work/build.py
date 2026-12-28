"""blender -b stage_<who>.blend -P build.py -- <who>   builds the whole outfit from params.py and saves ../Neku - <Who> blockout.blend"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *;from params import P
who=sys.argv[-1];p=P[who];TH=p["th"];R=math.radians;D=bpy.data.objects
body=D["Body"]
# --- collision (no underwear) and weight source
def arrays(o,skinonly):
    V=np.array([v.co for v in o.data.vertices]);sk=[i for i,m in enumerate(o.data.materials) if m.name.startswith("neku_skin")]
    F=[tuple(q.vertices) for q in o.data.polygons if not skinonly or q.material_index in sk];return V,F
def weldVF(V,F,tol=1e-4):
    k,i,inv=np.unique(np.round(V/tol).astype(np.int64),axis=0,return_index=True,return_inverse=True);inv=inv.ravel();G=[tuple(dict.fromkeys(int(inv[x]) for x in f)) for f in F];return V[i],[g for g in G if len(g)>2],i
bV,bF=arrays(body,True);cV,cF,_=weldVF(bV,bF);BODY=Surf(cV,cF)
aV,aF=arrays(body,False);wV,wF,wi=weldVF(aV,aF)
IV={"iv_daitai_phys_l":"j_asi_a_l","iv_daitai_phys_r":"j_asi_a_r","iv_shiri_l":"j_kosi","iv_shiri_r":"j_kosi","iv_kuritto":"j_kosi","iv_fukubu_phys":"j_sebo_a","iv_kyokin_phys_l":"j_sebo_c","iv_kyokin_phys_r":"j_sebo_c","iv_nitoukin_l":"j_ude_a_l","iv_nitoukin_r":"j_ude_a_r"}
gn=[g.name for g in body.vertex_groups];wW=[]
for i in wi:
    d={}
    for g in body.data.vertices[int(i)].groups:
        b=IV.get(gn[g.group],gn[g.group]);d[b]=d.get(b,0)+g.weight
    s=sum(d.values()) or 1;wW.append({b:x/s for b,x in d.items()})
torso=[f for f in wF if sum(w for i in f for b,w in wW[i].items() if any(t in b for t in("ude","te_","hkata","hhiji","hte","hito","ko_a","ko_b","kusu","naka","oya")))/len(f)<.6]
legs=[f for f in wF if max(wV[i][2] for i in f)<p["waist"]+.03 and sum(w for i in f for b,w in wW[i].items() if any(t in b for t in("ude","te_","hkata","hhiji","hte","hito","ko_a","ko_b","kusu","naka","oya")))/len(f)<.1]
SE=2/2.45
def ring(a,yf,yb,phi):
    """superellipse, phi 0 front .. 90 left side .. 180 back (degrees)"""
    s,c=math.sin(R(phi)),math.cos(R(phi));m=(yf+yb)/2;h=(yb-yf)/2;return np.array([a*spow(s,SE),m-h*spow(c,SE)])
# ================================================================ TOP
def build_top():
    NF,NS=14,10;nk=p["sh_col"];pc=5;a0,a1=p["arm_phi"]
    def phis(pw,a):
        pp=math.degrees(math.asin(min(.95,(pw/a)**(1/SE))));f=[pp*j/pc for j in range(pc+1)]+[lerp(pp,a0,(j-pc)/(NF-pc)) for j in range(pc+1,NF+1)]
        s=[lerp(a0,a1,j/NS) for j in range(1,NS)];b=[lerp(a1,180,j/NF) for j in range(NF+1)];return f+s+b
    J=NF+NS+NF;m=M();G=[];rows=18
    for r in range(rows+1):
        z=lerp(p["hem"],p["arm"],r/rows);a,yf,yb,pw=tab(p["top"],z);row=[]
        for j,ph in enumerate(phis(pw,a)):
            x,y=ring(a,yf,yb,ph);side=max(0,1-abs(j-(NF+NS/2))/(NS/2+1));zz=z-p["armdip"]*side*(r/rows)**4
            fo=p["fold"]*(1-r/rows)**1.3*(math.sin(R(ph)*7+1+1.5*r/rows)+.7*math.sin(R(ph)*12+2-2*r/rows))*sstep(8,40,ph);n=np.array([x,y-(yf+yb)/2]);n/=max(np.linalg.norm(n),1e-9)
            row.append((x+n[0]*fo*(1 if j else 0),y+n[1]*fo,zz+(.35*fo if r==0 else 0)))
        G.append(row)
    G=np.array(G);nk_=p["neck"];tip=np.array(p["sh_tip"]);nc=np.array([0,nk_["c"][1]])
    def neckpt(phi):
        x,y=ring(nk_["a"],nk_["yf"],nk_["yb"],phi);t=phi/90
        z=lerp(nk_["zf"],nk_["zs"],sstep(0,1,t)) if t<1 else lerp(nk_["zs"],nk_["zb"],sstep(0,1,t-1));return np.array([x,y,z])
    npp=math.degrees(math.asin((p["purp_neck"]/nk_["a"])**(1/SE)));NPH=[npp*j/pc for j in range(pc+1)]+[lerp(npp,90,(j-pc)/(nk-pc)) for j in range(pc+1,nk+1)]+[90+90*j/nk for j in range(1,nk+1)]
    TF=[neckpt(NPH[j]) for j in range(nk+1)];TB=[neckpt(NPH[nk+j]) for j in range(nk+1)]   # TB[0] at side .. TB[nk] back centre
    s0=TF[nk];seam=[s0+(tip-s0)*((j-nk)/(NF-nk))+np.array([0,0,.004*math.sin(math.pi*(j-nk)/(NF-nk))]) for j in range(nk,NF+1)]
    top_f=TF[:nk]+seam;top_b=seam[::-1]+TB[1:]      # front j=0..NF ; back j=0..NF (0 = arm edge)
    UR=14
    def panel(B,T,front):
        g=[]
        for r in range(UR+1):
            t=r/UR;row=[]
            for j in range(NF+1):
                b,e=B[j],T[j];h=e[2]-b[2];tb=np.array([0,0,1.0])*h*1.0;arm=(j if front else NF-j)/NF
                te=np.array([0,(.10 if front else -.10)*(h/.15)*lerp(.6,1.25,arm),.35*h*(1-arm*.75)])
                q=(2*t**3-3*t**2+1)*b+(t**3-2*t**2+t)*tb+(-2*t**3+3*t**2)*e+(t**3-t**2)*te
                q[0]-=.018*(tip[0]/.19)*sstep(.55,1,arm)*math.sin(math.pi*t)**1.0;row.append(q)
            g.append(row)
        return np.array(g)
    Bf=G[-1][:NF+1];Bb=G[-1][NF+NS:];pf=panel(Bf,top_f,True);pb=panel(Bb,top_b,False)
    # collar
    CR=22;C=[]
    for r in range(CR+1):
        s=r/CR;a,yf,yb,zf,zs,zb=tab(p["collar"],s);pw=lerp(p["purp_neck"],p["purp_collar"],s);pp=math.degrees(math.asin((pw/a)**(1/SE)));row=[]
        ph=[pp*j/pc for j in range(pc+1)]+[lerp(pp,90,(j-pc)/(nk-pc)) for j in range(pc+1,nk+1)]+[90+90*j/nk for j in range(1,nk+1)]
        for q in ph:
            x,y=ring(a,yf,yb,q);t=q/90;z=lerp(zf,zs,sstep(0,1,t)) if t<1 else lerp(zs,zb,sstep(0,1,t-1));w_=p["fold"]*1.1*math.sin(math.pi*min(1,s*1.15))*(math.sin(R(q)*5+3*s)+.6*math.sin(R(q)*9-4*s+1))*sstep(10,45,q)*sstep(180,150,q);k_=1+w_/a;row.append((x*k_,(y-(yf+yb)/2)*k_+(yf+yb)/2,z))
        C.append(row)
    C=np.array(C);C[0,:nk+1]=TF;C[0,nk:]=TB
    for sg in(1,-1):
        S=np.array([sg,1,1]);col=lambda r,c:"purple" if c<pc else "charcoal"
        m.grid(G*S,col);m.grid(pf*S,col);m.grid(pb*S,"charcoal");m.grid(C*S,col)
    for v in range(len(m.v)):
        if abs(m.v[v][0])<1e-7:m.v[v]=(0.0,)+tuple(m.v[v][1:])
    m.weld();V=np.array(m.v);pin=np.where(V[:,2]<p["arm"]-.02,.75,.15);pin=np.where(V[:,2]>nk_["zf"]-.002,np.where((abs(V[:,0])<nk_["a"]*1.05),.8,pin),pin);pin[V[:,2]>nk_["zb"]+.004]=.93
    top_z=max(v[2] for v in m.v);relax(m,BODY,p["gap"],it=26,pin=pin)
    V=np.array(m.v);z0,z1=p["hem"],p["arm"]
    for i,(x,y,z) in enumerate(V):
        if z>z1:continue
        t=1-(z-z0)/(z1-z0);ph=math.atan2(abs(x),-y);s_=1 if x>=0 else -1;yc=(tab(p["top"],z)[1]+tab(p["top"],z)[2])/2;d=np.array([x,y-yc]);d/=max(np.linalg.norm(d),1e-9)
        w=sstep(.35,.95,ph)*sstep(0,.35,t);f=p["fold"]*(.35+.65*t)*(math.sin(6*ph+4.2*t+.5*s_)+.7*math.sin(11*ph-5*t+1.3+s_)+.5*math.sin(17*t+3*ph+s_))
        V[i,0]+=d[0]*f*w*(abs(x)>1e-6);V[i,1]+=d[1]*f*w
    m.v=V;relax(m,BODY,p["gap"],it=0)
    o=m.obj("top");outward(o);cage=len(o.data.polygons)
    o=shell(o,TH,1,1,inner="charcoal_dark");S=OUT[o]
    # which columns are the panel border: follow the material border on the outer surface
    outl=[];me=o.data
    names=[x.name for x in me.materials];pi=names.index("neku_purple");ci=names.index("neku_charcoal");e2={}
    for q in me.polygons:
        for k in q.edge_keys:e2.setdefault(k,set()).add(q.material_index)
    bd=[k for k,s in e2.items() if s=={pi,ci}]
    parts=[o]
    for sg in(1,-1):
        nb={}
        for a,b in bd:
            if me.vertices[a].co.x*sg>0 and me.vertices[b].co.x*sg>0:nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
        st=min(nb,key=lambda v:me.vertices[v].co.z);path=[st];seen={st}
        while True:
            nx=[x for x in nb[path[-1]] if x not in seen]
            if not nx:break
            path.append(nx[0]);seen.add(nx[0])
        L=np.array([me.vertices[v].co for v in path]);k=[i for i in range(len(L)) if 0<=i];parts.append(pipe_on(S,L,p["pipe"],"yellow",n=170,it=3))
    # hem seam and armhole/collar rim binding
    b=bmesh.new();b.from_mesh(me);b.free()
    zs=p["hem"]+.030*(1 if who=="miqote" else .7);ring_=[]
    for q in range(0,360,5):
        a,yf,yb,_=tab(p["top"],zs);x,y=ring(a,yf,yb,q);h=S.ray((x*2.2,(y)*2.2,zs),(-x*2.2,-y*2.2,0));ring_.append(h if h is not None else (x,y,zs))
    parts.append(pipe_on(S,ring_,p["pipe"]*.55,"charcoal_dark",n=150,closed=True,lift=.3))
    o=join("Neku Top",parts);return o,S,cage
# ================================================================ SHORTS
def build_shorts():
    MM=32;GU=9;m=M();rows=14;G=[]
    fo=p["fold"]
    for r in range(rows+1):
        z=lerp(p["waist"],p["crotch"],r/rows);a,yf,yb=tab(p["hips"],z);G.append([(*ring(a,yf,yb,180*j/MM),z) for j in range(MM+1)])
    G=np.array(G);L=p["leg"];front,back=G[-1][0],G[-1][-1]
    g=[]
    for k in range(1,GU):
        t=k/GU;g.append((0,lerp(back[1],front[1],t),p["crotch"]-p["gus_dip"]*math.sin(math.pi*t)))
    ring0=np.vstack([G[-1],g])                       # MM+1 outer + gusset
    LR=22;legR=[]
    b0,b1=46,314
    beta=[lerp(b0,b1,j/MM) for j in range(MM+1)]+[lerp(b1,360+b0,k/GU) for k in range(1,GU)]
    e=2/2.3;hem=np.array([(L["cx"]-L["a"]*spow(math.cos(R(x)),e),L["cy"]-L["b"]*spow(math.sin(R(x)),e),p["hemz"]) for x in beta])
    span=p["crotch"]-p["hemz"]
    for r in range(LR+1):
        t=r/LR;row=[]
        for j in range(len(beta)):
            q0,q1=ring0[j],hem[j];tx=t**.55 if j>MM or j in(0,MM) else lerp(t**.55,t**.95,min(1,min(j,MM-j)/6));x=lerp(q0[0],q1[0],tx);y=lerp(q0[1],q1[1],t**.9);z=lerp(q0[2],q1[2],t)
            bb=R(beta[j]);f=.25*fo*t**1.2*(math.sin(5*bb+.7+1.2*t)+.75*math.sin(8*bb+2.1-1.8*t))*(1 if j<=MM else .3);d=np.array([-math.cos(bb),-math.sin(bb)]);x+=d[0]*f;y+=d[1]*f
            if r and x<.0035:x=.0035
            row.append((x,y,z))
        legR.append(row)
    legR=np.array(legR);trim=2
    # extra tight rows for the black hem edge
    hemrow=legR[-1];
    for sg in(1,-1):
        S=np.array([sg,1,1]);m.grid(G*S,"white");m.grid(legR*S,lambda r,c:"black" if r>=LR-1 else "white",closed=True)
    m.weld();V=np.array(m.v);pin=np.full(len(V),.55);pin[V[:,2]<p["hemz"]+.03]=.8;pin[V[:,2]>p["waist"]-.03]=.8
    CB=Surf(wV,[f for f in cleanlegs]);x0=V[:,0].copy();relax(m,CB,p["gap"],it=14,pin=pin)
    V=np.array(m.v);low=V[:,2]<p["crotch"]-p["gus_dip"]-.004;V[low&(x0>0),0]=np.maximum(V[low&(x0>0),0],.0045);V[low&(x0<0),0]=np.minimum(V[low&(x0<0),0],-.0045);m.v=V
    for i,(x,y,z) in enumerate(V):
        t=(p["waist"]-z)/(p["waist"]-p["hemz"]);s_=1 if x>=0 else -1;leg=sstep(p["crotch"]+.0,p["crotch"]-.25*(p["crotch"]-p["hemz"]),z)if z<p["crotch"] else 0;cx_=s_*L["cx"]*.85*sstep(0,1,(p["crotch"]-z)/(.25*(p["crotch"]-p["hemz"])))if z<p["crotch"] else 0
        d=np.array([x-cx_,y-L["cy"]]);d/=max(np.linalg.norm(d),1e-9);a=math.atan2(d[1],d[0]*s_);inner=sstep(-.2,.5,d[0]*s_)*(1-sstep(-.05,-.5,0)) if z<p["crotch"] else 1
        w=sstep(.10,.40,t)*inner;f=p["fold"]*1.25*(.4+.6*t)*(math.sin(4*a+5*t+.9*s_)+.7*math.sin(7*a-7*t+2)+.55*math.sin(15*t+2.2*a+s_))
        V[i,0]+=d[0]*f*w*(abs(x)>1e-6);V[i,1]+=d[1]*f*w
    m.v=V;relax(m,CB,p["gap"],it=0)
    cage=len(m.f)
    # parametric outer half (waist -> hem) for pockets, looked up by position after relaxing
    U=np.vstack([G,legR[1:,:MM+1]])
    o=m.obj("shorts");outward(o,(0,0,0));o=shell(o,TH,1,1,inner="black");S=OUT[o];parts=[o]
    zz=U[:,8,2]
    def at(col,z,sg):
        r=np.interp(-z,-zz,range(len(zz)));r0=int(min(r,len(U)-2));c0=int(min(col,MM-1));fr,fc=r-r0,col-c0
        q=(U[r0,c0]*(1-fr)*(1-fc)+U[r0,c0+1]*(1-fr)*fc+U[r0+1,c0]*fr*(1-fc)+U[r0+1,c0+1]*fr*fc)*np.array([sg,1,1])
        c=np.array([sg*L["cx"]*.8,L["cy"],q[2]]);d=q-c;d/=np.linalg.norm(d);h=S.ray(q+d*.12,-d)
        l,n,_,_=S.near(h if h is not None else q);return l,n
    pk=p["pocket"]
    for sg in(1,-1):
        NU,NV=18,18;Pg=[];Sf=[]
        for r in range(NV+1):
            v=r/NV;z=lerp(pk["z"][0],pk["z"][1],v);row=[]
            for c in range(NU+1):
                u=c/NU;taper=lerp(0,.6,v);cc=lerp(pk["c"][0]+taper,pk["c"][1]-taper,u);corner=(.012*(p["waist"]/1.07))*max(0,(abs(u-.5)*2-.75)/.25)**2*(1 if v>.5 else 0)*sstep(.6,1,v)
                q,n=at(cc,z+corner*2,sg);eu=min(u,1-u);wall=1-(1-min(1,eu/.10))**3.2;bot=1-(1-min(1,(1-v)/.12))**3
                bulge=lerp(1.32,.80,sstep(0,1,v))*(1+.12*math.sin(math.pi*u))
                n=n+np.array([sg*.25,0,.0]);n/=np.linalg.norm(n);row.append(q+n*(pk["d"]*wall*bot*bulge-.0015))
            Pg.append(row)
        x=M();bandrows=max(2,round(pk["band"]/((pk["z"][0]-pk["z"][1])/NV)));x.grid(Pg,lambda r,c:"purple" if r<bandrows else "white");x.weld()
        q=x.obj("pocket");me=q.data;c=np.mean([v.co for v in me.vertices],0);nn=np.mean([f.normal for f in me.polygons],0)
        if nn[0]*sg<0:me.flip_normals()
        q=shell(q,TH*.9,1,1,inner="purple_dark");SP=OUT[q];parts.append(q)
        Pg=np.array(Pg);parts.append(pipe_on(SP,Pg[bandrows],p["pipe"],"yellow",n=70));
        parts.append(pipe_on(SP,Pg[0]+np.array([0,0,TH*.3]),p["pipe"]*.8,"black",n=70))
        # white corner tab with button at the front top corner
        bc=Pg[max(1,bandrows-2)][3];l,n,_,_=SP.near(bc+np.array([sg*.02,-.01,0]));b=pk["btn"]
        parts.append(lathe([(1e-7,-b*.3),(b*1.38,-b*.3),(b*1.42,b*.02),(b*1.34,b*.16),(1e-7,b*.18)],l,n,"white"));parts.append(stud(l+n*b*.30,n,b))
    # hem stitch line
    for sg in(1,-1):
        C=legR[LR-4]*np.array([sg,1,1]);parts.append(pipe_on(S,C,p["pipe"]*.5,"grey",n=110,closed=True,lift=.35))
    # belt loops handled with the belt
    o=join("Neku Shorts",parts);return o,S,cage
# ================================================================ BELT
def build_belt(Ssh):
    b=p["belt"];N=120;cy=0.0;Q=[];
    for i in range(N):
        a=2*math.pi*i/N;d=np.array([math.sin(a),-math.cos(a),0]);z=b["z"]+b["tilt"]*d[0]*.09;rr=[]
        for dz in(-.5,0,.5):
            o=np.array([0,cy,z+dz*b["w"]]);h=Ssh.ray(o+d*.6,-d);rr.append(np.linalg.norm((h-o)[:2]) if h is not None else 0)
        Q.append((d,z,max(rr)))
    rad=np.array([q[2] for q in Q])
    # loose: running maximum then smoothing
    rad=np.max([np.roll(rad,k) for k in range(-5,6)],0)
    for _ in range(12):rad=.25*np.roll(rad,1)+.5*rad+.25*np.roll(rad,-1)
    rad+=.0035*(b["w"]/.04);C=np.array([[0,cy,z]+d*r for (d,z,_),r in zip(Q,rad)]);T=np.roll(C,-1,0)-np.roll(C,1,0);T/=np.linalg.norm(T,axis=1,keepdims=True);n=np.cross(T,np.array([0,0,1.]))
    n/=np.linalg.norm(n,axis=1,keepdims=True)
    if (n[N//4]@np.array([1,0,0]))<0:n*=-1
    w,t=b["w"]/2,b["th"];e=t*.3;prof=[(-w,e),(-w+e,0),(0,0),(w-e,0),(w,e),(w,t-e),(w-e,t),(0,t*1.12),(-w+e,t),(-w,t-e)];x=M();x.grid([[C[i]+np.array([0,0,1])*u+n[i]*v for u,v in prof] for i in list(range(N))+[0]],"black",closed=True);x.weld();o=x.obj("belt");SB=Surf.of(o);parts=[o]
    # buckle: rounded frame plate
    bx,bw,bh,bt=b["buckle"];h=SB.ray((bx,-1,b["z"]+b["tilt"]*.09*0),(0,1,0));l,nn,_,_=SB.near(h);nn[2]=0;nn/=np.linalg.norm(nn);X=np.cross(np.array([0,0,1.]),nn);c=l+nn*(bt*.75)
    parts.append(bbox_part(c,X,(0,0,1),nn,(bw,bh,bt),"silver",.22));parts.append(bbox_part(c+nn*bt*.75,X,(0,0,1),nn,(bw*.80,bh*.68,bt*.5),"silver",.2))
    # hanging strap: leaves the buckle, crosses the belt, falls over the left thigh
    L=[];NN=[]
    pts=np.array([(bx+bw*.55,0)]+[(bx+bw+q[0],q[1]) for q in b["hang"]]);dd=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))];tt=np.linspace(0,dd[-1],34)
    for s in tt:
        x_,dz=np.interp(s,dd,pts[:,0]),np.interp(s,dd,pts[:,1]);z=b["z"]+dz;ys=[]
        for S_,ex in((Ssh,.004),(SB,.0015)):
            for ox in(-.5,0,.5):
                h=S_.ray((x_+ox*b["hw"],-1,z),(0,1,0))
                if h is not None and h[1]<0:ys.append(h[1]-ex)
        L.append((x_,min(ys),z))
    L=np.array(L);y=L[:,1]
    for _ in range(3):y=np.minimum(y,np.r_[y[0],.5*(y[:-2]+y[2:]),y[-1]])
    for _ in range(4):y=np.r_[y[0],.25*y[:-2]+.5*y[1:-1]+.25*y[2:],y[-1]]
    L[:,1]=y-.001;L=smoothline(L,4)
    NN=np.tile(np.array([.12,-1,.05]),(len(L),1));parts.append(ribbon(L,NN,b["hw"],b["th"]*.8,"black",widths=np.linspace(b["w"]*.92,b["hw"]*1.12,len(L))))
    # keeper loop on the belt left of the buckle, and shorts loops
    for a in(38,-62,118,-118,180):
        i=int((a%360)/360*N);c=C[i];nn=n[i];parts.append(bbox_part(c+nn*(t*.75),T[i],(0,0,1),nn,(.0062*(b["w"]/.04),b["w"]*.60,t*.95),"white",.3))
    o=join("Neku Belt",parts);return o
# ================================================================ SHOES
def build_shoes():
    s=p["shoe"];NC=44;pc=3;Rn=s["up"]+s["cuff"];nu=len(s["up"]);ex=2/2.15
    def ph(w):
        pp=math.degrees(math.asin((s["stripe"]/w)**(1/ex)));H=NC//2
        half=[pp*j/pc for j in range(pc+1)]+[lerp(pp,180,(j-pc)/(H-pc)) for j in range(pc+1,H+1)];return half+[360-x for x in half[-2:0:-1]]
    def pt(rf,deg,off=0):
        yf,zf,yb,zb,w=tab([(i,*q) for i,q in enumerate(Rn)],rf);t=R(deg);u=(1-math.cos(t))/2;ball=1+.075*math.cos(t)*max(0,1-rf/7);m=(yf+yb)/2;h=(yb-yf)/2
        zz=lerp(zf,zb,u)+s["toe"]*max(0,1-rf/3)*sstep(.45,0,u);
        return np.array([(w*ball+off)*spow(math.sin(t),ex),m-(h+off)*spow(math.cos(t),ex),zz])
    rows=[0,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,5.5,6,6.5,7];cr=[7,7.5,8,8.5,9,9.5,10];parts=[]
    G=[[pt(r,d) for d in ph(tab([(i,q[4]) for i,q in enumerate(Rn)],r)[0])] for r in rows]
    x=M();x.grid(G,lambda r,c:"purple" if (c<pc or c>=NC-pc) else "charcoal",closed=True)
    # cuff: open at the front, edges fold outwards
    K=[]
    for r in cr:
        dd=ph(tab([(i,q[4]) for i,q in enumerate(Rn)],r)[0]);t=(r-7)/3;row=[]
        for c in range(pc,NC-pc+1):
            q=pt(r,dd[c]);k=min(c-pc,NC-pc-c);f=math.exp(-(k/3.4)**2)*sstep(0,1,t)
            sg=1 if c<NC/2 else -1;q=q+np.array([sg*.026*f,-.002*f,-.030*f*t])*(s["up"][0][4]/.069);row.append(q)
        K.append(row)
    x.grid(K,"charcoal");x.weld();cage=len(x.f);V=np.array(x.v)
    o=x.obj("upper");outward(o);o=shell(o,TH,1,1,inner="charcoal_dark");Sx=OUT[o];parts.append(o)
    # tongue
    tg=[]
    for r in np.linspace(5.2,9.1,12):
        row=[]
        for k in np.linspace(-1,1,9):
            q=pt(min(r,7)+max(0,r-7)*.55,k*24);q[1]+=.007*(s["cx"]/.0935);q[2]=pt(r,0)[2]-.004*abs(k)**2*(1 if r>8 else 0);q[0]*=1.12;row.append(q)
        tg.append(row)
    x=M();x.grid(tg,"purple");q=x.obj("tongue");n=np.mean([f.normal for f in q.data.polygons],0)
    if n[1]>0:q.data.flip_normals()
    parts.append(shell(q,TH*1.3,1,1))
    # sole
    out=[pt(1.0,d) for d in np.arange(NC)*360/NC];cx=np.mean([q[1] for q in out]);SG=[]
    for f,z in s["sole"]:
        row=[]
        for q in out:
            y=cx+(q[1]-cx)*(1+(f-1)*.62);fr=sstep(.35,1,(cx-q[1])/(cx-out[0][1]));row.append((q[0]*f,y,z+s["toe"]*fr*(.55 if z<0.0 else .85)))
        SG.append(row)
    x=M();x.grid(SG,"sole",closed=True)
    for g in(SG[0],SG[-1]):
        H=NC//2;lad=[[np.array(g[j])*(1-t)+np.array(g[(NC-j)%NC])*t for t in np.linspace(0,1,7)] for j in range(0,H+1)];x.grid(lad,"sole")
    x.weld();q=x.obj("sole");parts.append(subsurf(q,1));Ss=Surf.of(q)
    gl=[(q_[0]*1.056,cx+(q_[1]-cx)*1.036,s["sole"][4][1]*1.0+s["toe"]*.85*sstep(.35,1,(cx-q_[1])/(cx-out[0][1]))) for q_ in out];parts.append(pipe_on(Ss,gl,p["pipe"]*.7,"charcoal_dark",n=110,closed=True,lift=.15))
    # piping: up the stripe, round the cuff opening and rim
    for sg in(1,-1):
        c=pc if sg==1 else NC-pc;L=[G[i][c] for i in range(1,len(rows))]
        L2=[K[i][0 if sg==1 else -1] for i in range(1,len(cr))];parts.append(pipe_on(Sx,L+L2,p["pipe"],"yellow",n=100))
    parts.append(pipe_on(Sx,[np.array(q) for q in K[-1]],p["pipe"],"yellow",n=130))
    # straps
    for rf,w in s["strap"]:
        A=np.linspace(-66,82,37);L=[];N=[]
        for d in A:
            q,n,_,_=Sx.near(pt(rf,d,.01));lift=.0015+(.012 if d>0 else .004)*sstep(50,80,abs(d))*(s["cx"]/.0935);L.append(q+n*lift);N.append(n)
        L=smoothline(L,4);N=smoothline(N,4);wd=[w*(1+.42*sstep(44,80,abs(d))) for d in A];parts.append(ribbon(L,N,w,TH*.95,"white",widths=wd))
        for d in(-36,36):
            i=int(np.argmin(abs(A-d)));nn=N[i]/np.linalg.norm(N[i]);c=L[i]+nn*TH*1.1
            tt=L[i+1]-L[i-1];tt/=np.linalg.norm(tt);parts.append(bbox_part(L[i]+nn*TH*.75,tt,np.cross(nn,tt),nn,(w*.36,w*.68,TH*.75),"silver",.25));parts.append(stud(c+nn*TH*.55,nn,s["stud"],"yellow" if False else "purple"))
    o=join("shoe_l",parts);o.data.transform(Matrix.Translation((s["cx"],0,0)));r=o.copy();r.data=o.data.copy();bpy.context.scene.collection.objects.link(r);r.data.transform(Matrix.Scale(-1,4,(1,0,0)));r.data.flip_normals();return o,r,cage
# ================================================================ HEADPHONES
def build_phones():
    h=p["phones"];cx,cy,cz=h["cup"];ry,rz0=h["cr"][1],h["cr"][0];parts=[]
    def cup(sg):
        ax=np.array([sg*1.0,0,.10]);ax/=np.linalg.norm(ax);up=np.array([0,-.22,1.]);up-=ax*(up@ax);up/=np.linalg.norm(up);wv=np.cross(ax,up);t=h["cth"];pr=[(1e-6,-.10,"grey"),(.70,-.10,"grey"),(.90,-.04,"grey"),(.96,.10,"grey"),(.93,.24,"grey"),(.84,.29,"grey"),(.86,.31,"purple"),(1.0,.36,"purple"),(1.05,.46,"purple"),(1.05,.66,"purple"),(1.0,.80,"purple"),(.90,.88,"purple"),(.78,.90,"purple"),(.74,.87,"purple"),(.70,.86,"purple_dark"),(.52,.88,"purple_dark"),(.48,.93,"purple"),(.30,.96,"purple"),(1e-6,.97,"purple")]
        G=[]
        for r,d,_ in pr:
            row=[]
            for a in np.arange(40)*2*math.pi/40:
                e=2/2.9;row.append(np.array([sg*cx,cy,cz])+ax*(d-.30)*t+up*r*rz0*spow(math.cos(a),e)+wv*r*ry*spow(math.sin(a),e))
            G.append(row)
        x=M();x.grid(G,lambda r,c:pr[r+1][2],closed=True);x.weld(1e-6);return subsurf(x.obj("cup"),1),ax,up,wv
    ups=[]
    for sg in(1,-1):
        o,ax,up,wv=cup(sg);parts.append(o);ups.append((ax,up,wv))
    # band: arch from the top of one cup to the other, leaning forward so the cat ears stay free behind it
    yt,zt=h["band_top"];x0=cx+.012*(cx/.118);yb=cy+h["lean"]*.55;zb=cz+rz0*.55;C=[]
    A=np.linspace(0,math.pi,61);e=2/2.25
    for a in A:
        c,s_=math.cos(a),math.sin(a);C.append((x0*spow(c,e),lerp(yb,yt,s_**1.1),lerp(zb,zt,abs(s_)**e)))
    C=smoothline(resample(C,61),2);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);mid=np.array([0,yt*.4+cy*.6,cz]);
    Wd=np.array([0,1.,0]);Wd=np.tile(Wd,(61,1))+np.c_[0*A,0*A,np.sin(A)*.28];N=np.cross(Wd,T);N/=np.linalg.norm(N,axis=1,keepdims=True)
    if N[30][2]<0:N*=-1
    wds=[h["bw"]*lerp(.72,1.0,sstep(.15,.75,math.sin(a))) for a in A];parts.append(ribbon(C-N*h["bth"]/2,N,h["bw"],h["bth"],"purple",widths=wds,round_=.42))
    pad=slice(14,47);parts.append(ribbon((C-N*(h["bth"]*.5+h["bth"]*.55))[pad],N[pad],h["bw"]*.7,h["bth"]*.75,"grey",round_=.45))
    # sliders and yoke arms
    sx,sy,sz=h["slider"]
    for i in(9,51):
        n=N[i];b=np.cross(T[i],n);parts.append(bbox_part(C[i]+n*h["bth"]*.15,n,b,T[i],(sx,sy*1.05,sz),"grey",.22));j=i-5 if i<30 else i+5;parts.append(bbox_part(C[j]+N[j]*h["bth"]*.1,N[j],np.cross(T[j],N[j]),T[j],(sx*.72,sy*.82,sz*.8),"grey",.25))
    return join("Neku Headphones",parts)
# ================================================================ PLAYER
def build_player(St):
    q=p["player"];k=p["pipe"]/.0024;c=St.ray((0,-1,q["z"]),(0,1,0));l,n,_,_=St.near(c);n[0]=0;n/=np.linalg.norm(n);X=np.array([1.,0,0]);U=np.cross(n,X);U*=np.sign(U[2]);c=l+n*(q["d"]*1.15);H,Wd,Dp=q["h"],q["w"],q["d"];parts=[]
    G=[];pr=[(-(H-Wd)-Wd*math.cos(a),max(math.sin(a),1e-5)) for a in np.linspace(0,math.pi/2,9)];pr=pr+[(0,1.)]+[(-y_,k_) for y_,k_ in pr[::-1]]
    for yy,k_ in pr:G.append([c+U*yy+X*Wd*k_*spow(math.cos(t),.8)+n*Dp*k_**.8*spow(math.sin(t),.8) for t in np.arange(32)*2*math.pi/32])
    x=M();x.grid(G,"player",closed=True);x.weld(1e-6);parts.append(x.obj("player"))
    parts.append(bbox_part(c+n*Dp*.93+U*H*.30,X,U,n,(Wd*.42,H*.26,Dp*.20),"grey",.35));parts.append(lathe([(1e-7,0),(Wd*.36,0),(Wd*.40,Dp*.12),(Wd*.3,Dp*.22),(1e-7,Dp*.2)],c+n*Dp*.92-U*H*.30,n,"grey"))
    top=c+U*(H+.004*k);parts.append(lathe([(1e-7,-.006*k),(.0045*k,-.006*k),(.0055*k,-.003*k),(.0055*k,.005*k),(.004*k,.008*k),(1e-7,.0085*k)],top,U,"grey"));nk=p["neck"];knot=top+U*.020*k
    parts.append(bbox_part(knot,X,U,n,(.0062*k,.0080*k,.0055*k),"player",.35))
    # cord: single drop to the knot, then a loop that vanishes under the collar and runs round the neck
    r=q["cord"];parts.append(tube(resample([top+U*.006*k,(top+knot)/2+U*.003*k,knot],8),r,"player",n=8))
    for sg in(1,-1):
        L=[];
        for t in np.linspace(0,1,44):
            x_=sg*lerp(.002*k,nk["a"]*.80,t**1.05);z=lerp(knot[2]+.004*k,nk["zf"]+(nk["zs"]-nk["zf"])*.45,t**.92-.05*math.sin(math.pi*t));h=St.ray((x_,-1,z),(0,1,0));m_,nn,_,_=St.near(h);
            L.append(m_+nn*r*1.25)
        L[0]=knot+U*.006*k+X*sg*.002*k;L=smoothline(resample(L,60),5);parts.append(tube(L,r,"player",n=8))
    return join("Neku Player",parts)
bad=lambda f:False
cleanlegs=[f for f in legs]
if who=="lalafell":   # drafted loose: only the thighs and hips below/around count for collision, underwear shape is ignored
    cleanlegs=[f for f in cF if max(cV[i][2] for i in f)<p["waist"]+.03 and max(abs(cV[i][0]) for i in f)<p["hips"][1][1]+.02];wVc=cV
else:wVc=wV
_wV=wV
def run():
    global wV
    top,ST,c1=build_top();wV=wVc;shorts,SS,c2=build_shorts();wV=_wV;belt=build_belt(SS);sl,sr,c3=build_shoes();ph_=build_phones();pl=build_player(ST)
    print("CAGE quads",dict(top=c1,shorts=c2,shoe=c3))
    # ---- weights
    zk=p["hemz"]
    def torso_fn(q,d):
        d={b:x for b,x in d.items() if "asi" not in b} or {"j_kosi":1.}
        up=sstep(p["neck"]["zf"]+.005,p["neck"]["zb"]+.02,q[2]) if q[0]**2+(q[1])**2<(p["neck"]["a"]*1.75)**2 else 0
        if up>0:
            t=sstep(0,1,(q[2]-p["neck"]["zf"])/(p["collar"][-1][4]-p["neck"]["zf"]));c={"j_sebo_c":1-.75*t,"j_kubi":.75*t};d={b:x*(1-up) for b,x in d.items()}
            for b,x in c.items():d[b]=d.get(b,0)+x*up
        return d
    weights(top,wV,torso,wW,torso_fn,it=6)
    def legs_fn(q,d):
        o={}
        for b,x in d.items():
            if b[:7] in("j_asi_c","j_asi_d"):
                s=b[-2:];o["j_asi_a"+s]=o.get("j_asi_a"+s,0)+x*.55;o["j_asi_b"+s]=o.get("j_asi_b"+s,0)+x*.45
            elif "sebo_b" in b or "sebo_c" in b:o["j_sebo_a"]=o.get("j_sebo_a",0)+x
            else:o[b]=o.get(b,0)+x
        if q[2]<p["crotch"]-p["gus_dip"]:o={b:x for b,x in o.items() if not b.endswith("_r" if q[0]>0 else "_l")} or {"j_asi_a"+("_l" if q[0]>0 else "_r"):1.}
        return o
    weights(shorts,wV,legs,wW,legs_fn,it=8);
    gs=[g.name for g in shorts.vertex_groups];sW=[{gs[g.group]:g.weight for g in v.groups} for v in shorts.data.vertices];sP=np.array([v.co for v in shorts.data.vertices]);lim=p["belt"]["z"]-p["belt"]["w"]*.75
    def belt_fn(q,d):   # belt is rigid on the hips, the hanging strap follows the shorts under it
        t=sstep(0,1,(lim-q[2])/(p["belt"]["w"]*1.2));d={k:x*t for k,x in d.items()};d["j_kosi"]=d.get("j_kosi",0)+1-t;return d
    weights(belt,sP,[tuple(q.vertices) for q in shorts.data.polygons],sW,belt_fn,it=3)
    yb_=D["Skeleton"].data.bones.get("j_asi_e_l");ty=yb_.head_local[1] if yb_ else -.1
    for o,s in((sl,"_l"),(sr,"_r")):
        yy=np.array([v.co for v in o.data.vertices]);setw(o,[{"j_asi_e"+s:float(.85*(1-sstep(ty-.02,ty+.05*(p["shoe"]["cx"]/.0935),q[1]))*(1-sstep(p["shoe"]["up"][3][1],p["shoe"]["up"][5][1]*1.1,q[2])))} for q in yy],lambda q,d:{**d,"j_asi_d"+s:1-sum(d.values())},it=2)
    shoes=join("Neku Shoes",[sl,sr]);setw(ph_,[{"j_kao":1.}]*len(ph_.data.vertices));weights(pl,wV,torso,wW,lambda q,d:torso_fn(q,d) if q[2]>p["player"]["z"]+p["player"]["h"] else {"j_sebo_b":.35,"j_sebo_c":.65},it=2)
    return [top,shorts,belt,shoes,ph_,pl]
O=run();A=D["Skeleton"];col=bpy.data.collections.new("Neku outfit");bpy.context.scene.collection.children.link(col)
for o in O:
    for c in list(o.users_collection):c.objects.unlink(o)
    col.objects.link(o);o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
# ---- poke-through report: body points that lie outside their nearest garment, then remove skin that is fully covered
def report():
    tot=0
    for o in O:
        me=o.data;me.calc_loop_triangles();n=len(me.loop_triangles);tot+=n;nv=[len(v.groups) for v in me.vertices];print(f"TRIS {o.name}: {n}  verts {len(me.vertices)}  unweighted {sum(k==0 for k in nv)}  bones {len(o.vertex_groups)}")
    print("TRIS total",tot)
report();bpy.context.view_layer.update()
def cover(o):
    """delete body faces that no outside viewer can reach: rays from the face out to a sphere all hit clothing"""
    T=[Surf.of(x) for x in O[:4]];dirs=[Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e))) for e in(-.9,-.45,0,.45,.9) for a in np.arange(16)*math.pi/8];b=bmesh.new();b.from_mesh(o.data);b.faces.ensure_lookup_table();kill=[]
    for f in b.faces:
        n=f.normal;q=f.calc_center_median()+n*.0008;vis=False
        for d in dirs:
            if d@n<=.05:continue
            if not any(t.b.ray_cast(q,d,3)[0] is not None for t in T):vis=True;break
        if not vis:kill.append(f)
    print("covered skin faces removed",o.name,len(kill),"of",len(b.faces));return b,kill
for o in(D["Body"],D["Body feet"]):
    me=o.data
    b,kill=cover(o);v={x for f in b.faces if f not in set(kill) for x in f.verts} if kill else set()
    ks=set(kill);kill=[f for f in kill if not any(e_f not in ks for e in f.edges for e_f in e.link_faces)]   # keep a one-face margin
    und=[i for i,m in enumerate(me.materials) if m.name=="neku_black"];kill=list(set(kill)|{f for f in b.faces if f.material_index in und})
    bmesh.ops.delete(b,geom=kill,context="FACES");b.to_mesh(me);b.free();o.parent=A
    if not o.modifiers:o.modifiers.new("Armature","ARMATURE").object=A
    for a_,z in IV.items():
        pass
for n in("Face","Hair"):
    o=D[n];g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE");o.parent=A;o.modifiers.new("Armature","ARMATURE").object=A
A.hide_render=True;A.show_in_front=False;A.hide_set(True)
nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(W),f"Neku blockout - {nm}.blend"),compress=True);print("DONE",who)
