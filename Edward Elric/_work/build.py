"""blender -b scene_<who>.blend -P build.py -- <who> : Edward shape model -> ../Edward v1 - <Who>.blend"""
import os;W=os.path.dirname(os.path.abspath(__file__));exec(open(W+"/kit.py",encoding="utf8").read())
MATS.update(ed_red=((.33,.0075,.0110),.75,0),ed_red_s=((.33,.0075,.0110),.75,0),ed_red2=((.27,.008,.013),.8,0),ed_jack=((.022,.022,.028),.8,0),ed_jack_s=((.022,.022,.028),.8,0),ed_lin=((.040,.040,.048),.85,0),ed_white=((.80,.80,.78),.7,0),fx_black=((.012,.013,.018),.85,0),fx_lining=((.012,.012,.016),.85,0),fx_band=((.018,.018,.022),.8,0),fx_trouser=((.020,.020,.024),.8,0),
 ed_belt=((.105,.045,.020),.5,0),ed_silver=((.70,.70,.72),.3,.4),ed_glove=((.78,.78,.77),.75,0),ed_boot=((.014,.014,.016),.4,0),ed_strap=((.030,.030,.033),.5,0),ed_sole=((.36,.014,.012),.55,0),ed_sole2=((.02,.02,.022),.7,0))
corner=lambda v:bpy.app.driver_namespace.__setitem__("corner",v)
def calm(af):      # even sleeve: a smooth line over the arm's bumps, so shoulder and elbow leave no lump
    KW=np.linspace(-.24,.24,9);w=np.exp(-(KW/.15)**2);w/=w.sum()
    def f(t,ang,c,di):A=np.array([af(min(1,max(.10,t+k)),ang,cen(min(1,max(.10,t+k))),di) for k in KW]);return .55*np.tensordot(w,A,1)+.45*A[2:7].max(0)
    return f
def loopof(out):return max((E for _,E in border(out,0)),key=len)
# ---------------------------------------------------------------- cropped black jacket: held at the throat, falls open downwards
def build_jacket(TS):
    q=p["jacket"];af=calm(armfit());te=q["end"]
    def fn(t,ang,c,di):s=sstep(.18,te,t);return af(t,ang,c,di)+GAP*1.35+K*(.0035*(1-s)+.0030*s+.0018*np.cos(3*ang+7*t))
    m,_=upper(q,None,"ed_jack",merge(BODY,TS),GAP*.9,7,dict(t0=.18,n=13,end=te,fn=fn,pin=.62,mat="ed_jack_s"));V=np.array(m.v);n=len(V);dup={};F=[]
    for f in m.f:       # open the centre front
        if V[list(f)].mean(0)[0]<0:
            g=[]
            for i in f:
                if abs(V[i][0])<1e-6 and V[i][1]<0:dup.setdefault(i,n+len(dup));g.append(dup[i])
                else:g.append(i)
            f=tuple(g)
        F.append(f)
    V=np.vstack([V,V[list(dup)]]);sg=np.where(V[:,0]>1e-6,1.,-1.);sg[list(dup)]=1.;sg[n:]=-1.;z0,z1=q["rows"][0][0],q["neck"]["zf"];a=q["rows"][0][1]
    k=np.clip((z1-V[:,2])/(z1-z0),0,1);gp=lerp(q["gap"][1],q["gap"][0],k**.85);fr=(V[:,1]<.0)*np.clip(1-abs(V[:,0])/(a*.85),0,1)**1.2;V[:,0]+=sg*gp*fr;V[:,2]-=.012*K*fr*sstep(.75,1,k);m.v=[tuple(v) for v in V];m.f=F
    corner("PRESERVE_CORNERS");o,S,out=cloth(m,"jacket",TH*1.15,"ed_lin",lambda c:None,body=BODY,gap=GAP*.8,extra=[(TS,.0078*K)],rings=2);corner("ALL");parts=[o];cz=p["arm"]-.02*K
    for C_,E in border(out,.0032*K):
        big=E[:,2].min()<z0+.05*K and abs(E[:,0]).max()<p["tip"][0]*1.3
        parts.append(tape(S,C_,.0088*K if big else .0064*K,"ed_white",n=300 if big else 120,closed=True,lift=.0030*K if K==1 else (.0028 if big or abs(E[:,0]).max()>p['tip'][0]*1.3 else .0036),it=0))
    # stand collar with white edge
    nt=tuple(q["neck"][k_] for k_ in("a","yf","yb","zf","zs","zb"));hC=.038*K**.85;g=[]
    for ph in np.linspace(11,180,40):
        e=rim(nt,ph);l,nn=S.near(e)[:2];d=np.array([e[0],e[1]-.005*K,0]);d/=np.linalg.norm(d);up=np.array([0,0,1.])+d*lerp(.42,.12,sstep(0,60,ph));h=hC*lerp(.82,1,sstep(0,40,ph));e=e-np.array([0,0,.006*K]);w=.0020*K;g.append([e-d*w,e-d*w+up*h*.8,e-d*w+up*h,e+up*(h+.0022*K),e+d*w*1.4+up*h,e+d*w*1.4+up*h*.80,e+d*w*1.2+up*h*.4,e+d*w*1.8])
    g=np.array(g);g[-1][:,0]=0;x=M()
    for s in(np.array([1,1,1]),MIR):x.grid(g*s,lambda r,c:"ed_white" if c in(1,2,3,4) else "ed_jack");r=g[0]*s;x.add(r,[(0,1,5,6),(1,2,4,5),(2,3,4),(0,6,7)],"ed_white")
    parts.append(x.weld(1e-6).obj("jcol"))
    # one clasp at the throat
    e=rim(nt,0);c=np.array([0,e[1]-.0215*K,e[2]-.004*K]);k_=1.65*K**.8;parts.append(rbox(c,(1,0,0),(0,.25,.97),(0,-1,.25),(.017*k_,.0050*k_,.0030*k_),"ed_silver",.6))
    for s in(1,-1):parts.append(lathe([(.0088*k_,-.003*k_),(.0092*k_,.001*k_),(.0072*k_,.0034*k_),(.0045*k_,.0026*k_),(1e-6,.0042*k_)],c+np.array([s*.0175*k_,0,0]),(0,-1,.2),"ed_silver",n=14))
    return parts,S,out
# ---------------------------------------------------------------- long red coat, hood down
def build_coat(U,JS):
    q=p["haori"];af=calm(armfit(S=merge(ARM,Surf(JS.P,[f for f in JS.F if min(JS.P[i][0] for i in f)>p["tip"][0]*.98]))));te=q["end"]
    def fn(t,ang,c,di):s=sstep(.18,te,t);sn=np.sin(ang);return af(t,ang,c,di)+GAP*1.3+K*(.0035+s*(.024-.010*sn)+.0025*np.cos(3*ang+8*t)*s)
    m,_=upper(q,q["xf"],"ed_red",merge(BODY,U),GAP*1.2,16,dict(t0=.19,n=12,end=te,fn=fn,pin=.68,mat="ed_red_s"))
    low=q["rows"][0][0]
    def folds(V,N):
        d=creases(FR,BK,1.5)(V,N);h=np.clip((p["waist"]-V[:,2])/(p["waist"]-low),0,1);an=np.degrees(np.arctan2(abs(V[:,0]),-V[:,1]));side=np.sign(V[:,0]);return d+K*.0125*h**.9*(np.cos(np.radians(an*9+20*side))*.7+np.cos(np.radians(an*5+60+10*side)))*(V[:,2]<p["waist"])*sstep(0,.12,h)
    o,S,out=cloth(m,"coat",OT*1.35,"ed_red2",lambda c:False if who=="lalafell" and p["arm"]-.24*K<c[2]<p["arm"]+.10*K and abs(c[0])>p["haori"]["rows"][-1][1]*.50 and sleeve_t(np.array([abs(c[0]),c[1],c[2]]))[1]<.55 else True if c[2]<p["arm"]-.10*K else nolin(c),folds=folds,body=BODY,gap=GAP,extra=[(U,.0048*K)],rings=2);parts=[o]
    for C_,E in border(out,.0050*K):
        if abs(E[:,0]).min()>q["tip"][0]*.95:parts.append(tape(S,C_,.0070*K,"ed_red",n=48,closed=True,lift=.0010*K,it=0))
    E=front_edge(S,out,q);E=smoothline(resample(E,90),2);E[0][0]=0;I,N=into(S,E,out)
    parts.append(lay(S,E,I,lambda i,t:[(0,-.0015*K,0),(0,.0020*K,0),(.012*K,.0024*K,0),(.0235*K,.0018*K,0),(.0245*K,-.0004,0)],"ed_red")[0])
    ic=int(np.argmax(E[:,2]<p["arm"]-.015*K));Ec=resample(E[:ic+1],46);Ic=resample(I[:ic+1],46);Ic/=np.linalg.norm(Ic,axis=1,keepdims=True);Ec[0][0]=0;Ic[0]=(0,Ic[0][1],Ic[0][2]);wb,ws,hs,hb=p["hood"]
    def prof(i,t):      # soft roll round the neck that widens into the folded hood behind
        w=lerp(lerp(wb,ws,sstep(.02,.34,t)),.016*K**.9,sstep(.52,1.04,t));st=lerp(.030,.008,sstep(.35,.95,t))*K;h=lerp(lerp(hb,hs*.72,sstep(.05,.42,t)),.0040*K,sstep(.45,1,t));r=1+.03*math.cos(17*t)*sstep(0,.08,t)
        return[(0,-.0030*K,0),(.0010*K,.0020*K,st*.55),(.0060*K,.0055*K,st),(.014*K,h*.42,st*.95),(w*.20,h*.66*r,st*.42),(w*.36,h*.78*r,st*.10),(w*.55,h*.86*r,0),(w*.76,h*.98*r,0),(w*.93,h*.74,0),(w*1.0,h*.26,0),(w*.93,.0012*K,0),(w*.70,.0008*K,0)]
    c_,g=lay(S,Ec,Ic,prof,"ed_red");bpy.data.objects.remove(c_);x=M()
    mm=lambda r,c:"ed_red2" if c<3 else "ed_red"
    for s in(np.array([1,1,1]),MIR):x.grid(g*s,mm);r=g[-1]*s;nr=len(r);x.add(r,[(a,a+1,nr-2-a,nr-1-a) for a in range(nr//2-1)],"ed_red")
    x.weld(1e-6);hd=x.obj("hood");s=sum(np.array(f.normal)@S.near(f.center)[1]*f.area for f in hd.data.polygons if S.near(f.center)[3]>.010*K)
    if s<0:hd.data.flip_normals()
    hd=subsurf(hd,1);parts.append(hd);HS=Surf.of(hd);L=[]      # sewn edge: a narrow band just inside the outer edge of the collar
    for c in g[:-2,8]*.70+g[:-2,7]*.30:l,nn=HS.near(c)[:2];L.append(l)
    L=smoothline(np.array(L),2);L[0][0]=0;parts.append(tape(HS,np.vstack([(L*MIR)[::-1],L[1:]]),.0032*K,"ed_red",n=150,lift=.0013*K**.7,it=1));return parts,S,out
# ---------------------------------------------------------------- belt, buckle, watch chain
def build_belt(PS):
    zb=p["waist"]-p["belt"]*.52;a,yf,yb=tab(p["hips"],zb);R_=[]
    for f in np.arange(80)*360/80:
        d=np.array([math.sin(R(f)),-math.cos(R(f)),0]);h=PS.ray(np.array([0,(yf+yb)/2,zb])+d*.5*K,-d);R_.append(h if h is not None else R_[-1])
    parts=[tape(PS,np.array(R_),p["belt"],"ed_belt",n=96,closed=True,lift=.0052*K**.8,it=2)];BS=merge(PS,Surf.of(parts[0]));fr=lambda x_,z_=zb:BS.ray((x_,-1,z_),(0,1,0));k_=K**.8;w=p["belt"]
    L=[]
    for x_,z_ in((-.60,-.62),(.60,-.62),(.60,.62),(-.60,.62)):h=fr(x_*w*1.05,zb+z_*w*.60);h[2]=zb+z_*w*.92;L.append(h+np.array([0,-.0062*k_,0]))
    parts.append(tube(resample(np.array(L),28,True),.0050*k_,"ed_silver",closed=True,n=8));parts.append(tube([L[0]*.5+L[3]*.5+np.array([-.002*k_,-.0015,0]),(L[1]+L[2])/2+np.array([.001,-.0018,0])],.0030*k_,"ed_silver",n=6))
    for x_ in(.100,-.100,.150,-.150):
        x_*=K if K==1 else .72;h=fr(x_)
        if h is not None:
            l,nn=BS.near(h)[:2];T=np.cross((0,0,1.),nn);parts.append(rbox(l+nn*.0016*k_,T,(0,0,1),nn,(.0055*k_,w*.60,.0022*k_),"fx_trouser",.4))
    # keeper and chain at the wearer's right hip
    xa,xb=(-.058,-.142) if K==1 else (-.043,-.100);A_=fr(xa,zb-w*.45);B_=fr(xb,zb-w*.42);sag=.185*K;C=[]
    for t in np.linspace(0,1,40):x_=lerp(A_[0],B_[0],t);z_=lerp(A_[2],B_[2],t)-sag*4*t*(1-t);h=BS.ray((x_,-1,z_),(0,1,0));l,nn=BS.near(h)[:2] if h is not None else (C[-1],np.array([0,-1,0]));C.append(l+nn*.0050*k_)
    C=smoothline(resample(np.array(C),34),2);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);x=[]
    for i,(c,t) in enumerate(zip(C,T)):
        nn=BS.near(c)[1];s=np.cross(t,nn);s/=np.linalg.norm(s);n2=np.cross(s,t);u=(s if i%2 else n2)*.8+(n2 if i%2 else s)*.3;u/=np.linalg.norm(u);r=np.linalg.norm(C[1]-C[0])*.78;x.append(tube([c+t*r*math.cos(a)+u*r*.52*math.sin(a) for a in np.arange(8)*2*math.pi/8],.0015*k_,"ed_silver",closed=True,n=5))
    rr=.0155*k_;c=C[0]+np.array([0,-.0040*k_,-.002*k_]);x.append(tube([c+np.array([math.cos(a)*rr,0,math.sin(a)*rr]) for a in np.arange(22)*2*math.pi/22],.0026*k_,"ed_silver",closed=True,n=7))
    parts+=x
    for c in(C[-1],):parts.append(lathe([(.0052*k_,-.0012),(.0056*k_,.0010*k_),(1e-6,.0022*k_)],c+np.array([0,0,.002]),BS.near(c)[1],"ed_silver",n=10))
    return parts
def build_gloves():
    el_,wr_=BN["j_ude_b_l"],BN["j_te_l"];ax_=(wr_-el_)/np.linalg.norm(wr_-el_);L=np.linalg.norm(wr_-el_);s=(sV-el_)@ax_/L;ok=(sV[:,0]>0)&(arm>.6)&(s>.66);F=[f for f in sF if ok[list(f)].all()];m=M();m.v=sV;m.f=F;m.m=["ed_glove"]*len(F);m.weld();HB=Surf(sV,[f for f in sF if sV[f[0]][0]>0 and arm[list(f)].min()>.5]);relax(m,HB,p["glove"],it=5,lam=.35);V=np.array(m.v);r=M();r.add(V,m.f,"ed_glove");r.add(V*MIR,[f[::-1] for f in m.f],"ed_glove");GB=r.obj("Edward Gloves");GS=Surf(V,m.f);cu=[]
    u=np.cross(ax_,(0,1.,0));u/=np.linalg.norm(u);w=np.cross(ax_,u)
    for s0,wd,li in((.905,.030,.0030),(.885,.0050,.0046)):
        c=el_+ax_*L*s0;Q=[]
        for a in np.arange(40)*2*math.pi/40:d=u*math.cos(a)+w*math.sin(a);h=GS.ray(c+d*.12*K,-d);Q.append(h if h is not None else GS.near(c+d*.03*K)[0])
        cu.append(tape(GS,smoothline(np.array(Q),2,True),wd*K,"ed_glove",n=44,closed=True,lift=li*K**.8,it=2))
    kn=[BN[f"j_{f}_a_l"] for f in("hito","naka","kusu","ko")];up=np.array([0,0,1.]);pa=np.mean(kn,0)-wr_;pa/=np.linalg.norm(pa);bk=np.cross(pa,np.array(kn[3])-np.array(kn[0]));bk/=np.linalg.norm(bk);bk*=1 if bk@np.array([1.,0,.6])>0 else -1
    for a,c in zip(kn,kn[1:]):
        e=(np.array(a)+np.array(c))/2;C=[]
        for t in np.linspace(.42,.88,9):q=wr_*(1-t)+e*t;h=GS.ray(q+bk*.06*K,-bk);C.append(GS.near(h if h is not None else q+bk*.012*K)[0])
        cu.append(tape(GS,np.array(C),.0019*K**.6,"ed_glove",n=14,lift=.0006*K**.6,it=1))
    GB["n"]=1;return GB,cu
# ---------------------------------------------------------------- black boots, thick red soles
def build_boots(PS_):
    b=p["shoe"];cx=b["cx"];NC=28;ex=2/2.15;ph=np.arange(NC)*360/NC;ff=[(i,*q) for i,q in enumerate(b["foot"])];nf=len(ff)
    def foot(r,ph=ph):
        yf,zf,yb,zb,w=tab(ff,r);o=[]
        for a in ph:t=R(a);uu=(1-math.cos(t))/2;egg=1+.05*math.cos(t)*max(0,1-r/3.2)*(1 if math.cos(t)<.4 else 1-2.4*(math.cos(t)-.4));m_=(yf+yb)/2;h=(yb-yf)/2;o.append((cx+w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,uu**.85)+b["toe"]*max(0,1-r/3)*sstep(.42,0,uu)))
        return np.array(o)
    rows=[foot(r) for r in np.linspace(0,nf-1,9)];zl=b["foot"][-1][1];zt=b["top"];NZ=12;PS=Surf(PS_.P,[f for f in PS_.F if min(PS_.P[i][0] for i in f)>0]);zk=[BN[k][2] for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];yk=[BN[k][1]*.7+.006*K for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];di=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);last=rows[-1]
    for r in range(1,NZ+1):
        s=r/NZ;z=lerp(zl,zt,s);c=np.array([cx,np.interp(z,zk,yk),z]);e=np.maximum(np.nan_to_num(envelope(PS,c,di,.3*K,0)),envelope(LEGL,c,di,.3*K,.04*K));e=.55*e+.45*np.mean([np.roll(e,k) for k in range(-9,10)],0)+(.0026+.0022*s**2)*K;q=c+di*e[:,None];w=sstep(0,.34,s);q=q*w+(last+np.array([0,0,z-zl]))*(1-w);q[:,2]=z;rows.append(q)
    RW=np.array(rows)
    for _ in range(3):Q_=RW.copy();Q_[8:-1,:,:2]=.3*RW[7:-2,:,:2]+.4*RW[8:-1,:,:2]+.3*RW[9:,:,:2];RW=Q_
    lim=.0125*K;RW[:,:,0]=np.where(RW[:,:,0]<lim*2,lim+lim*np.exp((np.minimum(RW[:,:,0],lim*2)-lim*2)/lim)*1.0,RW[:,:,0])      # the two boots never touch
    def slouch(V,N):      # soft leather folds that sag around the ankle
        an=np.arctan2(V[:,0]-cx,-(V[:,1]-.02*K));z=(V[:,2]-zl)/(zt-zl);w=np.where(V[:,2]>zl*.86,np.clip((z+.16)/.16,0,1)*np.clip((.62-z)/.22,0,1),0)*(.55+.45*np.cos(an)**2);return K*.0042*w*np.cos(2*math.pi*(V[:,2]/(.041*K)+.30*np.cos(an)+.10*np.sin(3*an)))+K*.0014*w*np.cos(5*an+V[:,2]/(.02*K))
    RW[:,:,2]=np.maximum(RW[:,:,2],b["sole"]*.86)      # nothing hangs into the arch of the sole
    x=M();x.grid(RW,"ed_boot",closed=True);FT=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]);o,S,out=cloth(x.weld(),"boot",TH,"ed_strap",lambda c:c[2]>zt-.02*K or None,folds=slouch,levels=1,centre=(cx,-.02*K,0),body=FT,gap=.002*K,extra=[(PS,.003*K)],rings=1);parts=[o]
    parts.append(tube(resample(RW[-1],40,True),.0030*K,"ed_boot",closed=True,n=6))
    n2=80;p2=np.arange(n2)*360/n2;ol=foot(.75,p2);cy=ol[:,1].mean();Hs=b["sole"];SG=[];lug=np.array([1. if (i//2)%2 else 0. for i in range(n2)]);zb_=-.0075*max(K,.75)
    for f,h,l in((.88,0,0),(.985,0,1),(1.02,.05,1),(1.045,.26,1),(1.060,.34,0),(1.066,.70,0),(1.050,.75,0),(1.072,.80,0),(1.070,.97,0),(1.02,1.0,0)):
        fl=f-(.040*lug if l else 0);uo=(cy-ol[:,1])/(cy-ol[:,1].min());SG.append(np.stack([cx+(ol[:,0]-cx)*fl,cy+(ol[:,1]-cy)*(1+(fl-1)*.55),zb_+h*(Hs-zb_)+b["toe"]*sstep(.55,1,uo)*(1-.35*h)],1))
    SG=np.array(SG);yy=ol[:,1];yn=(yy-yy.min())/(yy.max()-yy.min())      # 0 toe, 1 heel: raised arch with a clear step in front of the heel
    ar=np.array([sstep(.40,.54,v)*sstep(.735,.700,v) for v in yn])*.46*(Hs-zb_)
    for i in range(len(SG)):h_=(SG[i][:,2]-SG[i][:,2].min())/(Hs-zb_);SG[i][:,2]+=ar*np.clip(1-h_*1.55,0,1)
    x=M();x.grid(SG,"ed_sole",closed=True);g=SG[0];h=n2//2;x.grid([[g[j]*(1-t)+g[(n2-j)%n2]*t for t in np.linspace(0,1,4)] for j in range(h+1)],"ed_sole");so=x.weld().obj("sole");parts.append(so)
    for e in so.data.polygons:e.use_smooth=False
    def strap(ring_,w):
        parts.append(tape(S,ring_,w,"ed_strap",n=56,closed=True,lift=.0044*K,it=1));zz=float(np.mean(np.array(ring_)[:,2]));h=S.ray((1,float(np.mean(np.array(ring_)[:,1])),zz),(-1,0,0))
        if h is not None:l,nn=S.near(h)[:2];X_=np.cross((0,0,1.),nn);X_/=np.linalg.norm(X_);up=np.cross(nn,X_);c=l+nn*.0080*K;parts.append(tube([c+X_*a*w*.66+up*d*w*.74 for a,d in((-1,-1),(1,-1),(1,1),(-1,1))],.0025*K**.8,"ed_silver",closed=True,n=6));parts.append(tube([c-X_*w*.66+nn*.001*K,c+X_*w*.66+nn*.001*K],.0017*K**.8,"ed_silver",n=5))
        if h is not None:      # the loose strap end and the loop that holds it
            for dx,wx,hh,li in((1.55,.95,.40,.0072),(1.75,.17,.60,.0094)):
                q,n2=S.near(l-X_*w*dx)[:2];X2=np.cross((0,0,1.),n2);X2/=np.linalg.norm(X2);parts.append(rbox(q+n2*li*K,X2,np.cross(n2,X2),n2,(w*wx,w*hh,.0016*K),"ed_strap",.35))
    strap(foot(4.35),.024*K)
    z_=lerp(zl,zt,.55);c=np.array([cx,np.interp(z_,zk,yk),z_]);R_=[]
    for a in np.arange(44)*2*math.pi/44:d_=np.array([math.sin(a),-math.cos(a),0]);h=S.ray(c+d_*.4*K,-d_);R_.append(h if h is not None else R_[-1])
    strap(np.array(R_),.024*K);return parts,S
def PFOLD(V,N):
    """knee folds: slanted, on the outside and back of the knee, the inside and the middle stay calm"""
    Z=V[:,2];X=np.abs(V[:,0]);lg=sorted(p["legs"]);cx,cy=[np.interp(Z,[q[0] for q in lg],[q[i] for q in lg]) for i in(1,2)];an=np.arctan2(X-cx,-(V[:,1]-cy));out=np.clip(.30+.70*np.sin(an),0,1);kz=BN["j_asi_b_l"][2];w=np.exp(-((Z-kz+.01*K)/(.085*K))**2);s=np.where(V[:,0]>0,0.,.8)
    return K**.9*(.0052*w*out*np.cos(2*math.pi*(Z-kz)/(.085*K)+2.0*an+s)+.0030*w*np.cos(2*math.pi*(Z-kz)/(.045*K)-1.2*an+s)*(np.cos(an)<.1))
exec(open(W+"/rig_ed.py",encoding="utf8").read())
