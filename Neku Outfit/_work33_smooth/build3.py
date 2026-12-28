"""blender -b stage_<who>.blend -P build.py -- <who>   version 2 from params2.py -> ../Neku v3.2 - <Who>.blend and ../Neku v3.2 sculpt - <Who>.blend"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib3 import *;from params3 import P
who=sys.argv[-1];p=P[who];TH=p["th"];R=math.radians;D=bpy.data.objects
for n_ in("Face","Hair"):bpy.data.objects.remove(D[n_],do_unlink=True)
es=open(W+"/earscene.py").read();es=es[es.index("src=open"):es.index("def S(o):")].replace('who,hair,size,out=sys.argv[-4:]','hair,size="0107","normal"').replace('for n in("Face","Hair"):bpy.data.objects.remove(D[n],do_unlink=True)','')
exec(es)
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
from lib3 import CUR

K=p["k"];SC={};FINE=[];rng=np.random.RandomState(7)
# ================================================================ TOP + COWL
def build_top(SS):
    NF,NS=11,8;nk=8;pc=4;a0,a1=p["arm_phi"];rows=11
    def phis(pw,a,n0=NF):
        pp=math.degrees(math.asin(min(.95,(pw/a)**(1/SE))));f=[pp*j/pc for j in range(pc+1)]+[lerp(pp,a0,(j-pc)/(NF-pc)) for j in range(pc+1,NF+1)]
        return f+[lerp(a0,a1,j/NS) for j in range(1,NS)]+[lerp(a1,180,j/NF) for j in range(NF+1)]
    m=M();G=[]
    def hem(ph):   # soft points at the front corners and behind the hips, lifted at the back
        return K*(-.013*math.exp(-((ph-62)/17)**2)-.010*math.exp(-((ph-122)/18)**2)+.007*sstep(140,180,ph)+.003*math.exp(-(ph/25)**2))
    for r in range(rows+1):
        z=lerp(p["hem"],p["arm"],r/rows);a,yf,yb,pw=tab(p["top"],z);row=[]
        for j,ph in enumerate(phis(pw+K*(.009 if r/rows>.55 else -.004),a)):
            x,y=ring(a,yf,yb,ph);side=max(0,1-abs(j-(NF+NS/2))/(NS/2+1));low=(1-r/rows)**3;h=hem(ph);yc=(yf+yb)/2;fl=1-low*h/K*2.2
            row.append((x*fl,yc+(y-yc)*fl,z-p["armdip"]*side*(r/rows)**4+h*low))
        G.append(row)
    G=np.array(G);nk_=p["neck"];tip=np.array(p["sh_tip"])
    def rim(t,ph):
        a,yf,yb,zf,zs,zb=t;x,y=ring(a,yf,yb,ph);q=ph/90;return np.array([x,y,lerp(zf,zs,sstep(0,1,q)) if q<1 else lerp(zs,zb,sstep(0,1,q-1))])
    def nph(pw,a):
        pp=math.degrees(math.asin((pw/a)**(1/SE)));return [pp*j/pc for j in range(pc+1)]+[lerp(pp,90,(j-pc)/(nk-pc)) for j in range(pc+1,nk+1)]+[90+90*j/nk for j in range(1,nk+1)]
    nt=(nk_["a"],nk_["yf"],nk_["yb"],nk_["zf"],nk_["zs"],nk_["zb"]);NP=nph(p["purp_neck"],nk_["a"]);TF=[rim(nt,NP[j]) for j in range(nk+1)];TB=[rim(nt,NP[nk+j]) for j in range(nk+1)];s0=TF[nk]
    seam=[s0+(tip-s0)*((j-nk)/(NF-nk))+np.array([0,0,.004*K*math.sin(math.pi*(j-nk)/(NF-nk))]) for j in range(nk,NF+1)];top_f=TF[:nk]+seam;top_b=seam[::-1]+TB[1:];UR=9
    def panel(B,T,front):
        g=[]
        for r in range(UR+1):
            t=r/UR;row=[]
            for j in range(NF+1):
                b,e=B[j],T[j];h=e[2]-b[2];tb=np.array([0,0,h]);arm=(j if front else NF-j)/NF;te=np.array([0,(.10 if front else -.10)*(h/.15)*lerp(.6,1.25,arm),.35*h*(1-arm*.75)])
                q=(2*t**3-3*t**2+1)*b+(t**3-2*t**2+t)*tb+(-2*t**3+3*t**2)*e+(t**3-t**2)*te;q[0]-=.018*(tip[0]/.19)*sstep(.55,1,arm)*math.sin(math.pi*t);row.append(q)
            g.append(row)
        return np.array(g)
    pf=panel(G[-1][:NF+1],top_f,True);pb=panel(G[-1][NF+NS:],top_b,False);CR=18;C=[]
    # cowl: loose rolls that sag towards the front, soft corners on the rim
    for r in range(CR+1):
        s=r/CR;t=tab(p["cowl"],s);a,yf,yb=t[:3];row=[]
        for j,ph in enumerate(nph(lerp(p["purp_neck"],p["purp_cowl"],sstep(0,.5,s))+K*(.009 if s>.62 else -.005),a)):
            q=rim(t,ph);yc=(yf+yb)/2;f=math.cos(R(ph));u=s*2.35-.30*f+.10*math.sin(R(ph)*3);w=(.5-.5*math.cos(2*math.pi*u))**1.35;d=p["roll"]*(w-.35)*sstep(0,.14,s)*(1-.55*sstep(.8,1,s))*(1-.35*max(0,f))
            d+=K*.010*sstep(.7,1,s)*(math.exp(-((ph-58)/13)**2)-.35*math.exp(-((ph-88)/16)**2)+.5*math.exp(-((ph-135)/18)**2));k_=1+d/a;q=np.array([q[0]*k_,yc+(q[1]-yc)*k_,q[2]-.38*max(d,0)]);row.append(q)
        C.append(row)
    C=np.array(C);C[0,:nk+1]=TF;C[0,nk:]=TB
    for sg in(1,-1):
        S=np.array([sg,1,1]);col=lambda r,c:"bluepurple" if c<pc else "navy";m.grid(G*S,col);m.grid(pf*S,col);m.grid(pb*S,"navy");m.grid(C*S,col)
    m.v=[(0. if abs(v[0])<1e-7 else v[0],v[1],v[2]) for v in m.v];m.weld();V=np.array(m.v)
    cw=C[1:].reshape(-1,3);iscw=np.array([min(np.linalg.norm(cw*np.array([1 if v[0]>=0 else -1,1,1])-v,axis=1))<1e-5 for v in V]);pin=np.where(V[:,2]<p["arm"]-.02*K,.8,.15);nr=np.array([min(np.linalg.norm(C[0]*np.array([1 if v[0]>=0 else -1,1,1])-v,axis=1))<1e-5 for v in V]);pin[nr]=.85;pin[iscw]=1
    relax(m,BODY,p["gap"],it=26,pin=pin)
    za,zh=p["arm"],p["hem"];zz=lambda t:lerp(zh,za,t)      # t 0 hem .. 1 armpit
    def folds(V,N):
        near=Surf(V,CUR["F"]);o=[]
        def P_(ph,t,sg):
            z=zz(t);a,yf,yb,_=tab(p["top"],z);x,y=ring(a,yf,yb,ph);return near.near((sg*x,y,z))[0]
        def add(sg,A,B,C_,w0,w1,h,fi=.12,fo=.45):
            j=lambda v:(v[0]+rng.uniform(-4,4),v[1]+rng.uniform(-.03,.03));L=bez(P_(*j(A),sg),P_(*j(B),sg),P_(*j(C_),sg));L=np.array([near.near(q)[0] for q in L]);o.append((L,w0*K*1.35,w1*K*1.2,h*p["fold"],fi,fo))
        for sg in(1,-1):
            add(sg,(66,1.02),(27,.74),(48,.92),.008,.017,.85);add(sg,(68,.98),(40,.52),(58,.80),.008,.018,.95);add(sg,(76,.95),(66,.42),(76,.7),.008,.016,.8)      # armpit fan, front
            add(sg,(113,1.0),(152,.80),(132,.95),.008,.017,.8);add(sg,(110,.97),(140,.50),(128,.78),.008,.019,1.);add(sg,(103,.95),(112,.40),(104,.7),.008,.016,.8)     # back
            add(sg,(97,.47),(48,.38),(72,.36),.009,.013,.8,.2,.4);add(sg,(92,.36),(38,.26),(66,.24),.009,.013,.95,.2,.4);add(sg,(100,.40),(158,.36),(128,.30),.009,.014,.95,.2,.4);add(sg,(98,.28),(146,.22),(124,.16),.009,.013,.8,.2,.4)  # waist
            for ph,h in((36,.6),(62,1.1),(92,.9),(122,1.1),(154,.8)):add(sg,(ph,.32),(ph+rng.uniform(-5,5),-.06),(ph+3,.12),.010,.022,h,.5,0)                    # hem flutes
            add(sg,(172,.95),(150,.62),(165,.76),.010,.018,.7);add(sg,(178,.55),(150,.33),(168,.42),.010,.016,.7)
        # drape lines crossing the cowl
        def Cq(ph,s,sg):
            t=tab(p["cowl"],s);q=rim(t,ph);return near.near((sg*q[0],q[1],q[2]))[0]
        for sg,L in((1,(((150,.95),(60,.45),(105,.55),1.2),((120,.7),(28,.24),(75,.32),1.),((60,.95),(20,.60),(38,.72),.8),((178,.55),(110,.25),(145,.32),1.))),(-1,(((165,.85),(75,.40),(120,.5),1.2),((105,.85),(35,.42),(70,.52),1.1),((130,.4),(50,.16),(90,.2),.9),((48,.9),(14,.50),(30,.62),.7)))):
            for A,B,Cc,h in L:
                Q=bez(Cq(*A,sg),Cq(*B,sg),Cq(*Cc,sg),11);o.append((np.array([near.near(q)[0] for q in Q]),.013*K,.017*K,h*p["fold"]*.95,.25,.35))
        return fold_field(V,N,o)
    zc=nk_["zf"]-.004*K
    def keep(c):
        r2=math.hypot(c[0],c[1]-.0);return True if c[2]>nk_["zb"]+.012*K else None
    o,S,out=cloth(m,"top",TH,"navy_dark",keep,folds=folds,body=BODY,gap=p["gap"]*.75,extra=[(SS,.0022*K+.001)]);SC["Top"]=out;parts=[o]
    # colour border -> flat yellow tape with the stepped jog
    F,mt,V=out["F"],out["m"],out["V"];e2={}
    for f,mm in zip(F,mt):
        for a,b in zip(f,f[1:]+f[:1]):e2.setdefault((min(a,b),max(a,b)),set()).add(mm)
    bd=[k for k,s in e2.items() if len(s)==2]
    for sg in(1,-1):
        nb={}
        for a,b in bd:
            if V[a][0]*sg>0 and V[b][0]*sg>0:nb.setdefault(a,[]).append(b);nb.setdefault(b,[]).append(a)
        st=min(nb,key=lambda v:V[v][2]);path=[st];seen={st}
        while True:
            nx=[x for x in nb[path[-1]] if x not in seen]
            if not nx:break
            path.append(nx[0]);seen.add(nx[0])
        parts.append(tape(S,V[path],.0088*K,"tape",n=84,lift=.0012,it=0))
    return join("Neku Top",parts),S,o
# ================================================================ SHORTS
def build_shorts():
    MM=30;GU=8;m=M();rows=10;G=[]
    for r in range(rows+1):
        z=lerp(p["waist"],p["crotch"],r/rows);a,yf,yb=tab(p["hips"],z);G.append([(*ring(a,yf,yb,180*j/MM),z) for j in range(MM+1)])
    G=np.array(G);L=p["leg"];front,back=G[-1][0],G[-1][-1];g=[(0,lerp(back[1],front[1],k/GU),p["crotch"]-p["gus_dip"]*math.sin(math.pi*k/GU)) for k in range(1,GU)];ring0=np.vstack([G[-1],g]);LR=14;legR=[];b0,b1=46,314
    beta=[lerp(b0,b1,j/MM) for j in range(MM+1)]+[lerp(b1,360+b0,k/GU) for k in range(1,GU)];e=2/2.2
    # flared hem that dips at the outer front and back corners
    hem=np.array([(L["cx"]-L["a"]*spow(math.cos(R(x)),e),L["cy"]-L["b"]*spow(math.sin(R(x)),e),p["hemz"]-K*.010*(math.exp(-((x-125)/25)**2)+.8*math.exp(-((x-238)/25)**2))+K*.006*math.exp(-((x-180)/22)**2)) for x in beta])
    for r in range(LR+1):
        t=r/LR;row=[]
        for j in range(len(beta)):
            q0,q1=ring0[j],hem[j];tx=t**.55 if j>MM or j in(0,MM) else lerp(t**.55,t**.95,min(1,min(j,MM-j)/6));x=lerp(q0[0],q1[0],tx)
            row.append((max(x,.0035) if r else x,lerp(q0[1],q1[1],t**.9),lerp(q0[2],q1[2],t)))
        legR.append(row)
    legR=np.array(legR)
    for sg in(1,-1):
        S=np.array([sg,1,1]);m.grid(G*S,"lavender");m.grid(legR*S,"lavender",closed=True)
    m.v=[(0. if abs(v[0])<1e-7 else v[0],v[1],v[2]) for v in m.v];m.weld();V=np.array(m.v);pin=np.full(len(V),.6);pin[V[:,2]<p["hemz"]+.04*K]=.9;pin[V[:,2]>p["waist"]-.03*K]=.85;x0=V[:,0].copy();relax(m,LEGS,p["gap"],it=14,pin=pin)
    V=np.array(m.v);low=V[:,2]<p["crotch"]-p["gus_dip"]-.004
    V[low&(x0>0),0]=np.maximum(V[low&(x0>0),0],.0062*K+TH);V[low&(x0<0),0]=np.minimum(V[low&(x0<0),0],-.0062*K-TH);m.v=V
    U=np.vstack([G,legR[1:,:MM+1]]);zz=U[:,8,2]
    def raw(col,z,sg):
        r=float(np.interp(-z,-zz,range(len(zz))));r0=int(min(r,len(U)-2));c0=int(min(col,MM-1));fr,fc=r-r0,col-c0;return (U[r0,c0]*(1-fr)*(1-fc)+U[r0,c0+1]*(1-fr)*fc+U[r0+1,c0]*fr*(1-fc)+U[r0+1,c0+1]*fr*fc)*np.array([sg,1,1])
    H=p["waist"]-p["hemz"];Z=lambda t:p["waist"]-t*H;tc=(p["waist"]-p["crotch"])/H
    def folds(V,N):
        near=Surf(V,CUR["F"]);o=[]
        def add(sg,A,B,C_,w0,w1,h,fi=.15,fo=.4):
            pts=[raw(np.clip((c+rng.uniform(-.4,.4))*MM/26,0,MM),Z(t+rng.uniform(-.015,.015)),sg) for c,t in(A,B,C_)];Q=bez(*pts,11);o.append((np.array([near.near(q)[0] for q in Q]),w0*K*1.45,w1*K*1.25,h*p["fold"]*1.15,fi,fo)) if h>0 else None      # h=0: fold taken out in v3.1, random numbers still drawn so every other piece stays the same
        for sg in(1,-1):
            add(sg,(.8,tc*.98),(9.5,tc*.55),(4.5,tc*.66),.009,.020,0);add(sg,(.8,tc*1.03),(10.5,tc*1.05),(5,tc*.92),.009,.024,0);add(sg,(.8,tc*1.10),(8.5,tc*1.45),(4.5,tc*1.15),.009,.026,0);add(sg,(.6,tc*1.18),(5,.90),(3.2,tc*1.4),.009,.026,0)       # crotch fan
            add(sg,(25.3,tc*1.0),(17,tc*.70),(21.5,tc*.76),.009,.021,0);add(sg,(25.3,tc*1.08),(16,tc*1.20),(21,tc*1.04),.009,.026,0);add(sg,(25.4,tc*1.18),(20,.88),(22.3,tc*1.4),.009,.026,0)      # seat
            for c,h in((3.2,.9),(6.2,1.1),(20.5,1.),(23.4,.9)):add(sg,(c,.10),(c+.6,.36),(c+.2,.22),.009,.018,0,.25,.6)                                        # gathers under the belt
            for c,h in((2,1.),(6,1.25),(10.5,1.2),(15,1.1),(19.5,1.25),(24,1.)):add(sg,(c+.5,.60),(c,1.04),(c-.3,.8),.020,.046,h*.50,.75,0)                       # hem flutes
        # v3.2: a few soft wrinkles on the lower and outer legs only; different on each leg, none near or pointing at the crotch, hips or seat.
        # column 0 = centre front, 13 = outer side, 26 = centre back; u = 0 at the crotch height, 1 at the hem
        o2=[];U_=lambda u:tc+(1-tc)*u
        def line(sg,A,B,C_):return np.array([near.near(q)[0] for q in bez(*[raw(c*MM/26,Z(U_(u)),sg) for c,u in(A,B,C_)],13)])
        for sg,A,B,C_,w0,w1,h,fi,fo in((1,(9.6,.30),(8.3,.97),(9.4,.66),.011,.019,.50,.35,.18),(1,(6.6,.62),(5.6,1.0),(6.3,.82),.010,.017,.36,.45,.10),(1,(17.6,.42),(18.9,.98),(17.9,.72),.011,.020,.48,.35,.15),(1,(12.0,.66),(12.7,.98),(12.0,.84),.010,.016,.38,.4,.12),
         (-1,(8.4,.46),(7.0,.99),(8.1,.74),.011,.020,.50,.35,.15),(-1,(10.8,.60),(10.6,.96),(11.1,.80),.010,.016,.38,.4,.2),(-1,(19.4,.55),(20.4,1.0),(19.5,.78),.010,.018,.40,.4,.10),(-1,(16.2,.36),(16.6,.90),(16.0,.62),.011,.019,.46,.35,.3)):
            o2.append((line(sg,A,B,C_),w0*K*1.2,w1*K*1.15,h*2.1*p["fold"]*1.15,fi,fo))
        FINE.clear()
        for sg,A,B,C_,w,h in((1,(7.4,.80),(10.6,.74),(9.0,.81),.0085,1.7),(1,(15.4,.79),(18.6,.84),(17.0,.77),.0080,1.5),(1,(11.4,.55),(14.2,.60),(12.8,.62),.0085,1.4),
         (-1,(6.6,.75),(9.2,.82),(8.0,.75),.0080,1.5),(-1,(12.2,.72),(15.2,.68),(13.8,.74),.0085,1.6),(-1,(18.0,.72),(20.6,.69),(19.4,.75),.0080,1.4)):
            FINE.append((line(sg,A,B,C_),w*.9*K,w*1.2*K,h*.0019*K,.45,.45))
        z0,z1=p["pocket"]["z"];ya=raw(4.6,(z0+z1)/2,1)[1];yb=raw(22.4,(z0+z1)/2,1)[1];X_=abs(raw(13,(z0+z1)/2,1)[0]);mk=sstep(.45*X_,.72*X_,abs(V[:,0]))*sstep(ya-.01*K,ya+.03*K,V[:,1])*(1-sstep(yb-.03*K,yb+.01*K,V[:,1]))*sstep(z1-.075*K,z1-.02*K,V[:,2])
        hl=p["hemz"]+.034*K;calm=.12+.88*sstep(hl+.004*K,hl+.034*K,V[:,2])      # folds die out before the hem line so it stays unbroken
        return (fold_field(V,N,o)+fold_field(V,N,o2)*calm)*(1-.9*mk)
    keep=lambda c:None if abs(c[0])<.05*K and c[2]>p["crotch"]-.07*K or c[2]>p["crotch"]+.045*K and c[1]<p["hips"][-1][2]*.45 else True
    def post(V):
        low=V[:,2]<p["crotch"]-p["gus_dip"]-.006*K;s=np.sign(V[:,0]);V[low,0]=s[low]*np.maximum(abs(V[low,0]),TH+.0022*K);return V
    o,S,out=cloth(m,"shorts",TH,"lavender_dark",keep,folds=folds,body=LEGS,gap=p["gap"]*.6,centre=(0,0,0),post=post);SC["Shorts"]=out;parts=[o]
    def at(col,z,sg):
        q=raw(col,z,sg);c=np.array([sg*L["cx"]*.8,L["cy"],q[2]]);d=q-c;d/=np.linalg.norm(d);h=S.ray(q+d*.12,-d);return S.near(h if h is not None else q)[:2]
    pk=p["pocket"];soft=lambda x:1-(1-min(1,x))**2.6
    for sg in(1,-1):
        NU,NV=14,12;Pg=[];Bq=np.zeros((NV+1,NU+1,3));Bn=Bq.copy()
        for r in range(NV+1):
            v=r/NV;row=[]
            for c in range(NU+1):
                u=c/NU;z=lerp(pk["z"][0],pk["z"][1],v)-K*.018*(u-.35)*(1-v)-K*.006*math.exp(-((abs(u-.5)-.5)/.2)**2)*(1-v)*-1;cc=lerp(pk["c"][0]+1.*v,pk["c"][1]-1.*v,u);Bq[r,c],Bn[r,c]=at(cc,z,sg)
        for _ in range(12):      # the pocket spans the shorts folds, it does not follow them
            for B_ in(Bq,Bn):
                e=np.pad(B_,((1,1),(1,1),(0,0)),mode="reflect",reflect_type="odd");B_[:]=.5*B_+.125*(e[:-2,1:-1]+e[2:,1:-1]+e[1:-1,:-2]+e[1:-1,2:])
        for r in range(NV+1):
            v=r/NV;row=[]
            for c in range(NU+1):
                u=c/NU;wall=soft(min(u,1-u)/.13);bot=soft((1-v)/.16);q,n=Bq[r,c],Bn[r,c]
                n=n*np.array([1,1,.3]);n=n/np.linalg.norm(n);row.append(q+n*(pk["d"]*wall*bot*lerp(pk.get("flare",1.55),.72,sstep(0,.85,v))*(1+.10*math.sin(2.3*math.pi*u+1)*(v))-.0015*K))
            Pg.append(row)
        x=M();x.grid(Pg,"lavender");q,SP,out_=cloth(x,"pocket",TH*.9,"navy",lambda c:None,rings=3,centre=(0,0,0),levels=1);nn=np.mean([f.normal for f in q.data.polygons],0)
        parts.append(q);Pg=np.array(Pg)
        def pg(u,v):
            a,b=v*NV,u*NU;i,j=int(min(a,NV-1)),int(min(b,NU-1));fa,fb=a-i,b-j;return Pg[i,j]*(1-fa)*(1-fb)+Pg[i,j+1]*(1-fa)*fb+Pg[i+1,j]*fa*(1-fb)+Pg[i+1,j+1]*fa*fb
        # purple panel with a white border, slightly slanted, on the front half of the pocket; big flat button low on it
        N1,N2=9,9;Gp=[[pg(lerp(.10,.63,c/N2)+.05*(r/N1),lerp(.05,.66,r/N1)-.05*math.sin(math.pi*c/N2)*(r/N1)*-1) for c in range(N2+1)] for r in range(N1+1)];wh=patch(SP,Gp,"offwhite",.0030*K);parts.append(wh);Sw=Surf.of(wh)
        Gq=[[pg(lerp(.143,.587,c/N2)+.05*(r/N1),lerp(.09,.605,r/N1)+.05*math.sin(math.pi*c/N2)*(r/N1)) for c in range(N2+1)] for r in range(N1+1)];pp=patch(Sw,Gq,"bluepurple",.0024*K);parts.append(pp);l,n=SP.near(pg(.385,.40))[:2];parts.append(button(l+n*.0068*K,n,pk["btn"]))
    # stitch lines at the hem, back slit pockets
    for sg in(1,-1):
        C=[V_ for V_ in legR[LR]*np.array([sg,1,1])+np.array([0,0,.034*K])];parts.append(tape(S,C,.0016*K,"lavender_dark",n=96,closed=True,lift=.0014))
        sx,sz,hw,hh=p["slit"];Gs=[]
        for r in range(4):
            row=[]
            for c in range(9):
                x_=sg*sx+hw*(c/8*2-1);z=sz+hh*(1-2*r/3);h=S.ray((x_,1,z+.004*K*(c/8-.5)*sg*-1),(0,-1,0));row.append(h)
            Gs.append(row)
        parts.append(patch(S,Gs,"navy",.0016*K))
    return join("Neku Shorts",parts),S,at
# ================================================================ BELT
def build_belt(Ssh):
    b=p["belt"];N=84;Q=[]
    for i in range(N):
        a=2*math.pi*i/N;d=np.array([math.sin(a),-math.cos(a),0]);z=b["z"]+b["tilt"]*d[0]*.09;rr=[]
        for dz in(-.5,0,.5):
            o=np.array([0,0,z+dz*b["w"]]);h=Ssh.ray(o+d*.6,-d);rr.append(np.linalg.norm((h-o)[:2]) if h is not None else 0)
        Q.append((d,z,max(rr)))
    rad=np.array([q[2] for q in Q]);rad=np.max([np.roll(rad,k) for k in range(-2,3)],0)
    for _ in range(6):rad=.25*np.roll(rad,1)+.5*rad+.25*np.roll(rad,-1)
    rad+=.002*K;C=np.array([[0,0,z]+d*r for (d,z,_),r in zip(Q,rad)]);T=np.roll(C,-1,0)-np.roll(C,1,0);T/=np.linalg.norm(T,axis=1,keepdims=True);n=np.cross(T,np.array([0,0,1.]));n/=np.linalg.norm(n,axis=1,keepdims=True)
    if n[N//4][0]<0:n*=-1
    w,t=b["w"]/2,b["th"];prof=[(-w,-t*.6),(-w,t*.6),(-w*.88,t),(0,t*1.1),(w*.88,t),(w,t*.6),(w,-t*.6)];x=M();x.grid([[C[i]+np.array([0,0,1])*u+n[i]*v for u,v in prof] for i in list(range(N))+[0]],"navy");x.weld();o=x.obj("belt");outward(o);SB=Surf.of(o);parts=[o]
    bx,bw,bh,bt=b["buckle"];h=SB.ray((bx,-1,b["z"]),(0,1,0));l,nn=SB.near(h)[:2];nn[2]=0;nn/=np.linalg.norm(nn);X=np.cross(np.array([0,0,1.]),nn);c=l+nn*(bt*.75);parts.append(rbox(c,X,(0,0,1),nn,(bw,bh,bt),"buckle",.5));parts.append(rbox(c+nn*bt*.8,X,(0,0,1),nn,(bw*.80,bh*.70,bt*.45),"buckle",.5))
    pts=np.array([(bx+bw*.55,0)]+[(bx+bw+q[0],q[1]) for q in b["hang"]]);dd=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))];L=[]
    for s in np.linspace(0,dd[-1],22):
        x_,dz=np.interp(s,dd,pts[:,0]),np.interp(s,dd,pts[:,1]);z=b["z"]+dz;ys=[]
        for S_,ex in((Ssh,.0035*K),(SB,.0012)):
            for ox in(-.5,0,.5):
                h=S_.ray((x_+ox*b["hw"],-1,z),(0,1,0))
                if h is not None and h[1]<0:ys.append(h[1]-ex)
        L.append((x_,min(ys),z))
    L=np.array(L);y=L[:,1]
    for _ in range(3):y=np.minimum(y,np.r_[y[0],.5*(y[:-2]+y[2:]),y[-1]])
    for _ in range(4):y=np.r_[y[0],.25*y[:-2]+.5*y[1:-1]+.25*y[2:],y[-1]]
    L[:,1]=y-.001;L=smoothline(L,4);st=ribbon(L,np.tile(np.array([.12,-1,.05]),(len(L),1)),b["hw"],b["th"]*.8,"navy",widths=np.linspace(b["w"]*.86,b["hw"]*1.18,len(L)));e=L[-1]
    for v in st.data.vertices:    # angled tip
        k=sstep(e[2]+.03*K,e[2],v.co.z);v.co.z-=k*(v.co.x-e[0])*.75
    parts.append(st)
    for a in(40,-50,112,-112,158,-158):      # wide cloth loops from the waistband over the belt
        i=int(round((a%360)/360*N))%N;d,z,_=Q[i];r0=lambda zz:(lambda h:h if h is not None else C[i])(Ssh.ray(np.array([0,0,zz])+d*.6,-d));zt,zb=z+w+.007*K,z-w-.013*K;q=[r0(zt)+n[i]*.0005,r0(z+w+.004*K)+n[i]*.002,C[i]+n[i]*(t*1.35)+[0,0,w*.8],C[i]+n[i]*(t*1.5),C[i]+n[i]*(t*1.35)-[0,0,w*.8],r0(z-w-.005*K)+n[i]*.0022*K,r0(zb)+n[i]*.0016*K]
        parts.append(ribbon(smoothline(resample(q,11),1),np.tile(n[i],(11,1)),.0165*K,.0024*K,"lavender"))
    return join("Neku Belt",parts)
# ================================================================ SHOES
def build_shoes():
    s=p["shoe"];NC=36;H=NC//2;pc=4;Rn=s["up"]+s["cuff"];ex=2/2.06;W=lambda r:tab([(i,q[4]) for i,q in enumerate(Rn)],r)[0]
    def ph(r):
        w=W(r)*1.06;pp=math.degrees(math.asin(min(.93,(tab(s["stripe"],r)[0]/w)**(1/ex))));half=[pp*j/pc for j in range(pc+1)]+[lerp(pp,180,(j-pc)/(H-pc)) for j in range(pc+1,H+1)];return half+[360-x for x in half[-2:0:-1]]
    def pt(rf,deg):
        yf,zf,yb,zb,w=tab([(i,*q) for i,q in enumerate(Rn)],rf);t=R(deg);u=(1-math.cos(t))/2;egg=1+.105*math.cos(t)*max(0,1-rf/6);m_=(yf+yb)/2;h=(yb-yf)/2;return np.array([w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,u**.85)+s["toe"]*max(0,1-rf/4)*sstep(.45,0,u)])
    rows=[0,.7,1.4,2.1,2.8,3.5,4.2,4.9,5.6,6.3,7];cr=[7,7.8,8.6,9.3,10];parts=[];G=[[pt(r,d) for d in ph(r)] for r in rows];x=M();x.grid(G,lambda r,c:"bluepurple" if (c<pc or c>=NC-pc) else "navy",closed=True);Kf=[]
    for r in cr:
        dd=ph(r);t=(r-7)/3;row=[]
        for c in range(pc,NC-pc+1):
            q=pt(r,dd[c]);k=min(c-pc,NC-pc-c);f=math.exp(-(k/2.8)**2)*sstep(0,1,t);sg=1 if c<H else -1;g=math.exp(-((c-H)/3.)**2)*t;row.append(q+np.array([sg*.024*f,-.010*f,-.016*f*t+.007*g])*K)
        Kf.append(row)
    x.grid(Kf,"navy");x.weld();cx3=(0,(s["up"][0][0]+s["up"][0][2])/2,0)
    def folds(V,N):
        near=Surf(V,CUR["F"]);o=[]
        def add(A,B,C_,w,h,fi=.25,fo=.3):
            Q=bez(pt(*A),pt(*B),pt(*C_),11);o.append((np.array([near.near(q)[0] for q in Q]),w*K*1.5,w*K*1.9,h*p["fold"]*1.15,fi,fo))
        for sg in(1,-1):
            add((6.4,sg*40),(5.7,sg*150),(5.6,sg*95),.0065,1.);add((5.5,sg*48),(4.6,sg*138),(4.6,sg*92),.0065,1.);add((7.3,sg*50),(6.8,sg*165),(6.7,sg*105),.006,.9);add((4.6,sg*52),(3.4,sg*104),(3.7,sg*76),.007,.8)
        add((3.55,-34),(3.55,34),(3.75,0),.0075,-.55)       # crease behind the toe dome
        return fold_field(V,N,o)
    zk=s["up"][6][3]
    o,Sx,out=cloth(x,"upper",TH,"navy_dark",lambda c:c[2]>s["cuff"][0][1]-.012*K,folds=folds,centre=cx3);SC["Shoe"]=out;parts.append(o);tg=[]
    for r in np.linspace(5.4,9.3,8):      # tongue, folding outwards over the top strap
        row=[];t=sstep(7.6,9.3,r)
        for k in np.linspace(-1,1,7):
            q=pt(min(r,7)+max(0,r-7)*.5,k*27);q=q+np.array([q[0]*.15,.006*K-.030*K*t**1.5,0]);q[2]=pt(min(r,8.6),0)[2]+(.004*K*(1-t)-.006*K*max(0,t-.75)*4)-.003*K*k*k;row.append(q)
        tg.append(row)
    x=M();x.grid(tg,"bluepurple");q=x.obj("t");n=np.mean([f.normal for f in q.data.polygons],0);bpy.data.objects.remove(q)
    x.f=[f if n[1]<0 else f[::-1] for f in x.f];q,_,_=cloth(x,"tongue",TH*1.2,"navy_dark",lambda c:True,centre=cx3)
    nn=np.mean([f.normal for f in list(q.data.polygons)[:40]],0)
    parts.append(q);outl=[pt(.8,d) for d in np.arange(40)*9.];cy=np.mean([q_[1] for q_ in outl]);y0=outl[0][1];SG=[]
    for f,z in s["sole"]:
        SG.append([(q_[0]*f,cy+(q_[1]-cy)*(1+(f-1)*.6),z+s["toe"]*sstep(.35,1,(cy-q_[1])/(cy-y0))*.95) for q_ in outl])
    x=M();x.grid(SG,"navy_dark",closed=True);g=SG[0];x.grid([[np.array(g[j])*(1-t)+np.array(g[(40-j)%40])*t for t in np.linspace(0,1,5)] for j in range(21)],"navy_dark");x.weld();q=x.obj("sole");parts.append(q)
    for sg in(1,-1):
        c=pc if sg==1 else NC-pc;parts.append(tape(Sx,[G[i][c] for i in range(0,len(rows))]+[Kf[i][0 if sg==1 else -1] for i in range(1,len(cr))],.0078*K,"tape",n=52,lift=.0013))
    parts.append(tape(Sx,[np.array(q) for q in Kf[-1]],.0056*K,"tape",n=60,lift=.0011))
    for i,(rf,w) in enumerate(s["strap"]):
        dg=math.degrees(math.asin(min(.9,(tab(s["stripe"],rf)[0]/(W(rf)*1.02))**(1/ex))));A=np.linspace(-dg-27,dg+27,23);L=[];N=[]
        for d in A:
            q,n=Sx.near(pt(rf,d))[:2];L.append(q+n*(.0012+.0045*sstep(dg+10,dg+27,abs(d)))*K);N.append(n)
        L=smoothline(L,3);N=smoothline(N,3);parts.append(ribbon(L,N,w,.0036*K,"offwhite",widths=[w*(1+.12*sstep(dg+4,dg+27,abs(d))) for d in A]))
        for d in(-dg,dg):
            j=int(np.argmin(abs(A-d)));nn=N[j]/np.linalg.norm(N[j]);parts.append(button(L[j]+nn*.0050*K,nn,s["stud"],seg=16))
    o=join("shoe_l",parts);o.data.transform(Matrix.Translation((s["cx"],0,0)));r=o.copy();r.data=o.data.copy();bpy.context.scene.collection.objects.link(r);r.data.transform(Matrix.Scale(-1,4,(1,0,0)));r.data.flip_normals();return o,r
# ================================================================ HEADPHONES
def build_phones():
    h=p["phones"];cx,cy,cz=h["cup"];ry,rz=h["cr"][1],h["cr"][0];parts=[]
    pr=[(1e-6,-.10,"darkgrey"),(.70,-.10,"darkgrey"),(.90,-.03,"darkgrey"),(.96,.10,"darkgrey"),(.92,.25,"darkgrey"),(.88,.30,"bluepurple"),(1.02,.36,"bluepurple"),(1.06,.50,"bluepurple"),(1.05,.66,"bluepurple"),(.97,.80,"bluepurple"),(.84,.86,"bluepurple"),(.76,.84,"darkgrey"),(.70,.80,"darkgrey"),(.62,.82,"bluepurple"),(.40,.90,"bluepurple"),(1e-6,.93,"bluepurple")]
    for sg in(1,-1):
        ax=np.array([sg*1.0,0,.10]);ax/=np.linalg.norm(ax);up=np.array([0,-.22,1.]);up-=ax*(up@ax);up/=np.linalg.norm(up);wv=np.cross(ax,up);e=2/2.5;G=[[np.array([sg*cx,cy,cz])+ax*(d-.30)*h["cth"]+up*r*rz*spow(math.cos(a),e)+wv*r*ry*spow(math.sin(a),e) for a in np.arange(28)*2*math.pi/28] for r,d,_ in pr];x=M();x.grid(G,lambda r,c:pr[r+1][2],closed=True);parts.append(x.weld(1e-6).obj("cup"))
    yt,zt=h["band_top"];x0=cx+.010*K;yb=cy+h["lean"]*.55;zb=cz+rz*.55;A=np.linspace(0,math.pi,41);e=2/2.25;C=[(x0*spow(math.cos(a),e),lerp(yb,yt,math.sin(a)**1.1),lerp(zb,zt,abs(math.sin(a))**e)) for a in A];C=smoothline(resample(C,41),2);T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);Wd=np.tile(np.array([0,1.,0]),(41,1))+np.c_[0*A,0*A,np.sin(A)*.28];N=np.cross(Wd,T);N/=np.linalg.norm(N,axis=1,keepdims=True)
    if N[20][2]<0:N*=-1
    parts.append(ribbon(C-N*h["bth"]/2,N,h["bw"],h["bth"],"bluepurple",widths=[h["bw"]*lerp(.8,1.,sstep(.15,.7,math.sin(a))) for a in A],round_=.4));sl=slice(10,31);parts.append(ribbon((C-N*h["bth"]*1.1)[sl],N[sl],h["bw"]*.72,h["bth"]*.65,"navy_dark"));sx,sy,sz=h["slider"]
    for i in(4,36):      # two dark hinge blocks above each cup
        for j,k in((i,1.),(i+(3 if i<20 else -3),.92)):parts.append(rbox(C[j]+N[j]*h["bth"]*.15,N[j],np.cross(T[j],N[j]),T[j],(sx*k,sy*k,sz*.8),"darkgrey",.4))
    return join("Neku Headphones",parts)
# ================================================================ PLAYER
def build_player(St):
    q=p["player"];nk=p["neck"];l,n=St.near(St.ray((0,-1,q["z"]),(0,1,0)))[:2];n[0]=0;n/=np.linalg.norm(n);X=np.array([1.,0,0]);U=np.cross(n,X);U*=np.sign(U[2]);H,Wd,Dp=q["h"],q["w"],q["d"];c=l+n*(Dp+.0035*K);parts=[]
    def stick(c,H,Wd,Dp,m,cap=6):
        pr=[(-(H-Wd)-Wd*math.cos(a),max(math.sin(a),1e-5)) for a in np.linspace(0,math.pi/2,cap)];pr=pr+[(-y,k) for y,k in pr[::-1]];x=M();x.grid([[c+U*y+X*Wd*k*math.cos(t)+n*Dp*k*math.sin(t) for t in np.arange(16)*2*math.pi/16] for y,k in pr],m,closed=True);x.weld(1e-6);return x.obj("stick")
    parts.append(stick(c,H,Wd,Dp,"silverwhite"));parts.append(rbox(c+n*Dp*.93-U*H*.05,X,U,n,(Wd*.34,H*.40,Dp*.12),"offwhite",.6));top=c+U*(H+.0055*K);parts.append(stick(c+U*(H*.80),H*.12,Wd*1.10,Dp*1.12,"offwhite",3));neckb=top+U*.0065*K;parts.append(tube([c+U*H*.95,top,neckb],q["cord"]*1.2,"darkgrey",n=6));cl=neckb+U*.0095*K;parts.append(rbox(cl,X,U,n,(.0068*K,.0100*K,.0058*K),"silverwhite",.5));r=q["cord"]
    for sg in(1,-1):
        for dbl in(0,1):     # doubled cord
            L=[]
            for t in np.linspace(0,1,30):
                x_=sg*(lerp(.0018*K,nk["a"]*.72,t**1.25)+dbl*q["gap"]*sstep(0,.18,t));z=lerp(cl[2]+.004*K,nk["zf"]+(nk["zs"]-nk["zf"])*.38,t**.90-.05*math.sin(math.pi*t));h_=St.ray((x_,-1,z),(0,1,0))
                if h_ is None:continue
                a_,nn=St.near(h_)[:2];L.append(a_+nn*r*1.2)
            # stay under the cowl: stop where the ray starts hitting the overhanging roll
            L=np.array(L);js=[i for i in range(1,len(L)) if L[i][1]-L[i-1][1]<-.012*K];L=L[:js[0]] if js else L;e_=L[-1]+(L[-1]-L[-2])*3+np.array([0,.010*K,0]);L=np.vstack([L,e_]);L[0]=cl+U*.008*K+X*sg*.0022*K;parts.append(tube(smoothline(resample(L,30),3),r,"offwhite",n=5))
    return join("Neku Player",parts)
# ================================================================ WRISTBAND (his left = +X)
def build_band():
    b=p["band"];B=D["Skeleton"].data.bones;e,w=np.array(B["j_ude_b_l"].head_local),np.array(B["j_te_l"].head_local);ax=(w-e)/np.linalg.norm(w-e);ctr=e+(w-e)*b["t"];u=np.array([0,1.,0]);u-=ax*(u@ax);u/=np.linalg.norm(u);v=np.cross(ax,u);n=24;x=M();base=[]
    # wrist outline measured on the skin
    for t in np.linspace(-.5,.5,9):
        o=ctr+ax*b["L"]*t;r=[]
        for a in np.arange(n)*2*math.pi/n:
            d=u*math.cos(a)+v*math.sin(a);h=BODY.ray(o+d*1e-4,d);r.append(np.linalg.norm(h-o) if h is not None else np.nan)
        base.append(r)
    base=np.array(base);base=np.where(np.isnan(base)|(base>.075*K),np.nanmedian(base),base)
    def ringp(t,off,pt_):
        i=(t+.5)*8;i0=int(np.clip(math.floor(i),0,7));f=np.clip(i-i0,0,1);r=base[i0]*(1-f)+base[i0+1]*f;r=.25*np.roll(r,1)+.5*r+.25*np.roll(r,-1);return [ctr+ax*b["L"]*(t+pt_*.13*max(0,math.cos(4*a+.6))**2*np.sign(t))+(u*math.cos(a)+v*math.sin(a))*(r[k]*.35+r.mean()*.65+(r.max()-r.mean())*.5+off*(1+pt_*.38*max(0,math.cos(4*a+.6))**2)) for k,a in enumerate(np.arange(n)*2*math.pi/n)]
    W_,Fl=b["waist"],b["flare"];pr=[(-.40,.0018*K,0),(-.50,Fl*.72,1),(-.53,Fl*.95,1),(-.46,Fl*1.02,1),(-.30,Fl*.62,.4),(-.12,W_*1.25,0),(.02,W_,0),(.14,W_*1.25,0),(.31,Fl*.60,.4),(.46,Fl,1),(.53,Fl*.92,1),(.50,Fl*.70,1),(.40,.0018*K,0)];x.grid([ringp(*q) for q in pr],"tape",closed=True);o=x.weld().obj("band",orient=False)
    c=np.mean([np.array(f.normal)@(np.array(f.center)-ctr-ax*((np.array(f.center)-ctr)@ax)) for f in list(o.data.polygons)[n*4:n*8]])
    if c<0:o.data.flip_normals()
    o=subsurf(o,1);o.name="Neku Wristband";return o
LEGS=None
def run():
    global LEGS
    if who=="lalafell":LEGS=Surf(cV,[f for f in cF if max(cV[i][2] for i in f)<p["waist"]+.03 and max(abs(cV[i][0]) for i in f)<p["hips"][1][1]+.02])
    else:LEGS=Surf(wV,legs)
    shorts,SS,_=build_shorts();top,ST,_=build_top(SS);belt=build_belt(SS);sl,sr=build_shoes();ph_=build_phones();pl=build_player(ST);bd=build_band()
    nk=p["neck"];cz=p["cowl"][-1]
    def torso_fn(q,d):
        o={}
        for b,x in d.items():
            if "asi" in b:continue
            if any(t in b for t in("ude","hkata")):     # keep the armhole from being dragged in with the arm
                s=b[-2:];o[b]=o.get(b,0)+x*.45;o["j_sako"+s]=o.get("j_sako"+s,0)+x*.25;o["j_sebo_c"]=o.get("j_sebo_c",0)+x*.30
            else:o[b]=o.get(b,0)+x
        d=o or {"j_kosi":1.}
        up=sstep(nk["zf"]+.004*K,nk["zb"]+.02*K,q[2]) if math.hypot(q[0],q[1])<nk["a"]*2.3 else 0
        if up>0:
            t=sstep(0,1,(q[2]-nk["zf"])/(cz[4]-nk["zf"]));c={"j_sebo_c":1-.60*t,"j_kubi":.60*t};d={b:x*(1-up) for b,x in d.items()}
            for b,x in c.items():d[b]=d.get(b,0)+x*up
        return d
    weights(top,wV,torso,wW,torso_fn,it=9)
    def legs_fn(q,d):
        o={}
        for b,x in d.items():
            if b[:7] in("j_asi_c","j_asi_d"):
                s=b[-2:];o["j_asi_a"+s]=o.get("j_asi_a"+s,0)+x*.30;o["j_asi_b"+s]=o.get("j_asi_b"+s,0)+x*.45;o["j_asi_c"+s]=o.get("j_asi_c"+s,0)+x*.25
            elif "sebo_b" in b or "sebo_c" in b:o["j_sebo_a"]=o.get("j_sebo_a",0)+x
            else:o[b]=o.get(b,0)+x
        kz=D["Skeleton"].data.bones["j_asi_b_l"].head_local[2];t=.75*sstep(kz+.11*K,kz-.05*K,q[2])      # the hem hangs from the knee instead of sticking out with the thigh
        s="_l" if q[0]>0 else "_r";o={b:x*(1-t) for b,x in o.items()};o["j_asi_b"+s]=o.get("j_asi_b"+s,0)+t*.6;o["j_asi_c"+s]=o.get("j_asi_c"+s,0)+t*.4
        lo=p["belt"]["z"]-(.13 if q[1]<0 else .11)*K*1.0;t=sstep(lo,p["belt"]["z"]-p["belt"]["w"]*.35,q[2]);o={b:x*(1-t) for b,x in o.items()};o["j_kosi"]=o.get("j_kosi",0)+t      # waistband stays on the hips
        if q[2]<p["crotch"]-p["gus_dip"]:o={b:x for b,x in o.items() if not b.endswith("_r" if q[0]>0 else "_l")} or {"j_asi_a"+("_l" if q[0]>0 else "_r"):1.}
        return o
    weights(shorts,wV,legs,wW,legs_fn,it=10);gs=[g.name for g in shorts.vertex_groups];sW=[{gs[g.group]:g.weight for g in v.groups} for v in shorts.data.vertices];sP=np.array([v.co for v in shorts.data.vertices]);bz,bw=p["belt"]["z"],p["belt"]["w"];hl=-p["belt"]["hang"][-1][1]
    def belt_fn(q,d):    # belt rigid on the hips; the hanging end leans onto the thigh a little ahead of the cloth under it
        if q[2]>bz-bw*.62 or q[1]>0:return {"j_kosi":1.}
        t=min(1.,sum(x for b,x in d.items() if "asi" in b)*1.04+.08*sstep(bz-bw*.6,bz-bw*2.2,q[2]));return {"j_kosi":1-t,"j_asi_a_l":t}
    weights(belt,sP,[tuple(q.vertices) for q in shorts.data.polygons],sW,belt_fn,it=3)
    s=p["shoe"];b_=D["Skeleton"].data.bones.get("j_asi_e_l");ty=b_.head_local[1]
    for o,sd in((sl,"_l"),(sr,"_r")):
        yy=[v.co for v in o.data.vertices];setw(o,[{"j_asi_e"+sd:float(.85*(1-sstep(ty-.02*K,ty+.05*K,q[1]))*(1-sstep(s["up"][3][1],s["up"][5][1]*1.15,q[2])))} for q in yy],lambda q,d:{**d,"j_asi_d"+sd:1-sum(d.values())},it=2)
    shoes=join("Neku Shoes",[sl,sr]);setw(ph_,[{"j_kao":1.}]*len(ph_.data.vertices));topP=np.array([v.co for v in top.data.vertices]);tg=[g.name for g in top.vertex_groups];tW=[{tg[g.group]:g.weight for g in v.groups} for v in top.data.vertices]
    weights(pl,topP,[tuple(q.vertices) for q in top.data.polygons],tW,lambda q,d:d if q[2]>p["player"]["z"]+p["player"]["h"]+.03*K else {"j_sebo_b":.4,"j_sebo_c":.6},it=4)
    setw(bd,[{"j_ude_b_l":.5,"n_hte_l":.5}]*len(bd.data.vertices))
    return [top,shorts,belt,shoes,ph_,pl,bd]
O=run();A=D["Skeleton"];col=bpy.data.collections.new("Neku v3.2 game mesh");bpy.context.scene.collection.children.link(col)
for o in O:
    for c in list(o.users_collection):c.objects.unlink(o)
    col.objects.link(o);o.parent=A;m=o.modifiers.new("Armature","ARMATURE");m.object=A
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
    hx=p["hips"][-1][1];forced=({f for f in b.faces if p["crotch"]-.025*K<f.calc_center_median().z<p["hem"]+.05*K and abs(f.calc_center_median().x)<hx and all(abs(v.co.x)<hx*1.15 for v in f.verts)}|{f for f in b.faces if p["hem"]<f.calc_center_median().z<p["neck"]["zf"]+.02*K and abs(f.calc_center_median().x)<p["sh_tip"][0]*.70})
    ks=set(kill);kill=[f for f in kill if not any(e_f not in ks for e in f.edges for e_f in e.link_faces)]   # keep a one-face margin
    und=[i for i,m in enumerate(me.materials) if m.name=="neku_black"];kill=list(set(kill)|forced|{f for f in b.faces if f.material_index in und})
    bmesh.ops.delete(b,geom=kill,context="FACES");b.to_mesh(me);b.free();o.parent=A
    if not o.modifiers:o.modifiers.new("Armature","ARMATURE").object=A
    for a_,z in IV.items():
        pass

for n in("Face","Hair","Kitty Ears"):
    o=D[n];g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1,"REPLACE");o.parent=A;o.modifiers.new("Armature","ARMATURE").object=A
A.hide_render=True;A.hide_set(True);nm={"miqote":"Miqote TBSE-X","lalafell":"Lalafell FluxHD2"}[who];root=os.path.dirname(W);bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root,f"Neku v3.2 - {nm}.blend"),compress=True)
# ---- sculpt source: the same outer skins, 4x denser each way, with fine creases on top (for baking normal maps later)
if "sculpt" in sys.argv:
    for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
    for name,out in SC.items():
        X=M();X.v=out["V"];X.f=out["F"];X.m=out["m"];o=X.obj("Sculpt "+name,orient=False);o=subsurf(o,2);me=o.data;V=np.array([v.co for v in me.vertices]);N=np.array([v.normal for v in me.vertices]);r=np.random.RandomState(3);fl=[];lo=V.min(0);kd=V.copy()
        for _ in range({"Shoe":36,"Shorts":0}.get(name,90)):      # v3.1: no small creases on the shorts
           
            i=r.randint(len(V));a=V[i];t=np.cross(N[i],r.normal(size=3));t/=max(np.linalg.norm(t),1e-6);ln=r.uniform(.025,.075)*K;pts=[a]
            for s_ in range(5):
                q=pts[-1]+t*ln/5;j=int(np.argmin(((V-q)**2).sum(1)));pts.append(V[j]);t=t-N[j]*(t@N[j])+r.normal(size=3)*.12;t/=max(np.linalg.norm(t),1e-6)
            w=r.uniform(.0028,.0055)*K;fl.append((np.array(pts),w,w*1.3,r.uniform(.0007,.0016)*K,.35,.45))
        if name=="Shorts":fl=FINE
        d=np.zeros(len(V))
        for f in fl:
            L=f[0];k=np.nonzero(((V-L.mean(0))**2).sum(1)<(.075*K)**2)[0];d[k]+=fold_field(V[k],N[k],[f])
        me.vertices.foreach_set("co",(V+N*d[:,None]).astype(np.float32).ravel());me.update();print("SCULPT",name,len(me.polygons)*2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root,f"Neku v3.2 sculpt source - {nm}.blend"),compress=True)
print("DONE",who)
