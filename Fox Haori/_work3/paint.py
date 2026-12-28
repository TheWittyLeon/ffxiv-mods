"""python paint.py <who> [piece,..] : UV geometry + soft shading -> tex/<who>/out/<piece>_{norm,mask,id,prev,rm}.png and <piece>.json (colour rows)"""
import numpy as np,sys,os,json,re,math
from PIL import Image,ImageDraw,ImageFilter
from foxart import Art
from fparams import P as PT
W=os.path.dirname(os.path.abspath(__file__));who=sys.argv[1];K={"miqote":1.,"lalafell":.60}[who];I_=f"{W}/tex/{who}";O=I_+"/out";os.makedirs(O,exist_ok=True)
SZ=dict(haori=4096,shirt=2048,tee=1024,pants=1024,shoes=1024,socks=512,pend=256)
INK=(.012,.007,.011)
# row -> colour A, colour B (blended by the painted picture), roughness, metal, tile, tile size mm, tile strength, dye channel of A, of B
SF=dict(fx_haori=((.0125,.0105,.0150),(.52,.040,.080),.80,0,21,14,.8,1,2),fx_band=((.022,.019,.026),(.075,.068,.085),.74,0,41,16,.45,1,1),fx_lining=((.085,.010,.020),(.05,.006,.012),.62,0,21,12,.4,0,0),
 art_white=((.80,.76,.72),INK,.80,0,21,14,.6,0,0),art_red=((.56,.018,.022),INK,.80,0,21,14,.6,0,0),art_pink=((.86,.36,.44),(.62,.055,.12),.80,0,21,14,.6,0,0),art_gold=((.72,.42,.11),INK,.55,.15,21,14,.4,0,0),
 fx_shirt=((.79,.60,.515),(.60,.42,.34),.84,0,31,11,.95,1,1),fx_shirt2=((.72,.535,.455),(.55,.38,.31),.86,0,31,11,.95,1,1),fx_button=((.36,.25,.20),(.16,.10,.08),.42,0,0,10,0,0,0),
 fx_black=((.0170,.0168,.0195),(.030,.030,.034),.90,0,30,7,.35,1,1),fx_trouser=((.0185,.0190,.0230),(.036,.037,.043),.82,0,41,15,.75,1,1),
 fx_shoe=((.0125,.0120,.0125),(.060,.056,.054),.33,0,37,17,.40,1,1),fx_sole=((.0085,.0085,.0090),(.03,.03,.03),.72,0,51,10,.7,0,0),fx_lace=((.020,.020,.022),(.05,.05,.05),.75,0,30,4,.5,2,2),fx_sock=((.74,.735,.72),(.46,.455,.45),.92,0,30,6,.35,1,1),fx_silver=((.72,.73,.76),(.22,.22,.24),.30,.75,0,9,0,0,0))
OVER={("tee","fx_band"):dict(col=(.0200,.0198,.0225),th=(.034,.034,.038),rough=.88,tile=30,mm=6,st=.35),("tee","fx_lining"):dict(col=(.012,.012,.014),th=(.02,.02,.02),dye=1,dyeb=1),("pants","fx_lining"):dict(col=(.010,.010,.012),th=(.02,.02,.02),dye=1,dyeb=1),("pants","fx_band"):dict(col=(.0165,.0170,.0205),th=(.036,.037,.043),tile=41,st=.6),("shoes","fx_lining"):dict(col=(.030,.024,.020),th=(.05,.04,.03),dye=0,dyeb=0),("shoes","fx_band"):dict(col=(.0125,.012,.0125),th=(.06,.056,.054),rough=.4)}
EXTRA=dict(haori=["art_white","art_red","art_pink","art_gold"])
def surf(key,m):
    r=dict(zip(("col","th","rough","metal","tile","mm","st","dye","dyeb"),SF[m]));r.update(OVER.get((key,m),{}));return r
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

def blur1(a,r0,r1,ax):
    """uneven blur: r0 across, r1 along"""
    for x,r in((ax,r1),(1-ax,r0)):
        k=max(1,int(3*r+.5));w=np.exp(-.5*(np.arange(-k,k+1)/r)**2);w/=w.sum();q=np.pad(a,[(k,k) if y==x else (0,0) for y in(0,1)],mode="edge");a=sum(w[i]*(q[i:i+a.shape[0]] if x==0 else q[:,i:i+a.shape[1]]) for i in range(2*k+1))
    return a
def job(key):
    n=SZ[key];d=np.load(f"{I_}/{key}.npz",allow_pickle=True);V,T,lv,U,tp,mt,lab,C,half=[d[k] for k in("V","T","lv","U","tp","mat","lab","C","half")]
    keep=~half[tp];T0=T[keep];tp0=tp[keep];tri=raster(U,T0,n);ok=tri>=0;names=[m for m in SF if (mt==m).any()]+EXTRA.get(key,[]);assert not set(mt)-set(names)
    fm=np.array([names.index(m) for m in mt]);mi=np.where(ok,fm[tp0[tri]],0);mi,_=grow(mi,ok,24);ref=V[lv];LB=np.where(ok,lab[tp0[tri]],-9)
    a3=np.linalg.norm(np.cross(ref[T0[:,1]]-ref[T0[:,0]],ref[T0[:,2]]-ref[T0[:,0]]),axis=1);e1,e2=U[T0[:,1]]-U[T0[:,0]],U[T0[:,2]]-U[T0[:,0]];a2=abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]);big=(lab[tp0]<10)|(lab[tp0]>=20);px=float(np.median(np.sqrt(a2/np.maximum(a3,1e-12))[big]))*n/1000
    # height of every texel on the body
    yy,xx=np.nonzero(ok);t=T0[tri[yy,xx]];A_,B_,C_=[U[t[:,i]]*n-.5 for i in range(3)];q=np.stack([xx,yy],1);den=(B_[:,0]-A_[:,0])*(C_[:,1]-A_[:,1])-(B_[:,1]-A_[:,1])*(C_[:,0]-A_[:,0]);w1=((q-A_)[:,0]*(C_-A_)[:,1]-(q-A_)[:,1]*(C_-A_)[:,0])/den;w2=((B_-A_)[:,0]*(q-A_)[:,1]-(B_-A_)[:,1]*(q-A_)[:,0])/den;P3=ref[t[:,0]]*(1-w1-w2)[:,None]+ref[t[:,1]]*w1[:,None]+ref[t[:,2]]*w2[:,None];P3D=np.zeros((n,n,3),np.float32);P3D[yy,xx]=P3;Z=P3D[...,2]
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
    seams=[];hems=[];edge={}
    ref_z=lambda l:V[l[0][1][0]][2]
    for ek,l in E.items():
        if len(l)!=2 or half[l[0][0]]:continue
        (q0,a0,b0),(q1,a1,b1)=l;l0,l1=lab[q0],lab[q1]
        if FN[q0]@FN[q1]<.55 or mt[q0]!=mt[q1]:
            for a_,b_ in((l[0],l[1]),(l[1],l[0])):
                q=a_[0]
                if FA[q]>=FA[b_[0]]*1.15 and 0<=lab[q]<10:edge.setdefault(mt[q],[]).append(side(*a_))
                elif lab[q]<0 and FA[q]>=FA[b_[0]]*1.15:edge.setdefault("strip_"+mt[q],[]).append(side(*a_))
        elif l0!=l1 and 0<=l0<10 and 0<=l1<10 and not(key in("haori","shirt") and (min(l0,l1)>=4 or (max(l0,l1)<4 and ref_z(l)>d["ax"][0][2]-.12*K))) and key!="tee":seams.append(l)      # no stitching where a panel is only split for the picture
    if key not in("socks","pend"):
        for l in seams:
            for x in l:groove([side(*x)],.8)
    if key in("shirt","pants"):
        for j in(0,1):stitch([side(*l[j]) for l in seams],3.5*K,3.6,2.2,.9)
    SX=Image.new("L",(n*2,n*2),0);
    half_=lambda im:np.array(im.resize((n,n),Image.BOX)).astype(np.float32)/255
    if key=="haori":stitch(edge.get("fx_haori",[]),9*K,4.2,2.6,.9);cloth_st=half_(S);S.paste(0,(0,0,n*2,n*2));stitch(edge.get("strip_fx_band",[]),2.6*K,3.8,2.4,.8)
    if key=="shirt":
        stitch(edge.get("fx_shirt",[]),6*K,3.4,2.2,.9)
        for k_ in("strip_fx_shirt","strip_fx_shirt2"):stitch(edge.get(k_,[]),3.2*K,3.4,2.2,.8)
    if key=="tee":stitch(edge.get("fx_black",[]),12*K,3.2,2.2,.9);stitch(edge.get("fx_black",[]),15*K,3.2,2.2,.9)
    if key=="pants":stitch(edge.get("fx_trouser",[]),16*K,3.8,2.6,1.0)
    if key=="shoes":stitch(edge.get("fx_shoe",[]),3.0*K,3.4,2.0,1.0)
    ST,GR=half_(S),half_(G);ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1));rg=np.random.RandomState(5);BLX=np.zeros((n,n),np.float32);hx=np.zeros((n,n),np.float32);msg=""
    if key=="haori":
        base=ok&(LB>=0)&(LB<8)&(mi==names.index("fx_haori"));ax0,ax1=d["ax"];dv=(ax1-ax0)/np.linalg.norm(ax1-ax0);sv_=(P3D-ax0*np.array([1,1,1]));q_=np.abs(P3D[...,0])*dv[0]+(P3D[...,1]-ax0[1])*dv[1]+(P3D[...,2]-ax0[2])*dv[2]
        slv=LB>=4;Hh=np.full((n,n),np.nan,np.float32);bd=base&~slv;Hh[bd]=(Z[bd]-Z[bd].min())/K;sl_=base&slv;Hh[sl_]=(q_[sl_].max()-q_[sl_])/K
        art=Art(n,px*K,base,Hh,LB,seed=dict(miqote=7,lalafell=23)[who]);fade,mi,BLX,hx,msg=art.paint(mi,[names.index(m) for m in EXTRA["haori"]],blur);fx_=mi==names.index("fx_haori");xf=PT[who]["haori"]["xf"];ed_=np.abs(P3D[...,0])<np.interp(Z,[r[0] for r in xf],[r[1] for r in xf])+.012*K;fade=np.where(ed_&(LB<2)&(LB>=0),0,fade);BLX=np.where(fx_&(LB>=0)&(LB<8),fade,BLX);hx=hx+cloth_st*.5
    if key in("shirt","tee","pants"):      # slightly uneven yarn, runs with the cloth
        a_=rg.rand(n,n);y1=blur1(a_,.5,7*K*px,0);y2=blur1(rg.rand(n,n),.5,7*K*px,1);yn=(y1-y1.mean())/y1.std()+(y2-y2.mean())/y2.std();BLX=np.clip(.14+dict(shirt=.045,tee=.03,pants=.05)[key]*yn,0,.6)
    if key=="shoes":
        w_=blur(rg.rand(n,n),7*K*px);w_=(w_-w_.mean())/w_.std();BLX=np.clip(.10+.10*w_,0,.4)*(mi==names.index("fx_shoe"))
    if key=="socks":      # knitted ribs around the leg
        cc=np.zeros((n,n));zz=Z[ok];edges=np.linspace(zz.min(),zz.max()+1e-6,14);sx=np.sign(P3D[...,0]);cxs=[];cys=[]
        for a_,b_ in zip(edges[:-1],edges[1:]):
            m_=ok&(Z>=a_)&(Z<b_);pp=P3D[m_];cxs.append((abs(pp[:,0]).min()+abs(pp[:,0]).max())/2);cys.append((pp[:,1].min()+pp[:,1].max())/2)
        zc_=(edges[1:]+edges[:-1])/2;an=np.arctan2(np.abs(P3D[...,0])-np.interp(Z,zc_,cxs),P3D[...,1]-np.interp(Z,zc_,cys));rb=np.cos(an*34);rb=np.where(ok,rb,0);hx=np.float32(rb*.55);BLX=np.clip(.34-.34*rb,0,1)*.55
    h=(blur(ST,.7)*.55-blur(np.clip(blur(ST,1.6)*2,0,1),1.2)*.18)*K*px*.9-blur(GR,.8)*.6*K*px+blur(hx,.7)*.55*K*px
    lo=blur(rg.rand(n,n),9*K*px);lo-=lo.mean();lo/=max(lo.std(),1e-9);h=h+np.float32(lo)*.16*K*px*(key not in("pend","socks"))
    # an even level at every island edge, so seams do not show a step
    N=np.dstack([np.gradient(h,axis=1),np.gradient(h,axis=0)]);v=np.dstack([-N[...,0],-N[...,1],np.ones((n,n))]);v/=np.linalg.norm(v,axis=-1,keepdims=True)
    nrm=np.dstack([(v[...,0]*.5+.5)*255,(v[...,1]*.5+.5)*255,np.full((n,n),255.)]);nrm,_=grow(nrm,ok,8);_,z=grow(ok*1,ok,8);nrm[~z]=(127.5,127.5,255)
    a0=np.load(f"{I_}/{key}_ao.npy");a0=a0 if n>a0.shape[0] or n==a0.shape[0] else a0;q=max(1,n//a0.shape[0]);c0=ok.reshape(a0.shape[0],q,a0.shape[0],q).all((1,3)) if q>1 else ok.copy();a0,_=grow(a0,c0,12)
    if key in("shirt","haori","tee"):      # stray dark specks of the shading bake are closed, real soft shadows stay
        im=Image.fromarray(np.uint8(np.clip(a0,0,1)*255));cl=np.array(im.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.MinFilter(11))).astype(np.float32)/255;L8=np.array(Image.fromarray(np.uint8((LB>=0)&(LB<8))*255).resize(im.size,Image.BOX))>250;a0=np.where(L8&(cl-a0>.10),cl,a0)
    ao=blur(np.clip(up(blur(a0,1.6),n),0,1),1.2);ao=1-.58*(1-np.clip(ao*1.12,0,1));ao=np.clip(ao*(1-.35*GR),.30,1);ao[~z]=1
    
    if key=="pants":ao=np.where((abs(P3D[...,0])<.08*K)&(Z>dict(miqote=.68,lalafell=.23)[who]),np.maximum(ao,.97),ao);ao=blur(ao,3)
    noise=blur(rg.rand(n,n),1.2)-.5;noise/=max(noise.std(),1e-6);noise2=blur(rg.rand(n,n),18)-.5;noise2/=max(noise2.std(),1e-6);rough=np.clip(178+5*noise+8*noise2-10*ST,110,235)
    BL=np.clip(ST*(1. if key!='haori' else .8)+BLX*(1-ST),0,1)
    save(key,n,px,names,mi,BL,ao,rough,nrm,z,f"stitches {cnt} {msg} ao {ao[ok].mean():.2f}")
def save(key,n,px,names,mi,BL,ao,rough,nrm,z,msg,alpha=None):
    row=[];sf=[surf(key,m) for m in names]
    for m,r in zip(names,sf):row.append(dict(name=m,color=list(r["col"]),thread=list(r["th"]),rough=r["rough"],metal=r["metal"],tile=r["tile"],scale=round(n/px/(r["mm"]*(1 if K==1 else .8)),1),strength=r["st"],dye=r["dye"],dyeb=r["dyeb"]))
    Cc=np.array([r["col"] for r in sf])[mi]*(1-BL[...,None])+np.array([r["th"] for r in sf])[mi]*BL[...,None];pv=np.clip(Cc*ao[...,None],0,1);pv=np.where(pv<=.0031308,pv*12.92,1.055*np.maximum(pv,1e-9)**(1/2.4)-.055);rr=np.array([r["rough"] for r in sf])[mi]*rough/178;me_=np.array([r["metal"] for r in sf])[mi];one=np.full((n,n),255.)
    if alpha is not None:nrm=np.dstack([nrm[...,:2],alpha*255])
    sv=lambda a,f,mx=9999:(lambda im:im.resize((mx,mx),Image.BOX) if im.size[0]>mx else im)(Image.fromarray(np.clip(np.round(a),0,255).astype(np.uint8)[::-1])).save(f"{O}/{key}_{f}.png")
    sv(np.dstack([nrm,one]),"norm",2048);sv(np.dstack([ao*255,rough,ao*255,one]),"mask",2048);sv(np.dstack([mi*17,255-BL*255,0*one,one]),"id");sv(pv*255,"prev");sv(np.dstack([rr*255,me_*255,0*one if alpha is None else alpha*255]),"rm");json.dump(dict(rows=row,px=px,size=n,alpha=alpha is not None),open(f"{O}/{key}.json","w"),indent=1);print(who,key,n,"px",round(px,2),"per mm",names,msg)
if __name__=="__main__":
    for k in(sys.argv[2].split(",") if len(sys.argv)>2 else list(SZ)):job(k)
