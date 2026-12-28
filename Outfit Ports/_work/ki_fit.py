import sys,os;sys.path.insert(0,os.getcwd())
from fit import *
from outdb import *
SRC="kiryu/c0101e0809_dwn.db";g=load(SRC,[1,2,3]);P0=g["P"]
Ys=np.linspace(0,1.12,1121)
def curve(pts,s=.02):
    x,y=zip(*pts);v=np.interp(Ys,x,y);n=int(s*3000);k=np.exp(-((np.arange(-n,n+1)*.001)/s)**2);k/=k.sum()
    pad=np.r_[v[0]-(v[1]-v[0])*np.arange(n,0,-1),v,v[-1]+(v[-1]-v[-2])*np.arange(1,n+1)];return np.convolve(pad,k,"valid")
g_y=curve([(0,0),(.055,.024),(.09,.040),(.15,.066),(.30,.118),(.40,.150),(.52,.190),(.60,.215),(.70,.250),(.80,.284),(.86,.307),(.92,.348),(1.0,.411),(1.076,.4585),(1.12,.486)])
E=[(.055,.060,.130,-.058,.034,.043,.094,-.057,.002),(.15,.060,.130,-.058,.034,.043,.094,-.057,.002),(.30,.048,.144,-.068,.034,.032,.104,-.062,.014),(.40,.035,.157,-.083,.050,.032,.105,-.063,.024),
(.52,.034,.146,-.061,.073,.026,.110,-.060,.037),(.60,.029,.143,-.048,.090,.021,.114,-.058,.044),(.70,.023,.158,-.058,.100,.015,.120,-.063,.054),(.80,.012,.172,-.069,.114,.010,.126,-.068,.063),
(.86,0,.175,-.086,.122,0,.127,-.071,.068),(.92,0,.170,-.101,.125,0,.127,-.089,.074),(1.0,0,.160,-.111,.121,0,.120,-.090,.093),(1.076,0,.138,-.082,.126,0,.108,-.0705,.091)]
C=[curve([(e[0],e[i]) for e in E],.03) for i in range(1,9)]
def warp(P):
    y=P[:,1];c=[np.interp(y,Ys,x) for x in C];s=np.where(P[:,0]>=0,1,-1);x=np.abs(P[:,0])
    X=c[4]+(x-c[0])*(c[5]-c[4])/(c[1]-c[0]);Z=c[6]+(P[:,2]-c[2])*(c[7]-c[6])/(c[3]-c[2])
    X=np.where(x<1e-5,0,np.maximum(X,0));Yt=np.interp(y,Ys,g_y);r=np.clip((Yt-.35)/.09,0,1);r=r*r*(3-2*r)
    return np.c_[s*X,Yt-.024*r*np.clip((Z+.07)/.16,-.1,1.1),Z]
P=warp(P0)
body=join(load("body/flux_c1201e0000_dwn.db",[0,1]),load("body/flux_c1201e0000_top.db",[1]));T=Surf(body["P"],body["F"],body["N"])
Pw=P;P=unpenetrate(P,T,.0022,sig=.014,rounds=16,maxd=.02)
# the pants replace the leg skin, so only the smooth part of the push matters: neighbouring layers (pocket, flap, belt) move together
P=Pw+spatial_smooth(P0,P-Pw,.03)
d,_,_=Surf(*[load("body/flux_c1201e0000_top.db",[1])[k] for k in("P","F","N")]).sdist(P[P[:,1]>.41]);print("  waist vs torso skin: inside %.1f%% worst mm %.2f"%((d<0).mean()*100,d.min()*1000))
N=renormal(P0,P,g["F"],g["N"])
os.makedirs("kiryu/out",exist_ok=True);idx={x:i for i,x in enumerate(g["K"])}
for v in("flux","ivcs"):
    for code in("c1101","c1201"):
        B=join(load(f"body/{v}_{code}e0000_dwn.db",[0,1]),load(f"body/{v}_{code}e0000_sho.db"),load(f"body/{v}_{code}e0000_top.db",[1]))
        W=[None]*len(P);cx=B["P"][B["F"]].mean(1)[:,0]
        for sg in(1,-1):
            m=np.where(P[:,0]*sg>=(0 if sg>0 else 1e-9))[0];b=dict(B);b["F"]=B["F"][cx*sg>=-1e-6]
            for i,w in zip(m,body_weights(P[m],b)):W[i]=w
        # toes never move the hem
        W=[{(("j_asi_d_l" if k.endswith("_l") else "j_asi_d_r") if (k.startswith("iv_asi") or k.startswith("j_asi_e")) else k):0 for k in d}|{} if False else d for d in W]
        fx=[]
        for d in W:
            o={}
            for k,w in d.items():
                if k.startswith("iv_asi") or k.startswith("j_asi_e"):k="j_asi_d"+k[-2:]
                o[k]=o.get(k,0)+w
            fx.append(o)
        W=smooth_weights(P,fx,g["F"],4)
        print(v,code,"bones",sorted({b for d in W for b in d}))
        assemble(SRC,f"kiryu/out/{v}_{code}e0809_dwn.db",[dict(src=SRC,mesh=m,material=f"/mt_c0101e0809_dwn_{s}.mtrl",P={x:P[i] for x,i in idx.items()},N={x:N[i] for x,i in idx.items()},W={x:W[i] for x,i in idx.items()}) for m,s in((1,"b"),(2,"c"),(3,"d"))])
