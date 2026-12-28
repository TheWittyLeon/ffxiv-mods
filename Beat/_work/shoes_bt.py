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
    for f,h in((.90,0),(.985,0),(1.020,.03),(1.050,.10),(1.062,.30),(1.066,.62),(1.070,.70),(1.082,.74),(1.082,.92),(1.068,.985),(1.02,1.0),(.95,1.0)):
        h_=h+ar*max(0,.30-h)*.95;SG.append(np.stack([cx+(ol[:,0]-cx)*f,cy+(ol[:,1]-cy)*(1+(f-1)*.60),zb_+h_*(Hs-zb_)+b["toe"]*np.array([sstep(.55,1,u) for u in uo])*(1-.35*h)],1))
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
        L=[on(wd*hw*t,s0+.035*t*t*(-1 if i<2 else 0),SP) for t in np.linspace(-1,1,25)];a,b_=L[0],L[-1];t_=tape(SP,smoothline(np.array(L),4),w,"bt_shoer",n=34,lift=.0030*K,it=2);parts.append(t_)
        ST=merge(SP,Surf.of(t_));e=[on(wd*hw*t,s0+.035*t*t*(-1 if i<2 else 0),ST) for t in np.linspace(.30,.96,9)];t2=tape(ST,smoothline(np.array(e),2),w*.74,"bt_shoer",n=16,lift=.0018*K,it=1);parts.append(t2)      # doubled end on the outside
    return parts,S
