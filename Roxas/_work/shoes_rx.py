def build_shoes2():
    b=p["shoe"];cx=b["cx"];NC=36;ex=2/2.35;ph=np.arange(NC)*360/NC;ff=[(i,*q) for i,q in enumerate(b["foot"])];nf=len(ff);Hs=b["sole"]
    def foot(r,ph=ph,o_=0):
        yf,zf,yb,zb,w=tab(ff,min(r,nf-1));o=[];w=w+o_;yf-=o_;yb+=o_
        for a in ph:t=R(a);uu=(1-math.cos(t))/2;egg=1+.07*math.cos(t)*max(0,1-r/3.2)*(1 if math.cos(t)<.4 else 1-1.9*(math.cos(t)-.4));m_=(yf+yb)/2;h=(yb-yf)/2;o.append((cx+w*egg*spow(math.sin(t),ex),m_-h*spow(math.cos(t),ex),lerp(zf,zb,uu**.85)+b["toe"]*max(0,1-r/3)*sstep(.42,0,uu)))
        return np.array(o)
    rows=[foot(r) for r in np.linspace(0,nf-1,11)];n0=len(rows);zl=b["foot"][-1][1];zt=b["top"];NZ=5;zk=[BN[k][2] for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];yk=[BN[k][1]*.7+.006*K for k in("j_asi_d_l","j_asi_c_l","j_asi_b_l")];di=np.stack([np.sin(np.radians(ph)),-np.cos(np.radians(ph)),0*ph],1);last=rows[-1]
    for r in range(1,NZ+1):
        s=r/NZ;z=lerp(zl,zt,s);c=np.array([cx,np.interp(z,zk,yk),z]);e=envelope(LEGL,c,di,.3*K,.04*K);e=.35*e+.65*np.mean([np.roll(e,k) for k in range(-9,10)],0)+(.0090+.0050*s**2)*K;q=c+di*e[:,None];w=sstep(0,.5,s);q=q*w+(last+np.array([0,0,z-zl]))*(1-w);q[:,2]=z+.012*K*s*np.cos(np.radians(ph));rows.append(q)
    RW=np.array(rows)
    for _ in range(3):Q_=RW.copy();Q_[n0-1:-1]=.3*RW[n0-2:-2]+.4*RW[n0-1:-1]+.3*RW[n0:];RW=Q_
    lim=.0080*K;RW[:,:,0]=np.where(RW[:,:,0]<lim*2,lim+lim*np.exp((np.minimum(RW[:,:,0],lim*2)-lim*2)/lim),RW[:,:,0])
    x=M();x.grid(RW,"rx_shoe",closed=True);FT=pick(lambda f:sV[f[0]][0]>0 and max(sV[i][2] for i in f)<p["crotch"]);o,S,out=cloth(x.weld(),"shoe",TH*1.2,"rx_shoe",lambda c:c[2]>zl*.95 or None,centre=(cx,-.02*K,0),body=FT,gap=.003*K,rings=2);parts=[o];parts.append(tube(resample(RW[-1],44,True),.0066*K,"rx_shoe",closed=True,n=8))
    # slate side panel all round: low at the toe, higher along the sides and heel
    G=[]
    for v,l in((0,.4),(0,1.),(.33,1.),(.66,1.),(.94,1.),(1.,.7),(1.,-.6)):
        row=[]
        for a in ph:
            c=(1-math.cos(R(a)))/2;rt=lerp(lerp(1.75,3.1,sstep(.02,.34,c)),3.5,sstep(.6,1,c));f=foot(lerp(.55,rt,v),[a])[0];q,nn=S.near(f)[:2];row.append(q+nn*.0052*K*l)
        G.append(row)
    G=np.array(G)
    for _ in range(2):G=.25*np.roll(G,1,1)+.5*G+.25*np.roll(G,-1,1)
    x=M();x.grid(G,"rx_shoeg",closed=True);sp=x.weld(1e-7).obj("side",orient=False);f=sp.data.polygons[NC*2+4]
    if np.array(f.normal)@S.near(f.center)[1]<0:sp.data.flip_normals()
    parts.append(sp);SP=merge(S,Surf.of(sp))
    # very thick light sole: smooth rounded wall in front, deep lugs along the sides and heel
    n2=120;p2=np.arange(n2)*360/n2;ol=foot(1.0,p2);cy=ol[:,1].mean();SG=[];uo=(cy-ol[:,1])/(cy-ol[:,1].min());lug=np.array([1. if (i%5) in(0,1) else 0. for i in range(n2)])*np.array([sstep(.93,.80,u) for u in uo]);zb_=-.0075*max(K,.75);arch=np.array([sstep(.30,.0,abs(u-.02))for u in uo])*.10
    for f,h,l in((.90,0,0),(.975,0,1),(1.010,.05,1),(1.040,.22,1),(1.060,.50,1),(1.070,.56,.10),(1.080,.60,0),(1.100,.70,0),(1.100,.86,0),(1.080,.97,0),(1.02,1.0,0),(.95,1.0,0)):
        fl=f-.135*lug*l;h_=h+(arch*(1-h)*0);SG.append(np.stack([cx+(ol[:,0]-cx)*fl,cy+(ol[:,1]-cy)*(1+(fl-1)*.60),zb_+h_*(Hs-zb_)+b["toe"]*np.array([sstep(.55,1,u) for u in uo])*(1-.35*h)],1))
    SG=np.array(SG);SG[:,:,0]=np.maximum(SG[:,:,0],.0030*K);x=M();x.grid(SG,"rx_sole",closed=True);g=SG[0];h=n2//2;x.grid([[g[j]*(1-t)+g[(n2-j)%n2]*t for t in np.linspace(0,1,4)] for j in range(h+1)],"rx_sole");so=x.weld().obj("sole");so.data.set_sharp_from_angle(angle=R(38));parts.append(so)
    # tongue, then the red straps with small buckles
    fl_=resample(np.array([RW[r][0] for r in range(3,len(RW)-1)]),60);wd=b["foot"][3][4]
    def on(x_,s,S_=S):
        c=fl_[int(np.clip(s,0,1)*59)];q_=c+np.array([x_,0,0]);dn=np.array([0,-.60,.80]);h=S_.ray(q_+dn*.12*K,-dn);return h if h is not None else S_.near(q_)[0]
    Gp=[[on(wd*lerp(.34,.46,r/9)*c,lerp(.50,.99,r/9)) for c in np.linspace(-1,1,7)] for r in range(10)];parts.append(patch(S,Gp,"rx_shoeg",.0026*K));SP=merge(SP,Surf.of(parts[-1]));w=.0225*K
    C=[SP.near(foot(r,[0])[0])[0] for r in np.linspace(.75,3.2,16)]+[on(0,s,SP) for s in np.linspace(.18,.54,8)];parts.append(tape(SP,smoothline(np.array(C),3),w*1.05,"rx_red",n=40,lift=.0050*K,it=2));S1=merge(SP,Surf.of(parts[-1]));SX=S1
    for sg,li in((1,.0036),(-1,.0040)):      # two straps crossing over the instep
        L=[]
        for t in np.linspace(-1,1,31):L.append(on(sg*wd*.80*np.clip(t,-1,1),lerp(.40,.74,(t+1)/2),SX))
        a0=SX.near(L[0]+np.array([sg*-.35*wd,0,-.016*K]))[0];a1=SX.near(L[-1]+np.array([sg*.30*wd,0,-.016*K]))[0];C=smoothline(np.array([a0]+L+[a1]),3);t_=tape(SX,C,w,"rx_red",n=34,lift=li*K,it=2);parts.append(t_);SX=merge(SX,Surf.of(t_));C=resample(C,40)
        i=5;l,nn=SX.near(C[i])[:2];t=C[i+1]-C[i-1];t-=nn*(t@nn);t/=np.linalg.norm(t);s=np.cross(nn,t);c=l+nn*.0016*K;q=[c+s*a*w*.66+t*b_*.0085*K for a,b_ in((-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0))];parts.append(tube(q,.0016*k8,"rx_silver",closed=True,n=6))
    return parts,merge(S,Surf.of(so)),S
