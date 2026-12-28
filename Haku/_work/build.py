"""blender -b scene_<who>.blend -P build.py -- <who> : Haku shape model -> ../Haku v3 - <Who>.blend"""
import os;W=os.path.dirname(os.path.abspath(__file__));exec(open(W+"/kit.py",encoding="utf8").read())
MATS.update(hk_white=((.76,.75,.71),.8,0),hk_white_s=((.76,.75,.71),.8,0),hk_white2=((.62,.61,.58),.85,0),fx_black=((.022,.070,.36),.8,0),fx_lining=((.045,.20,.45),.85,0),fx_trouser=((.060,.290,.640),.85,0),fx_band=((.050,.240,.55),.85,0),
 hk_sash=((.17,.055,.25),.7,0),hk_sash2=((.13,.040,.20),.7,0),hk_strap=((.40,.29,.17),.7,0),hk_sole=((.47,.36,.22),.8,0),hk_sole2=((.25,.17,.095),.8,0))
corner=lambda v:bpy.app.driver_namespace.__setitem__("corner",v);k8=K**.8;HR=p["haori"]["rows"];TE=p["haori"]["end"]
def calm(af):
    KW=np.linspace(-.24,.24,9);w=np.exp(-(KW/.15)**2);w/=w.sum()
    def f(t,ang,c,di):A=np.array([af(min(1,max(.10,t+k)),ang,cen(min(1,max(.10,t+k))),di) for k in KW]);return .55*np.tensordot(w,A,1)+.45*A[2:7].max(0)
    return f
def slit(q,grow=0.,low=None):
    """the open shoulder: front half of the seam between body and sleeve"""
    m=np.array([abs(q[0]),q[1],q[2]]);r,t=sleeve_t(m);d=m-cen(t);a=math.degrees(math.atan2(d@v_,d@u_))%360
    if grow and (m[0]<p['tip'][0]*(.62 if K==1 else .76) or r>.13*K):return False
    A=(a+70)%360;return .085-grow*.13<t<.265+grow*.11 and 38-(grow if low is None else low)*22<A<(272 if K==1 else 264)+(grow if low is None else low)*22
# ---------------------------------------------------------------- blue shirt below, only seen in the open shoulder
def build_under():
    end,ease=p["tee_sleeve"];af=armfit();q=dict(rows=p["tee"],neck=p["neck"],tip=p["tip"])
    m,_=upper(q,None,"fx_black",BODY,GAP,8,dict(t0=.17,n=6,end=end,fn=lambda t,ang,c,di:af(t,ang,c,di)+GAP*1.4+ease))
    return cloth(m,"under",TH*.7,"fx_lining",lambda c:None,body=BODY,gap=GAP*.8,rings=2)
def wrap(S,c,zf,prof,m,n=96,name="wrap",smooth=3):
    """soft band round S: at every angle the widest point below the band, evened out. prof: rows of (height 0..1, lift(angle))"""
    an=np.arange(n)*2*math.pi/n;R_=[];Z_=[]
    for a in an:
        d=np.array([math.sin(a),-math.cos(a),0]);z0,z1=zf(math.degrees(a));r=0
        for z in np.linspace(z0,z1,5):
            o=np.array([c[0],c[1],z]);h=S.ray(o+d*.45*K,-d)
            if h is not None:r=max(r,(h-o)@d)
        R_.append(r);Z_.append((z0,z1))
    R_=np.array(R_)
    for _ in range(smooth):R_=np.maximum(R_,.25*np.roll(R_,1)+.5*R_+.25*np.roll(R_,-1))
    G=[]
    for v,f in prof:G.append([np.array([c[0]+math.sin(a)*(r+f(math.degrees(a))),c[1]-math.cos(a)*(r+f(math.degrees(a))),lerp(z0,z1,v)]) for a,r,(z0,z1) in zip(an,R_,Z_)])
    x=M();x.grid(np.array(G),m,closed=True);o=x.weld(1e-7).obj(name);f=o.data.polygons[n*(len(G)//2)+3];cc=np.array(f.center)-np.array([c[0],c[1],f.center[2]])
    if np.array(f.normal)@cc<0:o.data.flip_normals()
    return subsurf(o,1)
def open_seam(m,V):
    """leaves out the first two rows of sleeve cloth next to the shoulder seam, front and top: the edge follows the seam cleanly"""
    sl=[n.endswith("_s") for n in m.m];bv={i for f,s in zip(m.f,sl) if not s for i in f};r1={i for i,(f,s) in enumerate(zip(m.f,sl)) if s and any(j in bv for j in f)};v1={j for i in r1 for j in m.f[i]};r2={i for i,(f,s) in enumerate(zip(m.f,sl)) if s and i not in r1 and any(j in v1 for j in f)}
    def an(i):q=V[list(m.f[i])].mean(0);q=np.array([abs(q[0]),q[1],q[2]]);d=q-cen(sleeve_t(q)[1]);return math.degrees(math.atan2(d@v_,d@u_))%360
    A0,A1=ENV('A0',34),ENV('A1',276 if K==1 else 275);print('ENDS',who,[(round((an(i)+70)%360),np.round(V[list(m.f[i])].mean(0),3).tolist()) for i in r1 if V[m.f[i][0]][0]>0][::4]);out={i for i in r1 if A0<(an(i)+70)%360<A1};ov=[set(m.f[i]) for i in out];out|={i for i in r2 if K<1 and 58<(an(i)+70)%360<256 and any(len(o&set(m.f[i]))>1 for o in ov)}
    ed=lambda f:[(min(a,b),max(a,b)) for a,b in zip(f,f[1:]+f[:1])];cn={}
    for i,f in enumerate(m.f):
        for e in ed(f):cn.setdefault(e,[]).append(i in out)
    nb={}
    for (a,b),c in cn.items():
        if len(c)==2 and c[0]!=c[1]:nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
    near_={};[near_.setdefault(a,set()).add(b) for i,f in enumerate(m.f) if i not in out for e in ed(f) for a,b in(e,e[::-1])]
    for _ in range(4):      # round both ends of the opening, then even out the cloth beside it
        W_=V.copy()
        for a,n in nb.items():
            if len(n)==2:W_[a]=.5*V[a]+.25*(V[n[0]]+V[n[1]])
        V[:]=W_
        for a in {b for q in nb for b in near_.get(q,()) if b not in nb and abs(V[b][0])>1e-6}:W_[a]=.65*V[a]+.35*np.mean([V[b] for b in near_[a]],0)
        V[:]=W_
    for a in nb:      # narrow slit: the sleeve edge comes close to the seam
        if a not in bv:
            b=min((b for b in nb if b in bv and V[b][0]*V[a][0]>0),key=lambda b:np.linalg.norm(V[b]-V[a]));V[a]+=(V[b]-V[a])*.12
    m.v=[tuple(v) for v in V];return [i for i in range(len(m.f)) if i not in out]
def topfolds():
    c0=creases(FR,BK,1.55 if K==1 else 1.25);zs=p["sash"][1]
    def fn(V,N):
        d=c0(V,N);Z=V[:,2];X=np.abs(V[:,0]);cy=np.interp(Z,[r[0] for r in HR],[(r[2]+r[3])/2 for r in HR]);a=np.interp(Z,[r[0] for r in HR],[r[1] for r in HR]);f=np.degrees(np.arctan2(V[:,0],-(V[:,1]-cy)));r=np.radians(f)
        ph=2*math.pi*f/17+.8*np.sin(3*r+.7)+.5*np.sin(5*r+2);h=(.085+.040*np.sin(4*r+1.1)+.018*np.sin(9*r))*K**.8;e=np.clip(1-(Z-zs-.004*K)/h,0,1);e=e*e*(3-2*e)
        return d+.0125*K**.85*np.cos(ph)*e*(.75+.25*np.sin(7*r+.4))*(X<a*1.08)*(Z<p["arm"]-.03*K)      # small gathers standing up from the sash
    return fn
# ---------------------------------------------------------------- white top: round closed neck, wide elbow sleeves, open shoulders
EDGE=[]
def clear_sleeve(m):
    """the free sleeve hangs beside the body and the sash, never inside them"""
    V=np.array(m.v);sv={i for f,s in zip(m.f,m.m) if s.endswith("_s") for i in f};E,_c=m.edges();NB=[[] for _ in V];g=(.014 if K==1 else .030)*K;zt=HR[2][0]
    for a,b in E:NB[a].append(b);NB[b].append(a)
    def push():
        n=0
        for i in sv:
            q=V[i];s=1 if q[0]>0 else -1;t=sleeve_t(q*np.array([s,1,1]))[1];w=sstep(.34,.50,t)
            if w<=0 or q[2]>p["arm"]:continue
            a,yf,yb=tab(HR,max(zt,q[2]));a+=g;h=(yb-yf)/2+g;yy=(abs(q[1]-(yf+yb)/2)/h)**(2/SE)
            if yy<1:
                l=a*(1-yy)**(SE/2)
                if abs(q[0])<l:V[i][0]=s*lerp(abs(q[0]),l,w);n+=1
        return n
    n=push()
    for _ in range(6):
        Q=V.copy()
        for i in sv:
            w=sstep(.40,.55,sleeve_t(V[i]*np.array([np.sign(V[i][0]),1,1]))[1])
            if w>0 and len(NB[i])>3:Q[i]=V[i]*(1-.5*w)+V[NB[i]].mean(0)*.5*w
        V[:]=Q;push()
    m.v=[tuple(v) for v in V];print("SLEEVE clear",n)
def build_top(PS,US):
    q=p["haori"];af=calm(armfit(S=merge(ARM,Surf(US.P,[f for f in US.F if min(US.P[i][0] for i in f)>p["tip"][0]*.98]))));w0,w1=q["wide"]
    def fn(t,ang,c,di):s=sstep(.18,.40,t);dn=np.clip(-np.sin(ang),0,1);return af(t,ang,c,di)+GAP*1.4+s*(w0+w1*dn**1.1*(.72+.28*sstep(.4,TE,t)))+K*(.0030*np.cos(4*ang+6*t)+.0040*dn*np.cos(7*ang+5*t))*s
    m,_=upper(q,None,"hk_white",merge(BODY,US),GAP*1.1,12,dict(t0=.19,n=14,end=TE,fn=fn,pin=.72,mat="hk_white_s"));clear_sleeve(m);V=np.array(m.v);k=open_seam(m,V);print("SLIT",who,len(m.f)-len(k),"faces open");m.f=[m.f[i] for i in k];m.m=[m.m[i] for i in k]
    u=sorted({i for f in m.f for i in f});re={v:i for i,v in enumerate(u)};m.v=[m.v[i] for i in u];m.f=[tuple(re[i] for i in f) for f in m.f]
    def lin(c):
        m_=np.array([abs(c[0]),c[1],c[2]])      # inside of the sleeves only, never round the armpit
        if m_[2]<p['sash'][1]+.11*K and m_[0]<q['tip'][0]*1.05:return False      # the lower hem is always below the sash
        if m_[2]>q['neck']['zf']-.05*K and m_[0]<q['tip'][0]*.75:return None
        return sleeve_t(m_)[1]>(.30 if K==1 else .42) and m_[0]>q['tip'][0]*1.05
    f0=topfolds()
    o,S,out=cloth(m,"top",TH,"hk_white2",lin,folds=f0,body=BODY,gap=GAP,extra=[(US,.0040*K if K==1 else .0034),(PS,.0050*K)],rings=2);parts=[o];bz=[]
    for C_,E in border(out,.0060*K):
        z=E[:,2]
        if z.min()>q["neck"]["zf"]-.03*K:parts+=collar(E)
        elif z.max()<p["waist"]+.03*K:pass
        else:
            sl_=sleeve_t(np.abs(E.mean(0))*np.array([1,0,1])+np.array([0,E.mean(0)[1],0]))[1]<.40;parts.append(tape(S,C_,(.0070 if sl_ else .0095)*K,"hk_white2",n=64,closed=True,lift=.0018*K,it=1));parts[-1].name="slit" if sl_ else "slvhem";EDGE.append((parts[-1],np.array(C_)))
    return parts,S,out
def collar(E):
    """wide loose standing band, a little away from the neck; the shirt collar below it shows inside"""
    E=smoothline(resample(E,72,True),6,True);c=E.mean(0);d=E-c;d[:,2]=0;d/=np.linalg.norm(d,axis=1,keepdims=True);h=p["colh"];pr=[]
    for nm,m_,in_,pf in(("collar","hk_white",0.,[(-.0010,-.12),(.0030,-.07),(.0060,.08),(.0092,.42),(.0124,.80),(.0133,.95),(.0122,1.02),(.0100,.98),(.0084,.70),(.0052,.32),(.0012,.0)]),("shirtcollar","fx_black",-.0062,[(.0030,-.05),(.0056,.40),(.0092,.90),(.0094,1.02),(.0076,1.11),(.0056,1.04),(.0040,.70),(.0006,.15),(-.0050,-.12),(-.0125,-.50)])):
        lap=lambda e:(lambda f:.0026*sstep(-34,-31,f)*sstep(75,10,f))(math.degrees(math.atan2(e[0]-c[0],-(e[1]-c[1])))) if m_=='hk_white' else 0.;G=np.array([[e+q*(o_+in_+lap(e))*K+np.array([0,0,h*z*(1+.05*math.sin(3*k*2*math.pi/72+.5))]) for k,(e,q) in enumerate(zip(E,d))] for o_,z in pf]);x=M();x.grid(G,m_,closed=True);o=x.weld(1e-7).obj(nm);bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(o.data);bm.free();f=o.data.polygons[72*2+5];fc=np.array(f.center)-c
        if np.array(f.normal)@np.array([fc[0],fc[1],0])<0:o.data.flip_normals()
        o=subsurf(o,1);o.name=nm;pr.append(o);EDGE.append((o,E))
    return pr
# ---------------------------------------------------------------- the tunic below the sash: front panel and two back halves, open at the sides and over the tail
def build_panels(PS):
    z0,z1=p["panel"];cy=(HR[1][2]+HR[1][3])/2;NZ=16;nA=120;an=np.arange(nA)*2*math.pi/nA;zs=np.linspace(z1,z0,NZ+1);RR=np.zeros((NZ+1,nA))
    for i,z in enumerate(zs):
        for j,a in enumerate(an):
            d=np.array([math.sin(a),-math.cos(a),0]);o=np.array([0,cy,z]);h=PS.ray(o+d*.45*K,-d);RR[i,j]=(h-o)@d if h is not None and (h-o)@d>0 else 0
    for i in range(NZ+1):      # bridges the gap between the legs
        x_=np.sin(an)*RR[i];y_=-np.cos(an)*RR[i]
        for j,a in enumerate(an):
            u=np.array([math.sin(a),-math.cos(a)]);best=RR[i,j]
            for k in range(1,12):      # chord between neighbours on both sides
                A_=np.array([x_[j-k],y_[j-k]]);B_=np.array([x_[(j+k)%nA],y_[(j+k)%nA]]);M_=np.array([u,A_-B_]).T
                if abs(np.linalg.det(M_))>1e-9:t_,s_=np.linalg.solve(M_,A_);best=max(best,t_) if 0<=s_<=1 else best
            RR[i,j]=best
        if i:RR[i]=np.maximum(RR[i],RR[i-1]*.985)
    for _ in range(3):RR=.25*np.roll(RR,1,1)+.5*RR+.25*np.roll(RR,-1,1)
    parts=[];SS_=[]
    def panel(f0,f1,name,lo=0.,vent=0):
        x=M();G=[];n=26
        for i,z in enumerate(zs):
            t=i/NZ;row=[]
            for j in range(n+1):
                u=j/n;a0,a1=f0,f1
                if vent>0:a0=f0+vent*sstep(0,.55,t)      # back halves: opening round the tail
                if vent<0:a1=f1+vent*sstep(0,.55,t)
                f=R(lerp(a0,a1,u));r_=np.interp(f%(2*math.pi),np.r_[an,2*math.pi],np.r_[RR[i],RR[i][0]]);ed=max(0,1-min(u,1-u)/.14)
                w=K**.85*(.0085+(.0030 if name=='pfront' else 0)*min(1,3*t)+(0 if name!='pfront' else float(np.interp((p['sash'][0]-z)/(p['sash'][0]-z0),[0,.15,.5,1],[0,1,.7,0]))*(.0068/K**.85 if K<1 else .0040)+((.0030+.0090*sstep(22,48,abs(lerp(f0,f1,u))))/K**.85*sstep(0,.27,(p['sash'][0]-z)/(p['sash'][0]-z0))+.0029/K**.85*sstep(0,.5,(p['sash'][0]-z)/(p['sash'][0]-z0)) if K<1 and name=='pfront' else 0))+.0045*t+.0040*t*math.cos(R(lerp(f0,f1,u)*7+20))+.0075*(1-t)**1.5*math.cos(R(lerp(f0,f1,u)*20))*(1-ed)+.0020*t*ed);row.append(np.array([math.sin(f)*(r_+w),cy-math.cos(f)*(r_+w),z+lo*t]))
            G.append(row)
        x.grid(np.array(G),"hk_white");o,S,out=cloth(x.weld(1e-7),name,TH*.9,"hk_white2",lambda c:True,body=None,extra=[(PS,.0050*K)],centre=(0,cy,z0),rings=2);parts.append(o);SS_.append(S)
        for C_,E in border(out,.0085*K):parts.append(tape(S,C_,.0085*K,"hk_white",n=150,closed=True,lift=.0010*K,it=0));parts[-1].name="panelhem"
    fs,bs=p["panelf"],p["panelb"];panel(-fs,fs,"pfront");panel(180+p["vent0"],360-bs,"pbackr",.006*K,p["vent"]);panel(bs,180-p["vent0"],"pbackl",.006*K,-p["vent"]);return parts,merge(*SS_)
TK=.0030*K**.85
def ribbon(C,A,N,W,m,wave,nu=9):
    """cloth strip with thickness: centre line C, across direction A, up N, width W(t), wave(t,u) = pleats"""
    n=len(C);G=[]
    for i in range(n):
        t=i/(n-1);w=W(t);u=np.linspace(-.5,.5,nu);r=[C[i]+A[i]*w*x+N[i]*wave(t,x) for x in u];th=lambda x:TK*.5*(1-.55*abs(2*x)**4);G.append([q+N[i]*th(x) for q,x in zip(r,u)]+[q-N[i]*th(x) for q,x in zip(r[::-1],u[::-1])])
    G=np.array(G);x=M();x.grid(G,m,closed=True)
    for g in(G[0],G[-1]):x.add(g,[(a,a+1,2*nu-2-a,2*nu-1-a) for a in range(nu-1)],m)
    o=x.weld(1e-7).obj("ribbon");f=o.data.polygons[(n//2)*2*nu+nu//2];q=np.array(f.center)-C[n//2]
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(o.data);bm.free();return subsurf(o,1)
# ---------------------------------------------------------------- sash, knotted in front (a little to the wearer's left), two hanging ends
def build_sash(TS,PS,PN):
    TS=Surf(TOUT["V"],[f for f,m_ in zip(TOUT["F"],TOUT["m"]) if not m_.endswith("_s")])      # the body only, never a hanging sleeve
    MS=merge(TS,PS,PN);z0,z1=p["sash"];cy=(HR[1][2]+HR[1][3])/2;tl=lambda a:(-.010 if K==1 else .012)*K*math.cos(math.radians(a))
    fo=lambda k,ph:(lambda a:(.0062+.0016*math.cos(math.radians(a*2+ph))+k)*K)
    prof=[(.02,lambda a:-.001*K),(.0,fo(-.001,0)),(.12,fo(.0014,40)),(.25,fo(-.0016,90)),(.38,fo(.0016,130)),(.52,fo(-.0014,200)),(.66,fo(.0018,250)),(.80,fo(-.0012,300)),(.93,fo(.0012,20)),(1.,fo(-.001,60)),(.98,lambda a:-.001*K)]
    band=wrap(MS,(0,cy),lambda a:(z0+tl(a),z1+tl(a)),prof,"hk_sash",n=96,name="sash");parts=[band];SB=merge(MS,Surf.of(band));f0=17.;zk=(z0+z1)/2+tl(f0)
    d=np.array([math.sin(R(f0)),-math.cos(R(f0)),0]);h=SB.ray(np.array([0,cy,zk])+d*.4*K,-d);n_=d*.97+np.array([0,0,.1]);n_/=np.linalg.norm(n_);X=np.cross((0,0,1.),n_);X/=np.linalg.norm(X);U=np.cross(n_,X)
    X=-X if X[0]<0 else X;TK=.0030*K**.85
    def tail(f1,L,w,lift,bow,sk,sd):      # hangs from the knot, opens into a slight fan, slanted end
        C=[];NN=[]
        for t in np.linspace(0,1,24):
            f=lerp(f0,f1,t)+bow*math.sin(math.pi*t);z=zk-.004*K-L*t;dd=np.array([math.sin(R(f)),-math.cos(R(f)),0]);o=np.array([0,cy,z]);g=SB.ray(o+dd*.4*K,-dd);C.append((g if g is not None else C[-1]));NN.append(dd)
        C=smoothline(np.array(C),5);NN=np.array(NN);k=np.linspace(0,1,24)[:,None];C=C+NN*(lift+.004*K*(1-k)**2+.0035*K*k**2);A=np.cross((0,0,1.),NN);A=A/np.linalg.norm(A,axis=1,keepdims=True);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);A=A-T*np.einsum("ij,ij->i",A,T)[:,None];N2=np.cross(T,A);N2*=np.sign(np.einsum("ij,ij->i",N2,NN))[:,None]
        C2=C.copy();o=ribbon(C2,A,N2,lambda t:w*lerp(.50,1.22,t**.8),"hk_sash",lambda t,u:.0032*K*math.cos(2*math.pi*(u*1.55+sd))*lerp(1.,.55,t));V0=np.array([v.co for v in o.data.vertices]);d=((V0-C[-1])@T[-1]);
        for v,q in zip(o.data.vertices,V0):      # slanted cut
            e=sstep(-.045*K,0,(q-C[-1])@T[-1]);v.co=q+T[-1]*e*sk*((q-C[-1])@A[-1])
        return o
    parts+=[tail(f0+13,.290*K**.9,.052*K,.0085*K,2.5,.45,.10),tail(f0-1.5,.238*K**.9,.050*K,.0140*K,-1.5,-.45,.42)]
    kc=h+n_*.0100*K
    def loop(sg,L,hh,w,drop,ns):      # folded loop: goes out from the knot, turns and comes back below itself
        a=R(drop);D=X*sg*math.cos(a)-U*math.sin(a);AC=np.cross(n_,D);AC/=np.linalg.norm(AC);t=np.linspace(0,1,30);cur=np.radians(20)
        out_=L*np.sin(math.pi*t)**.80;up=hh*np.sin(2*math.pi*t)*(.55+.45*np.sin(math.pi*t));C=np.array([kc+D*(x+.004*K)+n_*(y+.0015*K-.55*x*x/(.20*K)) for x,y in zip(out_,up)]);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);A=np.tile(AC,(30,1));N2=np.cross(T,A);N2/=np.linalg.norm(N2,axis=1,keepdims=True)
        return ribbon(C,A,N2,lambda t:w*(.42+.58*math.sin(math.pi*t)**.7),"hk_sash",lambda t,u:.0026*K*math.cos(2*math.pi*(u*1.5+ns))*(1-.55*math.sin(math.pi*t)))
    parts+=[loop(1,.066*K,.0125*K,.046*K,17,.2),loop(-1,.058*K,.0120*K,.044*K,24,.55)]
    g=[];nn,mm=26,13      # the knot itself: a band of cloth wrapped once round the middle, with creases running round it
    for i in range(nn):
        a=2*math.pi*i/nn;r=[]
        for j in range(mm):
            u=j/(mm-1)*2-1;s_=(1-.42*abs(u)**3);cr=1+.085*math.cos(2*math.pi*(1.6*u+.12*math.sin(a+.6)));r.append(kc+n_*(.0045*K)+X*(.0150*K*u*(1+.10*math.cos(a))+.0030*K*math.cos(a))+U*(.0205*K*math.sin(a)*s_*cr)+n_*(.0135*K*math.cos(a)*s_*cr))
        g.append(r)
    x=M();x.grid(np.array(g+[g[0]]),"hk_sash");o=x.weld(1e-7).obj("knot");f=o.data.polygons[mm//2]
    if np.array(f.normal)@(np.array(f.center)-kc-n_*.0045*K)<0:o.data.flip_normals()
    parts.append(subsurf(o,1));return parts,SB
# ---------------------------------------------------------------- gathered trousers, closed by a narrow band under the knee
def PFOLD(V,N):
    """gathers above the leg bands and small ones under the sash at the sides; front and back middle stay plain"""
    Z=V[:,2];lg=sorted(p["legs"]);cx,cy=[np.interp(Z,[r[0] for r in lg],[r[i] for r in lg]) for i in(1,2)];b=np.arctan2(np.abs(V[:,0])-cx,-(V[:,1]-cy));s=np.where(V[:,0]<0,.9,0.);z0=p["hem"]+p["cuffh"]*.6
    h=(.085+.035*np.sin(3*b+.6+s)+.015*np.sin(7*b+s))*K**.75;e=np.clip(1-(Z-z0)/h,0,1);e=e*e*(3-2*e);d=.0088*K**.8*np.cos(14*b+.8*np.sin(2*b+s)+s)*e*(Z<p["crotch"]-.05*K)*np.clip((Z-p['hem']-p['cuffh']*.35)/(p['cuffh']*.55),0,1)
    hp=sorted(p["hips"]);yc=np.interp(Z,[r[0] for r in hp],[(r[2]+r[3])/2 for r in hp]);f=np.degrees(np.arctan2(np.abs(V[:,0]),-(V[:,1]-yc)));w=np.clip((f-38)/18,0,1)*np.clip((142-f)/18,0,1);z1=p["sash"][0];e=np.clip(1-(z1-Z)/((.075+.02*np.sin(np.radians(f)*7+s))*K**.8),0,1)
    return d+.0085*K**.8*np.cos(2*math.pi*f/15+s)*w*e*e*(3-2*e)*(Z>p["crotch"]+.02*K)
def build_gathered():
    parts,S,out=build_pants()
    for o in parts[1:]:bpy.data.objects.remove(o)
    PL=Surf(S.P,[f for f in S.F if min(S.P[i][0] for i in f)>-1e-6]);_,cx,cy,a,b=p["legs"][-1];h=p["hem"];w=p["cuffh"];l=lambda q:(lambda a_:q*K)
    cf=wrap(PL,(cx,cy),lambda a_:(h-.006*K,h-.006*K+w),[(.12,l(-.0040)),(0.,l(.0005)),(.10,l(.0042)),(.5,l(.0050)),(.9,l(.0042)),(1.,l(.0010)),(.92,l(-.0040)),(.86,l(-.0200))],"fx_band",n=64,name="cuff");SC_=merge(PL,Surf.of(cf));tie=[];fz=52.;zz=h+w*.45      # tied at the outer front
    dd=np.array([math.sin(R(fz)),-math.cos(R(fz)),0]);on=lambda f,z:(lambda e:SC_.ray(np.array([cx,cy,z])+e*.3*K,-e))(np.array([math.sin(R(f)),-math.cos(R(f)),0]));kp=on(fz,zz)+dd*.0045*K;Xt=np.array([-dd[1],dd[0],0])
    for sg,L in((1,.062),(-1,.054)):
        C=np.array([kp+Xt*sg*(.004+.020*t)*K+np.array([0,0,-L*K*t])+dd*(.004*math.sin(math.pi*t)+.002)*K for t in np.linspace(0,1,14)]);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);A=np.cross(np.tile(dd,(14,1)),T);A/=np.linalg.norm(A,axis=1,keepdims=True);N_=np.cross(T,A);N_*=np.sign(N_@dd)[:,None];tie.append(ribbon(C,A,N_,lambda t:.0145*K*(1+.25*t),"fx_band",lambda t,u:.0012*K*math.cos(6*u+sg),nu=5))
    x=M();x.grid([[kp+Xt*.0095*K*math.cos(q)*math.sin(f)+np.array([0,0,1])*.0085*K*math.cos(f)+dd*.0065*K*math.sin(q)*math.sin(f) for q in np.arange(12)*math.pi/6] for f in np.linspace(.05,math.pi-.05,7)],"fx_band",closed=True);kn=x.weld(1e-7).obj("tieknot")
    if np.array(kn.data.polygons[40].normal)@(np.array(kn.data.polygons[40].center)-kp)<0:kn.data.flip_normals()
    tie.append(subsurf(kn,1));return [parts[0],cf,mirror(cf)]+tie+[mirror(q) for q in tie],S,out
# ---------------------------------------------------------------- flat sandals: one sole in the shape of the foot, V-shaped toe strap
def build_sandals():
    FV=np.array([v for v,l in zip(sV,leg) if v[0]>0 and v[2]<.10*K]);FT=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<.16*K);z0,z1=p["sole"];y0,y1=FV[:,1].min(),FV[:,1].max();L=y1-y0;ys=np.linspace(y0,y1,15);lo=[];hi=[]
    for y in ys:q=FV[(abs(FV[:,1]-y)<L*.045)&(FV[:,2]<.055*K)];lo.append(q[:,0].min());hi.append(q[:,0].max())
    lo,hi=np.array(lo),np.array(hi)
    for _ in range(3):lo[1:-1]=.25*lo[:-2]+.5*lo[1:-1]+.25*lo[2:];hi[1:-1]=.25*hi[:-2]+.5*hi[1:-1]+.25*hi[2:]
    mg=.0060*k8;n=64;an=np.arange(n)*2*math.pi/n;ym=(y0+y1)/2;ol=[]
    for a in an:      # outline: rounded ends, sides follow the foot
        yy=ym-math.copysign(abs(math.cos(a))**.80,math.cos(a))*(L/2+mg);yc=np.clip(yy,ys[0],ys[-1]);c_=(np.interp(yc,ys,lo)+np.interp(yc,ys,hi))/2;hw=(np.interp(np.clip(yy,ys[1],ys[-2]),ys,hi)-np.interp(np.clip(yy,ys[1],ys[-2]),ys,lo))/2+mg;ex=min(1,abs(math.sin(a))**.55*1.0);ol.append((c_+math.copysign(hw*ex,math.sin(a)),yy))
    ol=smoothline(np.array([(*q,0) for q in ol]),3,True);c0=ol.mean(0);G=[]
    for f,z in((.90,0),(.975,.0),(1.,.16),(1.,.52),(.985,.55),(.985,.60),(1.,.63),(1.,.90),(.985,1.),(.93,1.)):G.append([(c0[0]+(q[0]-c0[0])*f,c0[1]+(q[1]-c0[1])*(1-(1-f)*.45),lerp(z0,z1,z)) for q in ol])
    x=M();x.grid(np.array(G),lambda r,c:"hk_sole2" if r<4 else "hk_sole",closed=True)
    for g,m_ in((G[0],"hk_sole2"),(G[-1],"hk_sole")):
        h=n//2;x.grid([[np.array(g[j])*(1-t)+np.array(g[(n-j)%n])*t for t in np.linspace(0,1,7)] for j in range(h+1)],m_)
    so=x.weld(1e-6).obj("sole");parts=[so];down=np.array([0,0,-1.]);top=lambda x_,y_:FT.ray(np.array([x_,y_,.16*K]),down)
    yp=y0+.165*L;xs=np.linspace(np.interp(yp,ys,lo)+.12*(np.interp(yp,ys,hi)-np.interp(yp,ys,lo)),np.interp(yp,ys,lo)+.60*(np.interp(yp,ys,hi)-np.interp(yp,ys,lo)),50);hs=np.array([(lambda h:h[2] if h is not None else z1)(top(q,yp)) for q in xs]);hv=np.array([hs[max(0,i-9):i+1].max()+hs[i:i+10].max()-2*hs[i] for i in range(50)]);hv[:6]=0;hv[-6:]=0;i=int(hv.argmax());xg=xs[i] if hv[i]>.0015 else xs[int(50*.42)];print("SANDAL",who,"toe gap at",round(float(xg),4),"depth mm",round(1000*hv[i]/2,1),"foot",np.round((y0,y1),3))
    yb=y0+(.56 if K==1 else .37)*L;SF=merge(FT)
    for side in(0,1):
        xe=np.interp(yb,ys,lo)-.001 if side==0 else np.interp(yb,ys,hi)+.001;C=[]
        for t in np.linspace(0,1,24):
            x_=lerp(xg,xe,t**(1.35 if side==0 else .9))+(.10*(hi-lo).mean())*math.sin(math.pi*t)*(-.35 if side==0 else .35);y_=lerp(yp+.012*k8,yb,t);h=top(x_,y_);h=h if h is not None else np.array([x_,y_,lerp(C[-1][2],z1,.4) if C else z1]);C.append(h+np.array([0,0,.0006]))
        C.append(np.array([xe,yb+.003*K,z1+.003*K]));C=np.array(C)
        for k in range(3,len(C)-3):C[k][2]=max(C[k][2],.5*(C[k-3][2]+C[k+3][2]))      # reaches over the gaps between toes
        parts.append(tape(FT,smoothline(C,3),.0150*k8,"hk_strap",n=40,lift=.0036*k8,it=1));sv=[v for v in parts[-1].data.vertices if v.co.y>yb-.030*k8];zm=min(v.co.z for v in sv)      # both ends go right into the sole
        for v in sv:v.co.z-=max(0,1-(v.co.z-zm)/(.020*k8))*max(0,zm-(z1-.0025*k8))
    hp=top(xg,yp+.010*k8);hp=hp if hp is not None else np.array([xg,yp,z1+.02*K]);parts.append(tube(np.array([[xg,yp+.004*k8,z1-.002],[xg,yp+.004*k8,lerp(z1,hp[2],.5)],[xg,yp+.008*k8,hp[2]+.0015*k8],[xg,yp+.018*k8,hp[2]+.0030*k8]]),.0046*k8,"hk_strap",n=8));return parts
exec(open(W+"/rig_hk.py",encoding="utf8").read())
