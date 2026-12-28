"""blender -b scene_<who>.blend -P build.py -- <who> : Beat shape model -> ../Beat v4 - <Who>.blend"""
import os;W=os.path.dirname(os.path.abspath(__file__));exec(open(W+"/kit.py",encoding="utf8").read())
MATS.update(bt_white=((.78,.78,.77),.8,0),bt_white_s=((.78,.78,.77),.8,0),bt_red=((.50,.016,.018),.7,0),fx_lining=((.40,.35,.115),.85,0),bt_lin=((.62,.62,.61),.85,0),fx_trouser=((.62,.55,.18),.85,0),fx_band=((.58,.51,.165),.85,0),bt_sock=((.23,.235,.25),.85,0),bt_pend=((.030,.030,.034),.35,.2),
 bt_black=((.016,.016,.019),.75,0),bt_hat=((.020,.020,.024),.9,0),bt_hat2=((.030,.030,.035),.9,0),bt_silver=((.70,.70,.72),.3,.4),bt_bone=((.80,.79,.75),.5,0),bt_shoe=((.022,.022,.025),.5,0),bt_shoer=((.48,.016,.018),.5,0),bt_sole=((.70,.70,.71),.6,0),bt_shoes=((.56,.020,.022),.5,0))
corner=lambda v:bpy.app.driver_namespace.__setitem__("corner",v);k8=K**.8
# ---------------------------------------------------------------- loose sleeveless top, long in front, raised over the tail behind
def rise(y):
    """hem height from front (0) to back (1): one long even curve"""
    a=p["tee"][0];return .5-.5*np.cos(math.pi*np.clip((y-a[2]*.98)/((a[3]-a[2])*.96),0,1))
def build_tank(PS):
    q=dict(rows=p["tee"],neck=p["neck"],tip=p["tip"]);af=armfit()
    m,_=upper(q,None,"bt_white",BODY,GAP,10,dict(t0=.17,n=3,end=.34,fn=lambda t,ang,c,di:af(t,ang,c,di)+GAP*1.6,mat="bt_white_s"))
    k=[i for i,n in enumerate(m.m) if not n.endswith("_s")];m.f=[m.f[i] for i in k];m.m=["bt_white"]*len(k);m.weld();V=np.array(m.v);z0=p["tee"][0][0];h=np.clip((p["arm"]-.10*K-V[:,2])/(p["arm"]-.10*K-z0),0,1);zo=V[:,2].copy();V[:,2]+=p["tailrise"]*h**1.4*rise(V[:,1]);tr=np.array(p["tee"]);f_=[np.interp(V[:,2],tr[:,0],abs(tr[:,k]))/np.interp(zo,tr[:,0],abs(tr[:,k])) for k in(1,3)];V[:,0]*=f_[0];V[:,1]*=np.where(V[:,1]>0,f_[1],1);m.v=[tuple(v) for v in V]
    def folds(V,N):
        z=np.clip((p["arm"]-V[:,2])/(p["arm"]-z0),0,1);an=np.degrees(np.arctan2(abs(V[:,0]),-V[:,1]));s=np.sign(V[:,0]);
        X=np.abs(V[:,0]);ax_,az=p["tip"][0]*1.12,p["arm"]+.012*K;dx,dz=ax_-X,az-V[:,2];rho=np.hypot(dx,dz);th=np.arctan2(dz,np.maximum(dx,1e-4));fr=sstep(.02*K,-.03*K,V[:,1])+.55*sstep(.02*K,.06*K,V[:,1]);w_=sstep(.020*K,.055*K,rho)*np.exp(-(rho/(.165*K))**2)*(dz>-.02*K)*sstep(.0,.03*K,X)      # soft pulls running down and inwards from the armpit
        pull=K*.0076*w_*fr*(np.cos(th*9.5+.5+.35*s)*.75+np.cos(th*5.1-.6*s)*.45)
        return pull+K*.0125*z**1.0*(np.cos(np.radians(an*7+25*s))*.7+np.cos(np.radians(an*4+70-20*s)))*sstep(.10,.35,z)
    o,S,out=cloth(m,"tank",TH*.9,"bt_lin",lambda c:c[2]<p["waist"]+.05*K or None,folds=folds,body=BODY,gap=GAP*.8,extra=[(PS,.0062*K if K==1 else .0050)],centre=(0,0,0),rings=2);parts=[o]
    for C_,E in border(out,.0050*K):
        big=E[:,2].max()<p["waist"]+.10*K;parts.append(tape(S,C_,.0105*K,"bt_white",n=150 if big else 80,closed=True,lift=.0010*K if K==1 else .0009,it=1))
        if big:continue
        I=(C_-E)/(.0050*K);n=len(E);k=np.r_[np.arange(n),0];E2=resample(E,84,True);I2=np.array([I[np.argmin(((E-e)**2).sum(1))] for e in E2]);E2=smoothline(E2,2,True);I2=smoothline(I2,6,True);neck=abs(E[:,0].mean())<.02*K;g=[]
        for e,i in zip(E2,I2):
            w=(.0235 if neck else .0200)*K
            if neck:w*=lerp(.55,1.25,sstep(.02*K,-.05*K,e[1]))
            row=[]
            for f,h in((-.012*K,.0004),(-.004*K,.0016),(w*.35,.0024),(w*.80,.0024),(w,.0016),(w*1.02,.0002)):
                q_=e-i*f;l,nn=BODY.near(q_)[:2];d_=(q_-l)@nn;row.append(q_+nn*(max(h*(1 if K==1 else .72),(d_-(.0030 if K==1 else .0048)*K) if f<=0 else (d_-(.0030 if K==1 else .0048)*K)*lerp(1,.45,min(1,f/w)))-d_))
            g.append(row)
        g=np.array(g);H_=np.array([.0004,.0016,.0024,.0024,.0016,.0002])*(1 if K==1 else .72)
        if not neck:      # one point caught in the armpit crease must not pull the red edge in
            for b in range(2,6):o_=g[:,b]-g[:,1];g[:,b]=g[:,1]+np.median([np.roll(o_,s_,0) for s_ in range(-6,7)],0)
        for q_ in range(8):
            if q_<7:g[:,2:]=.5*g[:,2:]+.25*np.roll(g[:,2:],1,0)+.25*np.roll(g[:,2:],-1,0)
            for a in range(len(g)):
                for b in range(2,6):
                    l,nn=BODY.near(g[a,b])[:2];d_=(g[a,b]-l)@nn
                    if d_<H_[b]:g[a,b]+=nn*(H_[b]-d_)
        g=list(g);x=M();x.grid(np.array(g+[g[0]]),"bt_red");o=x.weld(1e-7).obj("under",orient=False)
        if sum(np.array(f.normal)@BODY.near(f.center)[1] for f in o.data.polygons)<0:o.data.flip_normals()
        parts.append(o)
    return parts,S,out
# ---------------------------------------------------------------- wide shorts to below the knee
def PFOLD(V,N):
    """heavy cloth: slanted folds pulling to the outside of the knee, long ones down the outer thigh, front and back middle calm"""
    Z=V[:,2];X=np.abs(V[:,0]);lg=sorted(p["legs"]);cx,cy=[np.interp(Z,[q[0] for q in lg],[q[i] for q in lg]) for i in(1,2)];an=np.arctan2(X-cx,-(V[:,1]-cy));out=np.clip(.35+.65*np.sin(an),0,1);kz=JB[2];w=np.exp(-((Z-kz+.02*K)/(.115*K))**2);s=np.where(V[:,0]>0,0.,.8)
    d=.0070*w*out*np.cos(2*math.pi*(Z-kz)/(.105*K)+2.1*an+s)+.0040*w*np.cos(2*math.pi*(Z-kz)/(.055*K)-1.3*an+s)*(np.cos(an)<.2)
    th=sstep(p["crotch"]+.10*K,p["crotch"]-.02*K,Z)*sstep(kz-.02*K,kz+.10*K,Z);return K**.9*(d+.0060*th*np.clip(np.sin(an),0,1)**2*np.cos(5*an+9*(Z-kz)/K+s))
def build_shorts():
    parts,S,out=build_pants()
    return parts,S,out
def links(C,BS,r,m,lift,flat=False):
    """real chain: links along C, every second one turned upright"""
    C=np.array(C);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);x=[];L=np.linalg.norm(C[1]-C[0])*.80
    for i,(c,t) in enumerate(zip(C,T)):
        nn=BS.near(c)[1];s=np.cross(t,nn);s/=np.linalg.norm(s);n2=np.cross(s,t);u=(s*.88+n2*(.48 if i%2 else -.48)) if flat else s*.93+n2*.37 if i%2==0 else n2*.93-s*.37;x.append(tube([c+t*L*(abs(math.cos(a))**.8*np.sign(math.cos(a)))+u*L*.60*(abs(math.sin(a))**.8*np.sign(math.sin(a))) for a in np.arange(12)*2*math.pi/12],r,m,closed=True,n=5))
    return x
def build_chain(PS):
    """heavy chain: both ends at the wearer's left hip, a long loop down to the knee, pointed heart at the bottom"""
    r=p["chain"];zb=p["chainz"];hem=lambda y:p["tee"][0][0]+p["tailrise"]*rise(y)-(.030 if K==1 else .086)*K;x=[];JX=p["legs"][1][1]
    def at(f,z):
        d=np.array([math.sin(R(f)),-math.cos(R(f)),0]);o_=np.array([lerp(JX*.75,.03*K,sstep(p["crotch"],p["waist"],z)),0,z]);h=PS.ray(o_+d*.5*K,-d);return PS.near(h if h is not None else o_+d*.12*K)[:2]
    f0,f1,fm=p.get('cang',(52,104,80));ends=[]
    for f in(f0,f1):y=at(f,p["waist"]-.10*K)[0][1];ends.append(at(f,hem(y)))
    C=[]
    for t in np.linspace(0,1,70):
        u=abs(2*t-1);e=ends[0] if t<.5 else ends[1];z=lerp(e[0][2]-.010*K,zb,1-u**1.55);f=lerp(fm,f0 if t<.5 else f1,u**.75);l,nn=at(f,z);C.append(l+nn*r*((2.5 if K==1 else 1.9)+.6*(1-u)))
    C=smoothline(np.array(C),9);n=int(np.linalg.norm(np.diff(C,axis=0),axis=1).sum()/(r*5.6));n+=1-n%2;C=resample(C,n);x=links(C,PS,r,"bt_silver",0)
    for (l,nn),c in zip(ends,(C[0],C[-1])):
        X_=np.cross((0,0,1.),nn);X_/=np.linalg.norm(X_);U=np.cross(nn,X_);x.append(rbox(l+nn*.0024*k8+U*.012*K,X_,U,nn,(.0090*k8,.0230*k8,.0034*k8),"fx_band",.5));rc=l+nn*r*1.9-U*.002*K;x.append(tube([rc+U*math.cos(q_)*r*2.6+nn*math.sin(q_)*r*2.6 for q_ in np.arange(16)*2*math.pi/16],r*.62,"bt_silver",closed=True,n=6))
    c=C[np.argmin(C[:,2])];l,nn=PS.near(c)[:2];nn=np.array([nn[0],nn[1],0]);nn/=np.linalg.norm(nn);U=np.array([0,0,1.]);X_=np.cross(U,nn);h=p["heart"];c=c-U*(r*2.2+h*1.06)+nn*r*.6      # heart with a spiked cross on top, point down
    HF=[(0,1.0),(.085,.66),(.30,.60),(.115,.47),(.13,.20),(.27,.34),(.44,.33),(.55,.19),(.54,.0),(.40,-.24),(.20,-.45),(0,-.68)];O=np.array(HF+[(-a,b) for a,b in HF[-2:0:-1]]);m_=M();cn=np.array([0,-.02]);g=[]
    for f,z in((.0,-.150),(.55,-.120),(.93,-.04),(1.,.0),(.93,.04),(.55,.120),(.0,.150)):g.append([c+X_*q[0]*h+U*q[1]*h+nn*z*h for q in [(cn*[0,1]+(o_-cn)*f) if f>.0 else np.array([0,np.clip(o_[1],-.35,.75)]) for o_ in O]])
    m_.grid(np.array(g),"bt_silver",closed=True);o=m_.weld(1e-6).obj("heart");o.data.set_sharp_from_angle(angle=R(32));x.append(o);x.append(tube([c+U*(h*1.02+r*.6)+X_*math.cos(a)*r*1.5+U*math.sin(a)*r*1.5 for a in np.arange(14)*2*math.pi/14],r*.42,"bt_silver",closed=True,n=5));return x
def build_cuffs():
    """wide black leather wristband on the wearer's left: two straps, silver rings, rows of square studs"""
    parts=[];NC=48;an=np.arange(NC)*2*math.pi/NC;di=np.cos(an)[:,None]*u_+np.sin(an)[:,None]*v_;t0,t1=(.785,.960) if K==1 else (.70,.955);ts=np.linspace(t0,t1,7);E=np.array([envelope(ARM,cen(t),di,.15*K,.03*K) for t in ts]);RW_=E.copy();E=np.array([.35*e+.65*np.mean([np.roll(e,k) for k in range(-6,7)],0) for e in np.maximum(E,E.mean(1)[:,None]*.9)]);E=np.maximum(np.maximum(E,.985*E.max(0)*.5+E*.5),RW_+.0005*k8);g=[]
    at=lambda t,i,h:cen(t)+di[i%NC]*(np.interp(t,ts,E[:,i%NC])+h*k8)
    def band(prof,m):
        x=M();x.grid(np.array([[at(t,i,h) for i in range(NC)] for t,h in prof]),m,closed=True);parts.append(x.weld().obj("cuff"))
    L=t1-t0;band([(t0+.01*L,.0006),(t0,.0034),(t0+.012*L,.0062),(t0+.04*L,.0062)]+[(t0+L*s,.0060) for s in(.2,.35,.5,.65,.8)]+[(t1-.04*L,.0062),(t1-.012*L,.0062),(t1,.0034),(t1-.01*L,.0006)],"bt_black");top_=int(round((math.atan2(-u_[1]*0-1,.35)%(2*math.pi))/(2*math.pi)*NC));out=int(NC*.25)      # v_ points up and away from the arm: the outside of the wrist
    for s in(.29,.71):
        c_=t0+L*s;w=L*.155;band([(c_-w,.0050),(c_-w*.96,.0088),(c_-w*.7,.0096),(c_+w*.7,.0096),(c_+w*.96,.0088),(c_+w,.0050)],"bt_black");i0=out-3
        # ring lying flat on the outside, with a short keeper on both sides
        c=at(c_,i0,.0125);n_=di[i0];X_=np.cross(n_,ax);X_/=np.linalg.norm(X_);rr=L*LA*.150;parts.append(tube([c+ax*math.cos(a)*rr+X_*math.sin(a)*rr+n_*(-.0016*k8*abs(math.sin(a))) for a in np.arange(18)*2*math.pi/18],.0021*k8,"bt_silver",closed=True,n=7))
        for sg in(1,-1):parts.append(rbox(c+X_*sg*rr-n_*.0012*k8,X_,ax,n_,(.0042*k8,rr*.42,.0036*k8),"bt_black",.45))
        ns=12 if K==1 else 10;arc=np.linspace(i0+7,i0+NC-7,ns)
        for f in arc:
            i=int(round(f));nn=di[i%NC];q=at(c_,i,.0092);h=min(.0074*k8,w*LA*.62);Y=np.cross(nn,ax);Y/=np.linalg.norm(Y);x=M();b=[q+ax*a*h+Y*b_*h for a,b_ in((-1,-1),(1,-1),(1,1),(-1,1))];mid=[q+nn*.0016*k8+ax*a*h+Y*b_*h for a,b_ in((-1,-1),(1,-1),(1,1),(-1,1))];tp=[q+nn*h*.82+ax*a*h*.14+Y*b_*h*.14 for a,b_ in((-1,-1),(1,-1),(1,1),(-1,1))];x.grid([b,mid,tp],"bt_silver",closed=True);x.add(tp,[(0,1,2,3)],"bt_silver");o=x.weld(1e-7).obj("stud");o.data.set_sharp_from_angle(angle=R(20));parts.append(o)
    return parts
def skull(c,X,U,Nn,r,m,md):
    """chunky skull: broad brow, sunken eyes, cheekbones, tapering jaw with teeth. r = half height"""
    parts=[];x=M();NR,NC=26,40;g=[];W=lambda y:np.interp(y,[-1,-.92,-.70,-.48,-.30,-.05,.25,.55,.80,.94,1],[.0,.34,.46,.50,.66,.80,.84,.76,.54,.28,0]);Dp=lambda y:np.interp(y,[-1,-.92,-.6,-.2,.3,.7,1],[0,.30,.40,.46,.50,.38,0])
    for i in range(NR+1):
        y=-math.cos(math.pi*i/NR);row=[]
        for k in range(NC):
            a=2*math.pi*k/NC;px=W(y)*spow(math.cos(a),.85);pz=Dp(y)*spow(math.sin(a),.85)
            if pz>0:
                for sg in(1,-1):pz-=.26*math.exp(-(((px-sg*.36)/.20)**4+((y-.02-.12*sg*(px-sg*.36))/.17)**4))      # eye hollows
                pz-=.13*math.exp(-((px/.085)**2+((y+.30)/.11)**2));pz+=.07*math.exp(-((y-.27)/.10)**2)*math.exp(-(px/.6)**4)
                pz-=.07*math.exp(-((y+.63)/.035)**2)*(abs(px)<.44)+.045*sum(math.exp(-((px-t)/.030)**2) for t in(-.30,-.10,.10,.30))*math.exp(-((y+.63)/.16)**4)
            if pz<0:pz*=.28      # flat back, lies against the chest
            row.append(np.array(c)+X*px*r+U*y*r+Nn*pz*r)
        g.append(row)
    x.grid(np.array(g),m,closed=True);parts.append(subsurf(x.weld(1e-6).obj("skull"),1));return parts
def seat(ls,S,r,z0):
    """links that sink into the cloth are lifted until the whole ring rests on it; neighbours come along a little so the chain stays even. Only above z0."""
    V=[np.array([v.co[:] for v in o.data.vertices]) for o in ls];C=np.array([v.mean(0) for v in V]);N=np.array([S.near(c)[1] for c in C]);N=smoothline(N,1);N/=np.linalg.norm(N,axis=1,keepdims=True);A=np.zeros(len(ls))
    def low(v,n):
        d=[]
        for q in v:
            h=S.ray(q+n*.030*K,-n)
            if h is not None:d.append((q-h)@n)
        return min(d) if d else 9.
    w=np.array([sstep(z0-.015*K,z0+.015*K,c[2]) for c in C]);b=np.array([low(v,n) for v,n in zip(V,N)]);A=np.clip(.0002*K-b,0,.02*K)*w
    for _ in range(2):A=np.maximum(A,.5*np.maximum(np.roll(A,1),np.roll(A,-1))*w)
    for o,v,n,a in zip(ls,V,N,A):
        for q,e in zip(v,o.data.vertices):e.co=Vector(q+n*a)
    a=np.array([low(v+n*t,n) for v,n,t in zip(V,N,A)]);print("SEAT",who,"links",len(ls),"sunk before",int((b<-.0003*K).sum()),"worst mm",round(b.min()*1000,1),"after, above the skull",int(((a<-.0003*K)&(w>.9)).sum()),"most lifted mm",round(A.max()*1000,1),"mm by link",[round(x*1000,1) for x in A[:len(A)//2+1]])
def build_necklace(TS):
    B2=merge(BODY,TS);n_=p["neck"];zp=p["pend"];C=[]      # flat black strap round the neck, skull on the chest
    bn=dict(a=n_["a"]*.86,yf=n_["yf"]*.80,yb=n_["yb"]*.86,zf=n_["zf"]+.03*K,zs=n_["zs"]+.006*K,zb=n_["zb"]+.014*K);nt=tuple(bn[k] for k in("a","yf","yb","zf","zs","zb"))
    for ph in np.linspace(180,75,14):q_=rim(nt,ph);l,nn=B2.near(q_)[:2];C.append(l+nn*.0030*K)
    e=C[-1]
    for t in np.linspace(.08,1,18):
        x_=e[0]*(1-t)**.85+.010*K*t;z=lerp(e[2],zp,t);h=B2.ray((x_,-1,z),(0,1,0));l,nn=B2.near(h)[:2] if h is not None else (C[-1],np.array([0,-1,0]));C.append(l+nn*.0034*K)
    C=smoothline(resample(np.array(C),52),4);C[0][0]=0;N=[]
    for i,q_ in enumerate(C):l,nn=B2.near(q_)[:2];N.append(nn);C[i]=l+nn*.0012*K
    C=smoothline(C,2);N=smoothline(np.array(N),6);r=p["neckr"];C=np.array([(lambda l,nn:l+nn*max(r*1.9,min((q_-l)@nn,r*2.3)))(*B2.near(q_)[:2]) for q_ in C]);C=smoothline(C,1);A_=np.vstack([(C*MIR)[::-1],C[1:]]);n=int(np.linalg.norm(np.diff(A_,axis=0),axis=1).sum()/(r*6.0));n+=1-n%2;parts=links(resample(A_,n),B2,r,"bt_pend",0,True);seat(parts,B2,r,zp+.075*K)
    e=(C[-1]*np.array([0,1,1]));rs=p["skullr"];hit=lambda z:(lambda h:h if h is not None else np.array([0,e[1],z]))(B2.ray((0,-1,z),(0,1,0)))      # the pendant lies on the chest, tilted like the cloth below it
    a_,b_=hit(e[2]),hit(e[2]-rs*2.1);U=a_-b_;U[0]=0;U/=np.linalg.norm(U);nn=np.array([0,-U[2],U[1]]);X=np.cross(U,nn);c=a_-U*rs*1.02;c=c+nn*max((hit(c[2]+q*rs)-c)@nn for q in(-.7,-.35,0,.35,.7,.95));c=c+nn*(rs*.13+.0008*K);tp_=c+U*rs*.96
    parts.append(tube([tp_+(e-tp_)*.5+(U*math.cos(q)*(np.linalg.norm(e-tp_)*.5+r*1.7)+X*math.sin(q)*r*2.0) for q in np.arange(16)*math.pi/8],r*.85,"bt_pend",closed=True,n=6));return parts+skull(c,X,U,nn,rs,"bt_pend","bt_black")
# ---------------------------------------------------------------- knitted hat: sits on the hair, the ears come out through it
def build_hat():
    """knit beanie: the rolled edge hugs the hair all round, steep front, rounded crown, small local bulges over single hair tips"""
    P_=np.array([tuple(D["Hair"].matrix_world@v.co) for v in D["Hair"].data.vertices]);h_=p["head"];cy=h_["cy"];NC=96;an=np.arange(NC)*2*math.pi/NC;zl=np.array([lerp(h_["z0f"],h_["z0b"],(1-math.cos(a))/2) for a in an]);Pt=np.vstack([P_,P_*MIR])
    a_=np.arctan2(Pt[:,0],-(Pt[:,1]-cy))%(2*math.pi);r_=np.hypot(Pt[:,0],Pt[:,1]-cy);zr=lerp(h_["z0f"],h_["z0b"],(1-np.cos(a_))/2);dz=Pt[:,2]-zr;da=lambda j:abs((a_-an[j]+math.pi)%(2*math.pi)-math.pi)
    R_=[]
    for j in range(NC):m=(da(j)<.24)&(dz>-.020)&(dz<.022);R_.append(np.percentile(r_[m],86) if m.sum()>3 else np.nan)
    R_=np.array(R_);k=np.nonzero(~np.isnan(R_))[0];R_=np.interp(np.arange(NC),np.r_[k-NC,k,k+NC],np.r_[R_[k],R_[k],R_[k]]);h=np.fft.rfft(R_);h[5:]=0;R_=np.fft.irfft(h,NC)+.0035*k8;R_=.5*R_+.5*R_[[(-j)%NC for j in range(NC)]]
    top=h_["top"];n_=2.45;H_=top-zl;NR=30;th=np.linspace(0,math.pi/2,NR+1);TH_=np.array([[th[r]]*NC for r in range(NR+1)])
    def at(t,j):return R_[j]*max(math.cos(t),0)**(2/n_),zl[j]+H_[j]*math.sin(t)**(2/n_)
    # how far hair sticks out of this shape, along the way from the head's middle
    inn=np.zeros((NR+1,NC));Rh=np.interp(a_,np.r_[an,2*math.pi],np.r_[R_,R_[0]]);Hh=top-zr;up=dz>-.004;F_=((r_/Rh)**n_+(np.maximum(dz,0)/Hh)**n_)**(1/n_);out_=np.maximum(0,(1-1/np.maximum(F_,1e-6)))*np.hypot(r_,dz)+.0035*k8*(F_>.97);tq=np.arctan2((np.maximum(dz,0)/Hh)**(n_/2),(r_/Rh)**(n_/2));fr_=np.abs((a_+math.pi)%(2*math.pi)-math.pi)<1.15;big=out_>np.where(fr_,.034 if K==1 else .050,.018)
    print("HAIR",who,"over the plain shape",int((up&(F_>1)).sum()),"of",int(up.sum()),"worst mm",round(out_[up].max()*1000,1),"left alone (tufts by the ears)",int((up&big).sum()))
    for q in np.nonzero(up&(out_>0)&~big)[0]:
        for r in range(NR+1):
            if abs(th[r]-tq[q])<.16:
                for j in np.nonzero(da_:=abs((a_[q]-an+math.pi)%(2*math.pi)-math.pi)*max(.25,math.cos(tq[q]))<.12)[0]:inn[r][j]=max(inn[r][j],out_[q])
    inn=np.maximum(inn,inn[:,[(-j)%NC for j in range(NC)]])      # same on both sides
    I0=np.minimum(inn,.016+(.012 if K==1 else .024)*np.array([sstep(1.2,.8,abs((a+math.pi)%(2*math.pi)-math.pi)) for a in an]));inn=I0.copy()
    for _ in range(60):q_=np.vstack([inn[:1],inn,inn[-1:]]);inn=np.maximum(.2*inn+.2*(q_[:-2]+q_[2:]+np.roll(inn,1,1)+np.roll(inn,-1,1)),I0*.97)
    for _ in range(5):q_=np.vstack([inn[:1],inn,inn[-1:]]);inn=.2*inn+.2*(q_[:-2]+q_[2:]+np.roll(inn,1,1)+np.roll(inn,-1,1))
    inn[-1]=inn[-1].mean();G=np.zeros((NR+1,NC,3))
    for r in range(NR+1):
        for j in range(NC):x_,z_=at(th[r],j);v=np.array([x_/R_[j]**2,(z_-zl[j])/H_[j]**2]);v/=np.linalg.norm(v);x_+=v[0]*inn[r][j];z_+=v[1]*inn[r][j];G[r][j]=(math.sin(an[j])*x_,cy-math.cos(an[j])*x_,z_)
    G=.5*G+.5*G[:,[(-j)%NC for j in range(NC)]]*MIR
    for r_ in range(NR+1):      # slouch: the knit falls over the band behind the head, down to the nape
        t=r_/NR
        for j in range(NC):
            bk=sstep(.15,1,(1-math.cos(an[j]))/2);bk2=sstep(.30,1,(1-math.cos(an[j]))/2);k1=sstep(0,.20,t)*sstep(1.02,.40,t);k2=sstep(0,.11,t)*sstep(.62,.16,t);a_=an[j];fo=sstep(.05,.18,t)*sstep(.95,.60,t)*bk*h_["fold"]
            w_=lambda q,b:math.exp(-(q/b)**2)-.45*math.exp(-((abs(q)-1.9*b)/b)**2);dv=a_-math.pi;f_=fo*sum(k_*w_(t-(t0+sl*dv+cv*dv*dv),b_)*math.exp(-((dv-a0)/wd_)**2) for t0,sl,cv,b_,a0,wd_,k_ in((.20,.05,-.02,.030,.35,1.1,-1.),(.33,-.07,-.03,.034,-.40,1.2,-1.1),(.47,.06,-.05,.036,.25,1.2,-1.),(.62,-.05,-.05,.040,-.2,1.3,-.8),(.27,.16,0,.028,1.15,.55,-.8),(.40,-.17,0,.030,-1.15,.55,-.8)))
            o_=h_["out"]*bk*k1+f_;G[r_][j]+=np.array([math.sin(a_)*(o_*.55),-math.cos(a_)*o_,-h_["drop"]*bk2*k2-.10*h_["drop"]*bk*k1+f_*.3])
        G[r_][:,2]+=h_["peak"]*sstep(.75,1,t)*0
    G[-1]=G[-1].mean(0)+(G[-1]-G[-1].mean(0))*.0+np.stack([np.sin(an),-np.cos(an),0*an],1)*.0015;zc=zl.mean()+.03;x=M();x.grid(G,"bt_hat",closed=True);x.add([*G[-1],G[-1].mean(0)+np.array([0,0,.0002])],[(i,(i+1)%NC,NC) for i in range(NC)],"bt_hat");o,S,out=cloth(x.weld(1e-5),"hat",.0030*k8,"bt_hat2",lambda c:None,centre=(0,cy,zc-.05),rings=3);parts=[o]
    cl=1 if K==1 else 1.5;cu=[];w=.024 if K==1 else .033      # turned-up edge
    for f,h in((-.004,.0),(.0030*cl,-.004),(.0052*cl,.25),(.0054*cl,.6),(.0046*cl,.95),(.0022*cl,1.0),(.0004,.92)):
        ring_=[]
        for j in range(NC):
            q_=G[0][j]*(1-h*.0)+np.array([0,0,h*w]);v_o=np.array([math.sin(an[j]),-math.cos(an[j]),0]);ring_.append(q_+v_o*(f+.0030)*k8 if h>0 and (1-math.cos(an[j]))>.9 else (lambda l,nn,k_:(l+nn*f*k8)*(1-k_)+(q_+v_o*(f+.0030)*k8)*k_)(*S.near(q_)[:2],sstep(.45,.9,1-math.cos(an[j]))))
        cu.append(ring_)
    x=M();x.grid(np.array(cu),"bt_hat2",closed=True);parts.append(subsurf(x.weld(1e-6).obj("cuffhat"),1));HO=Surf.of(parts[-1]);HM=merge(S,HO);zz=[v for v in Pt if v[2]>np.interp(v[1],[cy-.1*k8,cy+.1*k8],[h_["z0f"],h_["z0b"]])+.004];o_=[ (np.array(v)-HM.near(v)[0])@HM.near(v)[1] for v in zz];print("HAIR",who,"points under the hat",len(zz),"outside",sum(x>0 for x in o_),"worst mm",round(max(o_)*1000,1));return parts,S
# ---------------------------------------------------------------- chunky high shoes, red and black
def build_hitops():
    b=p["shoe"];cx=b["cx"];NC=36;ex=2/2.3;ph=np.arange(NC)*360/NC;ff=[(i,*q) for i,q in enumerate(b["foot"])];nf=len(ff);Hs=b["sole"]
    def foot(r,ph=ph):
        yf,zf,yb,zb,w=tab(ff,min(r,nf-1));o=[]
        for a in ph:t=R(a);uu=(1-math.cos(t))/2;egg=1+.06*math.cos(t)*max(0,1-r/3.2)*(1 if math.cos(t)<.4 else 1-2.1*(math.cos(t)-.4));m_=(yf+yb)/2;h=(yb-yf)/2;o.append((cx+w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,uu**.85)+b["toe"]*max(0,1-r/3)*sstep(.42,0,uu)))
        return np.array(o)
    rows=[foot(r) for r in np.linspace(0,nf-1,11)];n0=len(rows);zl=b["foot"][-1][1];zt=b["top"];NZ=8;zk=[BN[k][2] for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];yk=[BN[k][1]*.7+.006*K for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];di=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);last=rows[-1]
    for r in range(1,NZ+1):
        s=r/NZ;z=lerp(zl,zt,s);c=np.array([cx,np.interp(z,zk,yk),z]);e=envelope(LEGL,c,di,.3*K,.04*K);e=.35*e+.65*np.mean([np.roll(e,k) for k in range(-9,10)],0)+(.0190-.0020*s+.0175*sstep(.70,1,s)**1.3)*K;q=c+di*e[:,None];w=sstep(0,.5,s);q=q*w+(last+np.array([0,0,z-zl]))*(1-w);q[:,2]=z+(.010*s*np.cos(np.radians(ph))+.012*sstep(.7,1,s)*np.abs(np.sin(np.radians(ph))))*K;rows.append(q)
    RW=np.array(rows)
    for _ in range(3):Q_=RW.copy();Q_[n0-1:-3]=.3*RW[n0-2:-4]+.4*RW[n0-1:-3]+.3*RW[n0:-2];RW=Q_
    lim=.0085*K;RW[:,:,0]=np.where(RW[:,:,0]<lim*2,lim+lim*np.exp((np.minimum(RW[:,:,0],lim*2)-lim*2)/lim),RW[:,:,0])
    x=M();x.grid(RW,"bt_shoe",closed=True);FT=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]);o,S,out=cloth(x.weld(),"shoe",TH*1.2,"bt_shoe",lambda c:c[2]>zl*.95 or None,centre=(cx,-.02*K,0),body=FT,gap=.003*K,rings=2);parts=[o]
    parts.append(tube(resample(RW[-1],52,True),.0052*K,"bt_shoer",closed=True,n=8))      # red edge of the flared collar
    # thick white sole: smooth wall, step in front of the heel
    n2=120;p2=np.arange(n2)*360/n2;ol=foot(.95,p2);cy=ol[:,1].mean();uo=(cy-ol[:,1])/(cy-ol[:,1].min());zb_=-.0075*max(K,.75);ar=np.array([sstep(-.42,-.36,u)*sstep(.10,-.12,u) for u in uo]);SG=[]
    for f,h in((.90,0),(.985,0),(1.020,.03),(1.050,.10),(1.062,.30),(1.066,.58),(1.060,.62),(1.030,.64),(1.030,.69),(1.074,.72),(1.082,.75),(1.082,.92),(1.068,.985),(1.02,1.0),(.95,1.0)):
        h_=h+ar*max(0,.42-h)*.95;SG.append(np.stack([cx+(ol[:,0]-cx)*f,cy+(ol[:,1]-cy)*(1+(f-1)*.60),zb_+h_*(Hs-zb_)+b["toe"]*np.array([sstep(.55,1,u) for u in uo])*(1-.35*h)],1))
    SG=np.array(SG);SG[:,:,0]=np.maximum(SG[:,:,0],.0030*K);x=M();x.grid(SG,"bt_sole",closed=True);g=SG[0];h=n2//2;x.grid([[g[j]*(1-t)+g[(n2-j)%n2]*t for t in np.linspace(0,1,4)] for j in range(h+1)],"bt_sole");so=x.weld().obj("sole");so.data.set_sharp_from_angle(angle=R(38));parts.append(so)
    # ribbed sock above the collar
    z0,z1=p["sock"];rows=[]
    for r,z in enumerate(np.linspace(zt-.055*K,z1,8)):
        c=np.array([cx,np.interp(z,zk,yk),z]);e=envelope(LEGL,c,di,.3*K,.04*K);e=.5*e+.5*np.mean([np.roll(e,k) for k in range(-3,4)],0);rows.append(c+di*(np.minimum(e,.085*K)+(.0040+.0016*math.sin(r*2.2)*(r<7)+.0012*(r>=6))*K)[:,None])
    x=M();x.grid(np.array(rows),"bt_sock",closed=True);sk,_,_=cloth(x.weld(),"sock",TH*.8,"bt_sock",lambda c:None,centre=(cx,.01*K,0),body=FT,gap=.0016*K,rings=1);parts.append(sk)
    # tongue panel, three wide red straps with a stitched end
    fl_=resample(np.array([RW[r][0] for r in range(3,len(RW)-2)]),60);wd=b["foot"][3][4]
    def on(x_,s,S_=S):
        c=fl_[int(np.clip(s,0,1)*59)];q_=c+np.array([x_,0,0]);dn=np.array([0,-.70,.70]);h=S_.ray(q_+dn*.12*K,-dn);return h if h is not None else S_.near(q_)[0]
    SP=S;w=p["strapw"]
    for i,(s0,hw) in enumerate(p["straps"]):
        L=[on(wd*hw*t,s0+.035*t*t*(-1 if i<2 else 0),SP) for t in np.linspace(-1,1,25)];a,b_=L[0],L[-1];t_=tape(SP,smoothline(np.array(L),4),w,"bt_shoes",n=34,lift=.0046*K,it=2);parts.append(t_)
        ST=merge(SP,Surf.of(t_));e=[on(wd*hw*t,s0+.035*t*t*(-1 if i<2 else 0),ST) for t in np.linspace(.30,.96,9)];t2=tape(ST,smoothline(np.array(e),2),w*.74,"bt_shoes",n=16,lift=.0022*K,it=1);parts.append(t2)      # doubled end on the outside
    return parts,S
exec(open(W+"/rig_bt.py",encoding="utf8").read())
