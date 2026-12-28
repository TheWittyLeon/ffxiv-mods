"""Edward Elric: everything the shared texture kit (Alt Wardrobe/_texkit) needs to know"""
import numpy as np
NAME="Edward v5";TAG="ed";TITLE="Edward Elric v0.7 (test)";VERSION="0.7.0";EXTRA={"pantsl":"pants"}      # the leather version of the trousers
PC={"Edward Coat":("coat",4096,"top"),"Edward Jacket":("jack",2048,"top"),"Edward Top":("top",1024,"top"),"Edward Trousers":("pants",2048,"legs"),"Edward Belt":("belt",1024,"x"),"Edward Gloves":("glove",1024,"glove"),"Edward Boots":("boots",2048,"boots")}
UNDER={"Edward Jacket under coat":"Edward Jacket","Edward Top under coat":"Edward Top"};INNER=("ed_red2","ed_lin","fx_lining");PATTERN=();PATSMOOTH=0;SLEEVES={};CHUNK=.45;DENS={};MARGIN=5;NORMSIZE=4096;AOMIN=dict(glove=1.);STRAIGHT={("pants","miqote")}
HIDE=dict(coat=["Edward Jacket","Edward Top"],jack=["Edward Coat","Edward Top"],top=["Edward Coat","Edward Jacket"],pants=["Edward Coat","Edward Jacket","Edward Top","Edward Boots"],belt=["Edward Coat","Edward Jacket","Edward Top"],glove=["Edward Coat","Edward Jacket","Edward Top"],boots=["Edward Coat","Edward Trousers"])
# colour A, colour B, roughness, metal, tile, tile size mm, tile strength, dye of A, dye of B
SF=dict(ed_red=((.325,.0072,.0105),(.0095,.0085,.0105),.86,0,41,17,.85,1,0),ed_red2=((.180,.0045,.0072),(.25,.008,.012),.78,0,21,13,.7,1,1),
 ed_jack=((.0190,.0190,.0235),(.045,.045,.052),.80,0,21,14,.9,2,2),ed_lin=((.030,.030,.036),(.05,.05,.058),.62,0,21,10,.4,2,2),ed_white=((.79,.785,.76),(.58,.57,.55),.62,0,1,4.5,.35,0,0),
 fx_black=((.0125,.0130,.0165),(.030,.030,.036),.88,0,30,7,.4,2,2),fx_lining=((.010,.010,.012),(.02,.02,.022),.85,0,30,7,.3,2,2),fx_band=((.0135,.0140,.0175),(.034,.034,.040),.85,0,30,5,.5,2,2),
 fx_trouser=((.0140,.0140,.0165),(.030,.030,.036),.94,0,41,13,.75,1,1),ed_belt=((.098,.040,.016),(.27,.135,.062),.48,0,37,12,.5,2,2),ed_silver=((.70,.70,.72),(.26,.26,.28),.30,.85,0,9,0,0,0),
 ed_glove=((.79,.78,.76),(.56,.55,.53),.70,0,42,11,.5,1,1),ed_boot=((.0135,.0128,.0130),(.075,.066,.060),.58,0,37,15,.55,1,1),ed_strap=((.0175,.0165,.0165),(.085,.075,.068),.55,0,37,12,.5,1,1),ed_sole=((.33,.0120,.0105),(.15,.012,.010),.62,0,51,12,.6,2,2),ed_sole2=((.02,.02,.022),(.04,.04,.04),.7,0,51,12,.6,0,0))
P_=dict(col=(.0145,.0140,.0150),th=(.050,.046,.045),rough=.42,tile=37,mm=13,st=.40,dye=1,dyeb=1)
OVER={("pants","fx_band"):P_,("belt","fx_trouser"):P_,("pants","fx_lining"):dict(dye=1,dyeb=1),("pantsl","fx_lining"):dict(dye=1,dyeb=1)}
L_=dict(col=(.0145,.0140,.0150),th=(.036,.034,.033),rough=.64,tile=37,mm=13,st=.45,dye=1,dyeb=1)      # satin leather: softer than v0.1 (.42)
OVER.update({("pantsl","fx_trouser"):L_,("pantsl","fx_band"):L_})
STITCH=dict(coat=[("groove",.8),("ed_red",9,4.4,2.8,1.0),("ed_red",15,4.4,2.8,.7)],jack=[("groove",.7),("seams",3,3,2,.7),("ed_jack",7,3,2.0,.7)],top=[("groove",.6)],pants=[("groove",.9),("seams",3.2,3.6,2.2,.9),("fx_band",3,3.6,2.2,.8)],belt=[("ed_belt",3,3.6,2.2,.9)],boots=[("ed_boot",4,3.4,2,1.0),("ed_strap",2.6,3.2,2,.8)])
STITCH["pantsl"]=STITCH["pants"]
LUMPS=dict(coat=.14,glove=.06)
EMB=dict(miqote=(1.186,.262),lalafell=(.527,.138))      # middle height and size of the emblem
def leather(x,m,wear,z0=None,tone=.06):
    """worn leather: fine creases, rubbed lighter spots, uneven shine"""
    K=x.K;a=x.noise(10);s=np.clip(.55*x.noise(.9)+.95*x.noise(5)-1.15,0,1);cr=np.clip(1-np.abs(x.noise(3.2)+.35*x.noise(1.2))*4.5,0,1);w=wear*(s if z0 is None else s*z0);x.BL=np.where(m,np.clip(+.10+tone*a+.75*w,0,.8),x.BL);x.R+=np.where(m,.05*np.clip(a,-1.5,1.5)+.16*w,0);x.H-=np.where(m,.10*cr,0)
def paint(x):
    K,px=x.K,x.px
    if x.key=="coat":
        x.stitch_colour=0;m=x.is_("ed_red")&(x.CO==x.main);zc,sz=EMB[x.who];P=x.P;b=m&(P[...,1]>0)&(x.N[...,1]>.25)&(np.abs(P[...,0])<sz*.55)&(np.abs(P[...,2]-zc)<sz*.52);assert b.sum()>1000
        import emblem;w=1600;I=emblem.ink(w);u=(.5-P[...,0][b]/sz)*w-.5;v=(.5-(P[...,2][b]-zc)/sz)*w-.5;u0=np.clip(np.floor(u).astype(int),0,w-2);v0=np.clip(np.floor(v).astype(int),0,w-2);fu,fv=np.clip(u-u0,0,1),np.clip(v-v0,0,1);e=I[v0,u0]*(1-fu)*(1-fv)+I[v0,u0+1]*fu*(1-fv)+I[v0+1,u0]*(1-fu)*fv+I[v0+1,u0+1]*fu*fv
        E=np.zeros((x.n,x.n),np.float32);E[b]=e;x.BL=np.maximum(x.BL,E);x.H+=.22*x.blur(E,max(.6,.4*K*px));x.R-=.10*E;x.msg=f"emblem {int((E>.5).sum())} px"
        x.R+=np.where(x.is_("ed_red"),.02*x.noise(24),0);l=x.is_("ed_red2");x.BL=np.where(l,np.clip(.12+.06*x.noise(24),0,.5),x.BL)
    if x.key in("jack","top"):
        a=x.blur1(x.rg.rand(x.n,x.n),.5,7*K*px,0);b=x.blur1(x.rg.rand(x.n,x.n),.5,7*K*px,1);yn=(a-a.mean())/a.std()+(b-b.mean())/b.std();x.BL=np.clip(.12+.045*yn,0,.5);w=x.is_("ed_white");x.BL=np.where(w,np.clip(.06+.04*x.noise(4),0,.3),x.BL)
    if x.key=="pants":x.BL=np.clip(.14+.035*x.noise(9),0,.4)      # matte wool
    if x.key=="pantsl":leather(x,x.is_("fx_trouser","fx_band"),.05,None,.014)
    if x.key=="belt":leather(x,x.is_("ed_belt"),.9)
    if x.key=="boots":
        z=x.P[...,2]/K;leather(x,x.is_("ed_boot"),1.,.45+.75*x.ss(.14,.03,z));leather(x,x.is_("ed_strap"),.8);s=x.is_("ed_sole");x.BL=np.where(s,np.clip(.15+.15*x.noise(4)+.45*x.ss(.02,-.005,z),0,.8),x.BL)
    if x.key=="glove":x.BL=np.clip(.10+.05*x.noise(8),0,.4);x.H+=.06*x.noise(2.5)
    g=x.is_("ed_silver")
    if g.any():x.BL=np.where(g,np.clip(.16+.13*x.noise(2),0,.6),x.BL);x.R+=np.where(g,.05*x.noise(2),0)
E_="e6141"
TEX=[("coat",E_,"top","_coat"),("jack",E_,"top","_jacket"),("top",E_,"top","_inner"),("pants",E_,"dwn",""),("pantsl",E_,"dwn","_leather"),("belt",E_,"dwn","_belt"),("glove",E_,"glv",""),("boots",E_,"sho","")];ALT=[]
EXPORT=[("coat","Edward Coat"),("jacku","Edward Jacket under coat"),("jack","Edward Jacket"),("topu","Edward Top under coat"),("top","Edward Top"),("pants","Edward Trousers"),("belt","Edward Belt"),("glove","Edward Gloves"),("boots","Edward Boots")];SHOES="boots"
def jobs(mm,skin,heel):return {(E_,"top","_coat"):[mm(E_,"top","_coat","coat"),mm(E_,"top","_jacket","jacku"),mm(E_,"top","_inner","topu")]+skin("top"),(E_,"top","_jacket"):[mm(E_,"top","_jacket","jack"),mm(E_,"top","_inner","top")]+skin("top"),(E_,"dwn","_l"):[mm(E_,"dwn","_leather","pants"),mm(E_,"dwn","_belt","belt")]+skin("dwn"),(E_,"dwn","_w"):[mm(E_,"dwn","","pants"),mm(E_,"dwn","_belt","belt")]+skin("dwn"),(E_,"glv",""):[mm(E_,"glv","","glove")],(E_,"sho",""):[mm(E_,"sho","","boots",heel)]+skin("sho")}
def pieces(eqdp,eqp):
    T=eqdp("Body",6141,12)+[eqp("Body",6141,0x3F01)]
    return [("Red coat (default)","Body: Appointed Jacket. Red hooded coat with the black emblem on the back, over the short black jacket. Dye 1 = coat, dye 2 = jacket and top. The emblem and the white edging keep their colours.",E_,"top","_coat",["top_ed_coat","top_ed_jacket","top_ed_inner"],T),
     ("Black jacket only","Body: Appointed Jacket. The short black jacket without the coat. Dye 2 = jacket and top.",E_,"top","_jacket",["top_ed_jacket","top_ed_inner"],T),
     ("Leather (default)","Legs: Appointed Slacks. Black leather trousers with a soft satin sheen, and the belt. Dye 1 = trousers, dye 2 = belt.",E_,"dwn","_l",["dwn_ed_leather","dwn_ed_belt"],eqdp("Legs",6141,192)+[eqp("Legs",6141,0x61<<16)]),
     ("Wool","Legs: Appointed Slacks. Matte black wool trousers, and the belt. Dye 1 = trousers, dye 2 = belt.",E_,"dwn","_w",["dwn_ed","dwn_ed_belt"],eqdp("Legs",6141,192)+[eqp("Legs",6141,0x61<<16)]),
     ("White gloves","Hands: Appointed Gloves. Dye 1 = gloves.",E_,"glv","",["glv_ed"],eqdp("Hands",6141,48)+[eqp("Hands",6141,0x01<<24)]),
     ("Boots","Feet: Appointed Shoes. Dye 1 = leather, dye 2 = red soles.",E_,"sho","",["sho_ed"],eqdp("Feet",6141,768)+[eqp("Feet",6141,0x01<<32)])]
DESC="Red hooded coat with a winged cross and snake emblem, short black jacket with white edging, black trousers in leather or wool, brown belt with a watch chain, white gloves and boots with thick red soles. Inspired by Edward Elric. All models, textures and the emblem made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2. Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nEquip the Appointed Jacket, Appointed Gloves, Appointed Slacks and Appointed Shoes. Best worn as a full set, because the skin hidden under each piece was removed. Turn the coat off and pick leather or wool trousers in the options."
def groups(o):return [{"Name":"Coat","Description":"With or without the red coat.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":o[:2]},{"Name":"Trousers","Description":"Leather or wool.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":o[2:4]},{"Name":"Pieces","Description":"Turn the other pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":3,"Options":o[4:]}]
