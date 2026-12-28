"""blender -b scene_<who>.blend -P build.py -- <who> : Roxas shape model v3 (matched to the reference picture) -> ../Roxas v3 - <Who>.blend"""
import os;W=os.path.dirname(os.path.abspath(__file__));exec(open(W+"/kit.py",encoding="utf8").read())
CRM=(.80,.765,.625);LGT=(.60,.555,.485);DRK=(.058,.055,.042)
MATS.update(rx_white=(CRM,.8,0),rx_white_s=(CRM,.8,0),rx_white2=((.60,.575,.48),.85,0),rx_red=((.46,.014,.012),.75,0),rx_blk=((.018,.018,.021),.8,0),fx_black=((.018,.018,.021),.8,0),fx_lining=((.36,.33,.285),.85,0),rx_grey=((.22,.22,.24),.85,0),rx_lin=((.25,.26,.27),.85,0),
 fx_trouser=(LGT,.85,0),fx_band=(LGT,.85,0),rx_dark=(DRK,.85,0),rx_dark2=(DRK,.85,0),rx_silver=((.70,.70,.72),.3,.4),rx_pipe=((.44,.44,.47),.45,.2),rx_chk=((.80,.785,.70),.7,0),rx_shoe=((.020,.020,.023),.5,0),rx_shoeg=((.045,.049,.066),.6,0),rx_ztape=((.022,.022,.026),.8,0),rx_sole=((.50,.515,.55),.6,0),rx_sole2=((.20,.21,.23),.7,0))
corner=lambda v:bpy.app.driver_namespace.__setitem__("corner",v);k8=K**.8
CURV={}      # seam lines for the painter, wearer's left half
def calm(af):
    KW=np.linspace(-.24,.24,9);w=np.exp(-(KW/.15)**2);w/=w.sum()
    def f(t,ang,c,di):A=np.array([af(min(1,max(.10,t+k)),ang,cen(min(1,max(.10,t+k))),di) for k in KW]);return .55*np.tensordot(w,A,1)+.45*A[2:7].max(0)
    return f
def checker(S,C,w,closed=False,lift=.0016):
    """flat band with two rows of black and cream squares"""
    C=np.array(C);L=np.linalg.norm(np.diff(np.vstack([C,C[:1]]) if closed else C,axis=0),axis=1).sum();n=max(8,int(round(L/(w/2))));n+=n%2 if closed else 1-n%2;return tape(S,C,w,lambda r,c:"rx_blk" if (r+c//2)%2 else "rx_chk",n=n,closed=closed,lift=lift,it=2)
_patch=patch
def patch(S,G,m,lift,edge=None,fade=None):
    o=_patch(S,G,m,lift,edge,fade);s_=sum(np.array(f.normal)@S.near(f.center)[1]*f.area for f in o.data.polygons)
    if s_<0:o.data.flip_normals()
    return o
def over(name,o,S,SB_N):
    """clearance of every face centre of a sewn-on band above what lies below it (mm, must be > 0)"""
    V=[np.array(tuple(v.co)) for v in o.data.vertices];lo=[]
    for f in o.data.polygons:
        q=np.mean([V[i] for i in f.vertices],0);n=SB_N(q);h=S.ray(q+n*.012*K,-n)
        if h is not None:lo.append(((q-h)@n*1000,q[0]))
    print("OVER",name,"lowest",round(min(lo)[0],2),"mm; below zero at x =",[round(x*1000) for d,x in sorted(lo) if d<=0],"of",len(lo))
def band(S,PK,C,w,m,lift,n=48):
    """stitched band on top of a pocket: heights are taken over the smooth cloth of the jacket, so the end cannot stand away; it thins out over the last part and closes at the side seam"""
    C=smoothline(resample(C,n),1);P=[S.near(q)[:2] for q in C];L=np.array([a for a,_ in P]);N=smoothline(np.array([b for _,b in P]),4);N/=np.linalg.norm(N,axis=1,keepdims=True);T=np.gradient(L,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);U=(-.5,-.46,0,.46,.5);Q=np.zeros((n,5,3));H=np.zeros((n,5))
    for i in range(n):
        b=np.cross(N[i],T[i]);b/=np.linalg.norm(b)
        for k,u in enumerate(U):
            q,nn=S.near(L[i]+b*w*u)[:2];h=PK.ray(q+nn*.012*K,-nn);Q[i,k]=q;H[i,k]=max(0,(h-q)@nn) if h is not None else 0
    H=np.array([[H[max(0,i-1):i+2,max(0,k-1):k+2].max() for k in range(5)] for i in range(n)])
    for _ in range(4):H[1:-1]=.25*H[:-2]+.5*H[1:-1]+.25*H[2:]
    G=[];hc=[]
    for i in range(n):
        t=i/(n-1);f=lerp(1,.22,sstep(.62,.98,t));r=[]
        for k,e in enumerate((-.5,1,1.1,1,-.5)):r.append(Q[i,k]+N[i]*(H[i,k]*(1 if abs(e)>.6 else .3)+lift*e*f))
        hc.append(H[i,2]+lift*1.1*f);G.append(r)
    G.append([q+(T[-1]*.0010-N[-1]*.0014)*K for q in Q[-1]])
    x=M();x.grid(G,m);x.weld(1e-7);o=x.obj("tape",orient=False);print("BANDEND height at the side end mm",round(hc[-1]*1000,2),"middle",round(hc[n//2]*1000,2))
    if np.mean([np.array(f.normal)@S.near(f.center)[1] for f in list(o.data.polygons)[1::4]])<0:o.data.flip_normals()
    return o,np.array(hc)
def onring(S,rows,phi,z):
    a,yf,yb=tab(rows,z);x_,y_=ring(a,yf,yb,phi);c=np.array([0,(yf+yb)/2,z]);d=np.array([x_,y_,z])-c;d/=np.linalg.norm(d);h=S.ray(c+d*.5*K,-d);return h if h is not None and (np.array(h)-c)@d>0 else S.near((x_,y_,z))[0]
def clear(o,S,h,hid_=.0009):
    """lift every sewn-on vertex that sank into S; sunk edges stay sunk"""
    for _ in range(3):
        for v in o.data.vertices:
            l,n,_i,d=S.near(np.array(v.co));s_=(np.array(v.co)-l)@n
            if d<.03 and hid_-h*2<s_<h and s_>-.0025*K:v.co=Vector(np.array(v.co)+n*(h-s_))
    return o
def capped(gs,m,name):
    """thick strip given as closed cross sections (first half one side, second half back), ends closed"""
    x=M()
    for g in gs:
        x.grid(g,m)
        for r in(g[0],g[-1]):nr=len(r);x.add(r,[(a,a+1,nr-2-a,nr-1-a) for a in range(nr//2-1)],m if isinstance(m,str) else m(0,0))
    return x
def zipteeth(S,C,w,pitch,h,m="rx_silver"):
    """chunky zip teeth, left and right in turn"""
    L=np.linalg.norm(np.diff(C,axis=0),axis=1).sum();n=int(L/pitch);C=resample(C,n);T=np.gradient(C,axis=0);x=M()
    for i in range(n):
        l,nn=S.near(C[i])[:2];t=T[i]/np.linalg.norm(T[i]);t=t-nn*(t@nn);t/=np.linalg.norm(t);s=np.cross(nn,t);sg=1 if i%2 else -1;a=sg*(-.18*w);b=sg*w*.5;q=pitch*.40;V=[]
        for hh,k in((-.3*h,1),(h*.75,1),(h,.62)):V+=[l+nn*hh+s*(a+(b-a)*(.5+u*.5*k))+t*v*q*k for u,v in((-1,-1),(1,-1),(1,1),(-1,1))]
        x.add(V,[(j,(j+1)%4,4+(j+1)%4,4+j) for j in range(4)]+[(4+j,4+(j+1)%4,8+(j+1)%4,8+j) for j in range(4)]+[(8,9,10,11)],m)
    o=x.obj("teeth",smooth=False,orient=True);return o
# ---------------------------------------------------------------- black zip top: open collar with folded tips, hem split in front
VW,VH=(.036,.050) if K==1 else (.0235,.030)      # half width and height of the split
def build_top(PS):
    end,ease=p["tee_sleeve"];af=armfit();q=dict(rows=p["tee"],neck=p["neck"],tip=p["tip"]);zb=p["tee"][0][0];fd=.014*K      # front hem hangs a little lower than the back
    def fn(t,ang,c,di):s=(t-.18)/(end-.18);return af(t,ang,c,di)+GAP*1.5+ease*.5*s*(1-.35*np.sin(ang))
    m,_=upper(q,None,"fx_black",BODY,GAP,10,dict(t0=.17,n=6,end=end,fn=fn));done={}
    def post(V):
        if done:return V
        done[1]=1;k=np.clip((zb+.13*K-V[:,2])/(.13*K),0,1)*(V[:,2]<zb+.13*K);fr=sstepv(.02*K,-.09*K,V[:,1]);V[:,2]-=fd*k*fr;v=np.clip(1-abs(V[:,0])/VW,0,1);V[:,2]+=VH*v*k**1.5*(V[:,1]<0);return V
    corner("PRESERVE_CORNERS");o,S,out=cloth(m,"top",TH*.8,"rx_blk",lambda c:None,folds=creases(FR,BK,1.0),body=BODY,gap=GAP*.8,extra=[(PS,.0055*K if K==1 else .0045)],rings=2,post=post);corner("ALL");parts=[o]
    for C_,E in border(out,.004*K):
        if E[:,2].min()>zb+.05*K and E[:,2].min()<p["neck"]["zf"]-.03*K:parts.append(tape(S,C_,.0060*K,"rx_blk",n=34,closed=True,lift=.0010*K,it=0))
    # ribbed band, ends in two points at the split
    bw=p["band"];G=[];top_=[]
    zf0=lambda y:zb-fd*sstep(.02*K,-.09*K,y)
    for r in range(6):
        v=r/5;row=[];a,yf,yb=tab(p["tee"],zb+bw*v);xi=VW*max(0,1-(bw*v+.002*K)/(VH*1.02))+.0012*K;f0=phi_at(a,xi)
        for f in np.r_[np.linspace(f0,f0+14,8)[:-1],np.linspace(f0+14,180,50)]:
            y=ring(a,yf,yb,f)[1];row.append(onring(S,p["tee"],f,zf0(y)+.0015*K+bw*v))
        row=np.array(row);row[-1][0]=0;G.append(np.vstack([row,(row*MIR)[::-1][1:]]))
    G=np.array(G);nr_=len(G);zq=np.array([[zf0(g_[1])+.0015*K+bw*r_/(nr_-1) for g_ in G[r_]] for r_ in range(nr_)]);ce=np.array([0,np.mean(tab(p["tee"],zb)[1:]),0])
    for r_ in range(nr_-2,-1,-1):      # where the hem is a little shorter than the band, carry on straight down
        bad=abs(G[r_,:,2]-zq[r_])>.0015*K;G[r_][bad]=G[r_+1][bad]+(G[r_+1][bad]-ce)*np.array([1,1,0])*.004
    G[:,:,2]=zq
    for _ in range(3):Q_=G.copy();Q_[:,1:-1,:2]=.25*G[:,:-2,:2]+.5*G[:,1:-1,:2]+.25*G[:,2:,:2];G=Q_
    ou=(G-ce)*np.array([1,1,0]);ou/=np.linalg.norm(ou,axis=2,keepdims=True);F_=G+ou*.0074*K;I_=G-ou*.0005*K;x=M();x.grid(F_,"rx_grey");x.grid([I_[0],F_[0]],"rx_grey");x.grid([F_[-1],I_[-1]],"rx_grey")
    for c_ in(0,-1):x.grid([F_[:,c_],I_[:,c_]],"rx_grey")
    bd=x.weld(1e-7).obj("band",orient=False);f_=bd.data.polygons[80]
    if np.array(f_.normal)@(np.array(f_.center)-ce)*1.<0:bd.data.flip_normals()
    G=F_;bd.name="band";SBn=Surf.of(bd);nb_=0
    for v in o.data.vertices:      # the cloth under the band never comes through it
        z_=v.co.z;y_=v.co.y;z0_=zf0(y_)
        if not(z0_-.004*K<z_<z0_+bw*.96) or (y_<0 and abs(v.co.x)<VW*1.15):continue
        a_,f_,b_=tab(p["tee"],zb);c_=np.array([0,(f_+b_)/2,max(z_,z0_+.003*K)]);q_=np.array([v.co.x,y_,c_[2]]);d_=q_-c_;l_=np.linalg.norm(d_);d_/=l_;h_=SBn.ray(c_+d_*.5*K,-d_)
        if h_ is not None:
            m_=(h_-c_)@d_-.0045*K
            if l_>m_:v.co.x,v.co.y=(c_+d_*m_)[:2];nb_+=1
    print("BAND pulled in",nb_);parts.append(bd);parts.append(tape(merge(S,Surf.of(bd)),G[-1]-np.array([0,0,.0025*K]),.0036*K,"rx_pipe",n=170,lift=.0016*K,it=1))
    # collar: stands round the neck, open at the throat, the two tips fold outward
    nt=tuple(p["neck"][k_] for k_ in("a","yf","yb","zf","zs","zb"));hC=(.064 if K==1 else .038);g=[];edge=[];w=.0036*K;up=np.array([0,0,1.])
    for u in np.r_[np.linspace(0,.30,16)[:-1],np.linspace(.30,1,30)]:
        def pos(s):
            ph=lerp((44 if K==1 else 40)*s**.85*sstep(-.05,.5,s+.05),180,u);e=rim(nt,ph);d=np.array([e[0],e[1]-.005*K,0]);d/=np.linalg.norm(d);ln=lerp(.42,.05,sstep(0,.32,u));return e-up*.007*K+up*hC*s*lerp(.92,1,sstep(0,.3,u))+d*hC*ln*s**1.4,d
        T_,d=pos(1.);fl=lerp(.043 if K==1 else .026,.004*K,sstep(.08,.34,u));tn=np.array([d[1],-d[0],0]);tn=tn*(-1 if tn[1]>0 else 1);fv=d*fl*.80-up*fl*.62+tn*fl*.22*(1-sstep(0,.25,u))
        P_=[pos(s) for s in(0,.35,.7,.94)];c=[a-b*w for a,b in P_]+[T_+up*w*1.3]+[T_+fv*t+(d*.55+up*.8)*w*k_ for t,k_ in((.35,1.6),(.75,1.4),(.97,.9))]+[T_+fv]+[T_+fv*t-(d*.55+up*.8)*w*k_ for t,k_ in((.8,.7),(.35,.6))]+[a+b*w for a,b in(pos(.86),pos(.6),pos(.3),pos(0))]
        edge.append(T_+fv+(d*.5+up*.4)*w);g.append(c)
    g=np.array(g);g[-1][:,0]=0;g[0][0][0]=g[0][-1][0]=0;nr=g.shape[1];x=capped([g,g*MIR],lambda r,c_:"rx_lin" if c_<8 else "fx_black","jcol");co=x.weld(1e-6).obj("jcol");parts.append(co);edge=np.array(edge);edge[-1][0]=0
    parts.append(tube(np.vstack([edge,(edge*MIR)[::-1][1:]]),.0011*k8,"rx_pipe",n=6))
    # zip
    P0=[];z0=zb-fd+VH+.006*K
    for z in np.linspace(z0,p["neck"]["zf"]-.004*K,70):h=S.ray((0,-1,z),(0,1,0));P0.append(h if h is not None else P0[-1])
    P0=smoothline(np.array(P0),3);parts.append(tape(S,P0,.0200*k8,"rx_ztape",n=60,lift=.0022*K,it=1));SZ=merge(S,Surf.of(parts[-1]));parts.append(zipteeth(SZ,P0,.0115*k8,.0082*k8,.0030*k8))
    # star: four points on the diagonals, notched between the arms
    zs=p["neck"]["zf"]-.046*K;h=SZ.ray((0,-1,zs),(0,1,0));l,nn=SZ.near(h)[:2];nn=nn*np.array([0,1,1]);nn/=np.linalg.norm(nn);U=up-nn*nn[2];U/=np.linalg.norm(U);X=np.array([1.,0,0]);r=.052*k8;c=np.array([0,l[1],l[2]])+nn*.0105*k8;F_=[]
    for k in range(4):
        a=math.pi/4+math.pi/2*k
        for da,f in((-45,.27),(-19,.70),(0,1.),(19,.70)):q_=a+R(da);F_.append((U*math.cos(q_)+X*math.sin(q_))*r*f)
    n=16;ht=.0062*k8;V=[c+nn*ht,c-nn*.0010*k8]+[c+f+nn*.0006 for f in F_]+[c+f*.98-nn*.0018*k8 for f in F_]+[c+(F_[4*k+2]*.55)+nn*ht*.80 for k in range(4)];x=M();Fc=[]
    for k in range(4):
        i0,i1,i2,i3,i4=2+4*k,3+4*k,4+4*k,5+4*k,2+(4*k+4)%16;R_=2+32+k;Fc+=[(0,i0,R_),(i0,i1,R_),(i1,i2,R_),(i2,i3,R_),(i3,i4,R_),(i4,0,R_)]
    x.add(V,Fc+[(1,18+(k+1)%n,18+k) for k in range(n)]+[(2+k,18+k,18+(k+1)%n,2+(k+1)%n) for k in range(n)],"rx_silver");st=x.obj("star");s=sum(np.array(f.normal)@(np.array(f.center)-c) for f in st.data.polygons)
    if s<0:st.data.flip_normals()
    for f in st.data.polygons:f.use_smooth=False
    parts.append(st);parts.append(lathe([(1e-6,.0),(.0050*k8,.0),(.0050*k8,.0022*k8),(1e-6,.0030*k8)],c+nn*ht*.75,nn,"rx_ztape",n=10))
    zt=P0[-1];ls,ns=SZ.near(zt-up*.008*K)[:2];parts.append(rbox(ls+ns*.0050*k8,X,U,nn,(.0066*k8,.0085*k8,.0034*k8),"rx_silver",.4));parts.append(tube([ls+ns*.0088*k8,(ls+c)/2+nn*.0065*k8,c+U*r*.20+nn*.002*k8],.0022*k8,"rx_silver",n=6));return parts,S,out
sstepv=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
# ---------------------------------------------------------------- baggy trousers: light leg panels over a short dark part
LEGF=[  # (angle, height) -> (angle, height), width, depth. angle: 0 front, 90 outside, 180 back, -90 inside. height: 0 hem, 1 crotch
 ((112,.525),(28,.465),.015,.0075),((-95,.50),(-30,.455),.013,.0055),((95,.80),(52,.67),.016,.0045),((150,.70),(118,.58),.016,.0045),
 ((232,.560),(150,.500),.015,.0085),((130,.475),(215,.415),.014,.0080),((248,.440),(170,.360),.014,.0070),
 ((104,.425),(-8,.325),.016,.0085),((-88,.385),(8,.265),.014,.0080),((118,.300),(20,.225),.015,.0085),((228,.290),(140,.235),.014,.0080),
 ((-100,.235),(22,.165),.015,.0105),((128,.200),(-30,.120),.016,.0115),((238,.185),(120,.125),.015,.0105),((-110,.120),(-20,.070),.013,.0085),((95,.085),(10,.055),.012,.0070),((235,.085),(150,.050),.013,.0080)]
def legfolds(V,N):
    d=np.zeros(len(V));lg=sorted(p["legs"]);z=V[:,2];X=abs(V[:,0]);cx,cy=[np.interp(z,[l[0] for l in lg],[l[i] for l in lg]) for i in(1,2)];an=np.degrees(np.arctan2(X-cx,-(V[:,1]-cy)));H=p["crotch"]-p["hem"];rr=.105*K if K==1 else .074
    zz=z-p["hemrise"]*np.clip(1-(z-p["hem"])/(.17*K),0,1)*sstepv(.02*K,-.08*K,V[:,1]-cy)*0
    for sd in(1,-1):
        M_=V[:,0]*sd>0;ja,jt=(0,0) if sd>0 else (-11,.018)
        for (a0,t0),(a1,t1),w,a in (LEGF if K==1 else [LEGF[i] for i in(0,2,3,4,6,7,10,11,12,13,15)]):
            a0_,a1_=a0+ja,a1+ja;am=(a0_+a1_)/2;A=(an-am+180)%360-180;P=np.stack([np.radians(A)*rr,(zz-p["hem"])],1);q0=np.array([math.radians(a0_-am)*rr,(t0+jt)*H]);q1=np.array([math.radians(a1_-am)*rr,(t1+jt)*H]);D_=q1-q0;l=np.linalg.norm(D_);D_/=l;s=(P-q0)@D_;t=np.clip(s/l,0,1);bow=-.12*l*np.sin(math.pi*t);r=(P-q0)@np.array([-D_[1],D_[0]])-bow;e=np.clip(np.minimum(s/l+.12,1.12-s/l)/.26,0,1);e=e*e*(3-2*e);w=w*K*(1 if K==1 else 1.05);g=np.exp(-(r/w)**2)-.45*np.exp(-((r-1.8*w)/(1.1*w))**2);d+=M_*a*(K if K==1 else .70)*g*e
    fr_=sstepv(75,25,abs(an))*sstepv(.32,.12,(z-p['hem'])/H);return d*np.clip((p['crotch']-.02*K-z)/(.06*K),0,1)*(1-.55*fr_)
PANEL=[(90,.058),(60,.050),(35,.026),(14,-.006),(4,-.022),(-4,-.040),(-9,-.072),(-17,-.106),(-28,-.143),(-42,-.174),(-54,-.184),(-72,-.188),(-92,-.188),(-112,-.180),(-130,-.150),(-146,-.104),(-161,-.050),(-178,-.010),(-205,.024),(-235,.048),(-270,.058)]
def build_two(SH):
    MM,GU,RH=30,8,8;m=M();G=[];cr=p["crotch"];top=p["hips"][0][0]
    for r in range(RH+1):
        z=lerp(top,cr,r/RH);a,yf,yb=tab(p["hips"],z);G.append([(*ring(a,yf,yb,180*j/MM),z) for j in range(MM+1)])
    G=np.array(G);fr,bk=G[-1][0],G[-1][-1];dip=.010*K;g=[(0,lerp(bk[1],fr[1],k/GU),cr-dip*math.sin(math.pi*k/GU)) for k in range(1,GU)];ring0=np.vstack([G[-1],g]);n=len(ring0);lg=p["legs"];NR=30;legs=[ring0];zs=np.linspace(cr,p["hem"],NR+1);b0,b1=48,312;beta=np.array([lerp(b0,b1,j/MM) for j in range(MM+1)]+[lerp(b1,360+b0,k/GU) for k in range(1,GU)]);cb,sb=-np.cos(np.radians(beta)),-np.sin(np.radians(beta))
    for z in zs[1:]:
        cx,cy,a,b=tab(lg,z);sq=[lerp(.92,lerp(.24,.80,sstep(.25,.6,(cr-z)/(cr-p["hem"]))),sstep(.05,.55,-c)) for c in cb];x=np.array([spow(c,e_) for c,e_ in zip(cb,sq)]);y=np.array([spow(c,e_) for c,e_ in zip(sb,sq)])
        q=np.stack([cx+a*x,cy+b*y,np.full(n,z)],1);t=sstep(0,.075*K,cr-z);b_=ring0*np.array([1,1,0]);q[:,:2]=b_[:,:2]*(1-t)+q[:,:2]*t;q[:,2]=(ring0[:,2]-cr)*(1-t)+z;q[:,0]=np.maximum(q[:,0],(.0045+.0025*sstep(0,.03*K,cr-z))*K);legs.append(q)
    both(m,G,"rx_dark");both(m,np.array(legs),"rx_dark",closed=True);clean(m);V=np.array(m.v);pin=np.full(len(V),.93);pin[V[:,2]>top-.02*K]=.95;relax(m,BODY,GAP*.8,it=8,pin=pin);done={}
    def post(V):
        if not done:      # the hem climbs over the instep
            done[1]=1;h=p["hem"];cy=np.interp(V[:,2],[r[0] for r in sorted(lg)],[r[2] for r in sorted(lg)]);V[:,2]+=p["hemrise"]*np.clip(1-(V[:,2]-h)/(.34*K),0,1)**1.5*sstepv(.045*K,-.085*K,V[:,1]-cy)
        low=V[:,2]<cr-dip-.003*K;s=np.sign(V[:,0]);V[low,0]=s[low]*np.maximum(abs(V[low,0]),(TH+.0015*K)*sstepv(0,.030*K,cr-dip-V[low,2]));return V
    o,S,out=cloth(m,"Roxas Trousers",TH,"fx_lining",lambda c:None,folds=legfolds,body=BODY,gap=GAP*.6,centre=(0,0,0),post=post,rings=6);parts=[o]
    li=[i for i,m_ in enumerate(o.data.materials) if m_.name.endswith("fx_lining")][0];ins=set();oth=set()      # the lining sits a little deeper, so it cannot cut through sharp folds
    for f in o.data.polygons:(ins if f.material_index==li else oth).update(f.vertices)
    for i in ins-oth:v=o.data.vertices[i];n_=S.near(np.array(v.co))[1];v.co=Vector(np.array(v.co)-n_*.0030*K)
    # where the light leg panel starts
    PL=Surf(S.P,[f for f in S.F if min(S.P[i][0] for i in f)>-1e-6]);aa=np.arange(120)*3.;pa=np.array([a for a,_ in PANEL][::-1],float);pz=np.array([z for _,z in PANEL][::-1]);sc=K if K==1 else .56
    zc=lambda a:cr+(-.006*K)+sc*np.interp(((np.asarray(a,float)-90)%360)-270,pa,pz);xl=[l[0] for l in lg][::-1];cz=cr-.09*sc;cxy=np.array([np.interp(cz,xl,[l[1] for l in lg][::-1]),np.interp(cz,xl,[l[2] for l in lg][::-1])])
    def hit(a,z):
        d=np.array([math.sin(R(a)),-math.cos(R(a)),0]);c=np.array([*cxy,z]);h=PL.ray(c,d);return h
    L=[];prev=None
    for a in aa:h=hit(a,float(zc(a)));L.append(h if h is not None else L[-1])
    L=smoothline(np.array(L),1,True);me=o.data;me.materials.append(mat("fx_trouser"));k=len(me.materials)-1;ix=[i for i,m_ in enumerate(me.materials) if m_.name.endswith("rx_dark")][0]
    for q in me.polygons:
        if q.material_index!=ix:continue
        c=q.center;a=math.degrees(math.atan2(abs(c.x)-cxy[0],-(c.y-cxy[1])))
        if c.z<float(zc(a))-.007*K:q.material_index=k
    w=.024*K;C=L-np.array([0,0,.0]);T=np.roll(C,-1,0)-np.roll(C,1,0);C2=[]
    for c,t in zip(C,T):l,nn=PL.near(c)[:2];b=np.cross(nn,t);b/=np.linalg.norm(b);C2.append(b)
    C2=np.array(C2);sg=-1 if C2[30][2]>0 else 1;C=C+C2*sg*.0085*K      # shifted into the light part
    tp_=tape(PL,smoothline(C,2,True),w,"fx_band",n=150,closed=True,lift=.0042*K,it=1);ST=merge(PL,Surf.of(tp_));x=[tp_];CURV["panel"]=resample(C,240,True);aL=np.array([((a+180)%360)-180 for a in aa])
    for a in(3,-54):      # one rivet at the front corner, one at the inner end
        i=int(np.argmin(abs(aL-a)));l,nn=PL.near(C[i])[:2];l,nn=ST.near(l+nn*.03*K)[:2];x.append(lathe([(.0070*k8,-.0008),(.0070*k8,.0012*k8),(.0046*k8,.0032*k8),(1e-6,.0036*k8)],l,nn,"rx_silver",n=12))
    for q in x:parts+=[q,mirror(q)]
    for C_,E in border(out,.0170*K):
        if E[:,2].min()<p["hem"]+.05*K:parts.append(tape(S,C_,.0030*K,"fx_band",n=90,closed=True,lift=.0012*K,it=0))
        else:parts.append(tape(S,C_-np.array([0,0,.002*K]),.034*K,"rx_dark2",n=72,closed=True,lift=.0016*K,it=0))
    return parts,S,out
# ---------------------------------------------------------------- short cream jacket
def armlin(c):      # no lining round the armpit: with the arm up it folds and comes through the jacket
    m=np.array([abs(c[0]),c[1],c[2]]);q=p["haori"]["rows"]
    if m[0]<np.interp(m[2],[r[0] for r in q],[r[1] for r in q])*(.66 if K==1 else .70):return True
    return not (p["arm"]-(.19 if K==1 else .29)*K<m[2]<p["arm"]+.07*K and sleeve_t(m)[1]<(.385 if K==1 else .40))
def build_jacket(U,TS):
    q=p["haori"];af=calm(armfit(S=merge(ARM,Surf(TS.P,[f for f in TS.F if min(TS.P[i][0] for i in f)>p["tip"][0]*.98]))));te=q["end"]
    def fn(t,ang,c,di):s=sstep(.18,te,t);return af(t,ang,c,di)+GAP*1.2+K*(.0030+s*((.0085 if K==1 else .0125)-.003*np.sin(ang))+.0014*np.cos(3*ang+8*t)*s)
    m,_=upper(q,q["xf"],"rx_white",merge(BODY,U),GAP*1.1,13,dict(t0=.19,n=7,end=te,fn=fn,pin=.68,mat="rx_white_s"));f0=creases([f for f in FR if f[1][1]>.6],[f for f in BK if f[1][1]>.6],1.0)
    corner("PRESERVE_CORNERS");o,S,out=cloth(m,"jacket",OT*1.35,"rx_white2",armlin,folds=f0,body=BODY,gap=GAP,extra=[(U,.0044*K if K==1 else .0040)],rings=2);corner("ALL");parts=[o]
    for C_,E in border(out,.0100*K):
        if abs(E[:,0]).min()>q["tip"][0]*.95:parts.append(tape(Surf(out["V"],[f_ for f_,m_ in zip(out["F"],out["m"]) if m_.endswith("_s")]),C_,.0210*K,"rx_blk",n=52,closed=True,lift=.0022*K,it=0));parts[-1].name="slv"
    zb=q["rows"][0][0];rows=q["rows"];E=front_edge(S,out,q);E=smoothline(resample(E,90),2);E[0][0]=0;I,N=into(S,E,out);kt=[i for i,m_ in enumerate(out['m']) if not m_.endswith('_s')];SB=Surf(out['V'],[out['F'][i] for i in kt])
    # collar: ribbed, stands round the neck, falls over the shoulders and runs out into the front edges
    wb,wf,st0=p["collar"];ic=int(np.argmax(E[:,2]<p["arm"]+.050*K));Ec=resample(E[:ic+1],64);Ic=resample(I[:ic+1],64);Ic/=np.linalg.norm(Ic,axis=1,keepdims=True);Ec[0][0]=0;Ic[0]=(0,Ic[0][1],Ic[0][2]);NRB=7
    def prof(i,t):
        w=lerp(wb,wf,sstep(.10,.45,t))*(1-sstep(.38,1.04,t))**.85+.0075*K;st=lerp(st0,.004*K,sstep(.30,.95,t));h=.0085*K*lerp(1,.45,sstep(.6,1,t));hi=OT*1.35+.0016*K;o_=[(.0170*K*lerp(1,.35,sstep(.5,1,t)),-hi,0),(.0050*K,-hi,0),(-.0032*K,-hi*.9,0),(-.0034*K,.0008*K,0)]
        us=np.linspace(0,1,NRB*4+1);KN=[(0,.0020*K,0),(.10,.0068*K,st*.98),(.18,.0115*K,st*1.03),(.32,h*1.35,st*.66),(.55,h*1.15,st*.24),(.80,h*.95,0),(1.,h*.62,0)];A=np.array(KN)
        for j,u in enumerate(us):
            rb=.0019*K*(abs(math.sin(math.pi*u*NRB))**.7-.55)*lerp(1,.5,sstep(.7,1,t));o_.append((w*max(u,.012),float(np.interp(u,A[:,0],A[:,1]))+rb,float(np.interp(u,A[:,0],A[:,2]))))
        return o_+[(w*1.0,.0012*K,0),(w*.8,.0022*K,0),(w*.5,.0024*K,0)]
    # height profile is piecewise straight, so round it once along the cross section
    c_,g=lay(S,Ec,Ic,prof,"rx_red");bpy.data.objects.remove(c_);g=g.copy()
    n_=g.shape[1];x=M()
    for s in(np.array([1,1,1]),MIR):x.grid(g*s,"rx_red");r=g[-1]*s;x.add([*r,r.mean(0)],[(a,(a+1)%n_,n_) for a in range(n_)],"rx_red")
    x.weld(1e-6);hd=x.obj("collar");s=sum(np.array(f.normal)@S.near(f.center)[1]*f.area for f in hd.data.polygons if S.near(f.center)[3]>.006*K)
    if s<0:hd.data.flip_normals()
    parts.append(hd);oe=g[:,NRB*4+4];ie=g[:,4];CURV["ribs"]=np.array([g[:,4+4*j] for j in range(NRB+1)]);CURV["col_out"]=oe;CURV["col_in"]=ie
    # silver grey zip trim down the fronts, piping round the collar
    i0=max(0,ic-3);parts.append(lay(S,E[i0:],I[i0:],lambda i,t:[(0,-.0015*K,0),(-.0012*K,.0012*K,0),(.0006*K,.0040*K,0),(.0042*K,.0042*K,0),(.0070*K,.0030*K,0),(.0076*K,-.0004,0)],"rx_pipe")[0]);CURV["edge"]=E[i0:]
    pl=[];
    for c in resample(oe,60):l,nn=S.near(c)[:2];pl.append(l+nn*.0030*K)
    pl=smoothline(np.array(pl),2);pl[0][0]=0;parts.append(tube(np.vstack([(pl*MIR)[::-1],pl[1:]]),.0024*k8,"rx_pipe",n=7))
    # checker strips: along the armhole on the body side, and across the chest level with the armpits
    cn={}
    for f,m_ in zip(out["F"],out["m"]):
        for a,b in zip(f,f[1:]+f[:1]):cn.setdefault((min(a,b),max(a,b)),set()).add(m_.endswith("_s"))
    lp=np.array(sorted({i for e,s in cn.items() if len(s)==2 for i in e if out["V"][i][0]>0}));Q=S.P[lp];c0=Q.mean(0);an=np.degrees(np.arctan2(Q[:,1]-c0[1],Q[:,2]-c0[2]));o_=np.argsort(an);Q=smoothline(Q[o_],3,True);cw=.0252*K;Q=Q[(Q[:,2]>p["arm"]+(-.004 if K==1 else .016)*K)];Q=resample(Q,60);T=np.gradient(Q,axis=0);C=[]
    for a,t in zip(Q,T):
        l,nn=SB.near(a)[:2];b=np.cross(nn,t);b/=np.linalg.norm(b);b*=-1 if b[0]>0 and abs(b[0])>.3 else 1;C.append(b)
    C=np.array(C);
    for i in range(1,len(C)):
        if C[i]@C[i-1]<0:C[i]=-C[i]
    if C[30][0]>0:C=-C
    zc=p['arm']-(.034 if K==1 else .036)*K;A=np.array([SB.near(a+b*(cw*.5+.0110*K))[0] for a,b in zip(Q,smoothline(C,4))]);dn=lambda e:SB.near(np.array([e[0]-.003*K,e[1],zc+(.0125 if K==1 else .0070)*K]))[0];A=np.vstack([dn(A[0]),A,dn(A[-1])]);ck=checker(SB,smoothline(A,3),cw,lift=.0020*K);ck.name="bod";m_=mirror(ck);m_.name="bod";parts+=[ck,m_];CURV["armhole"]=Q
    fx=lambda z,off=0:phi_at(tab(rows,z)[0],np.interp(z,[r[0] for r in q["xf"]],[r[1] for r in q["xf"]])+off)
    def ringat(z,off):L=np.array([onring(SB,rows,f,z) for f in np.linspace(fx(z,off),180,70)]);L[-1][0]=0;return np.vstack([L,(L*MIR)[::-1][1:]])
    zc=p["arm"]-(.034 if K==1 else .036)*K;ph_=lambda e:math.degrees(math.atan2(e[0],-(e[1]-(tab(rows,zc)[1]+tab(rows,zc)[2])/2)));pf,pb=min(ph_(A[0]),ph_(A[-1])),max(ph_(A[0]),ph_(A[-1]));fr_=lambda z,o_:np.array([onring(SB,rows,f,z) for f in np.linspace(fx(z,o_),0,1)]) if 0 else None
    def upto(e,z,front):      # ring points from the front edge (or centre back) as far as the armhole strip
        L=[onring(SB,rows,f,z) for f in np.linspace(fx(z,.0085*K) if front else 180,96 if front else 84,90)];L=[q_ for q_ in L if q_[0]<e[0]+cw*.45 and (q_[1]<e[1]+cw*.4 if front else q_[1]>e[1]-cw*.4)];return np.array(L)
    ef,eb=(A[0],A[-1]) if A[0][1]<A[-1][1] else (A[-1],A[0]);F1=upto(ef,zc,True);B1=upto(eb,zc,False);B1[0][0]=0;b=checker(SB,F1,.0266*K,lift=.0030*K);m_=mirror(b);bk_=checker(SB,np.vstack([(B1*MIR)[::-1],B1[1:]]),.0266*K,lift=.0030*K)
    for o_ in(b,m_,bk_):o_.name="bod";parts.append(o_)
    CURV["chest"]=upto(ef,zc-.0206*K,True);CURV["chest_b"]=upto(eb,zc-.0206*K,False)
    # big slanted pocket on each lower front
    H=p["arm"]-zb;zl=zb+.017*K;z1=zb+(.128 if K==1 else .070);z2=zb+(.052 if K==1 else .030);f_out=92;NU=22;top_=[];G=[]
    for j in range(NU):
        u=j/(NU-1);f0=fx(z1,.012*K);f=lerp(f0,f_out,u);s=sstep(.16,1.05,u);top_.append((f,lerp(z1,z2,s**.85)))
    for r in range(11):
        v=r/10;row=[]
        for j,(f,zt) in enumerate(top_):z=lerp(zl,zt,v);row.append(onring(SB,rows,f+(fx(z,.012*K)-fx(z1,.012*K))*(1-j/(NU-1)),z))
        G.append(row)
    fd=lambda t:lerp(1,.16,sstep(.55,.97,t));b=patch(SB,np.array(G),"rx_white",.0044*K,fade=fd);b.name="bod";m_=mirror(b);m_.name="bod";parts+=[b,m_];SP_=merge(SB,Surf.of(b));PT_=np.array(G[-1]);NT_=np.array([SB.near(e)[1] for e in PT_]);TT_=np.gradient(PT_,axis=0);BT_=np.cross(NT_,TT_);BT_/=np.linalg.norm(BT_,axis=1,keepdims=True);BT_*=np.where(BT_[:,2:]>0,-1,1);PT_=PT_+BT_*.0074*K;b,HC_=band(SB,Surf.of(b),PT_,.0125*K,"rx_white",.0028*K);over("pocket band",b,SP_,lambda q:SB.near(q)[1]);b.name="bod";m_=mirror(b);m_.name="bod";parts+=[b,m_];tu_=np.linspace(0,1,NU);CURV["pocket"]=np.array(G[-1])+NT_*np.interp(tu_,np.linspace(0,1,len(HC_)),HC_)[:,None];CURV["pocket_side"]=np.array(G)[:,-1];CURV["arm"]=Q;CURV["hem"]=np.array([onring(SB,rows,f,zb+.001*K) for f in np.linspace(fx(zb),180,90)])
    # zip pull hanging from the wearer's right front edge
    e=E[-1]*MIR;l,nn=S.near(e+np.array([-.003*K,0,.012*K]))[:2];X=np.array([1.,0,0]);X-=nn*(X@nn);X/=np.linalg.norm(X);Z_=np.array([0,0,1.]);Z_-=nn*(Z_@nn);Z_/=np.linalg.norm(Z_);c=l+nn*.0060*k8
    ps=[rbox(c,X,Z_,nn,(.0056*k8,.0085*k8,.0030*k8),"rx_silver",.4),tube([c+nn*.0045*k8-Z_*.004*k8+(X*math.cos(a)*.0046+Z_*(math.sin(a)*.0060-.0060))*k8 for a in np.arange(12)*math.pi/6],.0012*k8,"rx_silver",closed=True,n=6),rbox(c+nn*.0045*k8-Z_*.034*k8,X,Z_,nn,(.0034*k8,.0200*k8,.0013*k8),"rx_silver",.4)]
    for o_ in ps:o_.name="bod"
    parts+=ps;np.savez(W+f"/tex/curves_{who}.npz",**CURV);return parts,S,out
# ---------------------------------------------------------------- checker wristband and two rings, wearer's left hand
def build_hand():
    NC=40;an=np.arange(NC)*2*math.pi/NC;di=np.cos(an)[:,None]*u_+np.sin(an)[:,None]*v_;t0,t1=(.842,.952) if K==1 else (.80,.958);ts=np.linspace(t0,t1,7);E=np.array([envelope(ARM,cen(t),di,.15*K,.03*K) for t in ts]);E=np.maximum(E,np.array([.35*e+.65*np.mean([np.roll(e,k) for k in range(-4,5)],0) for e in E]));E[1:-1]=np.maximum(E[1:-1],(E[:-2]+E[2:])/2);tt=[t0,t0+.0001,lerp(t0,t1,.09),lerp(t0,t1,.295),lerp(t0,t1,.5),lerp(t0,t1,.705),lerp(t0,t1,.91),t1-.0001,t1];g=[]
    for k,t in enumerate(tt):e=np.array([np.interp(t,ts,E[:,c]) for c in range(NC)]);g.append(cen(t)+di*(e+(.0008 if k in(0,8) else .0052)*k8)[:,None])
    x=M();x.grid(np.array(g),lambda r,c:"rx_blk" if r in(0,1,6,7) or ((0 if r<4 else 1)+c//4)%2 else "rx_chk",closed=True);band=x.weld().obj("wband");rings=[]
    for fn_,m_ in(("hito","rx_blk"),("naka","rx_chk")):
        a,b=BN[f"j_{fn_}_a_l"],BN[f"j_{fn_}_b_l"];ax_=(b-a)/np.linalg.norm(b-a);w=np.array([sum(x_ for bn,x_ in d.items() if fn_ in bn and bn.endswith("_l")) for d in sW]);c=lerp(a,b,.60);s=(sV-c)@ax_;Lf=np.linalg.norm(b-a);ok=(w>.5)&(abs(s)<Lf*.34);hw=min(.0088*k8,Lf*.30)
        Q=sV[ok];c=c+(Q-np.outer((Q-c)@ax_,ax_)-c).mean(0);u=np.cross(ax_,(0,0,1));u/=np.linalg.norm(u);v=np.cross(ax_,u);A_=np.arange(24)*2*math.pi/24;D_=np.array([math.cos(q_)*u+math.sin(q_)*v for q_ in A_]);G=[]
        for s_,h in((-1,.0002),(-.94,.0017),(-.4,.0021),(.4,.0021),(.94,.0017),(1,.0002)):
            z=c+ax_*s_*hw;N_=Q[abs((Q-z)@ax_)<max(hw*.7,Lf*.14)];N_=N_ if len(N_)>5 else Q;r=np.array([((N_-z)@d).max() for d in D_])+.0005;r=np.maximum(r,.5*r+.5*np.mean([np.roll(r,k) for k in(-2,-1,0,1,2)],0));G.append(z+D_*(r+h*k8)[:,None])
        x=M();x.grid(np.array(G),m_,closed=True);o=x.weld(1e-7).obj("ring_"+fn_);f=o.data.polygons[len(o.data.polygons)//2]
        if np.array(f.normal)@(np.array(f.center)-c)<0:o.data.flip_normals()
        print("RING",fn_,len(Q),round(hw*2000,1),"mm wide of",round(Lf*1000,1));rings.append((o,f"j_{fn_}_a_l"))
    return band,rings
exec(open(W+"/shoes_rx.py",encoding="utf8").read())
exec(open(W+"/rig_rx.py",encoding="utf8").read())
