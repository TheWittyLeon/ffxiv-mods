"""python paint.py <who> [piece,..] : UV geometry + soft shading -> tex/<who>/out/<piece>_{norm,mask,id,prev,rm}.png and <piece>.json (colour rows)"""
import numpy as np,sys,os,json,re,math
from PIL import Image,ImageDraw,ImageFilter
W=os.path.dirname(os.path.abspath(__file__));who=sys.argv[1];K={"miqote":1.,"lalafell":.62}[who];I_=f"{W}/tex/{who}";O=I_+"/out";os.makedirs(O,exist_ok=True)
SZ=dict(coat=2048,pants=1024,gloves=1024,boots=2048,cape=2048,circlet=512)
# name -> colour, colour of stitches/pattern, roughness, metal, tile, tile size mm, tile strength, dye channel
SF=dict(wp_white=((.78,.79,.81),(.50,.62,.76),.82,0,30,13,.55,1),wp_ice=((.30,.50,.70),(.56,.72,.86),.66,0,30,11,.45,2),wp_ice_dark=((.15,.29,.47),(.45,.60,.75),.62,0,37,16,.5,2),wp_lining=((.37,.55,.72),(.55,.70,.84),.60,0,21,11,.5,2),
 wp_silver=((.80,.83,.88),(.90,.92,.95),.38,.55,48,9,.30,0),wp_gem=((.25,.62,.92),(.5,.8,1),.10,.1,0,10,0,0),wp_trouser=((.60,.63,.69),(.44,.50,.60),.80,0,30,11,.5,1),wp_glove=((.72,.75,.80),(.50,.60,.72),.78,0,30,10,.5,1),wp_boot=((.40,.46,.56),(.62,.68,.76),.52,0,37,20,.65,1),wp_sole=((.12,.15,.21),(.3,.35,.42),.70,0,51,10,.7,0),wp_fur=((.88,.90,.93),(.60,.67,.78),.92,0,0,10,0,0))
OVER={("cape","wp_ice"):dict(dye=1,col=(.27,.47,.68),th=(.46,.65,.82)),("cape","wp_white"):dict(dye=2,col=(.68,.75,.83),th=(.8,.86,.92),tile=21,rough=.55),("cape","wp_silver"):dict(metal=.35,rough=.42),("cape","wp_gem"):dict(col=(.40,.76,1.)),("circlet","wp_silver"):dict(metal=.40,rough=.40),("circlet","wp_gem"):dict(col=(.40,.76,1.))}
def surf(key,m):
    r=dict(zip(("col","th","rough","metal","tile","mm","st","dye"),SF[m]));r.update(OVER.get((key,m),{}));return r
def raster(U,T,n):
    tri=np.full((n,n),-1,np.int32);best=np.full((n,n),-9.,np.float32);P=U*n-.5
    for i,t in enumerate(T):
        a,b_,c=P[t];x0,x1=int(max(0,math.floor(min(a[0],b_[0],c[0])-.7))),int(min(n-1,math.ceil(max(a[0],b_[0],c[0])+.7)));y0,y1=int(max(0,math.floor(min(a[1],b_[1],c[1])-.7))),int(min(n-1,math.ceil(max(a[1],b_[1],c[1])+.7)));d=(b_[0]-a[0])*(c[1]-a[1])-(b_[1]-a[1])*(c[0]-a[0])
        if abs(d)<1e-9 or x1<x0 or y1<y0:continue
        X=np.arange(x0,x1+1)[None];Y=np.arange(y0,y1+1)[:,None];w1=((X-a[0])*(c[1]-a[1])-(Y-a[1])*(c[0]-a[0]))/d;w2=((b_[0]-a[0])*(Y-a[1])-(b_[1]-a[1])*(X-a[0]))/d;m=np.minimum(np.minimum(w1,w2),1-w1-w2)
        B=best[y0:y1+1,x0:x1+1];k=(m>B)&(m>-.25);B[k]=m[k];tri[y0:y1+1,x0:x1+1][k]=i
    return tri
def grow(A,ok,it):
    """spread values into empty texels"""
    A=A.copy();ok=ok.copy()
    for _ in range(it):
        if ok.all():break
        for dy,dx in((0,1),(0,-1),(1,0),(-1,0),(1,1),(-1,-1),(1,-1),(-1,1)):
            r=np.roll(np.roll(A,dy,0),dx,1);q=np.roll(np.roll(ok,dy,0),dx,1);k=q&~ok;A[k]=r[k];ok|=k
    return A,ok
def blur(a,r):
    k=max(1,int(3*r+.5));w=np.exp(-.5*(np.arange(-k,k+1)/r)**2);w/=w.sum();a=np.asarray(a,np.float32)
    for ax in(0,1):
        q=np.pad(a,[(k,k) if x==ax else (0,0) for x in(0,1)],mode="edge");a=sum(np.float32(w[i])*(q[i:i+a.shape[0]] if ax==0 else q[:,i:i+a.shape[1]]) for i in range(2*k+1))
    return a
def up(a,n):return a if a.shape[0]==n else np.array(Image.fromarray(a.astype(np.float32)).resize((n,n),Image.BICUBIC))

def snow(d,c,r,rot,kind,w,v=255):
    """six-armed snowflake drawn with lines"""
    P=lambda a,q:(c[0]+q*math.sin(a),c[1]+q*math.cos(a))
    for k in range(6):
        a=rot+k*math.pi/3;d.line([P(a,r*.10),P(a,r)],fill=v,width=w)
        for f,l in(((.42,.30),(.68,.24)),((.55,.36),),((.35,.20),(.58,.27),(.80,.16)))[kind]:
            o=P(a,r*f)
            for s in(1,-1):d.line([o,(o[0]+r*l*math.sin(a+s*1.0),o[1]+r*l*math.cos(a+s*1.0))],fill=v,width=w)
    if kind!=1:
        h=[P(rot+math.pi/6+k*math.pi/3,r*.24) for k in range(7)];d.line(h,fill=v,width=w)
def scatter(n,px,good,Z,dens,rmin,rmax,gap,seed,tries=60000):
    """snowflakes placed at random without overlap; dens(z) gives 0..1"""
    rg=np.random.RandomState(seed);im=Image.new("L",(n*2,n*2),0);d=ImageDraw.Draw(im);ys,xs=np.nonzero(good);pl=[];A=np.zeros((0,3))
    for i in rg.randint(len(ys),size=tries):
        y,x=ys[i],xs[i];t=dens(Z[y,x])
        if rg.rand()>t:continue
        r=(rmin+(rmax-rmin)*rg.rand()**1.8*(.35+.65*t))*px
        if len(A) and (np.hypot(A[:,0]-x,A[:,1]-y)<A[:,2]+r+gap*px*(1+3.5*(1-t)**1.5)).any():continue
        a=np.arange(12)*math.pi/6;X=np.round(x+1.15*r*np.cos(a)).astype(int);Y=np.round(y+1.15*r*np.sin(a)).astype(int)
        if X.min()<0 or Y.min()<0 or X.max()>=n or Y.max()>=n or not good[Y,X].all():continue
        A=np.vstack([A,(x,y,r)]);snow(d,(2*x,2*y),2*r,rg.rand()*math.pi,rg.randint(3) if r>rmin*1.5*px else 1,max(2,round(2*px*K*(1.0+.45*(r/px/rmax)))))
    return np.array(im.resize((n,n),Image.BOX)).astype(np.float32)/255,len(A)
def job(key):
    n=SZ[key];d=np.load(f"{I_}/{key}.npz",allow_pickle=True);V,T,lv,U,tp,mt,lab,C,half=[d[k] for k in("V","T","lv","U","tp","mat","lab","C","half")]
    keep=~half[tp];T0=T[keep];tp0=tp[keep];tri=raster(U,T0,n);ok=tri>=0;names=[m for m in SF if (mt==m).any()];assert not set(mt)-set(names)
    fm=np.array([names.index(m) for m in mt]);mi=np.where(ok,fm[tp0[tri]],0);mi,_=grow(mi,ok,24);ref=V[lv];LB=np.where(ok,lab[tp0[tri]],-9)
    a3=np.linalg.norm(np.cross(ref[T0[:,1]]-ref[T0[:,0]],ref[T0[:,2]]-ref[T0[:,0]]),axis=1);e1,e2=U[T0[:,1]]-U[T0[:,0]],U[T0[:,2]]-U[T0[:,0]];a2=abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]);big=(lab[tp0]<10)|(lab[tp0]>=20);px=float(np.median(np.sqrt(a2/np.maximum(a3,1e-12))[big]))*n/1000
    # height of every texel on the body
    yy,xx=np.nonzero(ok);t=T0[tri[yy,xx]];A_,B_,C_=[U[t[:,i]]*n-.5 for i in range(3)];q=np.stack([xx,yy],1);den=(B_[:,0]-A_[:,0])*(C_[:,1]-A_[:,1])-(B_[:,1]-A_[:,1])*(C_[:,0]-A_[:,0]);w1=((q-A_)[:,0]*(C_-A_)[:,1]-(q-A_)[:,1]*(C_-A_)[:,0])/den;w2=((B_-A_)[:,0]*(q-A_)[:,1]-(B_-A_)[:,1]*(q-A_)[:,0])/den;P3=ref[t[:,0]]*(1-w1-w2)[:,None]+ref[t[:,1]]*w1[:,None]+ref[t[:,2]]*w2[:,None];Z=np.zeros((n,n));Z[yy,xx]=P3[:,2]
    npoly=len(mt);E={};ts={}
    for t,q in zip(T,tp):
        for a,b_ in((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):ts.setdefault((q,min(a,b_),max(a,b_)),[]).append((a,b_))
    FN=np.zeros((npoly,3));np.add.at(FN,tp,np.cross(ref[T[:,1]]-ref[T[:,0]],ref[T[:,2]]-ref[T[:,0]]));FA=np.linalg.norm(FN,axis=1);FN/=np.maximum(FA,1e-15)[:,None];UC=np.zeros((npoly,2));cn=np.zeros(npoly);np.add.at(UC,tp,U[T].mean(1));np.add.at(cn,tp,1);UC/=cn[:,None]
    for (q,a,b_),l in ts.items():
        if len(l)==1:a,b_=l[0];va,vb=lv[a],lv[b_];E.setdefault((min(va,vb),max(va,vb)),[]).append((q,(va,U[a]),(vb,U[b_])))
    H=Image.new("F",(n,n),0);S=Image.new("L",(n*2,n*2),0);G=Image.new("L",(n*2,n*2),0);ds=ImageDraw.Draw(S);dg=ImageDraw.Draw(G);cnt=0
    def chains(L):
        """join edges (one side each) into ordered runs; each edge: (va,uva,vb,uvb,inward)"""
        nx={}
        for i,e in enumerate(L):nx.setdefault(e[0],[]).append(i)
        used=set();out=[];ends={e[2] for e in L};order=[i for i,e in enumerate(L) if e[0] not in ends]+list(range(len(L)))
        for i in order:
            if i in used:continue
            r=[];
            while i is not None and i not in used:used.add(i);r.append(L[i]);i=next((j for j in nx.get(L[i][2],[]) if j not in used and np.linalg.norm(L[j][1]-L[r and i][3] if 0 else L[j][1]-r[-1][3])<.004),None)
            out.append(r)
        return out
    def side(q,x,y):
        (va,ua),(vb,ub)=x,y;t=ub-ua;w=np.array([-t[1],t[0]]);w/=max(np.linalg.norm(w),1e-12)
        if (UC[q]-ua)@w<0:w=-w
        return (va,ua,vb,ub,w)
    def stitch(L,dist,dash=5.2,gap=2.8,wd=1.5):
        nonlocal cnt
        for r in chains(L):
            pts=[];A_=[]
            for j,e in enumerate(r):
                w0=e[4]+(r[j-1][4] if j else e[4]);w0/=max(np.linalg.norm(w0),1e-9);pts.append((e[1]+w0*dist*px/n)*n*2)
            pts.append((r[-1][3]+r[-1][4]*dist*px/n)*n*2);pts=np.array(pts);L_=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            if L_[-1]<8*px*2*K:continue
            per=(dash+gap)*K*px*2;m=max(1,round(L_[-1]/per));per=L_[-1]/m;du=dash/(dash+gap)
            for k in range(m):
                z=np.linspace((k+.5*(1-du))*per,(k+1-.5*(1-du))*per,4);xy=[(float(np.interp(v,L_,pts[:,0])),float(np.interp(v,L_,pts[:,1]))) for v in z];ds.line(xy,fill=255,width=max(2,round(wd*K*px*2)));cnt+=1
    def groove(L,wd=1.1):
        for e in L:dg.line([tuple(e[1]*n*2),tuple(e[3]*n*2)],fill=255,width=max(2,round(wd*K*px*2*2)))
    seams=[];trim={};z0=V[:,2].min();z1=V[:,2].max()
    for ek,l in E.items():
        if len(l)!=2 or half[l[0][0]]:continue
        (q0,a0,b0),(q1,a1,b1)=l;l0,l1=lab[q0],lab[q1]
        if mt[q0]!=mt[q1]:
            for x in l:trim.setdefault((mt[x[0]],mt[l[1][0]] if x is l[0] else mt[l[0][0]]),[]).append(side(*x))
        elif l0!=l1 and 0<=l0<10 and 0<=l1<10 and (key=="boots" or key=="pants" and l0^l1==2):seams.append(l)
        elif FN[q0]@FN[q1]<.55 and mt[q0] in("wp_ice","wp_ice_dark") and key!="cape":
            x=l[0] if FA[q0]>FA[q1] else l[1];trim.setdefault((mt[q0],"edge"),[]).append(side(*x))
    if key in("coat","pants","gloves"):
        for l in seams:
            for x in l:groove([side(*x)])
        if key!="gloves":
            for j in(0,1):stitch([side(*l[j]) for l in seams],4.5*K)
    if key=="boots":
        for (a,b),l in trim.items():
            if a=="wp_ice_dark" and b=="edge":stitch(l,2.2*K,4,2.4,1.1)
            if a=="wp_boot" and b in("wp_sole","wp_ice"):stitch(l,3.5*K,4.6,2.4,1.4);groove(l,.8)
        for l in seams:
            for x in l:groove([side(*x)])
        for j in(0,1):stitch([side(*l[j]) for l in seams],4*K,4.6,2.4,1.3)
    if key=="coat":
        for (a,b),l in trim.items():
            if a=="wp_ice" and b in("wp_white","edge"):stitch(l,3.2*K,4.6,2.6,1.2)
    half_=lambda im:np.array(im.resize((n,n),Image.BOX)).astype(np.float32)/255
    ST,GR=half_(S),half_(G);PT=np.zeros((n,n),np.float32);cntf=0;ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
    if key=="cape":
        good=ok&(LB==0)&(mi==names.index("wp_ice"));zt=z0+(z1-z0)*.80;PT,cntf=scatter(n,px,good,Z,lambda z:max(0,1-(z-z0)/(zt-z0))**1.5*.97+.0,6*K,27*K,5*K,4)
        dots,c2=scatter(n,px,good&(blur(PT,6)<.02),Z,lambda z:max(0,1-(z-z0)/(zt-z0))**2.6,1.6*K,2.6*K,6*K,8,30000);PT=np.maximum(PT,dots*.9)*.80
    if key=="coat":
        good=ok&(LB>=0)&(LB<4)&(mi==names.index("wp_white"));PT,cntf=scatter(n,px,good,Z,lambda z:max(0,1-(z-z0)/((z1-z0)*.34))**1.4*.9,6*K,17*K,14*K,6);PT=PT*.55
    h=(blur(ST,.7)*.55-blur(np.clip(blur(ST,1.6)*2,0,1),1.2)*.18)*K*px*.9-blur(GR,.8)*.7*K*px+blur(PT,.7)*.30*K*px;rg=np.random.RandomState(5)
    # soft hand-made unevenness in wool and leather
    lo=blur(rg.rand(n,n),9*K*px);lo-=lo.mean();lo/=max(lo.std(),1e-9);lo=np.float32(lo)*np.isin(mi,[names.index(m) for m in names if m in("wp_boot","wp_white","wp_trouser","wp_glove","wp_ice")]);h=h+lo*.22*K*px*(1.5 if key in("boots","pants") else 1)
    # an even level at every island edge, so seams do not show a step
    N=np.dstack([np.gradient(h,axis=1),np.gradient(h,axis=0)]);v=np.dstack([-N[...,0],-N[...,1],np.ones((n,n))]);v/=np.linalg.norm(v,axis=-1,keepdims=True)
    nrm=np.dstack([(v[...,0]*.5+.5)*255,(v[...,1]*.5+.5)*255,np.full((n,n),255.)]);nrm,_=grow(nrm,ok,8);_,z=grow(ok*1,ok,8);nrm[~z]=(127.5,127.5,255)
    a0=np.load(f"{I_}/{key}_ao.npy");q=n//a0.shape[0];c0=ok.reshape(a0.shape[0],q,a0.shape[0],q).all((1,3)) if q>1 else ok.copy();a0,_=grow(a0,c0,12);ao=blur(np.clip(up(blur(a0,1.6),n),0,1),1.2);ao=1-.58*(1-np.clip(ao*1.12,0,1));ao=np.clip(ao*(1-.35*GR),.30,1);ao[~z]=1
    noise=blur(rg.rand(n,n),1.2)-.5;noise/=max(noise.std(),1e-6);noise2=blur(rg.rand(n,n),18)-.5;noise2/=max(noise2.std(),1e-6);rough=np.clip(178+5*noise+8*noise2-10*ST-26*PT,110,235)
    BL=np.clip(ST+PT*(1-ST),0,1)
    if key=="boots":BL=np.clip(BL+(mi==names.index("wp_boot"))*np.clip(noise2*.10+.06,0,.3),0,1)      # worn, slightly cloudy leather
    save(key,n,px,names,mi,BL,ao,rough,nrm,z,f"stitches {cnt} flakes {cntf} ao {ao[ok].mean():.2f}")
def save(key,n,px,names,mi,BL,ao,rough,nrm,z,msg,alpha=None):
    row=[];sf=[surf(key,m) for m in names]
    for m,r in zip(names,sf):row.append(dict(name=m,color=list(r["col"]),thread=list(r["th"]),rough=r["rough"],metal=r["metal"],tile=r["tile"],scale=round(n/px/(r["mm"]*(1 if K==1 else .8)),1),strength=r["st"],dye=r["dye"]))
    Cc=np.array([r["col"] for r in sf])[mi]*(1-BL[...,None])+np.array([r["th"] for r in sf])[mi]*BL[...,None];pv=np.clip(Cc*ao[...,None],0,1);pv=np.where(pv<=.0031308,pv*12.92,1.055*np.maximum(pv,1e-9)**(1/2.4)-.055);rr=np.array([r["rough"] for r in sf])[mi]*rough/178;me_=np.array([r["metal"] for r in sf])[mi];one=np.full((n,n),255.)
    if alpha is not None:nrm=np.dstack([nrm[...,:2],alpha*255])
    sv=lambda a,f:Image.fromarray(np.clip(np.round(a),0,255).astype(np.uint8)[::-1]).save(f"{O}/{key}_{f}.png")
    sv(np.dstack([nrm,one]),"norm");sv(np.dstack([ao*255,rough,ao*255,one]),"mask");sv(np.dstack([mi*17,255-BL*255,0*one,one]),"id");sv(pv*255,"prev");sv(np.dstack([rr*255,me_*255,0*one if alpha is None else alpha*255]),"rm");json.dump(dict(rows=row,px=px,size=n,alpha=alpha is not None),open(f"{O}/{key}.json","w"),indent=1);print(who,key,n,"px",round(px,2),"per mm",names,msg)
def fur():
    """eight painted locks side by side: darker cool roots, pale tips that split into fine strands"""
    n=512;rg=np.random.RandomState(11);h=np.zeros((n,n));sh=np.zeros((n,n));al=np.ones((n,n));v=(np.arange(n)+.5)/n;t=np.clip((v-.10)/.88,0,1)
    for c in range(8):
        x=np.arange(64);cen=np.sort(rg.uniform(0,64,17));wd=rg.uniform(3.2,5.2,17);end=rg.uniform(.66,1.02,17);end[rg.randint(0,17,5)]=1.05;ton=rg.uniform(-1,1,17);wob=rg.uniform(-2.5,2.5,17)
        for r in range(n):
            k=cen+wob*np.sin(t[r]*3);w=wd*np.clip(1.25-.75*t[r]**2,.2,2);dd=abs((x[:,None]-k+32)%64-32)/w;dd=np.where(t[r]>end,9,dd);j=dd.argmin(1);m=dd[np.arange(64),j];h[r,c*64:c*64+64]=np.clip(1-m**2,0,1);sh[r,c*64:c*64+64]=ton[j];al[r,c*64:c*64+64]=1. if t[r]<.42 else float(1)*(m<1.0+max(0,.62-t[r])*8)
    ro=(1-np.clip(t/.55,0,1))[:,None]**1.3;BL=np.clip(.60*ro+.10*(1-h)+.05*sh+.03,0,1);ao=np.clip(1-.30*ro-.06*(1-h),0,1);g=blur(h,1.0)*3.0;gx=np.gradient(g,axis=1)*.8;gy=np.gradient(g,axis=0)*.8;z=np.sqrt(gx**2+gy**2+1);nrm=np.dstack([(-gx/z*.5+.5)*255,(-gy/z*.5+.5)*255,np.full((n,n),255.)]);al=blur(al,.6)
    save("fur",n,1.,["wp_fur"],np.zeros((n,n),int),BL,ao,np.full((n,n),190.),nrm,None,"",alpha=al)
if __name__=="__main__":
    for k in(sys.argv[2].split(",") if len(sys.argv)>2 else list(SZ)+["fur"]):fur() if k=="fur" else job(k)
