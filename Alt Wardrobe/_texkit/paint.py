"""python paint.py <project _work> <who> [piece,..] : UV geometry + soft shading -> tex/<who>/out/<piece>_{norm,mask,id,prev,rm}.png and <piece>.json"""
import numpy as np,sys,os,json,re,math
from PIL import Image,ImageDraw,ImageFilter
PW,who=sys.argv[1:3];sys.path.insert(0,PW);import outfit as OF
K={"miqote":1.,"lalafell":.60}[who];I_=f"{PW}/tex/{who}";O=I_+"/out";os.makedirs(O,exist_ok=True)
SZ={k:s for k,s,_ in OF.PC.values()};EX=getattr(OF,'EXTRA',{});SZ.update({k:SZ[v] for k,v in EX.items()})      # EXTRA {new picture: piece whose shape it uses}
def surf(key,m):
    r=dict(zip(("col","th","rough","metal","tile","mm","st","dye","dyeb"),OF.SF[m]));r.update(OF.OVER.get((key,m),{}));return r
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
def ss(a,b,x):t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
class Ctx:pass
def job(key):
    n=SZ[key];src=EX.get(key,key);d=np.load(f"{I_}/{src}.npz",allow_pickle=True);V,T,lv,U,tp,mt,lab,C=[d[k] for k in("V","T","lv","U","tp","mat","lab","C")];names=[m for m in OF.SF if (mt==m).any()];assert not set(mt)-set(names),set(mt)-set(names);assert len(names)<=16
    tri=raster(U,T,n);ok=tri>=0;fm=np.array([names.index(m) for m in mt]);mi=np.where(ok,fm[tp[tri]],0);mi,_=grow(mi,ok,24);ref=V[lv];LB=np.where(ok,lab[tp[tri]],-9)
    a3=np.linalg.norm(np.cross(ref[T[:,1]]-ref[T[:,0]],ref[T[:,2]]-ref[T[:,0]]),axis=1);e1,e2=U[T[:,1]]-U[T[:,0]],U[T[:,2]]-U[T[:,0]];a2=abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]);inn=np.isin(mt[tp],OF.INNER);big=~inn if (~inn).any() else inn;px=float(np.median(np.sqrt(a2/np.maximum(a3,1e-12))[big]))*n/1000
    yy,xx=np.nonzero(ok);t=T[tri[yy,xx]];A_,B_,C_=[U[t[:,i]]*n-.5 for i in range(3)];q=np.stack([xx,yy],1);den=(B_[:,0]-A_[:,0])*(C_[:,1]-A_[:,1])-(B_[:,1]-A_[:,1])*(C_[:,0]-A_[:,0]);w1=((q-A_)[:,0]*(C_-A_)[:,1]-(q-A_)[:,1]*(C_-A_)[:,0])/den;w2=((B_-A_)[:,0]*(q-A_)[:,1]-(B_-A_)[:,1]*(q-A_)[:,0])/den
    def per(X):
        """any value stored per corner -> per pixel"""
        r=X[t[:,0]]*(1-w1-w2)[:,None]+X[t[:,1]]*w1[:,None]+X[t[:,2]]*w2[:,None];o=np.zeros((n,n,X.shape[1]),np.float32);o[yy,xx]=r;return o
    P3=per(ref);NR=per(d["N"].astype(float));CO=np.where(ok,C[tp[tri]],-1)
    npoly=len(mt);E={};ts={}
    for t_,q_ in zip(T,tp):
        for a,b_ in((t_[0],t_[1]),(t_[1],t_[2]),(t_[2],t_[0])):ts.setdefault((q_,min(a,b_),max(a,b_)),[]).append((a,b_))
    FN=np.zeros((npoly,3));np.add.at(FN,tp,np.cross(ref[T[:,1]]-ref[T[:,0]],ref[T[:,2]]-ref[T[:,0]]));FA=np.linalg.norm(FN,axis=1);FN/=np.maximum(FA,1e-15)[:,None];UC=np.zeros((npoly,2));cn=np.zeros(npoly);np.add.at(UC,tp,U[T].mean(1));np.add.at(cn,tp,1);UC/=cn[:,None]
    for (q_,a,b_),l in ts.items():
        if len(l)==1:a,b_=l[0];va,vb=lv[a],lv[b_];E.setdefault((min(va,vb),max(va,vb)),[]).append((q_,(va,U[a]),(vb,U[b_])))
    S=Image.new("L",(n*2,n*2),0);G=Image.new("L",(n*2,n*2),0);ds=ImageDraw.Draw(S);dg=ImageDraw.Draw(G);cnt=0
    def chains(L):
        nx={}
        for i,e in enumerate(L):nx.setdefault(e[0],[]).append(i)
        used=set();out=[];ends={e[2] for e in L};order=[i for i,e in enumerate(L) if e[0] not in ends]+list(range(len(L)))
        for i in order:
            if i in used:continue
            r=[]
            while i is not None and i not in used:used.add(i);r.append(L[i]);i=next((j for j in nx.get(L[i][2],[]) if j not in used and np.linalg.norm(L[j][1]-r[-1][3])<.004),None)
            out.append(r)
        return out
    def side(q_,x,y):
        (va,ua),(vb,ub)=x,y;t_=ub-ua;w=np.array([-t_[1],t_[0]]);w/=max(np.linalg.norm(w),1e-12)
        return (va,ua,vb,ub,-w if (UC[q_]-ua)@w<0 else w)
    def stitch(L,dist,dash,gap,wd):
        nonlocal cnt
        for r in chains(L):
            pts=[]
            for j,e in enumerate(r):w0=e[4]+(r[j-1][4] if j else e[4]);w0/=max(np.linalg.norm(w0),1e-9);pts.append((e[1]+w0*dist*px/n)*n*2)
            pts.append((r[-1][3]+r[-1][4]*dist*px/n)*n*2);pts=np.array(pts);L_=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            if L_[-1]<8*px*2*K:continue
            pr_=(dash+gap)*K*px*2;m=max(1,round(L_[-1]/pr_));pr_=L_[-1]/m;du=dash/(dash+gap)
            for k in range(m):
                z=np.linspace((k+.5*(1-du))*pr_,(k+1-.5*(1-du))*pr_,4);ds.line([(float(np.interp(v,L_,pts[:,0])),float(np.interp(v,L_,pts[:,1]))) for v in z],fill=255,width=max(2,round(wd*K*px*2)));cnt+=1
    seams=[];edge={};top=next(v[2] for v in OF.PC.values() if v[0]==src)=='top'
    def side_ok(ek):a,b=V[ek[0]],V[ek[1]];return max(a[2],b[2])<d['ax'][0][2]-.12*K and abs(a[2]-b[2])>.6*np.linalg.norm(a-b)      # only true side seams, no jagged picture borders
    for ek,l in E.items():
        if len(l)!=2:continue
        (q0,_,_),(q1,_,_)=l;l0,l1=lab[q0],lab[q1]
        if FN[q0]@FN[q1]<.55 or mt[q0]!=mt[q1]:
            for a_,b_ in((l[0],l[1]),(l[1],l[0])):
                if FA[a_[0]]>=FA[b_[0]]*1.15:edge.setdefault(mt[a_[0]],[]).append(side(*a_))
        elif l0!=l1 and 0<=l0<10 and 0<=l1<10 and max(l0,l1)<4 and mt[q0] not in OF.INNER and (not top or side_ok(ek)):seams.append(l)
    fit=None
    if (src,who) in getattr(OF,"STRAIGHT",()):      # the outer side seam follows stepped picture borders: leave it out and draw a straight one by position
        side_=[];rest=[]
        for l in seams:
            N_=FN[l[0][0]]+FN[l[1][0]];N_=N_/np.linalg.norm(N_);C_=(V[l[0][1][0]]+V[l[0][2][0]])/2;(side_ if N_[0]*np.sign(C_[0])>.72 else rest).append((l,C_))
        if len(side_)>8:Q_=np.array([c for _,c in side_]);fit=np.polyfit(Q_[:,2],Q_[:,1],3);print("side seam: straightened",len(side_),"edges, steps up to",round(1000*np.abs(np.polyval(fit,Q_[:,2])-Q_[:,1]).max(),1),"mm");seams=[l for l,_ in rest]
    for w in OF.STITCH.get(key,[]):
        if w[0]=="groove":
            for l in seams:
                for x in l:e=side(*x);dg.line([tuple(e[1]*n*2),tuple(e[3]*n*2)],fill=255,width=max(2,round(w[1]*K*px*4)))
        elif w[0]=="seams":
            for j in(0,1):stitch([side(*l[j]) for l in seams],w[1]*K,*w[2:])
        else:stitch(edge.get(w[0],[]),w[1]*K,*w[2:])
    hf=lambda im:np.array(im.resize((n,n),Image.BOX)).astype(np.float32)/255
    x=Ctx();x.key=key;x.n=n;x.px=px;x.K=K;x.who=who;x.ok=ok;x.LB=LB;x.P=P3;x.N=NR;x.CO=CO;x.names=names;x.mi=mi;x.is_=lambda *m:np.isin(mi,[names.index(a) for a in m if a in names])&ok;x.ST=hf(S);x.GR=hf(G);x.rg=np.random.RandomState(5);x.blur=blur;x.blur1=blur1;x.ss=ss;x.pat=per(d["pat"].astype(float)) if len(d["pat"]) else None;x.ax=d["ax"];x.main=int(d["main"])
    if fit is not None:
        mm_=.001*K;d_=(x.P[...,1]-np.polyval(fit,x.P[...,2]))/mm_;on=x.ok&(x.N[...,0]*np.sign(x.P[...,0])>.45)&~x.is_(*OF.INNER)&(x.P[...,2]<Q_[:,2].max()+.004*K)&(x.P[...,2]>Q_[:,2].min()-.004*K);ln=lambda c,h:np.clip((h-np.abs(d_-c))*K*px+.5,0,1)*on
        x.GR=np.maximum(x.GR,ln(0,.45)).astype(np.float32);x.ST=np.maximum(x.ST,np.maximum(ln(3.2,.45),ln(-3.2,.45))*((x.P[...,2]/mm_)%5.8<3.6)).astype(np.float32)
    x.BL=np.zeros((n,n),np.float32);x.H=np.zeros((n,n),np.float32);x.R=np.zeros((n,n),np.float32);x.AO=np.ones((n,n),np.float32);x.msg=""      # colour blend, height in mm, roughness change, extra shading
    def noise(r):a=blur(x.rg.rand(n,n),max(.6,r*K*px)) if r*K*px<24 else up(blur(x.rg.rand(n//8,n//8),r*K*px/8),n);return np.float32((a-a.mean())/max(a.std(),1e-9))
    x.noise=noise;x.stitch_colour=1.
    OF.paint(x);ST,GR=x.ST,x.GR;mm=px
    h=(blur(ST,.7)*.55-blur(np.clip(blur(ST,1.6)*2,0,1),1.2)*.18)*K*mm*.9-blur(GR,.8)*.6*K*mm+x.H*K*mm+noise(9)*OF.LUMPS.get(key,.16)*K*mm
    N=np.dstack([np.gradient(h,axis=1),np.gradient(h,axis=0)]);v=np.dstack([-N[...,0],-N[...,1],np.ones((n,n))]);v/=np.linalg.norm(v,axis=-1,keepdims=True)
    er=ok.copy()      # a texel beside empty space has no true slope
    for dy,dx in((0,1),(0,-1),(1,0),(-1,0)):er&=np.roll(np.roll(ok,dy,0),dx,1)
    nrm=np.dstack([(v[...,0]*.5+.5)*255,(v[...,1]*.5+.5)*255,np.full((n,n),255.)]);nrm,_=grow(nrm,er,10);_,z=grow(ok*1,ok,8);nrm[~z]=(127.5,127.5,255)
    a0=np.load(f"{I_}/{src}_ao.npy");q_=max(1,n//a0.shape[0]);c0=ok.reshape(a0.shape[0],q_,a0.shape[0],q_).all((1,3)) if q_>1 else ok.copy();a0,_=grow(a0,c0,12);im=Image.fromarray(np.uint8(np.clip(a0,0,1)*255));cl=np.array(im.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))).astype(np.float32)/255;a0=np.where(cl-a0>.12,cl,a0)
    ao=blur(np.clip(up(blur(a0,1.6),n),0,1),1.2);ao=1-.58*(1-np.clip(ao*1.12,0,1));ao=np.clip(ao*(1-.35*GR)*x.AO,getattr(OF,"AOMIN",{}).get(key,.30),1);ao[~z]=1
    rough=np.clip(178+4*noise(.5)+7*noise(8)-10*ST+x.R*178,60,250);BL=np.clip(ST*x.stitch_colour+x.BL*(1-ST*x.stitch_colour),0,1);BL,_=grow(BL,ok,8)
    save(key,n,px,names,mi,BL,ao,rough,nrm,z,f"stitches {cnt} {x.msg} ao {ao[ok].mean():.2f} empty {100*(1-ok.mean()):.0f}%")
def save(key,n,px,names,mi,BL,ao,rough,nrm,z,msg,alpha=None):
    row=[];sf=[surf(key,m) for m in names]
    for m,r in zip(names,sf):row.append(dict(name=m,color=list(r["col"]),thread=list(r["th"]),rough=r["rough"],metal=r["metal"],tile=r["tile"],scale=round(n/px/(r["mm"]*(1 if K==1 else .8)),1),strength=r["st"],dye=r["dye"],dyeb=r["dyeb"]))
    Cc=np.array([r["col"] for r in sf])[mi]*(1-BL[...,None])+np.array([r["th"] for r in sf])[mi]*BL[...,None];pv=np.clip(Cc*ao[...,None],0,1);pv=np.where(pv<=.0031308,pv*12.92,1.055*np.maximum(pv,1e-9)**(1/2.4)-.055);rr=np.array([r["rough"] for r in sf])[mi]*rough/178;me_=np.array([r["metal"] for r in sf])[mi];one=np.full((n,n),255.)
    if alpha is not None:nrm=np.dstack([nrm[...,:2],alpha*255])
    sv=lambda a,f,mx=9999:(lambda im:im.resize((mx,mx),Image.BOX) if im.size[0]>mx else im)(Image.fromarray(np.clip(np.round(a),0,255).astype(np.uint8)[::-1])).save(f"{O}/{key}_{f}.png")
    sv(np.dstack([nrm,one]),"norm",OF.NORMSIZE);sv(np.dstack([ao*255,rough,ao*255,one]),"mask",2048);sv(np.dstack([mi*17,255-BL*255,0*one,one]),"id");sv(pv*255,"prev");sv(np.dstack([rr*255,me_*255,0*one if alpha is None else alpha*255]),"rm");json.dump(dict(rows=row,px=px,size=n,alpha=alpha is not None),open(f"{O}/{key}.json","w"),indent=1);print(who,key,n,"px",round(px,2),"per mm",names,msg)
if __name__=="__main__":
    for k in(sys.argv[3].split(",") if len(sys.argv)>3 else list(SZ)):job(k)
