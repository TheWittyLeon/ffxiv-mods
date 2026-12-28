"""blender -b scene_<who>.blend -P build.py -- <who> : Howl shape model -> ../Howl v1 - <Who>.blend"""
import os;W=os.path.dirname(os.path.abspath(__file__));exec(open(W+"/kit.py",encoding="utf8").read())
MATS.update(hw_shirt=((.80,.79,.77),.85,0),hw_shirt_s=((.80,.79,.77),.85,0),hw_shirt2=((.70,.69,.68),.85,0),fx_trouser=((.017,.0175,.022),.8,0),fx_band=((.014,.0145,.018),.8,0),hw_red=((.23,.012,.022),.65,0),hw_gold=((.66,.41,.12),.42,.3),hw_cuff=((.80,.66,.36),.5,.12),
 hw_pink=((.58,.170,.215),.72,0),hw_pink_s=((.58,.170,.215),.72,0),hw_silver=((.70,.70,.72),.3,.4),hw_shoe=((.016,.014,.015),.36,0),hw_sole=((.010,.009,.009),.6,0),fx_shoe=((.016,.014,.015),.36,0),fx_sole=((.010,.009,.009),.6,0),hw_gem=((.02,.14,.55),.10,.1),hw_button=((.62,.58,.50),.4,0),fx_sock=((.05,.05,.06),.9,0))
def coatmat(n):
    """pink and grey blue diamonds, read from the pattern coordinates (preview only)"""
    m=bpy.data.materials.new("neku_"+n);m.use_nodes=True;nt=m.node_tree;b=next(x for x in nt.nodes if x.type=="BSDF_PRINCIPLED");b.inputs["Roughness"].default_value=.72
    u=nt.nodes.new("ShaderNodeUVMap");u.uv_map="pat";c=nt.nodes.new("ShaderNodeTexChecker");c.inputs["Scale"].default_value=1;nt.links.new(u.outputs[0],c.inputs["Vector"]);c.inputs["Color1"].default_value=(.58,.17,.215,1);c.inputs["Color2"].default_value=(.165,.215,.285,1);nt.links.new(c.outputs["Color"],b.inputs["Base Color"]);return m
for n in("hw_coat","hw_coat_s"):MATS[n]=((.5,.3,.35),.7,0);coatmat(n)
DW,DH=(.112,.215) if who=="miqote" else (.072,.130)
def pattern(o,fn):
    """fn(co, centre)-> (across, up) in metres; stored turned 45 degrees so a checker gives diamonds"""
    uv=o.data.uv_layers.new(name="pat");V=o.data.vertices;L=o.data.loops
    for q in o.data.polygons:
        c=q.center
        for li in q.loop_indices:
            a,b=fn(V[L[li].vertex_index].co,c);a/=DW;b/=DH;uv.data[li].uv=(a+b+500.001,a-b+500.001)
def PFOLD(V,N):
    """soft folds behind and above the knee and stacked at the ankle, thigh and seat stay calm"""
    z=V[:,2];kz=JB[2];x_=abs(V[:,0])-p["legs"][2][1];an=np.arctan2(x_,-V[:,1]);w=np.exp(-((z-kz)/(.085*K))**2);b=sstep(-.02*K,.05*K,V[:,1]);h=p["hem"];a=sstep(h+.15*K,h+.03*K,z)*sstep(h,h+.02*K,z)
    return K*(.0042*w*(.35+.65*b)*np.cos(2*math.pi*(z-kz)/(.050*K)+.9*np.sin(an))+.0036*a*np.cos(2*math.pi*z/(.042*K)+1.2*np.sin(an+.6)))
# ---------------------------------------------------------------- loose shirt, open neck, full gathered sleeves
def build_blouse():
    te=p["tee_sleeve"][0];q=dict(rows=p["tee"],neck=p["neck"],tip=p["tip"]);af=armfit()
    def ease(t):return sstep(.20 if who=='miqote' else .36,.68,t)*(1-.96*sstep(te-.110,te-.028,t))
    def fn(t,ang,c,di):sn=np.sin(ang);return af(t,ang,c,di)+GAP*1.5+K*((.010 if who=="miqote" else .003)*sstep(.18,.3,t)*(1-sstep(te-.10,te,t))+ease(t)*(.027-.017*sn))
    m,_=upper(q,p["xf"],"hw_shirt",BODY,GAP,11,dict(t0=.19,n=25,end=te,fn=fn,pin=.72,mat="hw_shirt_s"))
    zw=p["waist"]
    def folds(V,N):
        d=np.zeros(len(V));zz=V[:,2];w=sstep(zw+.016*K,zw+.050*K,zz)*sstep(zw+.17*K,zw+.045*K,zz);tors=abs(V[:,0])<p["tip"][0]*1.08;an=np.degrees(np.arctan2(abs(V[:,0]),-V[:,1]));d+=np.where(tors&(zz<p["arm"]),.0042*K*w*(np.cos(np.radians(an*13))+.5*np.cos(np.radians(an*7+40*np.sign(V[:,0])))),0)
        for i,v in enumerate(V):       # gathers above the cuff, a few long folds down the sleeve
            if abs(v[0])<p["tip"][0]*.98:continue
            s=1 if v[0]>0 else -1;q_=v*np.array([s,1,1]);t=sleeve_t(q_)[1]
            if t<.16:continue
            r=q_-cen(t);a=math.atan2(r@v_,r@u_);d[i]+=K*(.0085*sstep(te-.30,te-.05,t)*sstep(te-.026,te-.062,t)*math.cos(9*a+.8*s)+.0038*sstep(.22,.4,t)*sstep(te-.05,te-.35,t)*math.cos(3*a+5*t+s)+.0032*sstep(.16,.20,t)*sstep(.36,.22,t)*math.cos(7*a))
        return d
    o,S,out=cloth(m,"shirt",TH*.7,"hw_shirt2",lambda c:None,folds=folds,body=BODY,gap=GAP*.8,rings=2);parts=[o]
    # neck edge: wearer's left half from the centre back to the point of the V
    V_,F_=out["V"],out["F"];L=[E for _,E in border(out,0) if E[:,2].max()>p["neck"]["zs"]-.03*K and abs(E[:,0]).max()<p["tip"][0]][0]
    b=int(np.argmax(L[:,1]));L=np.roll(L,-b,0);f=int(np.argmin(L[:,2]));A_,B_=L[:f+1],np.vstack([L[f:],L[:1]])[::-1];E=A_ if A_[len(A_)//2][0]>0 else B_;E[0][0]=0;E[-1][0]=0;E=smoothline(resample(E,60),2);I,N=into(S,E,out);l=.0022*K
    b_,_=lay(S,E,I,lambda i,t:[(0,-.002*K,0),(0,l,0),(.007*K,l*1.2,0),(.0135*K,l,0),(.0145*K,-.0004,0)],"hw_shirt");parts.append(b_)
    zc=p["arm"]+.045*K;ic=int(np.argmax(E[:,2]<zc));Ec=resample(E[:ic+1],36);Ic=resample(I[:ic+1],36);Ic/=np.linalg.norm(Ic,axis=1,keepdims=True)
    def col(i,t):st=lerp(.030,.006,sstep(.35,1,t))*K;w=lerp(.042,.056,sstep(.30,.95,t))*K;h=.0042*K;return[(0,-.001*K,0),(.0005*K,.0012*K,st*.55),(.0030*K,.0018*K,st),(.0085*K,.0036*K,st*1.05),(w*.36,h*2.0,st*.62),(w*.68,h*1.5,st*.22),(w*.975,h,0),(w,h*.55,-.0003*K),(w*.95,h*.2,0)]
    c_,g=lay(S,Ec,Ic,col,"hw_shirt");bpy.data.objects.remove(c_);g=g.copy();n=len(g);T=Ec[-1]-Ec[-3];T/=np.linalg.norm(T)
    for i in range(n):
        s=sstep(.55,1,i/(n-1))
        for j in range(g.shape[1]):
            f_=min(1,max(0,(j-2)/(g.shape[1]-4)));d=T*.004*K*s*f_;q2,nn=S.near(g[i][j]+d)[:2];l0,n0=S.near(g[i][j])[:2];g[i][j]=q2+nn*((g[i][j]-l0)@n0) if f_>.3 else g[i][j]+d*.5
    x=M();x.grid(g,"hw_shirt");x.grid(g*MIR,"hw_shirt")
    for sg in(np.array([1,1,1]),MIR):r=g[-1]*sg;nr=len(r);x.add(r,[(a,a+1,nr-2-a,nr-1-a) for a in range(nr//2-1)],"hw_shirt")
    x.weld(1e-6);c_=x.obj("collar");s=sum(np.array(f_.normal)@S.near(f_.center)[1]*f_.area for f_ in c_.data.polygons if S.near(f_.center)[3]>.003*K)
    if s<0:c_.data.flip_normals()
    parts.append(c_);CS=Surf.of(c_)
    # cuffs, one calm oval closed around the wrist
    NC=32;an=np.arange(NC)*2*math.pi/NC;di=np.cos(an)[:,None]*u_+np.sin(an)[:,None]*v_
    def lp(e):h=np.fft.rfft(e);h[3:]=0;return np.fft.irfft(h,NC)
    def fit(ts):
        e=np.max([envelope(ARM,cen(t),di,.12*K,.034*K) for t in ts],0);f_=lp(e)
        for _ in range(40):f_=f_+lp(np.maximum(0,e-f_))
        return f_
    t0,t1=te-.018,min(te+.075,.985);r0,r1=fit([te-.01,te+.02]),fit([t1-.03,t1]);x=M()
    rg=lambda t,o_:cen(t)+di*((lerp(r0,r1,(t-t0)/(t1-t0))+o_*K)[:,None]);cg=np.array([rg(t,o_) for t,o_ in((t0+.02,.0030),(t0,.0062),(t0+.004,.0098),(t0+.012,.0104),((t0+t1)/2,.0098),(t1-.010,.0094),(t1-.002,.0082),(t1,.0062),(t1-.004,.0046),(t1-.03,.0044))]);both(x,cg,"hw_shirt",closed=True);cu=x.weld().obj("roll");parts.append(cu)
    tm=(t0+t1)/2;k=int(np.argmin(abs(an-R(-60))));
    for s in(1,-1):q_=rg(tm,.0098)[k];nn=di[k];parts.append(button(q_*np.array([s,1,1])+nn*np.array([s,1,1])*.0006*K,nn*np.array([s,1,1]),.0058*K**.8,"hw_button",seg=12))
    return parts,S,CS,Surf.of(cu)
# ---------------------------------------------------------------- coat worn like a cape: no armholes, empty sleeves from the shoulder edge
def binding(S,out,o,w,m,n=560,vent=None):
    """gold edge folded around the open edge of the cloth, measured on the finished cloth on both sides"""
    ins=[.0004*K,w*.36,w*.70,w];ch=[max(border(out,i),key=lambda e:len(e[0]))[0] for i in ins];A0=np.vstack([ch[0],ch[0][:1]]);L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(A0,axis=0),axis=1))];t=np.linspace(0,L[-1],n,endpoint=False)
    Q=[np.stack([np.interp(t,L,np.r_[c[:,k],c[:1,k]]) for k in range(3)],1) for c in ch];SO=Surf.of(o);N=np.array([S.near(q)[1] for q in Q[1]])
    def sm(a,k):
        for _ in range(k):a=.25*np.roll(a,1,0)+.5*a+.25*np.roll(a,-1,0)
        return a
    N=sm(N,8);N/=np.linalg.norm(N,axis=1,keepdims=True);up,dn=[],[]
    for q in Q[1:]:
        for sg,l in((1,up),(-1,dn)):
            h=np.zeros(n)
            for i in range(n):
                r=SO.ray(q[i]+N[i]*sg*.02*K,-N[i]*sg);h[i]=np.nan if r is None or abs((r-q[i])@N[i])>.012*K else (r-q[i])@N[i]*sg
            ok=~np.isnan(h);h=np.interp(np.arange(n),np.nonzero(ok)[0],h[ok]);h=np.maximum.reduce([np.roll(h,k) for k in(-2,-1,0,1,2)]);h=sm(h[:,None],6)[:,0]+.0024*K;l.append(q+N*(h*sg)[:,None])
    e=Q[0]-Q[1];e/=np.maximum(np.linalg.norm(e,axis=1,keepdims=True),1e-9);e=sm(e,2);tip=lambda b:b+(Q[0]-Q[1])+e*.0010*K
    a_,b_=up[2]-N*.0022*K,dn[2]+N*.0022*K;G=[a_,up[2],up[1],up[0],tip(up[0]),(tip(up[0])+tip(dn[0]))/2+e*.0014*K,tip(dn[0]),dn[0],dn[1],dn[2],b_];G=np.array([sm(g,1) for g in G])
    f=np.cross(G[2,1:]-G[2,:-1],G[3,1:]-G[2,1:]);x=M()
    if (f*N[1:]).sum()<0:G=G[:,::-1]
    mf=m if vent is None else (lambda r_,c:"hw_pink" if G[2,c%G.shape[1]][1]>0 and abs(G[2,c%G.shape[1]][0])<.034*K+.05*max(0,vent-G[2,c%G.shape[1]][2]) and G[2,c%G.shape[1]][2]<vent+.03*K and G[2,c%G.shape[1]][2]>p["haori"]["rows"][0][0]+.014*K else m);x.grid(G.transpose(1,0,2)[np.r_[0:G.shape[1],0]].transpose(1,0,2),mf);return x.weld().obj("bind")
def cuff_t(m):
    """how far down the arm the coat's short sleeve reaches at this side of the arm"""
    t=sleeve_t(m)[1];r=m-cen(t);r=r/max(np.linalg.norm(r),1e-9);h=p["haori"];return lerp(h["under"],h["end"],sstep(-.90,.60,r@v_+.20*(r@u_)))-t
def nolap(c):
    """no red lining deep in the armpit, where it could only show when the cloth folds"""
    q=p["haori"];x,z=abs(c[0]),c[2];a=q["rows"][-1][1]
    if z>p["arm"]+.10*K and x<p["tip"][0]*.9:return False
    if z<p["arm"]+.02*K and x<a*(1.04 if K==1 or z>p["arm"]-.045*K else 1.16):return z>p["arm"]-(.13 if K==1 else .18)*K and x>a*(.74 if K==1 else .70)
    return x>p["tip"][0]*.9 and cuff_t(np.array([x,c[1],z]))>.045
def build_coat(U):
    """real jacket fronts and back; the sleeve head is a pink cap, the empty sleeve hangs on from it behind the arm"""
    q=p["haori"];af=armfit(S=merge(ARM,Surf(U.P,[f for f in U.F if min(U.P[i][0] for i in f)>p["tip"][0]*.95])))
    def fn(t,ang,c,di):s=sstep(.14,q["end"],t);return af(t,ang,c,di)+GAP*1.6+.006*K*s+.007*K*sstep(.12,.2,t)*sstep(.34,.2,t)*np.clip(np.sin(ang),0,1)
    m,_=upper(q,q["xf"],"hw_coat",merge(BODY,U),GAP*1.2,13,dict(t0=.17,n=9,end=q["end"],fn=fn,pin=.75,mat="hw_pink_s"))
    V=np.array(m.v);sv=sorted({i for f,m_ in zip(m.f,m.m) if m_.endswith("_s") for i in f});a0=.185      # full short sleeve: short under the arm, long over the shoulder, one even edge
    for i in sv:
        sg=1 if V[i][0]>=0 else -1;c=V[i]*np.array([sg,1,1]);t=sleeve_t(c)[1]
        if t<=a0:continue
        r=c-cen(t);r/=np.linalg.norm(r);l_=lerp(q["under"],q["end"],sstep(-.90,.60,r@v_+.20*(r@u_)));t2=a0+(t-a0)*(l_-a0)/(q["end"]-a0);V[i]=(c+cen(t2)-cen(t))*np.array([sg,1,1])
    m.v=[tuple(q_) for q_ in V];low=q["rows"][0][0]
    def folds(V,N):
        d=creases(FR[:3],BK[:4],1.0)(V,N);h=np.clip((p["waist"]-V[:,2])/(p["waist"]-low),0,1);an=np.degrees(np.arctan2(abs(V[:,0]),-V[:,1]));sd=np.sign(V[:,0]);return d+K*.0062*h**1.1*(np.cos(np.radians(an*8+20*sd))*.7+np.cos(np.radians(an*4.5+60+10*sd)))
    corner=lambda v:bpy.app.driver_namespace.__setitem__("corner",v)
    corner("PRESERVE_CORNERS");o,S,out=cloth(m,"coat",OT*1.3,"hw_red",lambda c:False if nolap(c) else True,folds=folds,body=BODY,gap=GAP,extra=[(U,.0045*K)],rings=2);corner("ALL");parts=[o]
    parts.append(binding(S,out,o,.0100*K,"hw_gold",vent=q["vent"]))
    # sleeve seam: a thin pink piping where the sleeve head meets the diamonds
    ed={}
    for f,m_ in zip(out["F"],out["m"]):
        for a_,b_ in zip(f,f[1:]+f[:1]):ed.setdefault((min(a_,b_),max(a_,b_)),[]).append(m_.endswith("_s"))
    V_=out["V"]
    for sg in(1,-1):
        nb={}
        for (a_,b_),l in ed.items():
            if len(l)==2 and l[0]!=l[1] and V_[a_][0]*sg>0:nb.setdefault(a_,[]).append(b_);nb.setdefault(b_,[]).append(a_)
        ends=[k for k,v in nb.items() if len(v)==1];st=max(ends or list(nb),key=lambda k:-V_[k][2]);ch=[st]
        while True:
            nx=[k for k in nb[ch[-1]] if k not in ch]
            if not nx:break
            ch.append(nx[0])
        if K<1:ch=[k for k in ch if not(V_[k][1]>.01 and V_[k][2]<p['arm']+.009)]      # ends before the fold at the back of the armpit
        if len(ch)>6:parts.append(tape(S,smoothline(V_[ch],6),.0075*K,"hw_pink",n=60,lift=.0022*K,it=2))
    # tall collar: stands close to the neck, only the upper half leans out
    E=front_edge(S,out,q);E=smoothline(resample(E,120),2);ic=int(np.argmax(E[:,2]<p["arm"]+.050*K));L_=np.linalg.norm(np.diff(E[:ic+1],axis=0),axis=1).sum();Ec=resample(E[:ic+1],46);Ec[0][0]=0;hC=q["col"];g=[];kc=.62
    oc=np.array([e-np.array([0,.012*K,0]) for e in Ec]);oc[:,2]=0;oc/=np.linalg.norm(oc,axis=1,keepdims=True)
    for i,e in enumerate(Ec):
        t=i/(len(Ec)-1);h=hC*lerp(1,.10,sstep(kc*.80,1,t));o_=oc[i];up=np.array([0,0,1.])+o_*lerp(.16,.30,sstep(.2,kc,t));up/=np.linalg.norm(up);w=.0022*K;cv=lambda s_:o_*h*.20*s_*s_;pt=lambda s_,k:e+o_*w*k+up*h*s_+cv(s_)
        g.append([e-o_*w-up*.008*K,pt(.35,-1),pt(.70,-1),pt(.93,-1),e+up*(h+.002*K)+cv(1),pt(.93,1.6),pt(.70,1.4),pt(.35,1.4),e+o_*w*1.8-up*.006*K])
    g=np.array(g);g[0][:,0]=0;globals()['CBASE']=[(tuple(v),tuple(Ec[i])) for i in range(len(g)) for v in g[i]];x=M();mm=lambda r,c:"hw_red" if c<3 else "hw_gold" if c in(3,4) else "hw_pink"
    for s in(np.array([1,1,1]),MIR):x.grid(g*s,mm);r=g[-1]*s;x.add(r,[(0,1,7,8),(1,2,6,7),(2,3,5,6),(3,4,5)],"hw_gold")
    x.weld(1e-6);c_=x.obj("ccol");parts.append(c_);CC=Surf.of(c_)
    # empty sleeve: as wide as the sleeve head, flat, falls straight down behind the arm
    h_=p["hang"];C=smoothline(resample(np.array(h_["path"]),34),3);n=len(C);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);NC=30;a=np.arange(NC)*2*math.pi/NC;G=[]
    for i in range(n):
        t=i/(n-1);nn=np.array([.80,.60,0]);nn-=T[i]*(nn@T[i]);nn/=np.linalg.norm(nn);w=np.cross(T[i],nn);hw=h_["w"]*lerp(1.12,1.0,sstep(0,.4,t))*(1+.05*sstep(.6,1,t));th=lerp(h_["t"][0],h_["t"][1],sstep(0,.35,t))*(1+.30*sstep(.80,1,t));k=1+.10*np.cos(3*a+7*t)*sstep(.1,.4,t);G.append(C[i]+np.outer(np.cos(a)*hw*k,w)+np.outer(np.sin(a)*th*k,nn))
    G=np.array(G);inner=[C[j]+(G[j]-C[j])*k_ for j,k_ in((n-1,.92),(n-2,.86),(n-4,.82))];Gm=np.concatenate([G,inner]);Q=Gm.reshape(-1,3);SC=Surf(out["V"],[f for f,m_ in zip(out["F"],out["m"]) if m_.endswith("_s") and out["V"][f[0]][0]>0])
    for i,v in enumerate(Q):
        l_,nn,_,d=S.near(v);s=(v-l_)@nn;r_=i//NC
        if r_<9:      # grows out of the pink sleeve head, never sewn to the diamonds
            c_,cn_=SC.near(v)[:2];w_=sstep(0,9,r_);tgt=c_+cn_*K*lerp(-.006,(.0045+.007*sstep(-.5,.5,math.sin(a[i%NC]))),sstep(0,2,r_));v=tgt*(1-w_)+v*w_;l_,nn,_,d=S.near(v);s=(v-l_)@nn;Q[i]=v
            of=lerp(-.006,(.0045+.007*sstep(-.5,.5,math.sin(a[i%NC]))),sstep(0,2,r_))*K
            if d<.05*K and s<of:Q[i]=v+nn*(of-s)
        elif d<.05*K and s<.0085*K:Q[i]=v+nn*(.0085*K-s)
    Gm=Q.reshape(Gm.shape)
    for _ in range(6):K_=Gm.copy();K_[3:n-1]=.25*Gm[2:n-2]+.5*Gm[3:n-1]+.25*Gm[4:n];Gm=K_
    ht=lambda c:lerp(-.0045,.0062,sstep(-.45,.45,math.sin(a[c])))*K      # outer cloth lies on the sleeve head, inner cloth inside it: they meet along the fold only
    for it_ in range(3):
        for r_ in range(1,15):
            for c in range(Gm.shape[1]):
                e,en,_,d=SC.near(Gm[r_,c]);h=(Gm[r_,c]-e)@en;lat=np.linalg.norm(Gm[r_,c]-e-en*h);k_=sstep(13,5,r_)*sstep(.016,.004,lat/K)*(sstep(.024,.011,h/K) if h>0 else 1)
                if k_>0 and abs(h)<.06*K:Gm[r_,c]+=en*(ht(c)*sstep(0,2.5,r_)-.004*K*sstep(2.5,0,r_)-h)*k_
        if it_<2:K_=Gm.copy();K_[2:15]=.25*Gm[1:14]+.5*Gm[2:15]+.25*Gm[3:16];Gm=.5*K_+.25*np.roll(K_,1,1)+.25*np.roll(K_,-1,1) if it_==0 else K_
    for r_ in range(2,n):      # the inner cloth never comes out through the outer cloth
        nn=np.array([.80,.60,0]);nn-=T[r_]*(nn@T[r_]);nn/=np.linalg.norm(nn)
        for it_ in range(2):
            P_=Gm[r_].copy()
            for c in range(1,NC//2):
                o_,i_=Gm[r_,c],P_[NC-c];dv=min(max((o_-P_[NC-j])@nn-.0065*K*min(1,2*math.sin(a[c])) for j in(max(1,c-1),c,min(NC//2-1,c+1))),(o_-i_)@nn-.0065*K*min(1,2*math.sin(a[c])))
                if dv<0:Gm[r_,NC-c]+=nn*dv
    LL=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))];kc=int(np.argmax(LL>LL[-1]-.040*K));mm=lambda r,c:"hw_pink" if r<kc else "hw_cuff" if r<n else "hw_red"
    x=M();both(x,Gm,mm,closed=True);parts.append(x.weld().obj("hang"))
    for s in(1,-1):r=Gm[n-1]*np.array([s,1,1]);parts.append(tube(r,.0026*K,"hw_gold",closed=True,n=6))
    return parts,S,CC,C
# ---------------------------------------------------------------- plain leather shoes
def build_plain_shoes():
    b=p["shoe"];cx=b["cx"];z0,z1=p["sock"];NC=24;ph=np.arange(NC)*360/NC;d=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);LEG=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]);zk=[BN[k][2] for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];yk=[BN[k][1]*.7+.006*K for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];rows=[]
    for z in np.linspace(z0,z1,9):c=np.array([cx,np.interp(z,zk,yk),z]);rows.append(c+d*(np.minimum(envelope(LEG,c,d,.3*K,.04*K),.075*K)+.0028*K)[:,None])
    x=M();x.grid(np.array(rows),"fx_sock",closed=True);sock,SK_,_=cloth(x.weld(),"sock",TH*.5,"fx_sock",lambda c:None,centre=(cx,.01*K,0),rings=1)
    ff=[(i,*q) for i,q in enumerate(b["foot"])];nf=len(ff);ex=2/2.1;p1=np.arange(28)*360/28
    def foot(r,ph=p1):
        yf,zf,yb,zb,w=tab(ff,r);o=[]
        for a in ph:
            t=R(a);uu=(1-math.cos(t))/2;egg=1+.05*math.cos(t)*max(0,1-r/3.2)*(1 if math.cos(t)<.4 else 1-3.0*(math.cos(t)-.4));m_=(yf+yb)/2;h=(yb-yf)/2;o.append((cx+w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,uu**.85)+b["toe"]*max(0,1-r/3)*sstep(.42,0,uu)))
        return np.array(o)
    x=M();x.grid(np.array([foot(r) for r in np.linspace(0,nf-1,10)]),"hw_shoe",closed=True);FT=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"])
    o,S,out=cloth(x.weld(),"shoe",TH,"hw_sole",lambda c:c[2]>b["foot"][-2][1]*.8 or None,centre=(cx,-.05*K,0),body=FT,gap=.0022*K,extra=[(SK_,.0012*K)],rings=2);parts=[o]
    parts.append(tube(list(foot(nf-1.02)),.0032*K,"hw_shoe",closed=True,n=6))
    n2=48;p2=np.arange(n2)*360/n2;ol=foot(.75,p2);cy=ol[:,1].mean();Hs=b["sole"];SG=[];zb_=-.0040*max(K,.75)
    for f,h in((.90,0),(.985,0),(1.01,.12),(1.02,.55),(1.05,.62),(1.056,.80),(1.05,.94),(1.0,1.0)):
        uo=(cy-ol[:,1])/(cy-ol[:,1].min());heel=sstep(-.10,-.28,uo)*0+1;z=zb_+h*(Hs-zb_)+b["toe"]*sstep(.55,1,uo)*(1-.35*h)+(.0125*K*np.exp(-((uo+.10)/.36)**4) if h<.5 else 0);SG.append(np.stack([cx+(ol[:,0]-cx)*f,cy+(ol[:,1]-cy)*(1+(f-1)*.55),z],1))
    x=M();x.grid(np.array(SG),"hw_sole",closed=True);g=SG[0];h=n2//2;x.grid([[g[j]*(1-t)+g[(n2-j)%n2]*t for t in np.linspace(0,1,4)] for j in range(h+1)],"hw_sole");parts.append(x.weld().obj("sole"))
    # toe cap line and vamp seam: thin raised ridges
    for s_,zz in((.30,1),(.62,1)):
        L=[]
        for a in np.linspace(-1,1,13):
            y=lerp(b["foot"][1][0],b["foot"][-1][0],s_)+.012*K*a*a;h_=S.ray(np.array([cx+a*b["foot"][2][4]*.93,y,.3*K]),(0,0,-1))
            if h_ is not None and h_[2]>b["sole"]*.9:L.append(h_)
        if len(L)>5:parts.append(tape(S,np.array(L),.0035*K,"hw_shoe",n=24,lift=.0011*K,it=1))
    return sock,parts,S,SK_
# ---------------------------------------------------------------- blue drop pendant and earrings
def drop(c,up,nn,h,w,m="hw_gem",cap="hw_gold"):
    up=np.array(up,float);up/=np.linalg.norm(up);X=np.cross(up,nn);X/=np.linalg.norm(X);Z=np.cross(X,up);G=[];n=12
    for t in np.linspace(0,1,9):r=w*math.sin(math.pi*t**.62)**.9 if 0<t<1 else 1e-5;G.append([c-up*h*(.0+1*(1-t))*1.+up*h*.0+X*r*math.cos(a)+Z*r*.75*math.sin(a) for a in np.arange(n)*2*math.pi/n])
    G=[g for g in G];x=M();x.grid(np.array(G)[::1],m,closed=True);o=[x.weld(1e-7).obj("drop")]
    o.append(lathe([(w*.34,-h*.16),(w*.30,-h*.02),(w*.12,h*.06),(1e-6,h*.07)],c,up,cap,n=10));return o
def build_earrings():
    import json
    J=[json.loads(l) for l in open(rf"E:\custom14mods\_tools\TexTools\Skeletons\{'c1101' if who=='lalafell' else 'c0701'}b0001.skel",encoding="utf8") if l.strip()];j=next(j for j in J if j["BoneName"]=="n_ear_a_l");M_=np.linalg.inv(np.array(j["InversePoseMatrix"],float).reshape(4,4))[3,:3];e=np.array([M_[0],-M_[2],M_[1]]);e=e*np.array([.885 if who=="miqote" else 1,.8,1]);print("EAR",e.round(3),flush=True);k=K**.7;P_=[]
    for s in(1,-1):
        c=e*np.array([s,1,1]);P_.append(tube([c+np.array([0,.0035*k*math.sin(a),-.0035*k+.0035*k*math.cos(a)]) for a in np.arange(10)*2*math.pi/10],.0007*k,"hw_gold",closed=True,n=5));P_+=drop(c-np.array([0,0,.009*k]),(0,0,1),np.array([s,0,0.]),.026*k,.0074*k)
    return join("Howl Earrings",P_)
def build_necklace():
    n_=p["neck"];nt=(n_["a"]*.92,n_["yf"]*.95,n_["yb"]*.86,n_["zf"]+.006*K,n_["zs"]-.004*K,n_["zb"]-.010*K);zp=p["pend"];C=[rim(nt,ph) for ph in np.linspace(180,75,10)];e=C[-1]
    for t in np.linspace(.12,1,14):h=BODY.ray((e[0]*(1-t)**1.15,-1,lerp(e[2],zp,t)),(0,1,0));C.append(h if h is not None else C[-1])
    C=smoothline(resample(np.array(C),44),3);L=[]
    for q in C:l,nn=BODY.near(q)[:2];L.append(l+nn*.0024*K)
    L=smoothline(np.array(L),2);L[0,0]=0;L[-1,0]=0;parts=[tube(np.vstack([(L*MIR)[::-1],L[1:]]),.0011*max(K,.75),"hw_silver",n=5)];e=L[-1];nn=BODY.near(e)[1];up=np.array([0,0,1.])-nn*nn[2];up/=np.linalg.norm(up)
    return join("Howl Pendant",parts+drop(e+nn*.006*K-up*.003*K,up,nn,.039*K**.8,.0112*K**.8,cap="hw_silver"))
exec(open(W+"/rig_howl.py",encoding="utf8").read())
