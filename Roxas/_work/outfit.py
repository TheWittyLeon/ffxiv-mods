"""Roxas: everything the shared texture kit (Alt Wardrobe/_texkit) needs to know"""
import numpy as np,os
PATH=os.path.dirname(os.path.abspath(__file__))
from params import P as PAR
NAME="Roxas v8";TAG="rx";TITLE="Roxas v0.8 (test)";VERSION="0.8.0"
PC={"Roxas Jacket":("jack",4096,"top"),"Roxas Top":("top",2048,"top"),"Roxas Trousers":("pants",4096,"legs"),"Roxas Wristband":("wrist",512,"x"),"Roxas Rings":("ring",256,"x"),"Roxas Shoes":("shoes",2048,"boots")}
UNDER={"Roxas Top under jacket":"Roxas Top"};STRAIGHT=(("pants","miqote"),("pants","lalafell"));INNER=("rx_white2","fx_lining");NOTURN=True;PATTERN=();PATSMOOTH=0;SLEEVES={};CHUNK=.45;DENS={};MARGIN=5;NORMSIZE=4096;AOMIN={}
HIDE=dict(jack=["Roxas Top"],top=["Roxas Jacket"],pants=["Roxas Jacket","Roxas Top","Roxas Shoes"],wrist=[],ring=[],shoes=["Roxas Trousers"])
# colour A, colour B, roughness, metal, tile, tile size mm, tile strength, dye of A, dye of B
SF=dict(rx_white=((.790,.745,.590),(.60,.565,.445),.74,0,21,10,.55,1,1),rx_white2=((.66,.62,.49),(.52,.49,.385),.78,0,1,4.5,.35,1,1),rx_red=((.430,.0125,.0110),(.115,.0035,.0035),.74,0,21,7,.6,2,2),
 rx_blk=((.0140,.0140,.0165),(.040,.040,.045),.78,0,21,7,.5,0,0),rx_chk=((.76,.74,.64),(.60,.585,.50),.70,0,21,7,.4,0,0),
 fx_black=((.0125,.0125,.0150),(.034,.034,.040),.82,0,30,7,.5,1,1),rx_grey=((.205,.205,.225),(.085,.085,.095),.86,0,21,6,.6,2,2),rx_lin=((.215,.220,.235),(.110,.112,.120),.86,0,1,4,.7,2,2),rx_ztape=((.0150,.0150,.0180),(.05,.05,.055),.80,0,21,5,.5,0,0),rx_pipe=((.42,.42,.45),(.17,.17,.19),.45,.35,0,9,0,0,0),
 rx_dark=((.0560,.0530,.0400),(.140,.132,.104),.86,0,41,9,.7,1,1),rx_dark2=((.0560,.0530,.0400),(.140,.132,.104),.86,0,41,9,.7,1,1),fx_trouser=((.590,.545,.470),(.290,.260,.215),.86,0,41,9,.7,2,2),fx_band=((.610,.565,.490),(.250,.220,.180),.86,0,41,9,.7,2,2),fx_lining=((.40,.365,.31),(.30,.27,.23),.88,0,41,9,.5,2,2),
 rx_silver=((.70,.70,.72),(.24,.24,.26),.28,.85,0,9,0,0,0),
 rx_shoe=((.0155,.0150,.0165),(.105,.098,.094),.60,0,37,11,.4,1,1),rx_shoeg=((.044,.048,.065),(.022,.024,.035),.66,0,37,9,.45,0,0),rx_sole=((.47,.485,.525),(.115,.120,.135),.66,0,51,12,.5,0,0),rx_sole2=((.20,.21,.23),(.08,.08,.08),.75,0,51,12,.5,0,0))
OVER={("top","rx_blk"):dict(dye=1,dyeb=1),("shoes","rx_red"):dict(th=(.60,.12,.10),rough=.60,tile=21,mm=6),("ring","rx_blk"):dict(rough=.30,tile=0,st=0),("ring","rx_chk"):dict(rough=.30,tile=0,st=0)}
STITCH=dict(jack=[("rx_blk",2.6,3.2,2,.7)],top=[("groove",.7),("seams",3,3,2,.7),("rx_blk",2.4,3,2,.7),("rx_grey",2.2,3,2,.6)],pants=[("groove",1.0),("seams",3.4,3.8,2.2,1.0),("fx_band",3.2,4.2,2.6,1.6),("fx_band",7.6,4.2,2.6,1.6)],shoes=[("rx_red",2.6,3,1.8,.7)])
LUMPS=dict(ring=0,wrist=.05)
def lin(x,f,m,wd,dash=None,s=None):
    """a drawn line where the field f (metres) is 0; dash = (length, period) in metres along s"""
    r=np.where(m,np.clip((wd/2-np.abs(f))*1000*x.px+.5,0,1),0)
    return (r if dash is None else r*(np.mod(s,dash[1])<dash[0])).astype(np.float32)
def near(x,C,m,closed=False):
    """signed distance (metres) of every pixel in m to a seam line of the wearer's left half, and the length along it"""
    C=np.array(C,float);C=np.vstack([C,C[:1]]) if closed else C;l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))];n=160;s=np.linspace(0,l[-1],n);D=np.stack([np.interp(s,l,C[:,i]) for i in range(3)],1).astype(np.float32);T=np.gradient(D,axis=0);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9)
    sg=np.where(x.P[m][:,:1]<0,-1.,1.)*np.array([1.,0,0])+np.array([0,1.,1.]);P=(x.P[m]*sg).astype(np.float32);N=x.N[m]*sg;i=np.empty(len(P),np.int64);D2=(D**2).sum(1)
    for a in range(0,len(P),200000):i[a:a+200000]=(D2-2*P[a:a+200000]@D.T).argmin(1)      # nearest point first, then the exact spot on the two pieces beside it
    best=np.full(len(P),9.);S_=np.zeros(len(P));V_=np.zeros((len(P),3))
    for j in(np.maximum(i-1,0),np.minimum(i,n-2)):
        A=D[j];B=D[j+1]-A;t=np.clip(((P-A)*B).sum(1)/np.maximum((B*B).sum(1),1e-14),0,1);v=P-A-B*t[:,None];d=np.linalg.norm(v,axis=1);k=d<best;best[k]=d[k];S_[k]=(s[j]+t*(s[1]-s[0]))[k];V_[k]=v[k]
    b=np.cross(N,T[i]);f=np.full(x.H.shape,9.,np.float32);q=np.zeros(x.H.shape,np.float32);f[m]=best*np.where((V_*b).sum(1)<0,-1,1);q[m]=S_;return f,q
def paint(x):
    K,px=x.K,x.px;P=x.P;X,Y,Z=P[...,0],P[...,1],P[...,2];p=PAR[x.who];mm=.001*K
    if x.key in("jack","top"):
        a=x.blur1(x.rg.rand(x.n,x.n),.5,7*K*px,0);b=x.blur1(x.rg.rand(x.n,x.n),.5,7*K*px,1);yn=(a-a.mean())/a.std()+(b-b.mean())/b.std();x.BL=np.clip(.10+.03*yn+.04*x.noise(20),0,.45);x.stitch_colour=.75
        c=x.is_("rx_chk");x.BL=np.where(c,np.clip(.06+.03*x.noise(6),0,.3),x.BL)
    if x.key=="jack":
        CV=np.load(PATH+f"/tex/curves_{x.who}.npz");w=x.is_("rx_white");G=np.zeros_like(x.H);S=np.zeros_like(x.H);ST=(3.4*mm,5.6*mm);W_=.95*mm;up_=lambda f,Zc:f
        def two(f,s,mk,a,b_=None):
            nonlocal S
            for q in((a,) if b_ is None else (a,b_)):S=np.maximum(S,lin(x,np.abs(f)-q*mm,mk,W_,ST,s))
        f,s=near(x,CV["hem"],w&(Z<CV["hem"][:,2].max()+.03*K));two(f,s,w,6.0,10.0);G=np.maximum(G,.6*lin(x,np.abs(f)-13*mm,w,1.0*mm))
        f,s=near(x,CV["pocket"],w&(Y<.02*K));ps_=s;zl=CV["pocket"];sd=np.sign(np.median(f[w&(np.abs(f)<.02*K)&(Z<np.interp(np.abs(X),np.sort(zl[:,0]),zl[np.argsort(zl[:,0]),2])-.004*K)]));f=f*sd
        k=w&(Y<.02*K)&(ps_>.3*mm)&(ps_<ps_.max()-.3*mm);G=np.maximum(G,lin(x,f+.6*mm,k,1.8*mm));S=np.maximum(S,np.maximum(lin(x,f-5.2*mm,k,W_,ST,s),lin(x,f-9.4*mm,k,W_,ST,s)));x.AO*=np.where(k&(f<0),1-.42*np.exp(f/(4.5*mm)),1)
        f,_=near(x,CV["pocket_side"],w);G=np.maximum(G,.8*lin(x,f,w&(np.abs(near(x,CV["pocket_side"],w)[1])>0),1.2*mm))
        x.H-=.9*x.blur(G,.8);x.AO*=1-.42*x.blur(G,.9);x.H+=.42*x.blur(S,.7);x.BL=np.clip(np.maximum(x.BL,np.maximum(S*.85,x.blur(G,.7)*.9)),0,1)
        c=x.is_("rx_red");dd=np.sort(np.stack([np.abs(near(x,q,c)[0])[c] for q in CV["ribs"]]),0)[:2];q=np.ones_like(x.H);q[c]=dd[0]/np.maximum(dd[0]+dd[1],1e-6)*2;gr=np.where(c,np.clip(1-q/.45,0,1)**1.3,0);x.BL=np.where(c,np.clip(.06+.74*gr+.03*x.noise(3),0,.95),x.BL);x.AO*=1-.25*gr;x.H+=np.where(c,.20*np.cos(np.pi*q*5)*(1-gr)-.5*gr,0)
        c=x.is_("rx_pipe");f,s=near(x,CV["edge"],c);t=c&(np.abs(f)<.02*K);x.BL=np.where(c,np.where(t,np.clip(.35+.55*np.cos(2*np.pi*s/(3.0*mm)),0,.9),.15),x.BL);x.H+=np.where(t,.35*np.cos(2*np.pi*s/(3.0*mm)),0)
    if x.key=="top":
        g=x.is_("rx_grey");an=np.arctan2(X*.75,-Y);r=np.where(g,np.cos(an*(150 if x.who=="miqote" else 104)),0);x.H+=1.25*r;x.AO*=1-.36*np.clip(-r,0,1);x.BL=np.where(g,np.clip(.42-.42*r,0,.95),x.BL)      # ribbed hem
        m=x.is_("fx_black");tx,ty,tz=p["tip"];az=p["arm"];AX=np.abs(X);G=np.zeros_like(x.H);S=np.zeros_like(x.H);ST=(3.4*mm,5.6*mm)      # back yoke, shoulder and sleeve seams
        bk=m&(Y>ty)&(AX<tx*1.04);f=Z-(az+.050*K+.020*K*(AX/tx)**2);k=bk&(Z<tz);G=np.maximum(G,lin(x,f,k,2.0*mm));S=np.maximum(S,np.maximum(lin(x,f+3.6*mm,k,1.0*mm,ST,X),lin(x,f+7.4*mm,k,1.0*mm,ST,X)))
        f=Y-(ty+.004*K);k=m&(Z>az+.115*K)&(AX<tx*1.0);G=np.maximum(G,lin(x,f,k,1.8*mm));S=np.maximum(S,lin(x,f-3.4*mm,k,1.0*mm,ST,X))
        f=AX-(tx*1.02-.10*np.clip(tz-Z,0,.14*K));k=m&(Z>az+.012*K);G=np.maximum(G,lin(x,f,k,2.0*mm));S=np.maximum(S,lin(x,f+3.6*mm,k,1.0*mm,ST,Z))
        x.H-=1.0*x.blur(G,.8);x.AO*=1-.45*x.blur(G,1.0);x.H+=.5*x.blur(S,.7);x.BL=np.clip(np.maximum(x.BL+.25*x.blur(G,1.5),S*.95),0,1)
        g=x.is_("rx_lin");x.BL=np.where(g,np.clip(.25+.10*x.noise(1.2),0,.8),x.BL);x.BL=np.where(x.is_("rx_pipe"),.12,x.BL)
    if x.key=="pants":
        x.stitch_colour=.9;x.BL=np.clip(.10+.035*x.noise(1.1)+.05*x.noise(18),0,.45);m=x.is_("rx_dark","rx_dark2");fr=m&(x.N[...,1]<0);w0=p["waist"];AX=np.abs(X);G=np.zeros_like(x.H);S=np.zeros_like(x.H);ST=(3.8*mm,6.4*mm)
        def seam(f,mk,s):
            nonlocal G,S
            G=np.maximum(G,lin(x,f,mk,1.8*mm));S=np.maximum(S,np.maximum(lin(x,f-3.2*mm,mk,1.3*mm,ST,s),lin(x,f-7.0*mm,mk,1.3*mm,ST,s)))
        zc=w0-.185*K;fx=.030*K*np.sqrt(np.clip(1-np.clip((zc+.03*K-Z)/(.030*K),0,1)**2,0,1));k=fr&(Z>zc)&(Z<w0);S=np.maximum(S,np.maximum(lin(x,X-fx,k,1.4*mm,ST,Z),lin(x,X-fx+5*mm,k&(Z>zc+.004*K),1.4*mm,ST,Z)));x.H+=np.where(k&(X>0)&(X<fx),.45,0);G=np.maximum(G,lin(x,X,fr&(Z>zc-.004*K),1.6*mm));x.AO*=np.where(k&(X>fx),1-.30*np.exp(-(X-fx)/(5*mm)),1)
        xs=np.max(AX[m&(np.abs(Z-(w0-.09*K))<.02*K)]);pz=np.clip((w0-.030*K-Z)/(.135*K),0,1.4);f=(AX-(xs-.082*K))-.070*K*pz**1.35;seam(-f,fr&(Z<w0-.02*K)&(Z>w0-.19*K),Z);x.AO*=np.where(fr&(f>0)&(Z>w0-.19*K),1-.38*np.exp(-f/(6*mm)),1)
        x.H-=1.0*x.blur(G,.8);x.AO*=1-.40*x.blur(G,1.0);x.H+=.45*x.blur(S,.7);x.BL=np.clip(np.maximum(x.BL,S*.9),0,1)
        CV=np.load(PATH+f"/tex/curves_{x.who}.npz");l=x.is_("fx_trouser");f,_=near(x,CV["panel"],m|l,True);x.AO*=np.where(m|l,1-.30*np.exp(-np.abs(f)/(7*mm))*np.where(m,1,.5),1)      # soft shadow at the edge of the leg panels
        x.BL=np.where(x.is_("fx_trouser"),np.clip(x.BL+.10*(1-x.AO),0,1),x.BL)
    if x.key=="shoes":
        x.stitch_colour=.7;l=x.is_("rx_shoe");s=np.clip(.55*x.noise(.9)+.95*x.noise(5)-1.15,0,1);x.BL=np.clip(.10+.05*x.noise(8)+np.where(l,.14*s,0),0,.6);x.H-=np.where(l,.08*np.clip(1-np.abs(x.noise(3.4))*4.5,0,1),0);o=x.is_("rx_sole","rx_sole2");x.BL=np.where(o,np.clip(.12+.05*x.noise(6)+.16*x.ss(.02,-.005,Z/K)+1.5*np.clip(.78-x.AO,0,1),0,.95),x.BL)
    if x.key=="wrist":x.BL=np.clip(.08+.04*x.noise(4),0,.3)
    if x.key=="ring":x.BL=x.BL*0+.04
    g=x.is_("rx_silver")
    if g.any():x.BL=np.where(g,np.clip(.10+.05*x.noise(3),0,.6),x.BL);x.R+=np.where(g,.04*x.noise(2),0)
E_,A_="e6209","a0181"
TEX=[("jack",E_,"top","_jacket"),("top",E_,"top","_inner"),("pants",E_,"dwn",""),("shoes",E_,"sho",""),("wrist",A_,"wrs",""),("ring",A_,"ril","")]
ALT=[("top",E_,"top","_inner0",lambda r:dict(dye=0,dyeb=0))]      # under the jacket the top stays black, both dyes belong to the jacket
EXPORT=[("jack","Roxas Jacket"),("topu","Roxas Top under jacket"),("top","Roxas Top"),("pants","Roxas Trousers"),("shoes","Roxas Shoes"),("wrist","Roxas Wristband"),("ring","Roxas Rings")];SHOES="shoes"
def jobs(mm,skin,heel):return {(E_,"top","_jacket"):[mm(E_,"top","_jacket","jack"),mm(E_,"top","_inner0","topu")]+skin("top"),(E_,"top","_inner"):[mm(E_,"top","_inner","top")]+skin("top"),(E_,"dwn",""):[mm(E_,"dwn","","pants")]+skin("dwn"),(E_,"sho",""):[mm(E_,"sho","","shoes",heel)]+skin("sho"),(A_,"wrs",""):[mm(A_,"wrs","","wrist")],(A_,"ril",""):[mm(A_,"ril","","ring")]}
def pieces(eqdp,eqp):
    T=eqdp("Body",6209,12)+[eqp("Body",6209,0x3F01)]
    return [("Cream jacket (default)","Body: Neon Street Blouson. Short cream jacket with the ribbed red collar over the black zip top. Dye 1 = cream parts, dye 2 = red collar. The checkers, zip trim, black sleeve hems and the top keep their colours.",E_,"top","_jacket",["top_rx_jacket","top_rx_inner","top_rx_inner0"],T),
     ("Black zip top only","Body: Neon Street Blouson. The high-collar zip top without the jacket. Dye 1 = top, dye 2 = grey hem.",E_,"top","_inner",["top_rx_inner"],T),
     ("Two-tone trousers","Legs: Neon Street Cargo Trousers. Dye 1 = dark upper part, dye 2 = light leg panels.",E_,"dwn","",["dwn_rx"],eqdp("Legs",6209,192)+[eqp("Legs",6209,0x61<<16)]),
     ("Shoes","Feet: Neon Street Shoes. Dye 1 = black parts, dye 2 = red straps.",E_,"sho","",["sho_rx"],eqdp("Feet",6209,768)+[eqp("Feet",6209,0x01<<32)]),
     ("Checker wristband","Wrists: Bangles of the First Light. Left wrist only. No dyes on this item.",A_,"wrs","",["wrs_rx"],eqdp("Wrists",181,48)),
     ("Black and white rings","Left ring slot: Ring of the First Light. No dyes on this item.",A_,"ril","",["ril_rx"],eqdp("LFinger",181,768))]
DESC="Short cream jacket with a ribbed red collar, checker strips and big pockets, black zip top with an open collar and a star on the zipper, olive grey trousers with light leg panels, chunky shoes with red straps, checker wristband and two rings. Inspired by Roxas. All models and textures made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2. Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nEquip the Neon Street Blouson, Neon Street Cargo Trousers, Neon Street Shoes, Bangles of the First Light, and the Ring of the First Light in the left ring slot. Best worn as a full set, because the skin hidden under each piece was removed. Turn the jacket off in the options."
def groups(o):return [{"Name":"Jacket","Description":"With or without the cream jacket.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":o[:2]},{"Name":"Pieces","Description":"Turn the other pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":15,"Options":o[2:]}]
