"""Own artwork for the haori: fox festival masks, cherry blossoms and loose petals, drawn from outlines written here (nothing traced or copied)"""
import numpy as np,math
def smooth(P,n=6):
    """closed soft curve; points given as (x,y,1) stay sharp corners"""
    P=[(p[0],p[1],len(p)>2) for p in P];O=[];m=len(P)
    for i in range(m):
        a,b,c,d=[np.array(P[(i+k)%m][:2],float) for k in(-1,0,1,2)]
        if P[i][2]:a=2*b-c
        if P[(i+1)%m][2]:d=2*c-b
        for t in np.arange(n)/n:O.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    return np.array(O)
def sdf(Q,P):
    """signed distance to a closed outline, negative inside. Q: (...,2)"""
    d=np.full(Q.shape[:-1],1e9);s=np.ones(Q.shape[:-1]);
    for i in range(len(P)):
        a,b=P[i],P[i-1];e=b-a;w=Q-a;t=np.clip((w@e)/max(e@e,1e-12),0,1)[...,None];r=w-e*t;d=np.minimum(d,(r**2).sum(-1));c1=Q[...,1]>=a[1];c2=Q[...,1]<b[1];c3=e[0]*w[...,1]>e[1]*w[...,0];s=np.where((c1&c2&c3)|(~c1&~c2&~c3),-s,s)
    return s*np.sqrt(d)
def sym(R):return R+[(-x,*r) for x,*r in R[::-1] if abs(x)>1e-6]
HEAD=smooth(sym([(0,.44),(.13,.47),(.27,.60),(.47,1.0,1),(.60,.62),(.60,.28),(.66,.02),(.55,-.20),(.36,-.42),(.20,-.68),(.10,-.82),(0,-.86)]))
EAR=smooth([(.36,.60),(.455,.84,1),(.53,.58),(.52,.44),(.44,.50)])
EYE=smooth([(.13,-.045,1),(.25,.06),(.38,.115),(.52,.17,1),(.42,.03),(.29,-.03)])
LID=smooth([(.10,.02,1),(.22,.145),(.38,.215),(.58,.26,1),(.40,.17),(.24,.085)])
FLAME=smooth([(0,.40,1),(.055,.27),(.045,.16),(0,.10),(-.045,.16),(-.055,.27)])
FL2=smooth([(.13,.37,1),(.155,.27),(.125,.19),(.085,.17),(.09,.27)])
CH1=smooth([(.58,-.045,1),(.44,-.085),(.32,-.165,1),(.45,-.145)])
CH2=smooth([(.52,-.185,1),(.40,-.215),(.28,-.285,1),(.39,-.275)])
CH3=smooth([(.42,-.32,1),(.33,-.345),(.24,-.40,1),(.33,-.395)])
NOSE=smooth([(-.075,-.655),(0,-.635),(.075,-.655),(.045,-.725),(0,-.75),(-.045,-.725)])
MOUTH=smooth([(0,-.775,1),(.10,-.73),(.21,-.60,1),(.115,-.695),(0,-.735)])
PETAL=smooth([(0,.10,1),(.24,.38),(.30,.70),(.17,.96),(0,.84,1),(-.17,.96),(-.30,.70),(-.24,.38)])
class Art:
    def __init__(s,n,px,good,H,LB,seed):
        """n: picture size, px: texels per (body-scaled) mm, H: height above the hem in body-scaled metres"""
        s.n,s.px,s.good,s.H,s.LB=n,px,good,H,LB;s.rg=np.random.RandomState(seed);s.ys,s.xs=np.nonzero(good);s.sl=LB>=4
    def up(s,y,x):
        """direction 'away from the hem' in the picture"""
        g=[]
        for dy,dx in((0,1),(1,0)):
            v=[]
            for k in(24,14,8):
                a,b=(y-dy*k,x-dx*k),(y+dy*k,x+dx*k)
                if min(*a,*b)<0 or max(*a,*b)>=s.n:continue
                q=s.H[b]-s.H[a]
                if np.isfinite(q) and s.LB[a]==s.LB[b]:v.append(q/(2*k));break
            if not v:return None
            g.append(v[0])
        g=np.array(g);l=np.linalg.norm(g);return None if l<1e-9 else g/l
    def scatter(s,dens,size,gap,tries,tilt,lim,A=None,over=0.,inside=.85):
        A=np.zeros((0,3)) if A is None else A;L=[];own=np.zeros((0,3))
        for i in s.rg.randint(len(s.ys),size=tries):
            y,x=int(s.ys[i]),int(s.xs[i]);h=float(s.H[y,x]);t=dens(h,bool(s.sl[y,x]))
            if s.rg.rand()>t:continue
            r=size(t,s.rg)*s.px
            if len(A) and (np.hypot(A[:,0]-x,A[:,1]-y)<A[:,2]*(1-over)+r).any():continue
            if len(own) and (np.hypot(own[:,0]-x,own[:,1]-y)<own[:,2]+r+gap*s.px*(1+3*(1-t))).any():continue
            a=np.arange(12)*math.pi/6;X=np.round(x+inside*r*np.cos(a)).astype(int);Y=np.round(y+inside*r*np.sin(a)).astype(int)
            if X.min()<0 or Y.min()<0 or X.max()>=s.n or Y.max()>=s.n or not (s.good[Y,X]&(s.LB[Y,X]==s.LB[y,x])).all():continue
            u=s.up(y,x)
            if u is None:continue
            own=np.vstack([own,(x,y,r)]);L.append((y,x,r,math.atan2(u[0],u[1])+s.rg.uniform(-tilt,tilt)))
            if len(L)>=lim:break
        return L,own
    def frame(s,y,x,r,a,reach):
        R=int(r*reach)+2;y0,y1,x0,x1=max(0,y-R),min(s.n,y+R+1),max(0,x-R),min(s.n,x+R+1);Y,X=np.mgrid[y0:y1,x0:x1];dx,dy=(X-x)/r,(Y-y)/r;return (slice(y0,y1),slice(x0,x1)),np.stack([dx*math.cos(a)-dy*math.sin(a),dx*math.sin(a)+dy*math.cos(a)],-1)
    def put(s,w,sd,row,e,bl=0.,line=1.):
        """fill inside an outline; the last texel darkens towards the row's second colour, which smooths the edge"""
        k=(sd<0)&s.ok_;s.mi[w][k]=row;b=np.clip(1+sd/(1.3*e),0,1)*line;s.bl[w][k]=np.maximum(b,bl)[k] if np.ndim(bl) else np.maximum(b,bl)[k]
    def fox(s,y,x,r,a,rows):
        wh,rd,pk,gd=rows;r=r/.95;w,Q=s.frame(y,x,r,a,1.2);Q=Q+np.array([0,.06]);s.ok_=s.good[w]&(s.LB[w]==s.LB[y,x]);e=1/r;A=Q.copy();A[...,0]=abs(A[...,0]);h=sdf(Q,HEAD);out=max(.030,1.5*e);s.put(w,h-out,wh,e,1.);sh=np.clip(.05+.16*np.clip(1+h/.16,0,1)**2,0,.3);s.put(w,h,wh,e,sh);s.hx[w][(h<0)&s.ok_]=np.clip(-h[(h<0)&s.ok_]/.05,0,1)*.35
        for P,row in((EAR,rd),(LID,rd),(FLAME,rd),(FL2,gd),(CH1,rd),(CH2,rd),(CH3,rd),(MOUTH,rd)):s.put(w,np.maximum(sdf(Q if P is FLAME else A,P),h+.01),row,e,0.,.55)
        s.put(w,sdf(A,EYE),wh,e,1.);s.put(w,sdf(Q,NOSE),wh,e,1.)
        for px_,py_,q in((.235,-.50,.017),(.30,-.44,.015),(0,.055,.026)):s.put(w,np.hypot(A[...,0]-px_,A[...,1]-py_)-max(q,.7*e),gd if py_>0 else wh,e,0. if py_>0 else .9,.4)
    def blossom(s,y,x,r,a,rows):
        wh,rd,pk,gd=rows;w,Q=s.frame(y,x,r,a,1.2);s.ok_=s.good[w]&(s.LB[w]==s.LB[y,x]);e=1/r;R=np.hypot(Q[...,0],Q[...,1]);th=np.arctan2(Q[...,0],Q[...,1]);k=np.round(th/(2*math.pi/5));t2=th-k*2*math.pi/5;L=np.stack([R*np.sin(t2),R*np.cos(t2)],-1);d=sdf(L,PETAL);s.put(w,d-max(.05,1.2*e),pk,e,1.);s.put(w,d,pk,e,np.clip(.62*np.exp(-(R/.30)**2)+.10*(1-R),0,1),.9);s.hx[w][(d<0)&s.ok_]=np.clip(-d[(d<0)&s.ok_]/.08,0,1)*.3
        if r>7:
            st=np.minimum(np.where((R>.12)&(R<.42),abs(L[...,0])-.55*max(e,.018),9),np.hypot(L[...,0],L[...,1]-.44)-max(.045,.8*e));s.put(w,st,gd,e,0.,.2);s.put(w,R-.11,gd,e,0.,.5)
    def petal(s,y,x,r,a,rows):
        wh,rd,pk,gd=rows;w,Q=s.frame(y,x,r,a,1.3);s.ok_=s.good[w]&(s.LB[w]==s.LB[y,x]);e=1/r;d=sdf(Q*.62*np.array([1.05,1])+np.array([0,.52]),PETAL)/.62;s.put(w,d,pk,e,np.clip(.35-.35*(Q[...,1]+.6),0,.5),.8)
    def paint(s,mi,rows,blur):
        s.mi=mi.copy();s.bl=np.zeros((s.n,s.n),np.float32);s.hx=np.zeros((s.n,s.n),np.float32);H=np.nan_to_num(s.H,nan=9.)
        # colour rising from the hem like mist
        q=max(1,s.n//512);no=blur(s.rg.rand(s.n//q,s.n//q),15*s.px/q);no=(no-no.mean())/no.std();no=np.kron(no,np.ones((q,q)));top=np.where(s.sl,.15,.25)*(1+.20*np.clip(no,-2,2));t=np.clip(1-(H-.012)/top,0,1);fade=np.float32(np.clip(t**1.55*.96,0,1))
        f=lambda b,sl:max(0,1-b/(.19 if sl else .31))**1.15
        F,A=s.scatter(lambda h,sl:f(h-.05,sl) if h>.035 else .0,lambda t,g:(24+26*g.rand()**1.3*(.3+.7*t)),5,60000,.38,40)
        fb=lambda h,sl:max(0,1-h/(.24 if sl else .40))**1.1;B,B2=s.scatter(fb,lambda t,g:9+9*g.rand()*(.3+.7*t),4,60000,3.14,140,A,.22,.7)
        AB=np.vstack([A,B2]);P,_=s.scatter(lambda h,sl:max(0,1-h/(.30 if sl else .52))**.9*.8,lambda t,g:3.6+2.8*g.rand(),13,60000,3.14,260,AB,0.,.9)
        for l,fn in((P,s.petal),(B,s.blossom),(F,s.fox)):
            for m in l:fn(*m,rows)
        return fade,s.mi,s.bl,s.hx,f"foxes {len(F)} blossoms {len(B)} petals {len(P)}"
