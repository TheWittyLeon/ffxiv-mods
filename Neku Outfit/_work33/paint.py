"""python paint.py <who> [piece,..] : UV geometry + bakes -> tex/<who>/out/<piece>_{norm,mask,id}.png, a preview diffuse, and table.json (colour rows)"""
import numpy as np,sys,os,json,re,math
from PIL import Image,ImageDraw,ImageFilter
W=os.path.dirname(os.path.abspath(__file__));who=sys.argv[1];K={"miqote":1.,"lalafell":.62}[who];TH={"miqote":4.2,"lalafell":2.8}[who];I_=f"{W}/tex/{who}";O=I_+"/out";os.makedirs(O,exist_ok=True)
SZ=dict(top=2048,shorts=2048,belt=512,shoes=2048,phones=1024,player=512,band=512)
s=open(W+"/lib3.py").read();b=open(W+"/lib.py").read();MATS={};exec(b[b.index("MATS={"):b.index("def mat(")],{},ns:={});MATS=ns["MATS"]
i=s.index("MATS.update(");exec(s[i:s.index("\n",s.index("))",i) if 0 else s.index("\ndef ",i))],{"MATS":MATS})
# name -> (roughness, metal, tile, tile size mm, tile strength, thread factor or colour, dye channel)
SURF=dict(navy=(.62,0,21,11,1.,1.9,1),bluepurple=(.60,0,21,11,1.,1.45,2),tape=(.55,0,30,9,.6,.72,0),navy_dark=(.68,0,21,11,1.,1.5,1),lavender=(.62,0,30,10,.9,.72,1),lavender_dark=(.66,0,30,10,.9,.8,1),offwhite=(.58,0,30,9,.6,.70,0),
 buckle=(.34,.85,48,6,.35,.7,0),silverwhite=(.30,.55,0,10,0,.8,0),darkgrey=(.48,0,51,8,.4,1.4,0))
OVER={("shoes","navy"):(.60,0,17,13,.8,1.9,1),("shoes","bluepurple"):(.55,0,17,13,.7,1.45,2),("shoes","tape"):(.42,0,0,10,0,.72,0),("shoes","navy_dark"):(.62,0,51,9,.6,1.6,0),("phones","bluepurple"):(.36,0,0,10,0,1.3,1),("phones","navy"):(.42,0,0,10,0,1.5,1),("phones","navy_dark"):(.5,0,51,7,.4,1.5,2),("phones","darkgrey"):(.5,0,51,7,.5,1.4,2),("belt","navy"):(.56,0,30,8,.9,2.1,1),("band","tape"):(.46,0,51,8,.5,.75,1),("shorts","tape"):(.42,0,0,10,0,.75,0),("player","navy_dark"):(.4,0,0,10,0,1.5,0)}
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
def job(key):
    n=SZ[key];d=np.load(f"{I_}/{key}.npz",allow_pickle=True);V,T,lv,U,tp,mt,lab,C,half=[d[k] for k in("V","T","lv","U","tp","mat","lab","C","half")]
    keep=~half[tp];T0=T[keep];tp0=tp[keep];tri=raster(U,T0,n);ok=tri>=0;names=[m for m in SURF if (mt==m).any()];miss=set(mt)-set(names);assert not miss,miss
    fm=np.array([names.index(m) for m in mt]);mi=np.where(ok,fm[tp0[tri]],0);mi,_=grow(mi,ok,64);ref=V[lv]
    a3=np.linalg.norm(np.cross(ref[T0[:,1]]-ref[T0[:,0]],ref[T0[:,2]]-ref[T0[:,0]]),axis=1);e1,e2=U[T0[:,1]]-U[T0[:,0]],U[T0[:,2]]-U[T0[:,0]];a2=abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]);px=float(np.median(np.sqrt(a2/np.maximum(a3,1e-12))[lab[tp0]<10]))*n/1000   # texels per mm
    # polygon edges in UV: key (v0,v1) -> [(poly, uv0, uv1)]
    npoly=len(mt);PL=[[] for _ in range(npoly)];E={};ts={}
    for t,q in zip(T,tp):
        for a,b_ in((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):
            ts.setdefault((q,min(a,b_),max(a,b_)),[]).append((a,b_))
    FN=np.zeros((npoly,3));np.add.at(FN,tp,np.cross(ref[T[:,1]]-ref[T[:,0]],ref[T[:,2]]-ref[T[:,0]]));FA=np.linalg.norm(FN,axis=1);FN/=np.maximum(FA,1e-15)[:,None];UC=np.zeros((npoly,2));cn=np.zeros(npoly);np.add.at(UC,tp,U[T].mean(1));np.add.at(cn,tp,1);UC/=cn[:,None]
    for (q,a,b_),l in ts.items():
        if len(l)==1:
            a,b_=l[0];va,vb=lv[a],lv[b_];E.setdefault((min(va,vb),max(va,vb)),[]).append((q,(va,U[a]),(vb,U[b_])))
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
    lin={"top":"navy_dark","shorts":"lavender_dark"}.get(key);rims=[];seams={};sharp={};pock=[]
    for ek,l in E.items():
        if len(l)!=2 or half[l[0][0]]:continue
        (q0,a0,b0),(q1,a1,b1)=l;l0,l1=lab[q0],lab[q1]
        if l0>=0 and l1>=0:
            if (l0>=10)!=(l1>=10):
                q,a,b_=(q0,a0,b0) if l0<10 else (q1,a1,b1);rims.append(side(q,a,b_))
            elif l0!=l1 and l0<10:seams.setdefault((min(l0,l1),max(l0,l1)),[]).append(((q0,a0,b0),(q1,a1,b1)))
        elif l0<0:
            if key=="shorts" and {mt[q0],mt[q1]}=={"lavender","navy"}:
                q,a,b_=(q0,a0,b0) if mt[q0]=="lavender" else (q1,a1,b1);pock.append(side(q,a,b_))
            elif FN[q0]@FN[q1]<.62 and mt[q0]==mt[q1]:
                q,a,b_=(q0,a0,b0) if FA[q0]>FA[q1] else (q1,a1,b1);sharp.setdefault(mt[q],[]).append(side(q,a,b_))
    if key=="top":
        stitch(rims,12*K+2*TH*.55)
        for k,l in seams.items():
            if k!=(0,1):continue
            l=[x for x in l if V[x[0][1][0]][2]<(1.41 if who=='miqote' else .635)]      # side seams only: the shoulder split follows no garment seam
            if not l:continue
            for x,y in l:groove([side(*x),side(*y)])
            if 1:
                for j in(0,1):stitch([side(*x[j]) for x in l if k==(0,1) or lab[x[j][0]] in(0,1)],4.5*K)
        stitch(sharp.get("tape",[]),2.*K,4,2.4,1.1)
    if key=="shorts":
        stitch(rims,8*K+TH);stitch(pock,6*K+TH);stitch(sharp.get("offwhite",[]),2.4*K,4,2.4,1.2);stitch(sharp.get("lavender",[]),2*K,4,2.4,1.1)
        for k,l in seams.items():
            for x,y in l:groove([side(*x),side(*y)])
            for j in(0,1):stitch([side(*x[j]) for x in l],4.5*K)
    if key=="shoes":
        stitch(rims,6*K+TH,4.4,2.4,1.3);stitch(sharp.get("offwhite",[]),2.*K,3.6,2,1.1);my=V[:,1].mean();back=[x for l in seams.values() for x in l if V[x[0][1][0]][1]>my*0+.02*K]
        for x,y in back:groove([side(*x),side(*y)])
        for j in(0,1):stitch([side(*x[j]) for x in back],4*K,4.4,2.4,1.3)
    if key=="belt":
        l=[side(*(x if lab[x[0]]>=0 else x)) for x in []]
        for ek,e in E.items():
            if len(e)==2 and mt[e[0][0]]=="navy" and mt[e[1][0]]=="navy" and FN[e[0][0]]@FN[e[1][0]]<.8:
                q=max(e,key=lambda t:FA[t[0]]);l.append(side(*q))
        stitch(l,3.6*K,5,3,1.5)
    half_=lambda im:np.array(im.resize((n,n),Image.BOX)).astype(np.float32)/255
    ST,GR=half_(S),half_(G);h=(blur(ST,.7)*.55-blur(np.clip(blur(ST,1.6)*2,0,1),1.2)*.18)*K*px*.9-blur(GR,.8)*.7*K*px;rg=np.random.RandomState(5)
    N=np.zeros((n,n,2),np.float32)
    if os.path.exists(f"{I_}/{key}_n.npy"):
        q=np.load(f"{I_}/{key}_n.npy").astype(np.float32);good=(q[...,2]>.55)&ok;v=q*2-1;v/=np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-6);Z=np.maximum(v[...,2:],.3);N=np.where(good[...,None],-v[...,:2]/Z,0);print(who,key,f"baked relief on {good.sum()/ok.sum()*100:.0f}% of the used area, mean slope {abs(N[good]).mean():.3f}")
    N[...,0]+=np.gradient(h,axis=1);N[...,1]+=np.gradient(h,axis=0);v=np.dstack([-N[...,0],-N[...,1],np.ones((n,n))]);v/=np.linalg.norm(v,axis=-1,keepdims=True)
    nrm=np.dstack([(v[...,0]*.5+.5)*255,(v[...,1]*.5+.5)*255,np.full((n,n),255.)]);nrm,_=grow(nrm,ok,8);z=ok.copy();_,z=grow(ok*1,ok,8);nrm[~z]=(127.5,127.5,255)
    a0=np.load(f"{I_}/{key}_ao.npy");q=n//a0.shape[0];c0=ok.reshape(a0.shape[0],q,a0.shape[0],q).all((1,3)) if q>1 else ok.copy();a0,_=grow(a0,c0,12);ao=np.clip(up(blur(a0,1.6),n),0,1);ao=blur(ao,1.2);ao=1-.62*(1-np.clip(ao*1.12,0,1));cav=blur(h,.8);ao=np.clip(ao*(1-.45*np.clip(-(h-blur(h,3)),0,1))*(1-.35*GR),.25,1);ao[~z]=1
    noise=blur(rg.rand(n,n),1.2)-.5;noise/=max(noise.std(),1e-6);noise2=blur(rg.rand(n,n),18)-.5;noise2/=max(noise2.std(),1e-6);rough=np.clip(178+5*noise+7*noise2-10*ST,120,235)
    row=[];cols=[]
    for m in names:
        sf=OVER.get((key,m),SURF[m]);c=np.array(MATS[m][0]);th=np.clip(c*sf[5],0,1);row.append(dict(name=m,color=c.tolist(),thread=th.tolist(),rough=sf[0],metal=sf[1],tile=sf[2],scale=round(n/px/(sf[3]*(K if K==1 else .8)),1),strength=sf[4],dye=sf[6]));cols.append((c,th))
    R=mi*17;G_=255-np.clip(ST*255,0,255);G_=np.clip(G_,0,255);idm=np.dstack([R,G_,np.zeros((n,n))])
    Cc=np.array([c for c,_ in cols])[mi]*(1-ST[...,None])+np.array([t for _,t in cols])[mi]*ST[...,None];pv=np.clip(Cc*ao[...,None],0,1);pv=np.where(pv<=.0031308,pv*12.92,1.055*np.maximum(pv,1e-9)**(1/2.4)-.055)
    rr=np.array([OVER.get((key,m),SURF[m])[0] for m in names])[mi]*rough/178;me_=np.array([OVER.get((key,m),SURF[m])[1] for m in names])[mi]
    sv=lambda a,f:Image.fromarray(np.clip(np.round(a),0,255).astype(np.uint8)[::-1]).save(f"{O}/{key}_{f}.png")     # Blender rows run bottom-up
    sv(np.dstack([nrm,np.full((n,n),255)]),"norm");sv(np.dstack([ao*255,rough,ao*255,np.full((n,n),255)]),"mask");sv(np.dstack([idm,np.full((n,n),255)]),"id");sv(pv*255,"prev");sv(np.dstack([rr*255,me_*255,np.zeros((n,n))]),"rm")
    json.dump(dict(rows=row,px=px,size=n),open(f"{O}/{key}.json","w"),indent=1);print(who,key,n,"px",round(px,2),"per mm, rows",names,"stitches",cnt,"ao",ao[ok].mean().round(2))
if __name__=="__main__":
    for k in(sys.argv[2].split(",") if len(sys.argv)>2 else SZ):job(k)
