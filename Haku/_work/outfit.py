"""Haku: everything the shared texture kit (Alt Wardrobe/_texkit) needs to know"""
import numpy as np
from params import P as PAR
NAME="Haku v7";TAG="hk";TITLE="Haku v0.6 (test)";VERSION="0.6.0"
PC={"Haku Top":("top",4096,"top"),"Haku Under":("under",1024,"x"),"Haku Sash":("sash",2048,"x"),"Haku Trousers":("pants",4096,"legs"),"Haku Sandals":("shoes",2048,"boots")}
UNDER={};INNER=("hk_white2","fx_lining");NOTURN=True;PATTERN=();PATSMOOTH=0;SLEEVES={};SLEEVESEAM=True;FRONTONE=("top",);CHUNK=.45;DENS={};MARGIN=5;NORMSIZE=4096;AOMIN=dict(under=.75,sash=.55);STRAIGHT={("pants","miqote"),("pants","lalafell")}
HIDE=dict(top=["Haku Sash"],under=["Haku Top","Haku Sash"],sash=[],pants=["Haku Top","Haku Sash","Haku Sandals"],shoes=["Haku Trousers"])
BLUE,BLUE2=(.0980,.2900,.5150),(.0560,.1780,.3500);DEEP,DEEP2=(.0200,.0620,.3000),(.0120,.0380,.1900)
# colour A, colour B, roughness, metal, tile, tile size mm, tile strength, dye of A, dye of B
SF=dict(hk_white=((.840,.805,.725),(.640,.605,.530),.84,0,17,13,.45,1,1),hk_white_s=((.840,.805,.725),(.640,.605,.530),.84,0,17,13,.45,1,1),hk_white2=((.780,.745,.665),(.590,.560,.490),.84,0,17,13,.40,1,1),
 fx_black=(DEEP,DEEP2,.86,0,21,8,.6,0,0),
 hk_sash=((.1330,.1180,.2700),(.0700,.0620,.1550),.60,0,60,9,.6,2,2),
 fx_trouser=(BLUE,BLUE2,.88,0,17,12,.40,1,1),fx_band=((.0800,.2500,.4600),BLUE2,.88,0,17,12,.40,1,1),fx_lining=((.0440,.2150,.4600),(.030,.150,.340),.88,0,21,8,.4,1,1),
 hk_strap=((.270,.175,.095),(.150,.095,.050),.80,0,41,7,.5,1,1),hk_sole=((.600,.450,.245),(.330,.215,.095),.80,0,11,8,.3,0,0),hk_sole2=((.300,.205,.115),(.170,.110,.060),.82,0,51,12,.5,0,0))
OVER={("under","fx_lining"):dict(dye=0,dyeb=0,col=(.0160,.0500,.2500),th=(.0100,.0320,.1600))}
STITCH=dict(pants=[("groove",.8),("seams",3.2,3.8,2.4,.8),("fx_band",3.2,3.8,2.4,.8)],shoes=[("hk_strap",1.8,2.8,1.8,.6)])
LUMPS=dict(shoes=.08)
def slub(x,a=.10):
    """uneven yarn, like washed linen: fine streaks both ways"""
    K,px=x.K,x.px;yn=0
    for ax in(0,1):s=x.blur1(x.rg.rand(x.n,x.n),.55,9*K*px,ax);yn=yn+(s-s.mean())/s.std()
    x.H+=.045*yn;return np.clip(a+.035*yn+.05*x.noise(22),0,.5)
def paint(x):
    K,px=x.K,x.px;P=x.P;X,Y,Z=P[...,0],P[...,1],P[...,2];p=PAR[x.who];mm=.001*K
    if x.key in("top","under"):x.BL=slub(x);x.stitch_colour=.80
    if x.key=="top":      # closing seam: from the collar on the wearer's right down to the sash
        zf,zs=p["haori"]["neck"]["zf"],p["sash"][1];t=np.clip((zf-Z)/(zf-zs),0,1);cx=-(.040+.012*np.sin(np.pi*np.clip(t,0,1))+.006*t)*K**.75;k=(x.N[...,1]<.2)&(Y<0)&(Z>zs-.01*K)&(np.abs(X)<.12*K)&x.is_("hk_white");d=(X-cx)*1000*px
        g=np.where(k,np.clip(1.3-np.abs(d),0,1),0);x.H-=1.1*x.blur(g,.8);x.AO*=1-.40*x.blur(g,1.1);x.H+=np.where(k&(d>0)&(d<26*px*K),.35,0);x.BL=np.clip(x.BL+.35*x.blur(g,1.0),0,1)
    if x.key=="pants":x.BL=slub(x,.12);x.stitch_colour=.85
    if x.key=="sash":x.BL=np.clip(slub(x,.10)+.05*x.noise(5),0,.5)
    if x.key=="shoes":
        x.stitch_colour=.7;x.BL=np.clip(.12+.07*x.noise(3),0,.5);t=x.is_("hk_sole");tp=t&(x.N[...,2]>.6);sd=t&~tp      # woven rush: rows of reeds over straight warp threads
        k=.80 if K<1 else 1.;rw=4.2*mm*k/K*K**.55;cl=9.0*mm*k/K*K**.55;v=X/rw;r=np.floor(v);f=v-r;u=Y/cl+.5*np.mod(r,2);c=np.floor(u);g=u-c;rs=np.mod(np.sin(r*12.9898+c*78.233)*43758.5453,1)
        body=np.sqrt(np.clip(1-(2*f-1)**2,0,1));bow=np.sin(np.pi*np.clip(g,0,1))**.45;h=body*(.35+.65*bow);w=x.ss(.35,0,h);fib=np.sin(2*np.pi*(f*5+.35*np.sin(Y/(.012*K)+rs*9)))*.5+.5
        x.H+=np.where(tp,.62*h+.05*fib,0);x.AO*=np.where(tp,1-.42*w,1);x.BL=np.where(tp,np.clip(.06+.34*rs**1.5+.14*fib+.45*w,0,1),x.BL)
        q=np.sin(2*np.pi*Z/(2.6*mm));x.H+=np.where(sd,.25*q,0);x.BL=np.where(sd,np.clip(.22-.22*q+.05*x.noise(2),0,.7),x.BL)
        s=x.is_("hk_strap");x.H+=np.where(s,.05*x.noise(1.2),0)
E_="e6173"
TEX=[("top",E_,"top",""),("under",E_,"top","_under"),("sash",E_,"top","_sash"),("pants",E_,"dwn",""),("shoes",E_,"sho","")]
ALT=[]
EXPORT=[("top","Haku Top"),("under","Haku Under"),("sash","Haku Sash"),("pants","Haku Trousers"),("shoes","Haku Sandals")];SHOES="shoes"
def jobs(mm,skin,heel):return {(E_,"top",""):[mm(E_,"top","","top"),mm(E_,"top","_under","under"),mm(E_,"top","_sash","sash")]+skin("top"),(E_,"dwn",""):[mm(E_,"dwn","","pants")]+skin("dwn"),(E_,"sho",""):[mm(E_,"sho","","shoes",heel)]+skin("sho")}
def pieces(eqdp,eqp):
    return [("White top and sash","Body: Island Resort Shirt. White tunic with a loose collar and open shoulders over a deep blue shirt, purple sash tied over it. Dye 1 = white top, dye 2 = sash. The blue at the shoulders keeps its colour.",E_,"top","",["top_hk","top_hk_under","top_hk_sash"],eqdp("Body",6173,12)+[eqp("Body",6173,0x3F01)]),
     ("Gathered trousers","Legs: Island Resort Slacks. Blue trousers gathered below the knee. Dye 1 = trousers. Dye 2 does nothing.",E_,"dwn","",["dwn_hk"],eqdp("Legs",6173,192)+[eqp("Legs",6173,0x61<<16)]),
     ("Straw sandals","Feet: Island Resort Loop Sandals. Woven straw sandals. Dye 1 = straps. Dye 2 does nothing.",E_,"sho","",["sho_hk"],eqdp("Feet",6173,768)+[eqp("Feet",6173,0x01<<32)])]
DESC="White linen tunic with open shoulders and side slits over a deep blue shirt, a tied purple sash, full sky blue trousers gathered below the knee and flat straw sandals. Inspired by Haku. All models and textures made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2. Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nEquip the Island Resort Shirt, Island Resort Slacks and Island Resort Loop Sandals. Best worn as a full set, because the skin hidden under each piece was removed."
def groups(o):return [{"Name":"Pieces","Description":"Turn the pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":7,"Options":o}]
