"""blender -b scene_<who>.blend -P build.py -- <who> : Winter Prince shape model -> ../Winter Prince - <Who>.blend"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from wlib import *;from wparams import P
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
def cut(C,E,keep):
    """longest run of a closed chain where keep(edge point) holds"""
    k=np.array([keep(e) for e in E]);n=len(k)
    if k.all():return C,True
    s=[i for i in range(n) if k[i] and not k[i-1]];best=[]
    for i in s:
        r=[]
        while k[i%n] and len(r)<n:r.append(i%n);i+=1
        if len(r)>len(best):best=r
    return C[best],False
# ---------------------------------------------------------------- trousers
def build_pants():
    MM=20;GU=6;m=M();rows=7;G=[]
    for r in range(rows+1):
        z=lerp(p["waistpants"],p["crotch"],r/rows);a,yf,yb=tab(p["hips"],z);G.append([(*ring(a,yf,yb,180*j/MM),z) for j in range(MM+1)])
    G=np.array(G);front,back=G[-1][0],G[-1][-1];dip=.012*K;g=[(0,lerp(back[1],front[1],k/GU),p["crotch"]-dip*math.sin(math.pi*k/GU)) for k in range(1,GU)];ring0=np.vstack([G[-1],g]);b0,b1=52,308;beta=np.array([lerp(b0,b1,j/MM) for j in range(MM+1)]+[lerp(b1,360+b0,k/GU) for k in range(1,GU)]);dirs=np.stack([-np.cos(np.radians(beta)),-np.sin(np.radians(beta)),0*beta],1)
    zs=np.linspace(p["crotch"],p["pants_end"],10);leg_=[ring0]
    ys=[BN["j_asi_a_l"],BN["j_asi_b_l"],BN["j_asi_c_l"],BN["j_asi_d_l"]];zk=[q[2] for q in ys][::-1];yk=[q[1] for q in ys][::-1]
    for i,z in enumerate(zs[1:],1):
        zz=min(z,p["crotch"]-.035*K);c=np.array([p["leg_cx"],np.interp(z,zk,yk),zz]);r=envelope(LEGL,c,dirs,.4*K,.08*K);r=.7*r+.3*np.mean([np.roll(r,k) for k in range(-3,4)],0)+GAP*1.05;q=c+dirs*r[:,None];q[:,2]=z;t=sstep(0,p["crotch"]*.0+.11*K,p["crotch"]-z);q=ring0*np.array([1,1,0])*(1-t)+q*np.array([1,1,0])*t+np.array([0,0,1])*((ring0[:,2]-p["crotch"])*(1-t)+z)[:,None];q[:,0]=np.maximum(q[:,0],.004*K);leg_.append(q)
    both(m,G,"wp_trouser");both(m,np.array(leg_),"wp_trouser",closed=True);clean(m);V=np.array(m.v);pin=np.full(len(V),.55);pin[V[:,2]>p["waistpants"]-.02*K]=.9;x0=V[:,0].copy();relax(m,LEGS,GAP*.8,it=10,pin=pin)
    def post(V):
        low=V[:,2]<p["crotch"]-dip-.003*K;s=np.sign(V[:,0]);V[low,0]=s[low]*np.maximum(abs(V[low,0]),(TH+.0015*K)*sstep(0,.030*K,p["crotch"]-dip-V[low,2]));return V
    o,S,out=cloth(m,"Prince Trousers",TH*.7,"wp_trouser",lambda c:None,body=LEGS,gap=GAP*.6,centre=(0,0,0),post=post,rings=1);return o,S,out
# ---------------------------------------------------------------- coat
NF,NS,UR,nk=10,6,7,7
def build_coat(SP):
    a0,a1=p["arm_phi"];ph0=np.array([lerp(0,a0,j/NF) for j in range(NF+1)]+[lerp(a0,a1,j/NS) for j in range(1,NS)]+[lerp(a1,180,j/NF) for j in range(NF+1)]);rows=7;m=M();G=[]
    for r in range(rows+1):
        z=lerp(p["waist"],p["arm"],r/rows);a,yf,yb=tab(p["coat"],z);row=[]
        for j,ph in enumerate(ph0):
            x,y=ring(a,yf,yb,ph);side=max(0,1-abs(j-(NF+NS/2))/(NS/2+1));row.append((x,y,z-p["armdip"]*side*(r/rows)**4))
        G.append(row)
    G=np.array(G);n_=p["neck"];nt=tuple(n_[k] for k in("a","yf","yb","zf","zs","zb"));tip=np.array(p["tip"]);NP=[90*j/nk for j in range(2*nk+1)];TF=[rim(nt,NP[j]) for j in range(nk+1)];TB=[rim(nt,NP[nk+j]) for j in range(nk+1)];s0=TF[nk]
    seam=[s0+(tip-s0)*((j-nk)/(NF-nk))+np.array([0,0,.007*K*math.sin(math.pi*(j-nk)/(NF-nk))]) for j in range(nk,NF+1)];top_f=TF[:nk]+seam;top_b=seam[::-1]+TB[1:]
    def panel(B,T,front):
        g=[]
        for r in range(UR+1):
            t=r/UR;row=[]
            for j in range(NF+1):
                b,e=B[j],T[j];h=e[2]-b[2];tb=np.array([0,0,h]);ar=(j if front else NF-j)/NF;te=np.array([0,(.10 if front else -.10)*(h/.15)*lerp(.6,1.25,ar),.35*h*(1-ar*.75)]);q=(2*t**3-3*t**2+1)*b+(t**3-2*t**2+t)*tb+(-2*t**3+3*t**2)*e+(t**3-t**2)*te;row.append(q)
            g.append(row)
        return np.array(g)
    pf=panel(G[-1][:NF+1],top_f,True);pb=panel(G[-1][NF+NS:],top_b,False)
    both(m,G,"wp_white");both(m,pf,"wp_white");both(m,pb,"wp_white")
    # skirt
    RS=9;S_=[G[0]];(f0,f1),(v0,v1)=p["front_open"],p["vent_open"];H=p["waist"]-p["hem"]
    for r in range(1,RS+1):
        t=(r/(RS-1))*(1-.030*K**0/H*1.0*K) if r<RS else 1.;z=p["waist"]-H*t;a,yf,yb=tab(p["skirt"],z);pf_=f0*sstep(0,.12,t)+(f1-f0)*t**1.6;pb_=(v0+(v1-v0)*t)*sstep(-.001,.045*K,p["vent"]-z) if z<p["vent"] else 0.;row=[]
        for ph in ph0:
            q=pf_+(180-pf_-pb_)*ph/180;x,y=ring(a,yf,yb,q);cy=(yf+yb)/2;w=K*t**1.2*sstep(8,34,ph)*(.0135*math.cos(2*math.pi*(ph-14)/38)+.0060*math.cos(2*math.pi*(ph+5)/61));d=np.array([x,y-cy]);d/=max(np.linalg.norm(d),1e-9);row.append((x+d[0]*w,y+d[1]*w,z+.030*K*t**2*sstep(75,0,ph)))   # hem rises a little towards the front opening
        S_.append(row)
    S_=np.array(S_);nc=len(ph0)-1;both(m,S_,lambda r,c:"wp_ice" if r>=1 and (c==0 or r==RS-1 or (c==nc-1 and r>=2)) else "wp_white")
    # collar, open in a small V at the throat
    C=[]
    for r in range(6):
        s=r/5;t=tab(p["collar"],s);op=34*s**.8;C.append([rim(t,op+(180-op)*ph/180) if s else rim(nt,ph) for ph in NP])
    C=np.array(C);C[0,:nk+1]=TF;C[0,nk:]=TB;both(m,C,"wp_white")
    # sleeves
    loop=[G[-1][NF+j] for j in range(NS+1)]+[pb[r][0] for r in range(1,UR+1)]+[pf[r][NF] for r in range(UR-1,0,-1)];loop=np.array(loop);sh,el,wr=BN["j_ude_a_l"],BN["j_ude_b_l"],BN["j_te_l"];L1=np.linalg.norm(el-sh);L=L1+np.linalg.norm(wr-el);ax=(wr-sh)/np.linalg.norm(wr-sh);u=np.array([0,1.,0]);u-=ax*(u@ax);u/=np.linalg.norm(u);v=np.cross(ax,u);cen=lambda t:lerp(sh,el,t*L/L1) if t*L<L1 else lerp(el,wr,(t*L-L1)/(L-L1))
    N=len(loop);d0=loop-loop.mean(0);an=np.unwrap(np.arctan2(d0@v,d0@u));sg=np.sign(an[-1]-an[0]);ev=an[0]+sg*np.arange(N)*2*math.pi/N;ev+=np.mean(an-ev);SR=10;sl=[loop];T0=.20
    for r in range(1,SR+1):
        t=lerp(T0,p["sleeve_end"],(r-1)/(SR-1));w=sstep(0,.45,(t-T0)/(1-T0));ang=an*(1-w)+ev*w;di=np.cos(ang)[:,None]*u+np.sin(ang)[:,None]*v;c=cen(t);e=envelope(ARM,c,di,.3*K,.05*K);e=.55*e+.45*np.mean([np.roll(e,k) for k in range(-6,7)],0)+GAP*(1.5+1.2*math.exp(-((t-.5)/.10)**2));sl.append(c+di*e[:,None])
    both(m,np.array(sl),"wp_white",closed=True);clean(m);V=np.array(m.v)
    pin=np.full(len(V),.45);pin[V[:,2]<p["waist"]+.03*K]=.9;pin[V[:,2]<p["waist"]-.03*K]=1;rad=np.hypot(V[:,0],V[:,1]);col=(V[:,2]>n_["zf"]-.004*K)&(rad<n_["a"]*1.28);pin[col]=1
    relax(m,BODY,GAP,it=22,pin=pin)
    def keep(c):
        if c[2]<p["waist"]-.004*K and abs(c[0])<p["skirt"][-1][1]*1.15:return True
        if c[2]>n_["zf"] and math.hypot(c[0],c[1])<n_["a"]*1.30:return True
        return None
    o,S,out=cloth(m,"coat",TH,"wp_lining",keep,body=BODY,gap=GAP*.8,extra=[(SP,.0055*K)],rings=2);parts=[];ocl=out
    # silver edging on every open edge
    zc=n_["zf"]-.02*K
    F_,mt,V_=ocl["F"],ocl["m"],ocl["V"];e2={}
    for f,mm in zip(F_,mt):
        for a,b in zip(f,f[1:]+f[:1]):e2.setdefault((min(a,b),max(a,b)),set()).add(mm)
    nb={}
    for (a,b),q in e2.items():
        if len(q)==2:nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
    seen=set()
    for st in sorted(nb,key=lambda v:len(nb[v])):
        if st in seen:continue
        path=[st];seen.add(st)
        while True:
            nx=[x for x in nb[path[-1]] if x not in seen]
            if not nx:break
            path.append(nx[0]);seen.add(nx[0])
        if len(path)>8:parts.append(tape(S,V_[path],.0040*K,"wp_silver",n=70,lift=.0010*K+.0002,it=0))
    # lapels: ice blue facings from the collar to the waist
    zt=n_["zf"]-.006*K;zb_=p["waist"]+.075*K;ot=[(0,.060),(.18,.082),(.36,.090),(.60,.066),(.85,.033),(1,.0165)]
    front=lambda x,z:(lambda h:h if h is not None else np.array([x,-.1*K,z]))(S.ray((x,-1,z),(0,1,0)));hx=p["coat"][-1][1]/.190
    for sg in(1,-1):
        Gp=[[front(sg*lerp(.0135*K,tab(ot,r/16)[0]*hx,c/6),lerp(zt,zb_,r/16)+.030*K*(c/6)*(1-r/16)) for c in range(7)] for r in range(17)];pa=patch(S,Gp,"wp_ice",.0032*K);parts.append(pa)
    # placket + snowflake buttons
    zb2=p["waist"]+.012*K;Gp=[[front(x*K,lerp(zt-.010*K,zb2,r/20)) for x in(-.0125,-.006,0,.006,.0125)] for r in range(21)];pa=patch(S,Gp,"wp_white",.0040*K);parts.append(pa);Sp=Surf.of(pa)
    dark="wp_ice_dark"
    for i in range(3):          # toggles on cord loops
        z=lerp(p["fur"]["clasp"][0]-.085*K,p["waist"]+.075*K,i/2);xs=np.linspace(-.036,.036,9);L_=[front(x*K,z+.0025*K*math.sin(x*90)) for x in xs]
        for dz in(-.0045,.0045):parts.append(tube([np.array(q)+np.array([0,-(.0050+.0022*(abs(x)<.02))*K,dz*K*(1-abs(x/.036)**4)]) for q,x in zip(L_,xs)],.0016*K,"wp_ice",n=5))
        q=np.array(front(.0,z));parts.append(tube([q+np.array([x*K,-.0125*K,.10*x*K]) for x in(-.019,-.012,0,.012,.019)],.0058*K,dark,n=7))
    # soft sash with a knot at the side
    lim=p["coat"][0][1]*1.35;ST=Surf(S.P,[f for f in S.F if max(abs(S.P[i][0]) for i in f)<lim]);NA=72;NR=9;g=[];xk=.52*p["coat"][0][1];h=ST.ray((xk,-1,p["waist"]+.010*K),(0,1,0));AK=math.atan2(h[0],-h[1]);zw=p["waist"]+.010*K
    for r in range(NR):
        vv=r/(NR-1)*2-1;row=[]
        for i in range(NA):
            a=2*math.pi*i/NA;d=np.array([math.sin(a),-math.cos(a),0]);da=abs((a-AK+math.pi)%(2*math.pi)-math.pi);gt=math.exp(-(da/.20)**2);z=zw+vv*(.0235+.003*math.sin(2*a+1))*(1-.42*gt)*K-.0065*K*math.sin(a+.7)*(1-gt);o_=np.array([0,0,z]);h=ST.ray(o_+d*.6,-d);h=(h-o_)@d if h is not None else np.nan
            row.append((o_,d,h))
        e=np.array([q[2] for q in row]);k_=np.isnan(e);e[k_]=np.interp(np.nonzero(k_)[0],np.nonzero(~k_)[0],e[~k_]);e=np.maximum(e,np.convolve(np.r_[e[-2:],e,e[:2]],np.ones(5)/5,"valid"))
        g.append([o_+d*(x_+(.0004+.0085*(1-vv*vv)**.6+(.0020+.0022*math.exp(-(abs((2*math.pi*i/NA-AK+math.pi)%(2*math.pi)-math.pi)/.42)**2))*math.sin(7.5*vv+1.1*math.sin(2*math.pi*i/NA*2))*(1-vv*vv))*K) for i,((o_,d,_),x_) in enumerate(zip(row,e))])
    x=M();x.grid(np.array(g),"wp_ice",closed=True);sash=x.weld().obj("sash");parts.append(sash);SB=Surf.of(sash);kn=SB.ray((xk,-1,zw),(0,1,0));nk_=SB.near(kn)[1];nk_=np.array([nk_[0],nk_[1],0]);nk_/=np.linalg.norm(nk_);tk=np.array([-nk_[1],nk_[0],0]);tk=-tk if tk[0]<0 else tk;up=np.array([0,0,1.])
    def strand(P_,w_,h_,name,closed=False,n=12):
        """flat folded band along P_: w_ half width, h_ half thickness, two soft creases on top"""
        P_=np.array(P_);T_=(np.roll(P_,-1,0)-np.roll(P_,1,0)) if closed else np.gradient(P_,axis=0);T_/=np.linalg.norm(T_,axis=1,keepdims=True);c0=kn-nk_*.004*K;g=[]
        for q,t_ in zip(P_,T_):
            o_=q-c0;o_-=t_*(o_@t_);o_/=max(np.linalg.norm(o_),1e-9);b_=np.cross(t_,o_);g.append([q+b_*w_*math.cos(a)+o_*h_*math.sin(a)*(1+(.30*math.cos(5*a-.5*math.pi) if math.sin(a)>0 else 0)) for a in np.arange(n)*2*math.pi/n])
        if closed:g.append(g[0])
        y=M();y.grid(np.array(g),"wp_ice",closed=True);y.weld();return y.obj(name)
    E_=lambda a,ry,rz,tl:kn+nk_*(ry*math.cos(a)-.004*K)+(up*math.cos(tl)+tk*math.sin(tl))*rz*math.sin(a)
    parts.append(strand([E_(a,.0150*K,.0225*K,.30) for a in np.arange(18)*2*math.pi/18],.0115*K,.0052*K,"knot wrap",True))
    parts.append(strand([kn+tk*x*K+up*z*K+nk_*y*K for x,y,z in((-.036,-.002,.010),(-.026,.004,.010),(-.015,.008,.007),(-.004,.010,.002),(.008,.0095,-.004),(.019,.006,-.009),(.029,-.001,-.012))],.0095*K,.0048*K,"knot cross"))
    for dx,ln_,w0,w1 in((-.006,.175,.011,.024),(.020,.125,.010,.021)):
        Gp=[];
        for r in range(15):
            t=r/14;z=zw-.010*K-ln_*K*t;xc=xk+(dx*t**.7+.010*t)*K*1.5;w=lerp(w0,w1,t**.7)*K;Gp.append([front(xc+c*w,z-.006*K*c*t)+np.array([0,-(.0085+.0045*(dx<.01)*1+.0030*math.cos(c*4.2+t*2)*sstep(0,.3,t)+.010*(1-sstep(0,.16,t)))*K,0]) for c in np.linspace(-1,1,7)])
        Gp=np.array(Gp);Gp[:,:,1]=smoothline(Gp[:,:,1],2);x=M();x.grid(Gp,"wp_ice");x.grid(Gp[:,::-1]+np.array([0,.0016*K,0]),"wp_ice");parts.append(x.obj("tail",orient=False));parts[-1]["xk"]=xk
    # turned-back cuffs
    cS=pick_side(S);cu=[];t0,t1=p["cuff"];NC=20;cr=6;ang=np.arange(NC)*2*math.pi/NC
    out_dir=np.cross(ax,np.array([0,1.,0]));out_dir*=np.sign(out_dir[2]);po=math.atan2(out_dir@v,out_dir@u)
    rows_=[]
    for r in range(cr+1):
        s=r/cr;row=[]
        for a in ang:
            pk=max(0,math.cos(a-po))**3;t=lerp(t1+.012,t0-.012*pk,s);d=math.cos(a)*u+math.sin(a)*v;row.append((t,d,s))
        e=envelope(cS,cen(np.mean([q[0] for q in row])),np.array([q[1] for q in row]),.3*K,.05*K);e=.5*e+.5*e.mean()
        rows_.append([cen(t)+d*(e[i]+(.0050+.0032*s+.0030*math.sin(math.pi*s))*K) for i,(t,d,s) in enumerate(row)])
    rows_=np.array(rows_);cm=M();both(cm,rows_,"wp_ice",closed=True);cm.weld();cen_=None
    q=cloth_side(cm,"cuffs",TH,"wp_white",cS)
    return o,S,out,parts,q,(cen,u,v,ax)
def pick_side(S):
    """the wearer's left sleeve of a mirrored surface"""
    a,b=BN["j_ude_b_l"],BN["j_te_l"];e=b-a;L=e@e;t=(S.P-a)@e/L;d=np.linalg.norm(S.P-(a+np.clip(t,-.8,1.2)[:,None]*e),axis=1);ok=(d<.105*K)&(t>-.75)&(S.P[:,0]>p["coat"][-1][1]*.9);return Surf(S.P,[f for f in S.F if ok[list(f)].all()])
def cloth_side(cm,name,th,lin,cS):
    res=[]
    V=np.array(cm.v)
    for sg in(1,-1):
        k=[i for i,f in enumerate(cm.f) if V[f[0]][0]*sg>0];x=M();x.v=cm.v;x.f=[cm.f[i] for i in k];x.m=[cm.m[i] for i in k];x.weld();c=np.array(x.v).mean(0);o_=x.obj("t");me=o_.data;ce=np.array([q.center for q in me.polygons]);no=np.array([q.normal for q in me.polygons]);bpy.data.objects.remove(o_)
        axl=(BN["j_te_l"]-BN["j_ude_b_l"])*np.array([sg,1,1]);axl/=np.linalg.norm(axl);d=ce-c;d-=(d@axl)[:,None]*axl
        o,S,out=cloth_ax(x,name,th,lin,axl,c);res.append((o,S,out))
    return res
def cloth_ax(x,name,th,lin,ax,c):
    """cloth() for a tube that does not stand upright: turn it upright, build, turn it back"""
    q=Vector(ax).rotation_difference(Vector((0,0,1))).to_matrix();Q=np.array(q);x.v=[tuple(Q@(np.array(v)-c)) for v in x.v];o,S,out=cloth(x,name,th,lin,lambda c:True);o.data.transform(Matrix.Translation(Vector(c))@q.transposed().to_4x4());B=lambda P_:(P_@Q)+c;return o,Surf(B(S.P),S.F),dict(V=B(np.array(out["V"])),F=out["F"],m=out["m"])
# ---------------------------------------------------------------- gloves: the hand's own shape, smoothed and lifted
def build_gloves():
    el,wr=BN["j_ude_b_l"],BN["j_te_l"];ax=(wr-el)/np.linalg.norm(wr-el);L=np.linalg.norm(wr-el);res=M();s=(sV*np.array([1,1,1])-el)@ax/L;ok=(sV[:,0]>0)&(arm>.6)&(s>.74);F=[f for f in sF if ok[list(f)].all()];m=M();m.v=sV;m.f=F;m.m=["wp_glove"]*len(F);m.weld();HB=Surf(sV,[f for f in sF if sV[f[0]][0]>0 and arm[list(f)].min()>.5]);relax(m,HB,p["glove"],it=5,lam=.35);V=np.array(m.v);res.add(V,m.f,"wp_glove");res.add(V*MIR,[f[::-1] for f in m.f],"wp_glove");o=res.obj("Prince Gloves");return o
# ---------------------------------------------------------------- boots
def build_boots(SP):
    b=p["boot"];NC=24;ex=2/2.1;ph=np.arange(NC)*360/NC;m=M();rows=[]
    ff=[(i,*q) for i,q in enumerate(b["foot"])];nf=len(ff)
    arch=lambda u:sstep(.44,.55,u)*sstep(.78,.71,u)
    def foot(r,ph=ph):
        yf,zf,yb,zb,w=tab(ff,r);o=[]
        for d in ph:
            t=R(d);uu=(1-math.cos(t))/2;egg=1+.055*math.cos(t)*max(0,1-r/3.2)*(1 if math.cos(t)<.4 else 1-2.4*(math.cos(t)-.4));m_=(yf+yb)/2;h=(yb-yf)/2;o.append((b["cx"]+w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,uu**.85)+b["toe"]*max(0,1-r/3)*sstep(.42,0,uu)+.010*K*max(0,1-r/1.6)*arch(uu)))
        return np.array(o)
    for r in np.linspace(0,nf-1,8):rows.append(foot(r))
    zl=b["foot"][-1][1];zt=b["top"];NZ=7;PS=Surf(SP.P,[f for f in SP.F if min(SP.P[i][0] for i in f)>0]);zk=[BN[k][2] for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];yk=[BN[k][1]*.7+.006*K for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];dirs=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);last=rows[-1]
    top=[]
    for r in range(1,NZ+1):
        s=r/NZ;z=lerp(zl,zt,s);c=np.array([b["cx"],np.interp(z,zk,yk),z]);e1=envelope(PS,c,dirs,.3*K,0);e2=envelope(LEGL,c,dirs,.3*K,.04*K);e=np.maximum(np.nan_to_num(e1),e2);e=.45*e+.55*np.mean([np.roll(e,k) for k in range(-7,8)],0)+(.0075+.0045*s**3)*K;q=c+dirs*e[:,None];w=sstep(0,.30,s);q=q*w+(last+np.array([0,0,z-zl]))*(1-w);q[:,2]=z+b["peak"]*s**2*((1+np.cos(np.radians(ph)))/2)**1.5;rows.append(q)
    RW=np.array(rows);a_=7
    for _ in range(3):
        Q_=RW.copy();Q_[a_+1:-1,:,:2]=.3*RW[a_:-2,:,:2]+.4*RW[a_+1:-1,:,:2]+.3*RW[a_+2:,:,:2];RW=Q_
    m.grid(RW,"wp_boot",closed=True);m.weld();FT=pick(lambda f:sV[f[0]][0]>0 and min(sV[i][2] for i in f)>.085*K and max(sV[i][2] for i in f)<p["crotch"])
    o,S,out=cloth(m,"boot",TH,"wp_lining",lambda c:c[2]>zt-.02*K or None,extra=[(PS,.003*K)],centre=(b["cx"],.01*K,0),rings=1);parts=[o]
    # sole with a low heel
    NS_=56;p2=np.arange(NS_)*360/NS_;ol=foot(.55,p2);cy=ol[:,1].mean();uo=(1-np.cos(np.radians(p2)))/2;cx=b["cx"];SG=[]
    for f,z in((.90,-.0065),(.985,-.0065),(1.045,.000),(1.06,.0095),(1.02,.0145)):SG.append(np.stack([cx+(ol[:,0]-cx)*f,cy+(ol[:,1]-cy)*(1+(f-1)*.5),z*max(K,.75)+b["toe"]*sstep(.30,1,(cy-ol[:,1])/(cy-ol[:,1].min()))*.9+K*np.where(z<.005,.0150,.010)*(sstep(.42,.60,uo)*sstep(.755,.735,uo) if z<.005 else sstep(.44,.55,uo)*sstep(.78,.71,uo))-.0*uo],1))
    x=M();x.grid(np.array(SG),"wp_sole",closed=True);g=SG[0];h=NS_//2;x.grid([[g[j]*(1-t)+g[(NS_-j)%NS_]*t for t in np.linspace(0,1,4)] for j in range(h+1)],"wp_sole");parts.append(x.weld().obj("sole"))
    # ice blue turn-down with silver edges, seam trims, brooch
    cr=[];hb=b["band"]
    for r in range(6):
        s=r/5;row=[]
        for i,d in enumerate(ph):
            pk=b["peak"]*((1+math.cos(R(d)))/2)**1.5;pt_=max(0,math.cos(R(d)))**4*.034*K;z=zt+pk+.003*K-(hb+pt_)*s;q=np.array([b["cx"],np.interp(z,zk,yk),z]);h_=S.ray(np.array([q[0],q[1],min(z,zt+pk-.007*K)])+dirs[i]*.4*K,-dirs[i]);e=(h_-q)@dirs[i] if h_ is not None else np.nan;row.append((q,dirs[i],e))
        e=np.array([q[2] for q in row]);k_=np.isnan(e);e[k_]=np.interp(np.nonzero(k_)[0],np.nonzero(~k_)[0],e[~k_]);e=.25*np.roll(e,1)+.5*e+.25*np.roll(e,-1);cr.append([q+d*(x_+(.0032+.0040*s)*K) for (q,d,_),x_ in zip(row,e)])
    x=M();x.grid(np.array(cr),"wp_ice",closed=True);q,SC,oc=cloth(x.weld(),"band",TH*.8,"wp_lining",lambda c:True,centre=(b["cx"],.01*K,0));parts.append(q)
    def strap(ring_,w):
        parts.append(tape(S,ring_,w,"wp_ice_dark",n=44,closed=True,lift=.0038*K));q=S.ray((b["cx"]+b["foot"][-1][4]*.55,-1,float(np.mean(np.array(ring_)[:,2]))),(0,1,0));q=S.near(q if q is not None else ring_[4]);l,nn=q[:2];up=np.array([0,0,1.]);X_=np.cross(up,nn);X_/=np.linalg.norm(X_);h_=w*.72;L_=[l+nn*.0075*K+X_*a*h_*.85+up*c*h_ for a,c in((-1,-1),(1,-1),(1,1),(-1,1),(-1,-1))];parts.append(tube(L_,.0021*K,"wp_silver",n=5));parts.append(tube([l+nn*.0075*K-X_*h_*.85,l+nn*.0082*K+X_*h_*.9],.0015*K,"wp_silver",n=5))
    strap(foot(4.2),.0225*K)
    for s_ in((.30,.58) if K==1 else (.42,)):
        z_=lerp(zl,zt,s_);R_=[];cc_=np.array([b["cx"],np.interp(z_,zk,yk),z_])
        for a in np.arange(44)*2*math.pi/44:
            d_=np.array([math.sin(a),-math.cos(a),0]);q=S.ray(cc_+d_*.4*K,-d_);R_.append(q if q is not None else R_[-1])
        strap(R_,.0225*K)
    fc=np.array([c for c in cr[0]])+np.array([0,0,.004*K]);cn=fc.mean(0);N=fc-cn;N[:,2]=0;N/=np.linalg.norm(N,axis=1,keepdims=True)
    return parts,(resample(fc,40,True),N),S
# ---------------------------------------------------------------- cape
def build_cape(SC_,SCUFF):
    c=p["cape"];NU,NV=22,17;hs=c["hem"];GG=[]
    for sg in(1,-1):
        G=[]
        for r in range(NV+1):
            v=r/NV;row=[];zc=lerp(c["w"][0][0]-.012*K,hs,v);w=tab(c["w"],zc)[0];y=tab(c["y"],zc)[0];t=sstep(0,1,(c["w"][1][0]+.05*K-zc)/(c["w"][1][0]-hs));gp=c["gap"]*sstep(0,.05*K,c["split"]-zc)*lerp(1.35,.30,sstep(.42,1.,v)) if zc<c["split"] else 0.
            base=lambda uu:np.array([gp+(w-gp)*math.sin(uu*math.pi/2*.92)/math.sin(math.pi/2*.92),y-c["wrap"]*(1+.6*t)*uu**2.6,0])
            for j in range(NU+1):
                u=j/NU;z0,y0=tab([(q[0],q[1],q[2]) for q in c["top"]],u);top=np.array([u*tab(c["w"],9.)[0],y0,z0]);q=base(u);d=base(min(1,u+.01))-base(max(0,u-.01));nn=np.array([-d[1],d[0],0]);nn/=max(np.linalg.norm(nn),1e-9)
                fo=lerp(1,.35,sstep(.84,1,u))*(.030*math.cos(2*math.pi*(4.1*u+.10*math.sin(6*u+sg*.5*u)+.05))+.012*math.cos(2*math.pi*(1.7*u+.3+.12*sg*u)))*K*t**1.15
                q=q+nn*fo;q[2]=zc+K*t**2*(.150*(1-sstep(.04,.72,u))+.055*u**2.2+.016*math.sin(2*math.pi*(1.15*u+.08*sg*u)+.5+sg*.5*u)+.009*math.cos(2*math.pi*4.1*u)-.014*sg*u*(1-u)*2);b=sstep(0,1,min(1,v/.17));row.append(top*(1-b)+q*b)
            G.append(row)
        GG.append(np.array(G))
    for G in GG:
        for r in range(NV+1):
            for j in range(NU+1):
                q=G[r][j];a=sstep(c["w"][1][0]+.05*K,c["w"][1][0],q[2])*sstep(c["w"][2][0]-.10*K,c["w"][2][0]-.02*K,q[2])*sstep(.55,.95,j/NU);G[r][j]=q+np.array([.010*K,.028*K,.004*K])*a
    m=M();m.grid(GG[0],"wp_ice");m.grid(GG[1]*MIR,"wp_ice");G=GG[0];clean(m);V=np.array(m.v);pin=np.where(V[:,2]>c["w"][2][0],.35,.85);B=Surf(SC_.P,SC_.F);relax(m,B,.012*K,it=12,pin=pin,far=.12*K)
    o=m.obj("tmp");outw=(np.array([q.normal for q in o.data.polygons])*np.array([q.center for q in o.data.polygons]))[:,1].sum();bpy.data.objects.remove(o)
    o,S,out=cloth(m,"cape",TH,"wp_white",lambda q:True,centre=(0,-.35*K,0),extra=[(B,.0115*K)]);parts=[]
    hem=[]
    for C_,E in border(out,.0052*K):
        parts.append(tape(S,C_,.0058*K,"wp_silver",n=230,closed=True,lift=.0026*K,it=0));hem.append(E)
    return o,S,out,parts,np.array(G)
# ---------------------------------------------------------------- fur
def build_mantle(SS):
    f=p["fur"];n_=p["neck"];nt=tuple(n_[k] for k in("a","yf","yb","zf","zs","zb"));Pn=[];cz,cr=f["clasp"]
    for ph in np.linspace(180,30,18):
        q=rim(nt,ph);d=ring(1,-1,1,ph);d/=np.linalg.norm(d);o=.034*K*lerp(1.,.86,sstep(90,180,ph))*lerp(.75,1,sstep(30,80,ph));Pn.append(np.array([q[0]+d[0]*o,q[1]+d[1]*o,q[2]]))
    e=Pn[-1];h=lambda x,z:SS.ray((x,-1,z),(0,1,0))
    for t in np.linspace(.18,1,8):
        x=lerp(e[0],cr*.72,sstep(0,1,t));z=lerp(e[2],cz,t);q=h(x,z);Pn.append(q if q is not None else Pn[-1])
    L=[];N=[]
    for q in smoothline(resample(Pn,40),3):
        h_=SS.ray(np.array([q[0],q[1],q[2]+.5]),(0,0,-1)) if q[1]>n_["yf"]*1.0 else None;l,nn=SS.near(h_ if h_ is not None and abs(h_[2]-q[2])<.08*K else q)[:2];L.append(l);N.append(nn)
    L,N=np.array(L),np.array(N);N=smoothline(N,8);N/=np.linalg.norm(N,axis=1,keepdims=True);t=np.linspace(0,1,40);r=np.array([lerp(f["r"][1],f["r"][0],sstep(.42,.95,x)) for x in t]);ln=np.array([lerp(f["len"][1],f["len"][0],sstep(.42,.95,x)) for x in t]);C=L+N*r[:,None]*.42;C=smoothline(C,3)
    C[0,0]=0;C=np.vstack([C[::-1]*MIR,C[1:]]);N=np.vstack([N[::-1]*MIR,N[1:]]);r=np.r_[r[::-1],r[1:]];ln=np.r_[ln[::-1],ln[1:]];ce=np.array([0,n_["yb"]*.1,0])
    def flow(q,nn,t_):
        d=np.array([q[0],q[1]-ce[1],0]);d/=max(np.linalg.norm(d),1e-6);return d*.8+np.array([0,0,-.75])
    k=dict(flow=flow,short=(0,.55),sweep=.95,down=.22,curl=.6)
    core,fu=furtube(C,N,r,ln,int(f["n"]*.62),"wp_fur","Prince Cape fur",a0=-62,a1=100,seed=4,wk=.185,seg=3,**k);c2,f2=furtube(C,N,r,ln,int(f["n"]*.40),"wp_fur","Prince Cape fur low",a0=100,a1=298,seed=14,wk=.215,seg=2,only=lambda a:a<125 or a>235,**k);bpy.data.objects.remove(c2);return core,(fu,f2),C,r
# ---------------------------------------------------------------- circlet
def build_circlet():
    c=p["circlet"];s=[]
    V=[];F=[]
    for n in("Hair","Face"):
        me=D[n].data;b=len(V);V+=[v.co[:] for v in me.vertices];F+=[tuple(i+b for i in q.vertices) for q in me.polygons]
    H=Surf(V,F);ph=np.linspace(-c["phi"],c["phi"],61);z=np.array([lerp(c["z1"],c["z0"],abs(x/c["phi"])**1.7) for x in ph]);r=[]
    for a,zz in zip(ph,z):
        d=np.array([math.sin(R(a)),-math.cos(R(a)),0]);best=0
        for dz in(-.006,0,.006):
            o=np.array([0,-.004*K,zz+dz*K]);h=H.ray(o+d*.4,-d);best=max(best,(h-o)@d if h is not None else 0)
        r.append(best)
    raw=np.array(r);r=np.array([raw[max(0,i-3):i+4].max() for i in range(61)]);r=np.convolve(np.pad(r,5,mode="edge"),np.ones(11)/11,"valid");r=np.maximum(r,raw+.0004)+.0026*K**.6
    r=np.convolve(np.pad(r,2,mode="edge"),np.ones(5)/5,"valid");e_=sstep(.86,1.,abs(ph)/c["phi"]);r=r-.030*K**.6*e_;C=np.array([[math.sin(R(a))*q,-.004*K-math.cos(R(a))*q,zz] for a,q,zz in zip(ph,r,z)]);N=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);w=c["w"];wd=[w*lerp(1.,.6,abs(a/c["phi"])**1.5) for a in ph]
    C[:,2]+=.007*K*np.exp(-(ph/9)**2);parts=[ribbon(C,N,w,.0022*max(K,.8),"wp_silver",widths=wd)];up=np.array([0,.10,1.]);f=C[30]+N[30]*.0030*K;parts.append(flake(f+np.array([0,-.001,.004*K]),N[30],up,.0250*K**.7))
    for i in(21,39):parts.append(flake(C[i]+N[i]*.0026*K+np.array([0,0,.002*K]),N[i],up,.0145*K**.7,detail=1))
    for i in(26,34):     # little ice drops between the flakes
        parts.append(rbox(C[i]+N[i]*.0030*K+np.array([0,0,0]),np.cross(up,N[i]),up,N[i],(.0022*K**.7,.0042*K**.7,.0014*K**.7),"wp_gem",.6))
    return join("Prince Circlet",parts)
# ================================================================ assemble
wsrc=lambda o:(np.array([v.co for v in o.data.vertices]),[tuple(q.vertices) for q in o.data.polygons],[{o.vertex_groups[g.group].name:g.weight for g in v.groups} for v in o.data.vertices])
JL=BN["j_asi_a_l"]
def skirt(q):
    """weights of the game's long coats: hip at the belt, skirt bones below it. front / side / back by direction, a-b-c chain by height"""
    x,y,z=q;yc=.005*K;an=math.degrees(math.atan2(abs(x)/p["skirt"][3][1],-(y-yc)/((p["skirt"][3][3]-p["skirt"][3][2])/2)));f=sstep(94,54,an) if an<94 else 0.;b=sstep(98,138,an);s_=max(0.,1-f-b)
    k=sstep(p["waist"]-.012*K,p["waist"]-(.135 if y<0 else .15)*K,z) if z<p["waist"] else 0.;o={"j_kosi":1-k};L=sstep(-.02*K,.02*K,x) if z>p["vent"]-.03*K else float(x>0)
    for n,w in(("f",f),("s",s_),("b",b)):
        zb,zc=BN[f"j_sk_{n}_b_l"][2],BN[f"j_sk_{n}_c_l"][2];r=min(.07*K,(zb-zc)*.55);u=sstep(zb+r,zb-r,z);v=sstep(zc+r,zc-r,z)
        for c,t in(("a",1-u),("b",u*(1-v)),("c",u*v)):
            for sd,h in(("_l",L),("_r",1-L)):
                g=k*w*t*h
                if g>1e-3:o[f"j_sk_{n}_{c}{sd}"]=o.get(f"j_sk_{n}_{c}{sd}",0)+g
    return o
def coat_fn(q,d):
    d=dict(d)
    if q[2]<p["waist"]+.03*K and abs(q[0])<p["skirt"][-1][1]*1.12:
        t=sstep(0,1,(p["waist"]+.03*K-q[2])/(.06*K));o={b:x*(1-t) for b,x in d.items() if "asi" not in b}
        kk=skirt(q);an=math.degrees(math.atan2(abs(q[0])/p["skirt"][3][1],-(q[1]-.005*K)/((p["skirt"][3][3]-p["skirt"][3][2])/2)));hz=JL[2]
        # part of the front and side cloth rides on the thigh itself, so a lifted leg cannot come through it
        th=(float(os.environ.get("TH",.42)) if who=="lalafell" else .30)*sstep(p["waist"]-.045*K,p["waist"]-.21*K,q[2])*lerp(.55,1,sstep(hz-.36*K,hz-.12*K,q[2]))*sstep(125,88,an)*sstep(.015*K,.055*K,abs(q[0]))
        kk={b:x*(1-th) for b,x in kk.items()};sd="_l" if q[0]>0 else "_r";kk["j_asi_a"+sd]=th
        for b,x in kk.items():o[b]=o.get(b,0)+x*t
        return o
    n_=p["neck"]
    if q[2]>n_["zf"]-.01*K and math.hypot(q[0],q[1])<n_["a"]*1.35:
        t=sstep(0,1,(q[2]-n_["zf"])/(p["collar"][-1][4]-n_["zf"]));w=sstep(0,1,(q[2]-n_["zf"]+.01*K)/(.03*K));o={b:x*(1-w) for b,x in d.items()}
        for b,x in(("j_sebo_c",1-.55*t),("j_kubi",.55*t)):o[b]=o.get(b,0)+x*w
        return o
    return d
def rigid(o,b):setw(o,[{b:1.}]*len(o.data.vertices))
pants,SP,opants=build_pants();print("STEP trousers",flush=True)
coat,SCo,ocoat,ctr,cuffs,armf=build_coat(SP);print("STEP coat",flush=True)
def pants_fn(q,d):
    """upper front of the thigh, always under the coat: moves less with the leg so it does not rise above the sash"""
    g=float(os.environ.get("PG",.70))*sstep(JL[2]-.20*K,JL[2]-.02*K,q[2])*sstep(.05*K,-.03*K,q[1])*sstep(.012*K,.05*K,abs(q[0]))
    o={};m=0
    for b,x in d.items():
        if "j_asi" in b:o[b]=x*(1-g);m+=x*g
        else:o[b]=x
    o["j_kosi"]=o.get("j_kosi",0)+m;return o
weights(pants,cV,cF,cW,pants_fn,it=16);weights(coat,cV,cF,cW,coat_fn,it=14);cs=wsrc(coat)
def hipfix(q,d):
    a=sum(x for b,x in d.items() if "asi" in b or "j_sk" in b);o={b:x for b,x in d.items() if not("asi" in b or "j_sk" in b)};o["j_kosi"]=o.get("j_kosi",0)+a;return o
def tailw(o):
    V=np.array([v.co for v in o.data.vertices]);xk=o["xk"];S=Surf(cs[0],cs[1]);D_=[]
    for v in V:
        r=V[abs(V[:,2]-v[2])<.010*K];c=np.array([r[:,0].mean(),r[:,1].mean(),v[2]]);l,_,f=S.near(c)[:3];f=cs[1][f];w=1/np.maximum(np.linalg.norm(cs[0][list(f)]-l,axis=1),1e-5)**2;w/=w.sum();d={}
        for k,x in zip(f,w):
            for b,y in cs[2][k].items():d[b]=d.get(b,0)+x*y
        D_.append(d)
    setw(o,D_,it=3)
for q in ctr:
    if q.name.startswith("tail"):tailw(q)
    else:weights(q,*cs,hipfix if q.name.startswith(("sash","knot")) else None,it=0)
coat=join("Prince Coat",[coat]+ctr)
for q,S_,oc in cuffs:
    pr=[q]
    q=join("cuff",pr);weights(q,cV,cF,cW,None,it=6);coat=join("Prince Coat",[coat,q])
gloves=build_gloves();weights(gloves,cV,cF,cW,None,it=1);print("STEP gloves",flush=True)
bp,(fc,fn_),SBo=build_boots(SP);boot=join("Prince Boots",bp);FS=cV,cF,cW
bcore,bfur=furtube(fc,np.array([ (q-fc.mean(0))*np.array([1,1,0])/np.linalg.norm((q-fc.mean(0))[:2]) for q in fc]),.0160*K,.0290*K,420,"wp_fur","Prince Boots fur",closed=True,a0=-105,a1=150,seed=9,flow=lambda q,n,t:np.array([0,0,-1.])+n*.25,sweep=.85,down=.3,wk=.34,seg=2)
def mirror(o):
    r=o.copy();r.data=o.data.copy();bpy.context.scene.collection.objects.link(r);cn=np.zeros(len(r.data.loops)*3,np.float32)
    has=r.data.has_custom_normals
    if has:nv=np.array([c.vector[:] for c in r.data.corner_normals]);ord_=[list(q.loop_indices) for q in r.data.polygons]
    r.data.transform(Matrix.Scale(-1,4,(1,0,0)));r.data.flip_normals()
    if has:
        vn=np.zeros((len(r.data.vertices),3));lv=np.array([l.vertex_index for l in o.data.loops]);np.add.at(vn,lv,nv*np.array([-1,1,1]));vn/=np.maximum(np.linalg.norm(vn,axis=1,keepdims=True),1e-9);r.data.normals_split_custom_set_from_vertices(vn.tolist())
    return r
def bootw(q,d):
    s="_l" if q[0]>0 else "_r";o={b:x for b,x in d.items() if b.endswith(s) and "asi" in b and not b.startswith("j_asi_a")};z=p["boot"]["top"]
    if q[2]>z*.72:       # the stiff boot top follows the shin, not the knee
        t=sstep(z*.72,z*.95,q[2]);o={b:x*(1-t) for b,x in o.items()};o["j_asi_c"+s]=o.get("j_asi_c"+s,0)+t
    return o or {"j_asi_c"+s:1.}
B2=[boot,mirror(boot)];boots=join("Prince Boots",B2);weights(boots,cV,cF,cW,bootw,it=4)
bc2=[bcore,mirror(bcore)];bf2=mirror(bfur);bf=[bfur,bf2]
for a_,sd in((bc2[0],"_l"),(bc2[1],"_r"),(bf[0],"_l"),(bf[1],"_r")):rigid(a_,"j_asi_c"+sd)
bcore=join("Prince Boots fur core",bc2)
print("STEP boots",flush=True)
cape,SCa,ocape,cptr,Gc=build_cape(Surf(np.vstack([SCo.P]+[c[1].P for c in cuffs][:0]),SCo.F),None);print("STEP cape",flush=True)
def cape_fn(q,d):
    t=sstep(0,1,(p["cape"]["w"][1][0]+.03*K-q[2])/(.16*K));o={b:x*(1-t) for b,x in d.items() if "asi" not in b};lo=sstep(0,1,(p["cape"]["w"][2][0]-q[2])/(p["cape"]["w"][2][0]-p["cape"]["hem"]));
    for b,x in(("j_sebo_c",.75*(1-lo)),("j_sebo_b",.25+.35*lo),("j_sebo_a",.40*lo)):o[b]=o.get(b,0)+x*t
    t2=.92*sstep(p["waist"]+.05*K,p["waist"]-.17*K,q[2])
    if t2>0:
        q2=np.array([q[0]*.9,max(q[1],.06*K),q[2]]);o={b:x*(1-t2) for b,x in o.items()}
        for b,x in skirt(q2).items():o[b]=o.get(b,0)+x*t2
    # keep the shoulder cloth calmer than the arm under it
    a=sum(x for b,x in o.items() if any(k in b for k in("ude","hkata")));
    if a>0:
        o={b:(x*.92 if any(k in b for k in("ude","hkata")) else x) for b,x in o.items()};o["j_sebo_c"]=o.get("j_sebo_c",0)+a*.08
    return o
weights(cape,*cs,cape_fn,it=8);ks=wsrc(cape)
for q in cptr:weights(q,*ks,it=0)
SS=Surf(np.vstack([SCo.P,SCa.P]),list(SCo.F)+[tuple(i+len(SCo.P) for i in f) for f in SCa.F]);mcore,(mfur,mfur2),MC,MR=build_mantle(SS)
def man_fn(q,d):
    a=sum(x for b,x in d.items() if any(k in b for k in("ude","hkata")));o={b:(x*.35 if any(k in b for k in("ude","hkata")) else x) for b,x in d.items() if "asi" not in b};o["j_sebo_c"]=o.get("j_sebo_c",0)+a*.65+.6;return {b:x/1.6 for b,x in o.items()}
for o in(mcore,mfur,mfur2):weights(o,*cs,man_fn,it=0)
# fur follows its roots: one weight set per lock
def lockw(o,per):
    n=len(o.data.vertices)//per;gs=[g.name for g in o.vertex_groups]
    for i in range(n):
        d={gs[g.group]:g.weight for g in o.data.vertices[i*per].groups}
        for k in range(1,per):
            v=i*per+k
            for g in list(o.data.vertices[v].groups):o.vertex_groups[g.group].remove([v])
            for b,x in d.items():o.vertex_groups[b].add([v],x,"REPLACE")
lockw(mfur,10);lockw(mfur2,7)
# fur edge along the cape hem
hf=[]
# clasp
cz,cr=p["fur"]["clasp"];h=SCo.ray((0,-1,cz),(0,1,0));cr*=1.42;y=float(np.percentile([v.co.y for v in mfur.data.vertices if abs(v.co.x)<cr*.8 and abs(v.co.z-cz)<cr*.7],7));y=max(y,h[1]-.046*K);cl=[flake((0,y,cz),(0,-1,.10),(0,0,1),cr,th=.0050*K)]
e=MC[-1];
for sg in(1,-1):
    a=np.array([sg*e[0]*sstep(0,1,1.) if abs(e[0])>0 else sg*.02*K,e[1],e[2]]);cl.append(tube(bez((sg*cr*.55,y+.004*K,cz+.004*K),(sg*abs(e[0])*1.25,e[1]-.004*K,cz+.020*K),(sg*cr*.95,y-.001*K,cz+.018*K),7),.0026*K,"wp_silver",n=6))
clasp=join("Prince Clasp",cl);rigid(clasp,"j_sebo_c")
cape=join("Prince Cape",[cape]+cptr+[clasp]);circ=build_circlet();rigid(circ,"j_kao");print("STEP circlet",flush=True)
FUR=[mfur,mfur2]+bf+[o for o in hf if "core" not in o.name];CORE=[mcore,bcore]+[o for o in hf if "core" in o.name]
cc=join("Prince Fur core",CORE);
# tail guide: only shows where a tail comes out, never part of the outfit
(ty,td,tl,tr)=p["tail"];C=[np.array(ty)]
for i in range(1,24):
    t=i/23;C.append(C[-1]+np.array([0,td[1]*(1-.55*t),td[2]-.35*t+.9*max(0,t-.45)])*tl/23)
rr=np.array([tr*(.75+1.3*math.sin(math.pi*min(1,.12+.8*x))**1.2) if x<1 else 0 for x in np.linspace(0,1,24)]);rr[-1]=tr*.4;t1,t2=furtube(C,np.tile([0,.3,1.],(24,1)),rr*.8,.030*K,520,"wp_tail","Tail guide",a0=-180,a1=180,seed=31,flow=lambda q,n,t:t,squash=1.,sweep=1.4,down=.1,wk=.3)
tail=t1
for o in(t1,t2):rigid(o,"j_kosi")
t1.name="Tail guide core"

def lighter(o,ratio,mats=None,spare=None):
    """fewer triangles on plain cloth; edges next to trims stay exactly where they are"""
    for x in bpy.context.view_layer.objects:x.select_set(False)
    m=o.modifiers.new("d","DECIMATE");me=o.data;keep=1.
    if mats:
        g=o.vertex_groups.new(name="_d");ok=np.ones(len(me.vertices),bool);n=t=0
        for q in me.polygons:
            hit=any(me.materials[q.material_index].name.endswith(k) for k in mats);t+=len(q.vertices)-2;n+=(len(q.vertices)-2)*hit
            if not hit:ok[list(q.vertices)]=False
        ec={}
        for q in me.polygons:
            for e in q.edge_keys:ec[e]=ec.get(e,0)+1
        for e,c in ec.items():
            if c==1:ok[list(e)]=False
        if spare:
            for v in me.vertices:
                if spare(v.co):ok[v.index]=False
        g.add([int(i) for i in np.where(ok)[0]],1.,"REPLACE");m.vertex_group="_d";keep=1-n/t*(1-ratio)
    m.ratio=ratio if not mats else keep;m.use_symmetry=True;m.symmetry_axis="X";bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.modifier_apply(modifier="d")
    if mats:o.vertex_groups.remove(o.vertex_groups["_d"])
# trousers a little slimmer where the coat lies over a lifted thigh (the skin below is hidden anyway)
me=pants.data;dm=(.017 if who=="lalafell" else .009);hz=BN["j_asi_a_l"][2]
nr=np.array([v.normal for v in me.vertices]);co=np.array([v.co for v in me.vertices])
for v,n,c in zip(me.vertices,nr,co):
    t=sstep(hz-.22*K,hz-.10*K,c[2])*sstep(p["waist"]+.01*K,hz+.05*K,c[2])*sstep(.02*K,.075*K,abs(c[0]))*sstep(.075*K,.02*K,c[1])
    if t>0:v.co=c-n*dm*t
lighter(pants,.75 if who=="miqote" else .9,("wp_trouser","wp_lining","wp_white","wp_ice"),lambda c:c[2]>p["pants_end"] and c[1]<.02*K);lighter(coat,.72,("wp_white","wp_lining"),lambda c:p["waist"]-.20*K<c[2]<p["waist"]+.03*K and abs(c[0])<p["skirt"][3][1]*1.1);lighter(boots,.68,("wp_boot","wp_lining"))
lighter(gloves,.72)
circ.name="Optional circlet";O=[coat,pants,boots,gloves,cape,cc]+FUR;NAMES=[o.name for o in O]
for o in O+[t1,t2,circ]:
    o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
tot=0
for o in O:
    me=o.data;me.calc_loop_triangles();n=len(me.loop_triangles);tot+=n;print(f"TRIS {who} {o.name}: {n} unweighted {sum(len(v.groups)==0 for v in me.vertices)}")
print("TRIS",who,"total",tot)
# hide the skin under the outfit (kept in a copy for tests)
for n in("Body","Body feet"):
    me=D[n].data;b=bmesh.new();b.from_mesh(me);z=p["neck"]["zf"]-.034*K;bl=[i for i,m in enumerate(me.materials) if "black" in m.name];bmesh.ops.delete(b,geom=[f for f in b.faces if f.material_index in bl or min(v.co.z for v in f.verts)<z or max(abs(v.co.x) for v in f.verts)>p["neck"]["a"]*1.0],context="FACES");b.to_mesh(me);b.free();D[n].parent=A
    if not D[n].modifiers:D[n].modifiers.new("Armature","ARMATURE").object=A
for n in("Face","Hair","Kitty Ears"):
    o=D[n]
    if not o.vertex_groups.get("j_kao"):
        g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE")
    o.parent=A
    if not any(m.type=="ARMATURE" for m in o.modifiers):o.modifiers.new("Armature","ARMATURE").object=A
col=bpy.data.collections.new("Winter Prince");bpy.context.scene.collection.children.link(col)
for o in O:
    for c in list(o.users_collection):c.objects.unlink(o)
    col.objects.link(o)
c2=bpy.data.collections.new("Optional");bpy.context.scene.collection.children.link(c2)
for c in list(circ.users_collection):c.objects.unlink(circ)
c2.objects.link(circ);circ.hide_render=True;circ.data.calc_loop_triangles();print("TRIS",who,"optional circlet",len(circ.data.loop_triangles))
A.hide_render=True;A.hide_set(True);nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(W),f"Winter Prince v3 - {nm}.blend"),compress=True);print("DONE",who)
