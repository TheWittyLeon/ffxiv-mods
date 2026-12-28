"""shared pattern kit (from Fox Haori): surfaces, upper body, trousers, rigging"""
"""blender -b scene_<who>.blend -P build.py -- <who> : Fox Haori shape model -> ../Grunge Flannel v1 - <Who>.blend"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from wlib import *;from params import P
MATS.update(fx_black=((.055,.055,.064),.8,0),fx_trouser=((.085,.088,.105),.85,0),fx_lining=((.075,.070,.080),.85,0),fx_haori=((.040,.035,.048),.7,0),fx_band=((.085,.075,.095),.7,0),fx_hem=((.56,.075,.11),.7,0),fx_hem2=((.20,.035,.055),.7,0),
 fx_shirt=((.76,.60,.52),.8,0),fx_shirt2=((.68,.52,.45),.8,0),fx_button=((.45,.33,.28),.4,0),fx_sock=((.82,.82,.83),.9,0),fx_shoe=((.030,.029,.031),.38,0),fx_sole=((.018,.018,.02),.6,0),fx_lace=((.075,.075,.08),.7,0),fx_silver=((.72,.73,.76),.3,.35),fx_haori_s=((.040,.035,.048),.7,0),fx_shirt_s=((.76,.60,.52),.8,0),fx_tail=((.20,.115,.065),.9,0))
who=sys.argv[-1];p=P[who];K=p["K"];TH=p["th"];GAP=p["gap"];D=bpy.data.objects;A=D["Skeleton"];BN=add_skirt_bones(A,who)
# ---------------------------------------------------------------- body surfaces and weights
def weldVF(V,F,tol=1e-4):
    k,i,inv=np.unique(np.round(V/tol).astype(np.int64),axis=0,return_index=True,return_inverse=True);inv=inv.ravel();G=[tuple(dict.fromkeys(int(inv[x]) for x in f)) for f in F];return V[i],[g for g in G if len(g)>2],i
aV=[];aF=[];aS=[];aW=[]
for n in("Body","Body feet"):
    o=D[n];gn=[g.name for g in o.vertex_groups];b0=len(aV);aV+=[v.co[:] for v in o.data.vertices];sk=[i for i,m in enumerate(o.data.materials) if "skin" in m.name]
    for v in o.data.vertices:
        s=sum(g.weight for g in v.groups) or 1;aW.append({gn[g.group]:g.weight/s for g in v.groups})
    for q in o.data.polygons:aF.append(tuple(i+b0 for i in q.vertices));aS.append(q.material_index in sk)
aV=np.array(aV);cV,cF,ci=weldVF(aV,aF);cW=[aW[i] for i in ci]
sV,sF,si=weldVF(aV,[f for f,s in zip(aF,aS) if s]);sW=[aW[i] for i in si]
ARMB=("ude","te_","hkata","hhiji","hte","hito","ko_a","ko_b","kusu","naka","oya");arm=np.array([sum(w for b,w in d.items() if any(t in b for t in ARMB)) for d in sW]);leg=np.array([sum(w for b,w in d.items() if "asi" in b) for d in sW])
pick=lambda fn:Surf(sV,[f for f in sF if fn(f)])
BODY=Surf(sV,sF);ARM=pick(lambda f:arm[list(f)].min()>.35 and sV[f[0]][0]>0);LEGL=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]+.02*K and leg[list(f)].min()>.4)
LEGS=pick(lambda f:max(sV[i][2] for i in f)<p["crotch"]+.02*K and leg[list(f)].min()>.4);TORSO=pick(lambda f:min(sV[i][2] for i in f)>p["waist"]-.05*K and arm[list(f)].max()<.98)
MIR=np.array([-1,1,1])
def both(m,G,mat_,**k):
    m.grid(G,mat_,**k);m.grid(np.asarray(G)*MIR,mat_,**k)
def clean(m):m.v=[(0. if abs(v[0])<1e-7 else v[0],v[1],v[2]) for v in m.v];return m.weld()
def border(out,inset):
    """open-edge chains of a cloth's outside, moved in from the edge along the cloth"""
    V,F=out["V"],out["F"];c={}
    for f in F:
        for a,b in zip(f,f[1:]+f[:1]):c.setdefault((min(a,b),max(a,b)),[]).append(f)
    bd=[e for e,f in c.items() if len(f)==1];I=np.zeros_like(V);nb={}
    for a,b in bd:
        f=c[(a,b)][0];t=V[b]-V[a];t/=max(np.linalg.norm(t),1e-9);d=V[list(f)].mean(0)-(V[a]+V[b])/2;d-=t*(d@t);d/=max(np.linalg.norm(d),1e-9);I[a]+=d;I[b]+=d;nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
    L=np.linalg.norm(I,axis=1);I/=np.maximum(L,1e-9)[:,None];O=[];seen=set()
    for s in nb:
        if s in seen:continue
        ch=[s];seen.add(s)
        while True:
            q=[x for x in nb[ch[-1]] if x not in seen]
            if not q:break
            ch.append(q[0]);seen.add(q[0])
        O.append((V[ch]+I[ch]*inset,V[ch]))
    return O

def merge(*S):
    V=[];F=[]
    for s in S:b=len(V);V+=[tuple(x) for x in s.P];F+=[tuple(i+b for i in f) for f in s.F]
    return Surf(V,F)
JL=BN["j_asi_a_l"];sh,el,wr=BN["j_ude_a_l"],BN["j_ude_b_l"],BN["j_te_l"];L1=np.linalg.norm(el-sh);LA=L1+np.linalg.norm(wr-el);ax=(wr-sh)/np.linalg.norm(wr-sh);u_=np.array([0,1.,0]);u_-=ax*(u_@ax);u_/=np.linalg.norm(u_);v_=np.cross(ax,u_)
if v_[2]<0:v_=-v_      # v_ points up, away from the arm
cen=lambda t:lerp(sh,el,t*LA/L1) if t*LA<L1 else lerp(el,wr,(t*LA-L1)/(LA-L1))
ARMALL=pick(lambda f:arm[list(f)].min()>.05 and sV[f[0]][0]>0)
def phi_at(a,x):return math.degrees(math.asin(min(1,(max(x,0)/a))**(1/SE)))
def sleeve_t(q):
    best=(9,0)
    for a,b,t0,t1 in((sh,el,0,L1/LA),(el,wr,L1/LA,1)):
        e=b-a;s=float(np.clip((q-a)@e/(e@e),0,1));d=np.linalg.norm(q-(a+e*s));best=min(best,(d,lerp(t0,t1,s)))
    return best
def sleeve_only(S,t0=.34,r=.15):
    ok=np.array([(lambda z:z[1]>t0 and z[0]<r*K and P_[0]>0)(sleeve_t(P_)) for P_ in S.P]);return Surf(S.P,[f for f in S.F if ok[list(f)].all()])
# ---------------------------------------------------------------- upper bodies (tee and both open jackets share one pattern)
def upper(q,open_,mat_,under,gap,rows_n,sleeve,post=None,name="x"):
    """q: rows/neck/tip. open_=None: closed front (tee), else half opening by height. returns welded cage"""
    NF,NS,nk=(12,6,6);NB=NF;a0,a1=p["arm_phi"];n_=q["neck"];nt=tuple(n_[k] for k in("a","yf","yb","zf","zs","zb"));tip=np.array(q["tip"]);zs=np.linspace(q["rows"][0][0],p["arm"],rows_n+1);G=[];vent=q.get("vent",-9)
    for r,z in enumerate(zs):
        a,yf,yb=tab(q["rows"],z);row=[];f0=phi_at(a,tab(open_,z)[0]) if open_ else 0;h=(z-zs[0])/(zs[-1]-zs[0]);vo=0
        if z<vent:vo=phi_at(a,lerp(q["vo"][1],q["vo"][0],(z-zs[0])/(vent-zs[0])))
        ph=np.r_[np.linspace(f0,a0,NF+1),np.linspace(a0,a1,NS+1)[1:-1],np.linspace(a1,180-vo,NB+1)]
        for j,f in enumerate(ph):
            x,y=ring(a,yf,yb,f);side=max(0,1-abs(j-(NF+NS/2))/(NS/2+1));lo=sstep(.62,0,h);w=0;zz=z-p["armdip"]*side*h**4
            if open_ or q.get("wave"):
                d=np.array([x,y-(yf+yb)/2]);d/=max(np.linalg.norm(d),1e-9);wv=q.get("wave",0)*lo*(math.cos(2*math.pi*(f-20)/41)+.45*math.cos(2*math.pi*(f+8)/67))*sstep(f0-1,f0+16,f)*sstep(181-vo,160,f) ;x+=d[0]*wv;y+=d[1]*wv
                zz+=q.get("rise",0)*sstep(.35,0,h)*math.exp(-((f-92)/26)**2)
            row.append((x,y,zz))
        G.append(row)
    G=np.array(G);nc=G.shape[1];TB=[rim(nt,90+90*j/nk) for j in range(nk+1)];s0=TB[0];ks=NF-nk
    seam=lambda n:[s0+(tip-s0)*t+np.array([0,0,.007*K*math.sin(math.pi*t)]) for t in np.linspace(0,1,n+1)]
    if open_:top_f=seam(NF);sb=[None]*0
    else:top_f=[rim(nt,90*j/nk) for j in range(nk)]+seam(NF-nk)
    # back: tip -> neck side -> centre back; its shoulder columns use the same points as the front
    if open_:
        # front has NF seam cells, back NF-nk: rebuild the front so the inner cells collapse on the neck side edge
        top_f=[None]*(NF+1);zc=q["neck"]["zf"]
        sb=seam(NF-nk)
        for j in range(nk,NF+1):top_f[j]=sb[j-nk]
        b0=G[-1][0]
        for j in range(nk):      # the neck side of the front edge climbs from the chest to the shoulder
            t=j/nk;q_=b0*(1-t)+s0*t;c=np.array([tab(open_,p["arm"])[0]*(1.0)+.004*K,G[-1][0][1]*.80,lerp(b0[2],s0[2],.55)]);top_f[j]=(1-t)**2*(b0+np.array([0,0,.055*K]))+2*t*(1-t)*c+t*t*s0
        tb=sb[::-1]+TB[1:]
    else:tb=seam(NF-nk)[::-1]+TB[1:]
    UR=8
    def panel(B,T,front):
        g=[]
        for r in range(UR+1):
            t=r/UR;row=[]
            for j in range(NF+1):
                b,e=np.array(B[j]),np.array(T[j]);h=e[2]-b[2];tb_=np.array([0,0,h]);ar=(j if front else NF-j)/NF;te=np.array([0,(.10 if front else -.10)*(h/.15)*lerp(.6,1.25,ar),.35*h*(1-ar*.75)]);row.append((2*t**3-3*t**2+1)*b+(t**3-2*t**2+t)*tb_+(-2*t**3+3*t**2)*e+(t**3-t**2)*te)
            g.append(row)
        return np.array(g)
    pf=panel(G[-1][:NF+1],top_f,True);pb=panel(G[-1][NF+NS:],tb,False);m=M();mf=mat_ if isinstance(mat_,str) else (lambda r,c:mat_(r,c));m0=mat_ if isinstance(mat_,str) else mat_(99,0)
    both(m,G,mf);both(m,pf,m0);both(m,pb,m0)
    loop=[G[-1][NF+j] for j in range(NS+1)]+[pb[r][0] for r in range(1,UR+1)]+[pf[r][NF] for r in range(UR-1,0,-1)];loop=np.array(loop);N=len(loop);d0=loop-loop.mean(0);an=np.unwrap(np.arctan2(d0@v_,d0@u_));sg=np.sign(an[-1]-an[0]);ev=an[0]+sg*np.arange(N)*2*math.pi/N;ev+=np.mean(an-ev);sl=[loop];T0,SR=sleeve["t0"],sleeve["n"]
    for r in range(1,SR+1):
        t=lerp(T0,sleeve["end"],(r-1)/(SR-1));w=sstep(0,.45,(t-T0)/(1-T0));ang=an*(1-w)+ev*w;di=np.cos(ang)[:,None]*u_+np.sin(ang)[:,None]*v_;c=cen(t);e=sleeve["fn"](t,ang,c,di);g=c+di*e[:,None]
        for k in range(N):          # the underside never reaches into the body panel
            if t>.27 and g[k][2]<p["arm"]:
                a,yf,yb=tab(q["rows"],g[k][2]);yy=min(1,abs(g[k][1]-(yf+yb)/2)/((yb-yf)/2))**(2/SE);lim=a*max(0,1.10-yy)**(SE/2)+.008*K;g[k][0]=max(g[k][0],lim)
        sl.append(g)
    both(m,np.array(sl),sleeve.get("mat",m0),closed=True);clean(m);V=np.array(m.v);pin=np.full(len(V),.45);pin[V[:,2]<p["arm"]-.02*K]=.8;arm_=abs(V[:,0])>q["tip"][0]*1.05;pin[arm_&(V[:,2]>p["arm"]-.35*K)]=sleeve.get("pin",.6)
    nr=np.hypot(V[:,0],V[:,1]-.008*K)<n_["a"]*1.30;pin[(V[:,2]>n_["zf"]-.004*K)&nr]=1
    if q.get('square'):pin[V[:,2]<q['rows'][0][0]+.12*K]=1
    m.f=[tuple(f) for f in m.f];relax(m,under,gap,it=20,pin=pin);return m,dict(NF=NF,NS=NS,UR=UR,s0=s0,cols=nc)
def armfit(extra_mid=1.2,base=1.5,S=None):
    def fn(t,ang,c,di):
        e=envelope(S or ARM,c,di,.3*K,.05*K);e=.5*e+.5*np.mean([np.roll(e,k) for k in range(-6,7)],0);return e
    return fn
def build_tee():
    end,ease=p["tee_sleeve"];af=armfit();q=dict(rows=p["tee"],neck=p["neck"],tip=p["tip"])
    def fn(t,ang,c,di):s=(t-.18)/(end-.18);return af(t,ang,c,di)+GAP*1.6+ease*.62*s*(1-.35*np.sin(ang))+.10*ease*s*np.cos(3*ang)
    m,_=upper(q,None,"fx_black",BODY,GAP,8,dict(t0=.17,n=6,end=end,fn=fn))
    o,S,out=cloth(m,"Fox Tee",TH*.8,"fx_lining",lambda c:None,body=BODY,gap=GAP*.8,rings=2);parts=[o]
    for C_,E in border(out,.0085*K):       # neck rib
        z=E[:,2]
        if z.min()>p["neck"]["zf"]-.03*K:
            n=len(C_);C=resample(C_,56,True);x=M();g=[];c0=E.mean(0)
            for i,q_ in enumerate(C):
                l,nn=S.near(q_)[:2];d=np.array([l[0]-c0[0],l[1]-c0[1],0]);d/=np.linalg.norm(d);inn=np.array([-d[0],-d[1],.75]);inn/=np.linalg.norm(inn);T=nn-inn*(nn@inn);T/=np.linalg.norm(T);W_=.0105*K;g.append([l-inn*W_*1.0+nn*.0002,l-inn*W_*.9+T*.0024*K,l+T*.0034*K,l+inn*W_*.9+T*.0030*K,l+inn*W_*1.15,l+inn*W_*.8-T*.0014*K])
            x.grid(np.array(g+[g[0]]),"fx_band");r=x.weld(1e-7).obj("rib",orient=False);f=r.data.polygons[2*5+1]
            if np.array(f.normal)@S.near(f.center)[1]<0:r.data.flip_normals()
            parts.append(r)
        else:parts.append(tape(S,C_,.0030*K,"fx_band",n=72 if len(E)>60 else 34,closed=True,lift=.0010*K,it=0))
    return parts,S,out
# ---------------------------------------------------------------- open edge of a jacket: hem -> neck -> hem, with the direction into the cloth
def front_edge(S,out,q):
    V,F=out["V"],out["F"];c={}
    for f in F:
        for a,b in zip(f,f[1:]+f[:1]):c.setdefault((min(a,b),max(a,b)),[]).append(f)
    nb={};own={}
    for (a,b),f in c.items():
        if len(f)==1:nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
    zmin=q["rows"][0][0];arms=lambda i:abs(V[i][0])>q["tip"][0]*1.1 and V[i][2]>p["arm"]-.35*K
    st=max((i for i in nb if not arms(i) and V[i][2]>q["neck"]["zb"]-.03*K),key=lambda i:V[i][1]);out_=[]
    for first in nb[st]:
        ch=[st,first]
        while True:
            nx=[x for x in nb[ch[-1]] if x!=ch[-2]]
            if not nx or len(ch)>900:break
            t0=V[ch[-1]]-V[ch[-2]];t1=V[nx[0]]-V[ch[-1]];t0=t0/np.linalg.norm(t0);t1=t1/np.linalg.norm(t1)
            if V[ch[-1]][2]<zmin+.06*K and (t0@t1<.60 or abs(t1[2])<.62):break      # hem corner
            ch.append(nx[0])
        out_.append(V[ch])
    a,b=out_;a,b=(a,b) if a[-1][0]>0 else (b,a);return a          # wearer's left half, centre back first
def into(S,E,out):
    """unit vectors pointing from the edge into the cloth, along the surface"""
    T=np.gradient(E,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);I=[];N=[]
    for e,t in zip(E,T):
        n=S.near(e)[1];i=np.cross(n,t);i/=np.linalg.norm(i);I.append(i);N.append(n)
    I,N=np.array(I),np.array(N);k=len(E)*2//3
    if I[k][0]<0:I=-I
    I=smoothline(I,14);I/=np.linalg.norm(I,axis=1,keepdims=True);return I,smoothline(N,6)
def lay(S,E,I,prof,m,mirror_=True):
    """strip along the edge. prof(i,t)->list of (distance into cloth, height above cloth, extra up)"""
    g=[]
    for i,(e,d) in enumerate(zip(E,I)):
        r=[]
        for w,h,up in prof(i,i/(len(E)-1)):
            q,n=S.near(e+d*w)[:2];r.append((q if w>0 else e+d*w)+n*h+np.array([0,0,up]))
        g.append(r)
    g=np.array(g)
    for _ in range(5):      # calm along the strip, then lift again wherever it sank
        k=g.copy();k[1:-1]=.25*g[:-2]+.5*g[1:-1]+.25*g[2:];g=k
    if mirror_ and abs(g[0][:,0]).max()<.02*K:g[0][:,0]=0      # both halves meet exactly at the centre back
    x=M();x.grid(g,m)
    if mirror_:x.grid(g*MIR,m)
    x.weld(1e-6);o=x.obj("strip");c=np.array([q.center for q in o.data.polygons]);k=len(o.data.polygons)//4;f=o.data.polygons[2];s=0
    for f in list(o.data.polygons)[::5]:s+=np.array(f.normal)@S.near(f.center)[1]*f.area
    if s<0:o.data.flip_normals()
    return o,g
# ---------------------------------------------------------------- soft drape creases, drawn flat: u = across (1 = armpit), v = up (0 = haori hem, 1 = armpit)
OT=TH*.58
def nolin(c):
    """no lining deep in the armpit: it can never be seen there and would push through when the arm folds"""
    m=np.array([abs(c[0]),c[1],c[2]]);return not(p["arm"]-.10*K<m[2]<p["arm"]+.07*K and m[0]>p["haori"]["rows"][-1][1]*.62 and sleeve_t(m)[1]<.36)
def creases(front,back,amp=1.9):
    q=p["haori"]["rows"];W_=q[-1][1];z0=q[0][0];H_=p["arm"]-z0
    def fn(V,N):
        d=np.zeros(len(V));X=np.abs(V[:,0]);Z_=V[:,2];yc=np.interp(Z_,[r[0] for r in q],[(r[2]+r[3])/2 for r in q])
        for L_,m in((front,N[:,1]<.25),(back,N[:,1]>-.25)):
            for (u0,v0),(u1,v1),w,a,sd in L_:       # sd: 0 both sides, 1 wearer's left, -1 right
                A_=np.array([u0*W_,z0+v0*H_]);B_=np.array([u1*W_,z0+v1*H_]);D_=B_-A_;l=np.linalg.norm(D_);D_/=l;s=(X-A_[0])*D_[0]+(Z_-A_[1])*D_[1];t=np.clip(s/l,0,1);bow=.10*l*np.sin(math.pi*t);r=(X-A_[0])*-D_[1]+(Z_-A_[1])*D_[0]-bow
                e=np.clip(np.minimum(s/l+.10,1.12-s/l)/.22,0,1);e=e*e*(3-2*e);w=w*K;g=np.exp(-(r/w)**2)-.62*np.exp(-((r-1.9*w)/(1.2*w))**2);side=1. if sd==0 else np.where(V[:,0]*sd>0,1.,.35);wt=np.clip((N[:,1]*(-1 if L_ is front else 1)+.25)/.5,0,1);d+=a*K*amp*g*e*side*wt*m
        return d
    return fn
FR=[((.99,.99),(.66,.50),.014,.0042,0),((1.0,.88),(.88,.18),.016,.0045,1),((1.0,.80),(.80,.28),.017,.0040,-1),((.62,1.28),(.95,1.02),.014,.0032,0),((1.10,1.02),(1.72,1.10),.014,.0045,0),((1.12,.93),(1.95,.86),.016,.0048,1),((1.30,1.26),(1.62,.92),.015,.0040,-1)]
BK=[((.99,.98),(.55,.72),.015,.0042,0),((1.0,.88),(.74,.15),.017,.0045,-1),((1.0,.84),(.90,.20),.016,.0040,1),((.30,1.22),(.85,1.04),.015,.0034,0),((1.10,1.02),(1.75,1.06),.015,.0045,0),((1.15,.95),(1.90,.80),.016,.0045,-1)]
# ---------------------------------------------------------------- outer layer A
def build_haori(TS):
    q=p["haori"];up,dn,dp=q["sl"];U=merge(BODY,TS);af=armfit(S=merge(ARM,Surf(TS.P,[f for f in TS.F if min(TS.P[i][0] for i in f)>p["tip"][0]*.95])))
    def fn(t,ang,c,di):
        s=sstep(.14,q["end"],t);sn,cs=np.sin(ang),np.cos(ang);v=np.where(sn>0,lerp(up*.92,up,s),lerp(dn*.86,dn,s));h=lerp(dp*.80,dp,s);ex=lerp(2.6,q["sq"],s);r=(abs(cs/h)**ex+abs(sn/v)**ex)**(-1/ex);return np.maximum(r+.0035*K*s*np.cos(4*ang+.6),af(t,ang,c,di)+GAP*1.8)
    nr=9;m,_=upper(q,q["xf"],lambda r,c:"fx_hem" if r==0 else "fx_hem2" if r==1 else "fx_haori",U,GAP*1.2,nr,dict(t0=.20,n=9,end=q["end"],fn=fn,pin=.86,mat="fx_haori_s"))
    keep=nolin
    bpy.app.driver_namespace["corner"]="PRESERVE_CORNERS"
    o,S,out=cloth(m,"haori",OT,"fx_lining",keep,folds=creases(FR,BK),body=BODY,gap=GAP,extra=[(TS,.0042*K)],rings=2);bpy.app.driver_namespace["corner"]="ALL";E=front_edge(S,out,q);E=smoothline(resample(E,72),2);I,N=into(S,E,out);w=q["band"];parts=[o]
    def prof(i,t):
        b=sstep(.30,.06,t);l=(.0026+.0026*sstep(.55,.35,t))*K;return[(0,-OT*1.2,0),(-.0024*K,OT*.1,0),(0,l*.9,.0035*K*b),(w*.10,l*1.25,.0060*K*b),(w*.5,l*1.15,.0030*K*b),(w*.92,l*1.0,0),(w*.99,l*.8,0),(w,-.0006*K,0)]
    b_,_=lay(S,E,I,prof,"fx_band");parts.append(b_)
    for C_,E_ in border(out,.0045*K):     # stitched sleeve openings
        if abs(E_[:,0]).min()>q["tip"][0]*.95:parts.append(tape(S,C_,.0075*K,"fx_band",n=52,closed=True,lift=.0009*K,it=0))
    return parts,S,out
# ---------------------------------------------------------------- outer layer B
def build_shirt(TS):
    def side(c):a,yf,yb=tab(p["tee"],min(c[2],p["arm"]));return c[2]<p["arm"]+.004*K and (abs(c[0])/a)**(2/SE)+(abs(c[1]-(yf+yb)/2)/((yb-yf)/2))**(2/SE)<1.35
    q=p["shirt"];U=merge(BODY,TS);af=armfit(S=merge(ARM,Surf(TS.P,[f for f in TS.F if min(TS.P[i][0] for i in f)>p["tip"][0]*.95 and not side(np.mean([TS.P[i] for i in f],0))])))
    def fn(t,ang,c,di):s=sstep(.18,q["end"],t);return af(t,ang,c,di)*lerp(1,1.04,s)+GAP*1.7+K*((.0055 if who=="miqote" else 0.)*sstep(.14,.24,t)*sstep(.52,.40,t)+(.0045 if who=="miqote" else 0.)*sstep(.40,.50,t)*sstep(.70,.60,t)+.004*sstep(.18,.35,t)*(1-.5*sstep(.5,.7,t))-.004*np.sin(ang)*s+.0022*np.cos(3*ang+9*t))
    m,_=upper(q,q["xf"],"fx_shirt",U,GAP*1.2,11,dict(t0=.20,n=10,end=q["end"],fn=fn,pin=.55,mat="fx_shirt_s"))
    elb=[]      # room for the inner elbow when the arm bends
    if who=="miqote":elb=[(Surf(BODY.P,[f for f in BODY.F if all(.355<abs(BODY.P[i][0])<.450 and BODY.P[i][2]>1.12 for i in f)]),float(os.environ.get("EL",".012"))*K)]
    o,S,out=cloth(m,"shirt",OT*float(os.environ.get("SO","1.6" if who=="miqote" else "2.1")),"fx_shirt2",nolin,folds=creases(FR+[((.55,.10),(.72,-.45),.018,.0045,1),((.95,.20),(.98,-.45),.018,.0045,-1),((1.95,1.0),(1.75,.72),.012,.0042,0)],BK+[((.45,.30),(.58,-.42),.019,.0050,1),((.92,.15),(.95,-.42),.018,.0045,-1),((1.95,.98),(1.78,.70),.012,.0042,0)]),body=BODY,gap=GAP,extra=[(TS,.0042*K)]+elb,rings=2);E=front_edge(S,out,q);E=smoothline(resample(E,72),2);I,N=into(S,E,out);parts=[o];z=E[:,2];zc=p["arm"]+.052*K;ic=int(np.argmax(z<zc))
    def plk(i,t):l=.0021*K;w=q["band"];return[(0,-OT*.8,0),(0,l,0),(w*.5,l*1.1,0),(w*.95,l,0),(w,-.0004,0)]
    k0=max(0,ic-6);b_,_=lay(S,E[k0:],I[k0:],plk,"fx_shirt");parts.append(b_)
    # collar: stand + fall folded over, longest at the front points
    Ec,Ic=E[:ic+1],I[:ic+1];Ec=resample(Ec,34);Ic=resample(Ic,34);Ic=Ic/np.linalg.norm(Ic,axis=1,keepdims=True)
    def col(i,t):
        st=lerp(.026,.004,sstep(.35,1,t))*K;w=lerp(.040,.066,sstep(.30,.95,t))*K;l=.0027*K;return[(0,-OT*.8,0),(.0005*K,.0012*K,st*.55),(.0025*K,.0016*K,st),(.0062*K,.0028*K,st*1.08+.0006*K),(w*.36,l*1.6,st*.60),(w*.68,l*1.3,st*.20),(w*.975,l*1.0,0),(w,l*.55,-.0003*K),(w*.95,l*.2,0)]
    tl=.030*K
    g_=[]
    c_,g=lay(S,Ec,Ic,col,"fx_shirt");T=Ec[-1]-Ec[-3];T/=np.linalg.norm(T);bpy.data.objects.remove(c_);g=g.copy();n=len(g)
    for i in range(n):       # sweep the free corner down into a point
        s=sstep(.62,1,i/(n-1))
        for j in range(g.shape[1]):
            f=max(0,(j-2)/(g.shape[1]-4));f=min(1,f);d=T*tl*s*f;q2,nn=S.near(g[i][j]+d)[:2];h=(g[i][j]-S.near(g[i][j])[0])@S.near(g[i][j])[1];g[i][j]=q2+nn*h if f>.3 else g[i][j]+d*.5
    x=M();x.grid(g,"fx_shirt");x.grid(g*MIR,"fx_shirt")
    for sg in(np.array([1,1,1]),MIR):      # close the front end of the collar
        r=g[-1]*sg;nr=len(r);x.add(r,[(a,a+1,nr-2-a,nr-1-a) for a in range(nr//2-1)],"fx_shirt")
    x.weld(1e-6);c_=x.obj("collar")
    f=min(c_.data.polygons,key=lambda f:-f.center.y+abs(f.center.x)*3-f.center.z*0+(0 if S.near(f.center)[3]>.004*K else 9))
    if f.normal.y<0 and abs(f.normal.y)>.2:c_.data.flip_normals()
    parts.append(c_)
    # buttons (wearer's right) and chest pocket (wearer's left)
    Er=E[ic+2:-4];Ir=I[ic+2:-4];
    for t in np.linspace(.03,.93,6):
        i=int(t*(len(Er)-1));qf=(Er[i]+Ir[i]*q["band"]*.5)*MIR;l,nn=S.near(qf)[:2];parts.append(button(l+nn*.0038*K,nn,.0054*K**.8,"fx_button",seg=12))
    fr=lambda x_,z_:(lambda h:h if h is not None else np.array([x_,-.15*K,z_]))(S.ray((x_,-1,z_),(0,1,0)));x0=(tab(q["xf"],p["arm"])[0]+q["band"]+.012*K);wp=(.066 if who=="miqote" else .0235);zt=p["arm"]-(.004 if who=="miqote" else .012)*K;hp=(.078 if who=="miqote" else .050)*K
    Gp=[[fr(x0+wp*c/5,zt-hp*r/6-(.010*K*(1-abs(c/2.5-1)) if r==6 else 0)) for c in range(6)] for r in range(7)];parts.append(patch(S,Gp,"fx_shirt2",.0022*K))
    # rolled sleeves: two soft folded layers
    cS=Surf(out["V"],[f for f,m_ in zip(out["F"],out["m"]) if m_.endswith("_s") and np.mean([out["V"][i][0] for i in f])>0]);NC=36;an=np.arange(NC)*2*math.pi/NC;di=np.cos(an)[:,None]*u_+np.sin(an)[:,None]*v_;x=M();te=q["end"];cw=q["cuff"]
    def raw(t):return envelope(cS,cen(min(t,te-.02)),di,.16*K,.05*K)
    def lp(e):h=np.fft.rfft(e);h[3:]=0;return np.fft.irfft(h,NC)
    def fit(ts):
        """one calm oval that lies outside the sleeve everywhere: the cuff keeps an even edge whatever the cloth below does"""
        e=np.max([raw(t) for t in ts],0);f=lp(e)
        for _ in range(60):f=f+lp(np.maximum(0,e-f))
        return f+min(max(0,(e-f).max()),.004*K)
    eU=fit(te-cw*np.array([1.05,.95,.85,.7,.55]));eL=fit(te-cw*np.array([.6,.45,.3])if cw*.3>.02 else [te-.03]);eL=np.maximum(eL,eU*.94);print("CUFF",(eU/K*1000).round(0).min(),(eU/K*1000).round(0).max(),(eL/K*1000).round(0).min(),(eL/K*1000).round(0).max())
    def ringat(t,o_,tuck=0):
        k=min(1,max(0,(t-(te-cw))/cw));e=lerp(eU,eL,k)+o_*K
        if tuck:e=lerp(e,raw(t)-.0022*K,tuck)
        return cen(min(t,.99))+di*e[:,None]
    pr=[(te-.030,0,1),(te-.004,-.0030,0),(te+.010,-.0016,0),(te+.014,.0022,0),(te+.010,.0058,0),(te-cw*.18,.0068,0),(te-cw*.50,.0066,0),(te-cw*.54,.0040,0),(te-cw*.57,.0044,0),(te-cw*.80,.0042,0),(te-cw*.98,.0036,0),(te-cw,.0008,.35),(te-cw*.95,0,1)]
    g=[ringat(*q_) for q_ in pr];g=np.array(g)
    for r in range(len(g)):g[r]+=ax*(.0030*K*np.sin(an+.7))[:,None]
    both(x,g,"fx_shirt",closed=True);cu=x.weld().obj("roll");parts.append(cu)
    return parts,S,out
# ---------------------------------------------------------------- wide cropped trousers
if os.environ.get("HF") or p.get("lapslim"):p["hips"]=[(z,x,f*lerp(1,float(os.environ.get("HF",p.get("lapslim",1))),sstep(p["waist"]+.01*K,p["crotch"]+.10*K,z)),b) for z,x,f,b in p["hips"]]
DONE_={}
def build_pants():
    MM,GU,RH=30,8,8;m=M();G=[];cr=p["crotch"];top=p["hips"][0][0]
    plx=(.34,.56)      # soft pleats start beside the front, never at the middle
    for r in range(RH+1):
        z=lerp(top,cr,r/RH);a,yf,yb=tab(p["hips"],z);row=[]
        for j in range(MM+1):
            ph=180*j/MM;x,y=ring(a,yf,yb,ph);t=r/RH;d=np.array([x,y-(yf+yb)/2]);d/=max(np.linalg.norm(d),1e-9);w=p.get('hippleat',1)*.0075*K*sstep(0,.45,t)*sum(math.cos(max(-math.pi,min(math.pi,(ph-c)/9*math.pi/1.6))) *math.exp(-((ph-c)/11)**2) for c in(34,58));row.append((x+d[0]*w,y+d[1]*w,z))
        G.append(row)
    G=np.array(G);fr,bk=G[-1][0],G[-1][-1];dip=.010*K;g=[(0,lerp(bk[1],fr[1],k/GU),cr-dip*math.sin(math.pi*k/GU)) for k in range(1,GU)];ring0=np.vstack([G[-1],g]);n=len(ring0);lg=p["legs"];NR=13;legs=[ring0];zs=np.linspace(cr,p["hem"],NR+1)
    b0,b1=48,312;beta=np.array([lerp(b0,b1,j/MM) for j in range(MM+1)]+[lerp(b1,360+b0,k/GU) for k in range(1,GU)]);cb,sb=-np.cos(np.radians(beta)),-np.sin(np.radians(beta))
    for z in zs[1:]:
        cx,cy,a,b=tab(lg,z);s=(cr-z)/(cr-p["hem"]);sq=[lerp(.92,.24,sstep(.05,.55,-c)) for c in cb]      # full, square inner corners: both legs meet flat at the front, nothing pinches in the middle
        x=np.array([spow(c,e_) for c,e_ in zip(cb,sq)]);y=np.array([spow(c,e_) for c,e_ in zip(sb,sq)]);dd=beta-270
        # deep soft folds that open towards the hem: two pressed-in pleats at the front, looser waves round the rest
        A=K*p.get('pleat',1)*(.0110+.0130*s)*sstep(0,.16,s);dv=((beta-90)%360);front=np.exp(-(((dv+180)%360-180)/62)**2);wv=A*(front*(1.0*np.cos(np.radians(dv*9.5)))+(1-front)*np.cos(np.radians(dv*6+30+25*s)));inner=np.array([sstep(-.2,.75,-c) for c in cb*-1]) if False else np.clip((cb+1)/.55,0,1);wv=wv*inner
        q=np.stack([cx+(a+wv)*x,cy+(b+wv)*y,np.full(n,z)],1);t=sstep(0,.075*K,cr-z);b_=ring0*np.array([1,1,0]);q[:,:2]=b_[:,:2]*(1-t)+q[:,:2]*t;q[:,2]=(ring0[:,2]-cr)*(1-t)+z;q[:,0]=np.maximum(q[:,0],(.0045+.0025*sstep(0,.03*K,cr-z))*K);legs.append(q)
    both(m,G,"fx_trouser");both(m,np.array(legs),"fx_trouser",closed=True);clean(m);V=np.array(m.v);pin=np.full(len(V),.93);pin[V[:,2]>top-.02*K]=.95;relax(m,BODY,GAP*.8,it=8,pin=pin)
    def post(V):
        low=V[:,2]<cr-dip-.003*K;s=np.sign(V[:,0]);V[low,0]=s[low]*np.maximum(abs(V[low,0]),(TH+.0015*K)*sstep(0,.030*K,cr-dip-V[low,2]))
        if p.get("hemrise") and not DONE_.get("hem"):      # the hem runs up over the instep at the front
            DONE_["hem"]=1;h=p["hem"];cy=np.interp(V[:,2],[r[0] for r in sorted(lg)],[r[2] for r in sorted(lg)]);V[:,2]+=p["hemrise"]*np.clip(1-(V[:,2]-h)/(.10*K),0,1)*sstep(.01*K,-.075*K,V[:,1]-cy)
        return V
    o,S,out=cloth(m,"Fox Trousers",TH,"fx_lining",lambda c:None,body=BODY,gap=GAP*.6,centre=(0,0,0),post=post,rings=6,folds=globals().get("PFOLD"));parts=[o]
    for C_,E in border(out,.0200*K):
        if E[:,2].max()<p["hem"]+.05*K:parts.append(tape(S,C_,.0036*K,"fx_band",n=76,closed=True,lift=.0016*K,it=0))
        else:parts.append(tape(S,C_-np.array([0,0,.002*K]),.034*K,"fx_band",n=72,closed=True,lift=.0016*K,it=0))
    return parts,S,out
# ---------------------------------------------------------------- socks and chunky lace-up shoes (wearer's left, mirrored later)
def build_shoes():
    b=p["shoe"];cx=b["cx"];z0,z1=p["sock"];LEG=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]);NC=24;ph=np.arange(NC)*360/NC;d=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);zk=[BN[k][2] for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];yk=[BN[k][1]*.7+.006*K for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];rows=[]
    for r,z in enumerate(np.linspace(z0,z1,11)):
        c=np.array([cx,np.interp(z,zk,yk),z]);e=envelope(LEG,c,d,.3*K,.04*K);sl=.0016*K*math.sin(r*1.9)*(1-r/11);rows.append(c+d*(np.minimum(e,.075*K)+.0032*K+sl)[:,None])
    x=M();x.grid(np.array(rows),"fx_sock",closed=True);sock,SK_,_=cloth(x.weld(),"sock",TH*.6,"fx_sock",lambda c:None,centre=(cx,.01*K,0),rings=1);parts=[]
    ff=[(i,*q) for i,q in enumerate(b["foot"])];nf=len(ff);NS_=28;p1=np.arange(NS_)*360/NS_;ex=2/2.15
    def foot(r,ph=p1):
        yf,zf,yb,zb,w=tab(ff,r);o=[]
        for a in ph:
            t=R(a);uu=(1-math.cos(t))/2;egg=1+.05*math.cos(t)*max(0,1-r/3.2)*(1 if math.cos(t)<.4 else 1-2.4*(math.cos(t)-.4));m_=(yf+yb)/2;h=(yb-yf)/2;o.append((cx+w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,uu**.85)+b["toe"]*max(0,1-r/3)*sstep(.42,0,uu)))
        return np.array(o)
    x=M();RW=[foot(r) for r in np.linspace(0,nf-1,10)];x.grid(np.array(RW),"fx_shoe",closed=True);x.weld();FT=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"])
    o,S,out=cloth(x,"shoe",TH,"fx_lining",lambda c:c[2]>b["foot"][-2][1]*.8 or None,centre=(cx,-.05*K,0),body=FT,gap=.0022*K,extra=[(SK_,.0012*K)],rings=2);parts.append(o)
    # padded collar
    rim_=foot(nf-1.02);parts.append(tube([q for q in rim_],.0046*K,"fx_shoe",closed=True,n=7))
    # welt + thick sole with cut lugs
    n2=80;p2=np.arange(n2)*360/n2;ol=foot(.75,p2);cy=ol[:,1].mean();Hs=b["sole"];SG=[];lug=np.array([1. if (i//2)%2 else 0. for i in range(n2)])
    zb_=-.0075*max(K,.75)
    for f,h,l in((.86,0,0),(.965,0,1),(1.005,.07,1),(1.030,.34,1),(1.048,.42,0),(1.052,.74,0),(1.040,.80,0),(1.062,.84,0),(1.062,.97,0),(1.02,1.0,0)):
        fl=f-(.045*lug if l else 0);uo=(cy-ol[:,1])/(cy-ol[:,1].min());z=zb_+h*(Hs-zb_)+b["toe"]*sstep(.55,1,uo)*(1-.35*h);SG.append(np.stack([cx+(ol[:,0]-cx)*fl,cy+(ol[:,1]-cy)*(1+(fl-1)*.55),z],1))
    x=M();x.grid(np.array(SG),lambda r,c:"fx_sole",closed=True);g=SG[0];h=n2//2;x.grid([[g[j]*(1-t)+g[(n2-j)%n2]*t for t in np.linspace(0,1,4)] for j in range(h+1)],"fx_sole");so=x.weld().obj("sole");parts.append(so)
    for e in so.data.polygons:e.use_smooth=False
    # facing with laces
    ins=lambda x_,s:(lambda q:q if q is not None else np.array([cx+x_,-.1*K,.1*K]))(S.ray(np.array([cx+x_,lerp(b["foot"][-1][0],b["foot"][2][0]*.86,s),.4*K]),(0,0,-1)));wd=b["foot"][3][4]
    Gp=[[ins(wd*lerp(.44,.36,r/8)*c,lerp(.10,.98,r/8)) for c in np.linspace(-1,1,7)] for r in range(9)];parts.append(patch(S,Gp,"fx_band",.0016*K))
    SP=merge(S,Surf.of(parts[-1]));rl=.0021*K**.8
    for i in range(4):
        s=lerp(.16,.80,i/3);w_=wd*.40
        for a_,b_ in(((-1,s),(1,s+.13)),((1,s),(-1,s+.13))):
            L=[]
            for t in np.linspace(0,1,7):
                q=ins(lerp(a_[0],b_[0],t)*w_,lerp(a_[1],b_[1],t));l,nn=SP.near(q)[:2];L.append(l+nn*(.0024*K+(.0018*K if a_[0]>0 else 0)*math.sin(math.pi*t)))
            parts.append(tube(L,rl,"fx_lace",n=5))
    k=ins(0,.12);nn=np.array([0,-.55,.83]);k=k+nn*.0060*K
    for sg in(1,-1):
        lo=[k+np.array([sg*x_,y_,z_])*K for x_,y_,z_ in((0,0,0),(.012,-.004,.009),(.026,-.006,.006),(.030,-.012,-.004),(.018,-.012,-.005),(0,0,0))];parts.append(tube(smoothline(resample(lo,14),1),rl*.95,"fx_lace",n=5))
        lo=[k+np.array([sg*x_,y_,z_])*K for x_,y_,z_ in((0,0,0),(.010,-.012,-.003),(.017,-.026,-.013),(.020,-.036,-.024))];parts.append(tube(resample(lo,7),rl*.95,"fx_lace",n=5))
    parts.append(rbox(k,(1,0,0),(0,.83,.55),nn,(.0052*K,.0042*K,.0036*K),"fx_lace",.5))
    # pull tab and tongue
    top_=foot(nf-1)[0];g=[]
    for r in range(8):
        t=r/7;row=[]
        for c in np.linspace(-1,1,9):
            e=1-.22*max(0,t-.6)/.4*abs(c)**2;row.append(np.array([cx+wd*.44*c*(1-.10*t)*(1 if t<.95 else .93),top_[1]+(.012-.030*(1-t)**1.5+.014*t+.016*c*c)*K,top_[2]+(-.018+.040*t*e)*K]))
        g.append(row)
    g=np.array(g);x=M();x.grid(g,"fx_shoe");x.grid(g[:,::-1]+np.array([0,.0050*K,0]),"fx_shoe");x.grid([g[-1],g[-1]+np.array([0,.0050*K,0])],"fx_shoe")
    for c in(0,-1):x.grid([g[:,c],g[:,c]+np.array([0,.0050*K,0])],"fx_shoe")
    parts.append(x.weld(1e-6).obj("tongue"))
    return sock,parts,S,SK_
# ---------------------------------------------------------------- long pendant
def build_pendant(TS):
    n_=p["neck"];nt=tuple(n_[k] for k in("a","yf","yb","zf","zs","zb"));zp=p["pend"];h=lambda x,z:TS.ray((x,-1,z),(0,1,0));C=[]
    for ph in np.linspace(180,62,12):
        q=rim(nt,ph);d=ring(1,-1,1,ph);d/=np.linalg.norm(d);C.append(np.array([q[0]+d[0]*.019*K,q[1]+d[1]*.019*K,q[2]-.004*K]))
    e=C[-1]
    for t in np.linspace(.12,1,14):
        x=e[0]*(1-t)**1.25;z=lerp(e[2],zp,t);q=h(x,z);C.append(q if q is not None else C[-1]+np.array([0,0,-.01*K]))
    C=smoothline(resample(C,44),3);L=[]
    for q in C:l,nn=TS.near(q)[:2];L.append(l+nn*.0026*K)
    L=smoothline(np.array(L),2);L[0,0]=0;L[-1,0]=0;A_=np.vstack([L[::-1]*MIR,L[1:]]) if False else np.vstack([L[::-1]*MIR,L[1:]]);A_=np.vstack([(L*MIR)[::-1],L[1:]])
    parts=[tube(A_,.0011*max(K,.75),"fx_silver",n=5)];e=L[-1];nn=TS.near(e)[1];up=np.array([0,0,1.]);up-=nn*(up@nn);up/=np.linalg.norm(up);X=np.cross(up,nn);c=e+nn*.0028*K-up*.020*K
    k_=max(K,.75);c=e+nn*.0030*K-up*.0135*k_;hx_=[(16*math.sin(a)**3,13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)) for a in np.arange(28)*2*math.pi/28]      # small puffed heart
    hr=lambda f,h:[c+(X*x_*f+up*y_*f)*.00078*k_+nn*h*k_ for x_,y_ in hx_];hm=M();hm.grid(np.array([hr(.05,-.0022),hr(.7,-.0022),hr(1.,-.0006),hr(1.,.0008),hr(.8,.0026),hr(.45,.0036),hr(.05,.0038)]),"fx_silver",closed=True);parts.append(hm.weld().obj("heart"));parts.append(tube([e+nn*.003*K+up*.0030*K*math.cos(a)+X*.0030*K*math.sin(a) for a in np.arange(10)*2*math.pi/10],.0009*max(K,.75),"fx_silver",closed=True,n=5))
    return join("Fox Pendant",parts)

wsrc=lambda o:(np.array([v.co for v in o.data.vertices]),[tuple(q.vertices) for q in o.data.polygons],[{o.vertex_groups[g.group].name:g.weight for g in v.groups} for v in o.data.vertices])
ENV=lambda k,d:float(os.environ.get(k,d))
def skirt(q,R_):
    """weights like the game's coats: hip at the waist, skirt bones below it"""
    x,y,z=q;a,yf,yb=tab(R_,z);an=math.degrees(math.atan2(abs(x)/a,-(y-(yf+yb)/2)/((yb-yf)/2)));f=sstep(94,54,an) if an<94 else 0.;b=sstep(98,138,an);s_=max(0.,1-f-b);w0=p["waist"]
    kt=.030*K;k=sstep(w0+kt,w0-(ENV("KF",.24 if who=="lalafell" else .165) if y<0 else .15)*K,z) if z<w0+kt else 0.;o={"j_kosi":1-k};L=sstep(-.02*K,.02*K,x)
    for n,w in(("f",f),("s",s_),("b",b)):
        zb,zc=BN[f"j_sk_{n}_b_l"][2],BN[f"j_sk_{n}_c_l"][2];r=min(.07*K,(zb-zc)*.55);u=sstep(zb+r,zb-r,z);v=sstep(zc+r,zc-r,z)
        for c,t in(("a",1-u),("b",u*(1-v)),("c",u*v)):
            for sd,h in(("_l",L),("_r",1-L)):
                g=k*w*t*h
                if g>1e-3:o[f"j_sk_{n}_{c}{sd}"]=o.get(f"j_sk_{n}_{c}{sd}",0)+g
    return o
ARMT=BVHTree.FromPolygons([tuple(x) for x in ARM.P],ARM.F)
def armw(q):
    l,_,i,_=ARMT.find_nearest(Vector(q));f=ARM.F[i];w=bary(sV[list(f)],np.array(l));d={}
    for k,x in zip(f,w):
        for b,y in sW[k].items():d[b]=d.get(b,0)+x*y
    return d
def nearw(T_,F_,src,q):
    """weights of a finished piece at the point nearest to q"""
    l,_,i,_=T_.find_nearest(Vector(q));f=F_[i];w=bary(src[0][list(f)],np.array(l));d={}
    for k,x in zip(f,w):
        for b,y in src[2][k].items():d[b]=d.get(b,0)+x*y
    return d
def rho(q,R_):
    a,yf,yb=tab(R_,q[2]);return (abs(q[0])/a)**(2/SE)+(abs(q[1]-(yf+yb)/2)/((yb-yf)/2))**(2/SE)
def mix(o,d,k):
    for b,x in d.items():o[b]=o.get(b,0)+x*k
    return o
def tagger(o):
    """sleeve or body panel: read from the sleeve material the pattern was built with"""
    from mathutils.kdtree import KDTree
    me=o.data;P_=[];S_=[]
    for q in me.polygons:
        n=me.materials[q.material_index].name
        if n.endswith("lining") or n.endswith("shirt2") or n.endswith("white2"):continue
        for i in q.vertices:P_.append(me.vertices[i].co);S_.append(n.endswith("_s"))
    kd=KDTree(len(P_));[kd.insert(c,i) for i,c in enumerate(P_)];kd.balance();return lambda q:S_[kd.find(Vector(q))[1]]
def jacket_fn(R_,fore,lag,tsrc,psrc,tag):
    """chest and back move exactly like the tee below, the skirt part mostly like the trousers below it, the rest hangs on the game's skirt bones"""
    tF=[f for f in tsrc[1] if max(rho(tsrc[0][i],p["tee"]) for i in f)<1.4 or min(tsrc[0][i][2] for i in f)>p["arm"]];TT=BVHTree.FromPolygons([tuple(x) for x in tsrc[0]],tF);PT=BVHTree.FromPolygons([tuple(x) for x in psrc[0]],psrc[1])
    th0=ENV("TH",p.get("ride_haori",p["ride"][0])) if R_ is p["haori"]["rows"] else ENV("TS",p["ride"][0])
    def fn(q,d):
        q=np.array(q);sg=1 if q[0]>=0 else -1;m=q*np.array([sg,1,1]);r,t=sleeve_t(m);slv=tag(q);torso=not slv and q[2]<p["arm"];wt=p["waist"]
        d=nearw(TT,tF,tsrc,q)
        if not slv and q[2]<p["arm"]:          # below the armpit the panel never follows the arm
            c=sum(x for b,x in d.items() if any(k in b for k in ARMB));k=sstep(p["arm"],p["arm"]-.085*K,q[2]);d={b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in d.items()};d["j_sebo_b"]=d.get("j_sebo_b",0)+c*k
        if torso:
            h=sstep(wt+ENV('HA',0. if who=='lalafell' else .035)*K,wt-ENV('HB',.13 if who=='lalafell' else .03)*K,q[2])
            if h>0:
                an=math.degrees(math.atan2(abs(q[0])/tab(R_,q[2])[0],-q[1]/.17/K));r0,r1=ENV("R0",p["ride"][3]),ENV("R1",p["ride"][4]);th=th0*sstep(wt-r0*K,wt-r1*K,q[2])*sstep(125,88,an)*sstep(ENV('FA',.010)*K,ENV('FB',.045)*K,abs(q[0]));o={};lp=ENV("LP",p.get("lap",0));mix(o,skirt(q,R_),1-th);mix(o,{"j_asi_a"+("_l" if sg>0 else "_r"):1},th*(1-lp));mix(o,nearw(PT,psrc[1],psrc,q),th*lp)
                d=mix({b:x*(1-h) for b,x in d.items()},o,h)
            return d
        w=sstep(.10,.24,t)*sstep(p["tip"][0]*.98,p["tip"][0]*1.12,m[0])
        if slv:w=max(w,sstep(p["arm"]+.01*K,p["arm"]-.07*K,q[2])*sstep(.13,.30,t))
        if not slv:w*=sstep(p["arm"]-.02*K,p["arm"]+.05*K,q[2])
        if w>0:
            c=cen(t);u=m-c;n=np.linalg.norm(u);a=armw(c+u/max(n,1e-6)*.045*K)
            if sg<0:a={(b[:-2]+{"_l":"_r","_r":"_l"}[b[-2:]] if b[-2:] in("_l","_r") else b):x for b,x in a.items()}
            sd="_l" if sg>0 else "_r";o={}
            for b,x in a.items():
                if any(k in b for k in("ude_b","hhiji","te_","hte")):mix(o,{b:fore,"j_ude_a"+sd:1-fore},x)
                else:mix(o,{b:1},x)
            lo=lag*sstep(.02*K,-.09*K,float(u@v_));o={b:x*(1-lo) for b,x in o.items()};mix(o,{"j_sebo_c":.6,"j_sebo_b":.4},lo);d=mix({b:x*(1-w) for b,x in d.items()},o,w)
        return d
    return fn
def tee_fn(q,d):
    if rho(q,p["tee"])<1.45 and q[2]<p["arm"]:      # side panels stay with the chest when the arm moves
        c=sum(x for b,x in d.items() if any(k in b for k in ARMB));k=sstep(p["arm"]-.01*K,p["arm"]-.10*K,q[2]);d={b:(x*(1-k) if any(z in b for z in ARMB) else x) for b,x in d.items()};d["j_sebo_c"]=d.get("j_sebo_c",0)+c*k*.5;d["j_sebo_b"]=d.get("j_sebo_b",0)+c*k*.5
    o={b:x for b,x in d.items() if "asi" not in b};a=1-sum(o.values());o["j_kosi"]=o.get("j_kosi",0)+max(a,0);return o
def pants_fn(q,d):
    """hip to thigh from the body; the wide leg bends gently over a long stretch around the knee"""
    q=np.array(q);sd="_l" if q[0]>0 else "_r";leg_=sum(x for b,x in d.items() if "asi" in b);cr=p["crotch"];z=q[2]
    g=sstep(p["waist"]-.03*K,cr-.03*K,z+(.05*K*sstep(-.02*K,.09*K,q[1])));g=min(1,.5*g+.5*max(g,leg_)) if z>cr else 1.
    gs=p.get('gs',0)
    if z>cr-.02*K-gs*K:g=g*(1-ENV("PG",p["ride"][2])*sstep(cr-gs*K,cr+.12*K,z)*sstep(.05*K,-.03*K,q[1]))
    kz=JB[2]+ENV('KS',0.)*K*sstep(0,.09*K,q[1]);kn=sstep(kz+ENV("KA",.075)*K,kz-ENV("KB",.095)*K,z)*ENV("KN",p["knee"]);L=lerp(sstep(-.045*K,.045*K,q[0]),float(q[0]>0),sstep(cr-.01*K,cr-.17*K,z));o={"j_kosi":1-g}
    for s_,h in(("_l",L),("_r",1-L)):
        if h>0:o["j_asi_a"+s_]=g*h*(1-kn);cs=lerp(.5,ENV("CS",1.),sstep(JB[2]+.01*K,p["sock"][1]+.02*K,z));o["j_asi_b"+s_]=g*h*kn*(1-cs);o["j_asi_c"+s_]=g*h*kn*cs      # at the hem the leg moves exactly with the calf and sock
    return o
JB=BN["j_asi_b_l"]
def rigid(o,b):setw(o,[{b:1.}]*len(o.data.vertices))
def mirror(o):
    r=o.copy();r.data=o.data.copy();bpy.context.scene.collection.objects.link(r);r.data.transform(Matrix.Scale(-1,4,(1,0,0)));r.data.flip_normals();return r
def nopair(o):
    a=o.data.attributes.get('pair')
    if a:o.data.attributes.remove(a)
    return o
def finish(name,parts,fn,it):
    """main cloth gets transferred weights, everything sewn on follows the cloth exactly"""
    weights(parts[0],cV,cF,cW,fn,it=it);src=wsrc(parts[0])
    for q in parts:nopair(q)
    for q in parts[1:]:
        f=src[1]
        if q.name.startswith("roll"):tg=tagger(parts[0]);ok=np.array([sleeve_t(v*np.array([np.sign(v[0]) or 1,1,1]))[1]>.42 and tg(v) for v in src[0]]);f=[g for g in f if ok[list(g)].all()]
        if q.name[:3] in("slv","bod"):      # sleeve trims follow only the sleeve, body trims only the body
            tg=tagger(parts[0]);tv=[bool(tg(v)) for v in src[0]];f=[g for g in src[1] if (all(tv[i] for i in g) if q.name[:3]=="slv" else not any(tv[i] for i in g))]
        weights(q,src[0],f,src[2],None,it=0)
    return join(name,parts)
