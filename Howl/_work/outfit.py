"""Howl: everything the shared texture kit (Alt Wardrobe/_texkit) needs to know"""
import numpy as np,os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from params import P as PAR
NAME="Howl v5";TAG="hw";TITLE="Howl v0.4 (test)";VERSION="0.4.0"
PC={"Howl Coat":("coat",4096,"cape"),"Howl Shirt":("shirt",2048,"top"),"Howl Trousers":("pants",2048,"legs"),"Howl Shoes":("shoes",1024,"boots"),"Howl Socks":("socks",512,"x"),"Howl Pendant":("pend",512,"x"),"Howl Earrings":("ear",512,"x")}
UNDER={"Howl Shirt under coat":"Howl Shirt"};INNER=("hw_red","hw_shirt2","fx_lining");PATTERN=("hw_coat",);PATSMOOTH=0;SLEEVESEAM=True;SLEEVES={};CHUNK=.55;DENS={};MARGIN=5;NORMSIZE=4096
AOMIN=dict(shirt=.86)      # no grey smudges on the white shirt next to the coat
HIDE=dict(coat=["Howl Shirt"],shirt=["Howl Coat"],pants=["Howl Coat","Howl Shirt"],shoes=["Howl Trousers"],socks=["Howl Trousers"],pend=["Howl Coat","Howl Shirt"],ear=[])
# colour A, colour B, roughness, metal, tile, tile size mm, tile strength, dye of A, dye of B
PINK=(.575,.160,.205);BLUE=(.150,.200,.275)
SF=dict(hw_coat=(PINK,BLUE,.84,0,21,13,.95,1,2),hw_pink=(PINK,(.40,.09,.15),.84,0,21,13,.95,1,1),hw_red=((.21,.008,.018),(.40,.022,.040),.34,0,11,10,.35,0,0),hw_gold=((.83,.53,.16),(.42,.22,.05),.33,.75,1,7,.55,0,0),hw_cuff=((.80,.52,.17),(.42,.22,.05),.36,.60,1,7,.5,0,0),hw_silver=((.70,.70,.72),(.26,.26,.28),.28,.85,0,9,0,0,0),
 hw_shirt=((.80,.785,.76),(.62,.60,.57),.88,0,31,10,.85,1,1),hw_shirt2=((.72,.70,.675),(.58,.56,.53),.88,0,31,10,.85,1,1),hw_button=((.80,.77,.70),(.6,.57,.5),.25,0,0,9,0,0,0),
 fx_trouser=((.0150,.0155,.0190),(.036,.037,.044),.80,0,41,14,.7,1,1),fx_lining=((.011,.0115,.014),(.02,.02,.024),.8,0,31,10,.3,1,1),fx_band=((.0135,.0140,.0172),(.036,.037,.044),.78,0,41,14,.6,1,1),
 hw_shoe=((.0140,.0125,.0130),(.070,.062,.058),.36,0,37,15,.35,1,1),hw_sole=((.010,.009,.009),(.03,.026,.024),.65,0,51,10,.6,0,0),fx_sock=((.050,.050,.062),(.02,.02,.026),.92,0,30,6,.4,1,1),hw_gem=((.004,.050,.36),(.10,.52,.95),.05,0,0,9,0,0,0))
OVER={("pend","hw_gold"):dict(tile=0,st=0,rough=.24,metal=.85),("pend","hw_silver"):dict(tile=0,st=0),("ear","hw_gold"):dict(tile=0,st=0,rough=.24,metal=.85)}
STITCH=dict(coat=[("hw_cuff",3,3.6,2.2,.8)],shirt=[("groove",.7),("seams",3.2,3.2,2.0,.7),("hw_shirt",5,3.2,2.0,.8)],pants=[("groove",.8),("seams",3.4,3.6,2.2,.8),("fx_trouser",15,3.8,2.4,.9),("fx_band",3,3.6,2.2,.8)],shoes=[("hw_shoe",3,3.2,1.9,.9)])
LUMPS=dict(pend=0,ear=0,socks=.05,coat=.12)
def paint(x):
    K,px=x.K,x.px
    if x.key in("shirt","coat"):      # upper arm: no baked shadow of layers that move apart when the arm moves
        t_=.214 if x.who=="miqote" else .110;X_=np.abs(x.P[...,0]);z_=1.335 if x.who=="miqote" else .592;w_=x.ss(t_*.88,t_*1.05,X_)*x.ss(t_*2.1,t_*1.7,X_)*x.ss(z_-.09*K,z_-.02*K,x.P[...,2]);w_=np.where(x.is_("hw_pink") if x.key=="coat" else x.is_("hw_shirt"),w_,0);x.AO=x.AO*(1+1.4*w_)
    if x.key=="coat":
        x.stitch_colour=0;m=x.is_("hw_coat");u,v=x.pat[...,0].astype(np.float64),x.pat[...,1].astype(np.float64);DW,DH=(.112,.215) if x.who=="miqote" else (.072,.130);cell=1000/np.hypot(1/DW,1/DH)      # mm from line to line
        c=(np.floor(u)+np.floor(v))%2;f=lambda a:np.abs(a-np.round(a))*cell;du,dv=f(u),f(v);d=np.minimum(du,dv);x.BL=np.where(m,np.clip(.5+(c-.5)*2*.5*np.clip(d*px/.8,0,1),0,1),x.BL)
        d=np.where(m,d,99)/K;x.H-=.42*np.exp(-(d/.8)**2);x.AO*=1-.22*np.exp(-(d/1.1)**2)      # patches are sewn together
        for a,b in((du,v),(dv,u)):
            l=np.exp(-((a/K-2.6)/.42)**2);da=(np.abs(b)*cell/K)%5.2;x.H+=np.where(m,l*x.ss(.4,1.0,da)*x.ss(5.2,4.6-.0,da)*.0+l*((da>.9)&(da<4.3))*.26,0)
        w=.5*x.noise(1.2)+.8*x.noise(26);x.R+=np.where(m,.02*w,0);r=x.is_("hw_red");x.BL=np.where(r,np.clip(.16+.09*x.noise(30),0,.6),x.BL);x.H*=np.where(r,.4,1)
        g=x.is_("hw_gold");x.BL=np.where(g,np.clip(.16+.10*x.noise(2.5),0,.6),x.BL);x.R+=np.where(g,.03*x.noise(3),0);p=x.is_("hw_pink");x.BL=np.where(p,np.clip(.05+.03*x.noise(20),0,.3),x.BL);q=x.is_("hw_cuff");x.BL=np.where(q,np.clip(.10+.05*x.noise(8),0,.4),x.BL)
    if x.key in("shirt","pants"):
        a=x.blur1(x.rg.rand(x.n,x.n),.5,7*K*px,0);b=x.blur1(x.rg.rand(x.n,x.n),.5,7*K*px,1);yn=(a-a.mean())/a.std()+(b-b.mean())/b.std();x.BL=np.clip((.10 if x.key=="shirt" else .14)+.035*yn,0,.5)
    if x.key=="pants":      # tailored: fly, slanted pockets, darts at the back
        P=x.P;X,Z=P[...,0],P[...,2];mm=.001*K;pp=PAR[x.who];w0=pp["waist"];m=x.is_("fx_trouser");fr=m&(x.N[...,1]<0);bk=m&(x.N[...,1]>=0);G=np.zeros_like(x.H);S=np.zeros_like(x.H);ST=(3.4*mm,5.6*mm)
        def lin(f,mk,w,s=None):
            v=np.where(mk,np.clip((w/2-np.abs(f))*1000*px+.5,0,1),0)
            return v if s is None else v*((s%ST[1])<ST[0])
        zc=w0-.165*K;fx=.026*K*np.sqrt(np.clip(1-np.clip((zc+.028*K-Z)/(.028*K),0,1)**2,0,1));k=fr&(Z>zc)&(Z<w0-.012*K);G=np.maximum(G,lin(X,fr&(Z>zc-.004*K),1.6*mm));S=np.maximum(S,lin(X-fx,k,1.2*mm,Z));x.H+=np.where(k&(X>0)&(X<fx),.40,0)
        AX=np.abs(X);xs=np.max(AX[m&(np.abs(Z-(w0-.09*K))<.02*K)]);pz=np.clip((w0-.022*K-Z)/(.130*K),0,1.4);f=AX-(xs-.060*K)-.044*K*pz;k=fr&(Z<w0-.016*K)&(Z>w0-.150*K);G=np.maximum(G,lin(f,k,2.0*mm));S=np.maximum(S,lin(f+3.6*mm,k,1.2*mm,Z));x.AO*=np.where(k&(f>0),1-.45*np.exp(-f/(6*mm)),1)
        k=bk&(Z<w0-.016*K)&(Z>w0-.085*K);G=np.maximum(G,lin(AX-.075*K,k,1.6*mm))
        x.H-=1.0*x.blur(G,.8);x.AO*=1-.45*x.blur(G,1.0);x.H+=.40*x.blur(S,.7);x.BL=np.clip(np.maximum(x.BL+.10*x.blur(G,1.4),S*.8),0,1)
    if x.key=="shirt":x.H+=.10*x.noise(3.5);x.BL=np.where(x.is_("hw_button"),.1,x.BL);x.stitch_colour=.55
    if x.key=="shoes":
        l=x.is_("hw_shoe");w=x.noise(9);s=np.clip(x.noise(1.0)*.6+x.noise(5)*.9-1.1,0,1);z=x.P[...,2]/K;x.BL=np.where(l,np.clip(.08+.05*w+.10*s*x.ss(.085,.02,z),0,.7),x.BL);x.R+=np.where(l,.10*np.clip(w,-1,1)*.4+.05*s,0);x.H+=np.where(l,.05*x.noise(2),0)
    if x.key=="socks":
        an=np.arctan2(np.abs(x.P[...,0])-np.median(np.abs(x.P[...,0][x.ok])),x.P[...,1]);rb=np.where(x.ok,np.cos(an*34),0);x.H+=.3*rb;x.BL=np.clip(.25-.25*rb,0,.6)
    if x.key in("pend","ear"):      # glass: dark and deep at the top, light gathers at the bottom
        g=x.is_("hw_gem")
        for c in np.unique(x.CO[g]):
            m=g&(x.CO==c);z=x.P[...,2][m];s=(z-z.min())/max(np.ptp(z),1e-9);nz=x.N[...,1][m];x.BL[m]=np.clip(.95*x.ss(.62,.02,s)*(.55+.45*x.ss(.4,-.8,nz))+.10*x.ss(.75,.95,s),0,1)
        x.AO=np.where(g,1.15,x.AO)
E_,A_="e6058","a0153"
TEX=[("coat",E_,"top","_coat"),("shirt",E_,"top","_shirt"),("pants",E_,"dwn",""),("shoes",E_,"sho",""),("socks",E_,"sho","_sock"),("pend",A_,"nek",""),("ear",A_,"ear","")]
ALT=[("shirt",E_,"top","_shirt0",lambda r:dict(dye=0,dyeb=0))]      # under the coat the shirt keeps its colour, both dyes belong to the coat
EXPORT=[("coat","Howl Coat"),("shirtu","Howl Shirt under coat"),("shirt","Howl Shirt"),("pants","Howl Trousers"),("shoes","Howl Shoes"),("socks","Howl Socks"),("pend","Howl Pendant"),("ear","Howl Earrings")];SHOES="shoes"
def jobs(mm,skin,heel):return {(E_,"top","_coat"):[mm(E_,"top","_coat","coat"),mm(E_,"top","_shirt0","shirtu")]+skin("top"),(E_,"top","_shirt"):[mm(E_,"top","_shirt","shirt")]+skin("top"),(E_,"dwn",""):[mm(E_,"dwn","","pants")]+skin("dwn"),(E_,"sho",""):[mm(E_,"sho","","shoes",heel),mm(E_,"sho","_sock","socks")]+skin("sho"),(A_,"nek",""):[mm(A_,"nek","","pend")],(A_,"ear",""):[mm(A_,"ear","","ear")]}
def pieces(eqdp,eqp):
    T=eqdp("Body",6058,12)+[eqp("Body",6058,0x3F01)]
    return [("Coat on the shoulders (default)","Body: Spring Shirt. Diamond coat worn over the shoulders with empty sleeves, over the white shirt. Dye 1 = pink, dye 2 = blue. The gold, the red lining and the shirt keep their own colours.",E_,"top","_coat",["top_hw_coat","top_hw_shirt","top_hw_shirt0"],T),
     ("Shirt only","Body: Spring Shirt. The white shirt without the coat. Dye 1 = shirt.",E_,"top","_shirt",["top_hw_shirt"],T),
     ("Trousers","Legs: Spring Bottoms. Dye 1 = trousers.",E_,"dwn","",["dwn_hw"],eqdp("Legs",6058,192)+[eqp("Legs",6058,0x61<<16)]),
     ("Shoes and socks","Feet: Spring Shoes. Dye 1 = leather and socks.",E_,"sho","",["sho_hw","sho_hw_sock"],eqdp("Feet",6058,768)+[eqp("Feet",6058,0x01<<32)]),
     ("Blue pendant","Neck: Enaretos Necklace. No dyes on this item.",A_,"nek","",["nek_hw"],eqdp("Neck",153,12)),
     ("Blue earrings","Ears: Enaretos Earrings. No dyes on this item.",A_,"ear","",["ear_hw"],eqdp("Ears",153,3))]
DESC="Pink and blue diamond coat worn over the shoulders, loose white shirt, slim dark trousers, black shoes, blue pendant and earrings. Inspired by Howl. All models and textures made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2. Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nEquip the Spring Shirt, Spring Bottoms, Spring Shoes, Enaretos Necklace and Enaretos Earrings. Best worn as a full set, because the skin hidden under each piece was removed. Turn the coat off in the options."
def groups(o):return [{"Name":"Coat","Description":"With or without the coat.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":o[:2]},{"Name":"Pieces","Description":"Turn the other pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":15,"Options":o[2:]}]
