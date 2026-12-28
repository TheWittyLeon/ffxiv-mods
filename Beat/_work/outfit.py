"""Beat: everything the shared texture kit (Alt Wardrobe/_texkit) needs to know"""
import numpy as np
from params import P as PAR
NAME="Beat v8";TAG="bt";TITLE="Beat v0.8 (test)";VERSION="0.8.0"
PC={"Beat Tank":("tank",4096,"top"),"Beat Shorts":("shorts",4096,"legs"),"Beat Chain":("chain",1024,"x"),"Beat Cuffs":("cuffs",1024,"x"),"Beat Necklace":("neck",1024,"x"),"Beat Hat":("hat",4096,"x"),"Beat Shoes":("shoes",4096,"boots")}
FRONTONE=("tank",);STRAIGHT={("shorts","miqote"),("shorts","lalafell")};UNDER={};INNER=("bt_lin","fx_lining");PATTERN=();PATSMOOTH=0;NOTURN=True;SLEEVES={"tank":False};CHUNK=.45;DENS={};MARGIN=5;NORMSIZE=4096;AOMIN=dict(hat=.80)
HIDE=dict(tank=["Beat Necklace","Beat Chain"],shorts=["Beat Tank","Beat Chain","Beat Shoes"],chain=["Beat Tank"],cuffs=[],neck=["Beat Hat"],hat=[],shoes=["Beat Shorts"])
# colour A, colour B, roughness, metal, tile, tile size mm, tile strength, dye of A, dye of B
SF=dict(bt_white=((.80,.795,.77),(.60,.595,.58),.72,0,1,4.5,.45,1,1),bt_red=((.47,.0130,.0170),(.24,.0070,.0090),.70,0,21,8,.5,2,2),bt_lin=((.70,.695,.67),(.55,.545,.53),.75,0,1,4.5,.35,1,1),
 fx_trouser=((.620,.480,.120),(.335,.235,.052),.86,0,41,9,.7,1,1),fx_band=((.590,.455,.112),(.335,.235,.052),.86,0,41,9,.7,1,1),fx_lining=((.410,.320,.085),(.30,.22,.05),.88,0,41,9,.5,1,1),bt_pend=((.0190,.0190,.0215),(.075,.075,.080),.34,.35,0,9,0,0,0),bt_sock=((.215,.220,.235),(.12,.122,.13),.88,0,21,5,.6,0,0),
 bt_black=((.0140,.0135,.0145),(.075,.068,.064),.55,0,37,10,.5,1,1),bt_hat=((.0135,.0135,.0160),(.660,.650,.600),.92,0,21,9,.8,1,0),bt_hat2=((.0185,.0185,.0215),(.660,.650,.600),.92,0,21,9,.8,1,0),
 bt_shoes=((.560,.0180,.0220),(.66,.12,.12),.50,0,37,12,.45,2,2),
 bt_silver=((.66,.67,.70),(.085,.085,.095),.28,.85,0,9,0,0,0),bt_bone=((.80,.79,.75),(.5,.49,.45),.5,0,0,9,0,0,0),
 bt_shoe=((.0150,.0145,.0160),(.47,.0130,.0170),.50,0,37,12,.45,1,2),bt_shoer=((.47,.0130,.0170),(.62,.10,.10),.52,0,37,12,.45,2,2),bt_sole=((.74,.74,.745),(.42,.42,.43),.62,0,51,12,.35,0,0),bt_lace=((.76,.755,.735),(.52,.515,.50),.80,0,21,5,.6,0,0))
OVER={}
STITCH=dict(tank=[("bt_red",2.4,2.6,1.8,.6)],shorts=[("groove",1.0),("seams",3.4,3.8,2.2,1.0),("fx_band",3,3.8,2.2,.9)],cuffs=[("bt_black",3,3.4,2,.8)],shoes=[])
LUMPS=dict(chain=0,neck=0,hat=.12)
def lin(x,f,m,wd,gap=None,dash=None,s=None):
    """a drawn line where the field f (metres) is 0; dash = (length, period) in metres along s"""
    d=np.abs(f);r=np.where(m,np.clip((wd/2-d)*1000*x.px+.5,0,1),0)
    if dash is not None:q=np.mod(s,dash[1]);r=r*((q<dash[0])*1.)
    return r.astype(np.float32)
def BND(p,who):return -.005 if who=='miqote' else -.004
def paint(x):
    K,px=x.K,x.px;P=x.P;X,Y,Z=P[...,0],P[...,1],P[...,2];p=PAR[x.who];mm=.001*K
    if x.key=="tank":
        x.stitch_colour=.35;a=x.blur1(x.rg.rand(x.n,x.n),.5,6*K*px,0);yn=(a-a.mean())/a.std();x.BL=np.clip(.10+.03*yn+.05*x.noise(22),0,.4);w=x.is_("bt_white","bt_lin");x.H+=np.where(w,.10*x.noise(14),0)
    if x.key=="shorts":
        x.stitch_colour=.9;x.BL=np.clip(.10+.035*x.noise(1.1)+.05*x.noise(18),0,.45);m=x.is_("fx_trouser");fr=m&(x.N[...,1]<0);bk=m&(x.N[...,1]>=0);w0=p["waist"];AX=np.abs(X);G=np.zeros_like(x.H);S=np.zeros_like(x.H);ST=(2.4*mm*1.6,4.0*mm*1.6)
        def seam(f,mk,s,both=False,raised=0):
            nonlocal G,S
            G=np.maximum(G,lin(x,f,mk,1.5*mm));S=np.maximum(S,lin(x,f-3.2*mm,mk,1.3*mm,dash=ST,s=s))
            if both:S=np.maximum(S,lin(x,f-7.0*mm,mk,1.3*mm,dash=ST,s=s))
        lo=w0-.205*K      # two pairs of double stitched lines at the front, a level seam across the front between them
        for c in(-.040*K,.040*K):
            k=fr&(Z>lo-.012*K);G=np.maximum(G,lin(x,X-c,k,1.7*mm));S=np.maximum(S,lin(x,X-c-3.4*mm,k,1.4*mm,dash=ST,s=Z));S=np.maximum(S,lin(x,X-c+3.4*mm,k,1.4*mm,dash=ST,s=Z))
        f=Z-(w0-.150*K);k=fr;G=np.maximum(G,lin(x,f,k,1.6*mm));S=np.maximum(S,lin(x,f+3.4*mm,k,1.4*mm,dash=ST,s=X))
        xs=np.max(AX[m&(np.abs(Z-(w0-.10*K))<.02*K)]);pz=np.clip((w0-.055*K-Z)/(.150*K),0,1.4);f=AX-(xs-.062*K)-.046*K*pz;k=fr&(Z<w0-.045*K)&(Z>w0-.205*K);G=np.maximum(G,lin(x,f,k,2.2*mm));S=np.maximum(S,np.maximum(lin(x,f+3.6*mm,k,1.4*mm,dash=ST,s=Z),lin(x,f+7.4*mm,k,1.4*mm,dash=ST,s=Z)));x.AO*=np.where(k&(f>0),1-.40*np.exp(-f/(7*mm)),1)      # side pockets
        x.H-=1.0*x.blur(G,.8);x.AO*=1-.35*x.blur(G,1.0);x.H+=.45*x.blur(S,.7);x.BL=np.clip(np.maximum(x.BL+.25*x.blur(G,1.6*K*px),S*.9),0,1)
        hem=p["leghem"] if "leghem" in p else Z[m].min();x.BL=np.clip(x.BL+np.where(x.is_("fx_band"),.06,0),0,1)
    if x.key=="cuffs":x.stitch_colour=.8;b=x.is_("bt_black");s=np.clip(.55*x.noise(.9)+.95*x.noise(5)-1.15,0,1);x.BL=np.where(b,np.clip(.10+.05*x.noise(8)+.5*s,0,.7),x.BL);x.H-=np.where(b,.10*np.clip(1-np.abs(x.noise(3.2))*4.5,0,1),0)
    if x.key=="neck":b=x.is_("bt_pend");x.BL=np.where(b,np.clip(.10+.10*x.noise(4),0,.5),x.BL)
    if x.key=="hat":
        x.stitch_colour=0;h=x.is_("bt_hat","bt_hat2");an=np.arctan2(X,-(Y-p["head"]["cy"]));rib=np.where(h,np.cos(an*(74 if x.who=="miqote" else 64)),0);top=x.is_("bt_hat2");x.H+=np.where(top,.75,.40)*rib;x.AO*=1-.16*np.clip(-rib,0,1)*h
        import skull;cy=p["head"]["cy"];zc=p["head"]["z0f"]+.02;D=np.stack([X,Y-cy,Z-zc],-1);out=(D*x.N).sum(-1)>0;a0=-.42      # turned to the wearer's right
        f=h&out;lo=np.arctan2(X,-(Y-cy))-a0;fm=f&(np.abs(lo)<.10);r_=np.hypot(X,Y-cy);r0=float(np.percentile(r_[fm],80))
        zz=np.linspace(Z[fm].min(),Z[fm].max(),50);rr=np.array([np.percentile(r_[fm&(np.abs(Z-q)<.003)],70) if (fm&(np.abs(Z-q)<.003)).sum()>4 else np.nan for q in zz]);ok=~np.isnan(rr);zz,rr=zz[ok],rr[ok];arc=np.r_[0,np.cumsum(np.hypot(np.diff(zz),np.diff(rr)))];vz=np.interp(Z,zz,arc);rz=np.interp(Z,zz,rr)
        V1=float(np.interp(p["head"]["top"]-(.004 if x.who=="miqote" else .010),zz,arc));v0=.003*K;sz=V1-v0;w=1600;I=skull.ink(w);wi=I.shape[1];sx=sz*skull.ASPECT*1.22;rm=np.maximum(rz,r0*.80);u=(lo*rm/sx+.5)*wi;q=(1-(vz-v0)/sz)*w;k=f&(np.abs(lo)<1.5)&(u>1)&(u<wi-2)&(q>1)&(q<w-2);E=np.zeros_like(x.H);ui=np.clip(u,0,wi-2).astype(int);qi=np.clip(q,0,w-2).astype(int);fu,fq=np.clip(u-ui,0,1),np.clip(q-qi,0,1)
        E[k]=(I[qi,ui]*(1-fu)*(1-fq)+I[qi,ui+1]*fu*(1-fq)+I[qi+1,ui]*(1-fu)*fq+I[qi+1,ui+1]*fu*fq)[k];x.BL=np.maximum(x.BL*0,E*(1.-.02+.006*rib-.05*np.clip(x.noise(14),0,1)));x.AO=x.AO*(1-E)+E*(1-.02*np.clip(-rib,0,1));x.H=x.H*(1-.88*E)+.8*x.blur(E.astype(np.float32),max(.6,.6*K*px));x.msg=f"skull {sz*1000:.0f} mm high, {sx*1000:.0f} wide, {int((E>.5).sum())} px"
    if x.key=="shoes":
        x.stitch_colour=0;l=x.is_("bt_shoe");sg=np.where(X>0,1,-1);xx=(X-sg*p["shoe"]["cx"])*sg;y0,y1=Y[l].min(),Y[l].max();L=y1-y0;ft=p["shoe"]["foot"];zt=ft[-1][1];u=(Y-y0)/L;W0=ft[1][4];h=np.clip(Z/zt,0,2)
        # red: toe, front half of the sides, tongue under the straps. Black: ankle and heel, a small patch on both sides of the toe, one slanted stripe per side
        ell=lambda cx_,cy_,a,b,e=2.:((np.abs((xx-cx_)/a)**e+np.abs((u-cy_)/b)**e)**(1/e)-1)*min(1,1)*a
        toe=(.215-.03*np.abs(xx/W0)**2-u)*L;hole=-ell(0,.300,.70*W0,.165,2.6);hole=np.where(Z>ft[2][1]*.72,hole,-1.);R_=toe
        lean=u+.10*(h-.5);front=np.where(Z<zt*1.02,(.655-lean)*L,-1.);patch=-(((np.abs(np.abs(xx)-.66*W0)/(.25*W0))**2.4+(np.abs(u-.275+.10*(np.abs(xx)/W0-.66))/.068)**2.4)**(1/2.4)-1)*.068*L;patch=np.where(Z>ft[0][1]*.9,patch,-1.);stripe=np.minimum((.026-np.abs(lean-.520))*L,np.abs(xx)-.50*W0);side=np.where(np.abs(xx)>.45*W0,1,-1);bands=np.maximum(.036-np.abs(lean-.475),.030-np.abs(lean-.625)*1.)*L;bands=np.where((Z<zt*1.02),bands,np.minimum(bands,(zt*1.02-Z)));bands=np.minimum(bands,(np.abs(xx)-.42*W0));W=np.where(l,np.minimum(front,np.minimum(-patch,-stripe)),-1.)
        ty=np.where(Z>zt*1.02,Z,9.);cz=p["shoe"]["top"];col_=np.minimum((.036+.10*np.clip((Z-zt)/K,0,1))*K-np.abs(xx),np.where((Y<BND(p,x.who))&(Z>zt*1.05),1.,-1.));tg=np.minimum((.62*W0-np.abs(xx)),np.minimum((u-(.075 if x.who=='miqote' else .060)-.10*(xx/W0)**2)*L,np.where((Y<BND(p,x.who)-.004*K),1.,-1.)));W=np.where(l,np.minimum(W,-tg),W)      # black tongue: shows between the three red straps
        E=np.where(l,np.clip(W*1000*px+.5,0,1),0);x.BL=np.where(l,E*(.97-.05*np.clip(x.noise(8),-1,1)),x.BL);x.H+=np.where(l,.8*x.blur(E.astype(np.float32),max(.6,.35*K*px)),0);x.AO*=np.where(l&(W<0)&(W>-.0040*K),.74,1)
        D=(3.0*mm*1.2,4.8*mm*1.2);S=lin(x,W-3.0*mm,l,1.3*mm,dash=D,s=np.where(np.abs(W-toe)<1e-6,xx,Z));G_=lin(x,toe,l&(np.abs(xx)<1.2*W0)&(patch<-.002*K),1.6*mm);S=np.maximum(S,lin(x,toe+3.4*mm,l&(patch<-.002*K),1.3*mm,dash=D,s=xx));x.H-=.9*x.blur(G_,.9);x.AO*=1-.35*x.blur(G_,1.2);x.H-=.35*x.blur(S,.8);x.BL=np.clip(x.BL-.55*S,0,1)
        lt=x.is_("bt_shoe","bt_shoer","bt_shoes");x.H-=np.where(lt,.08*np.clip(1-np.abs(x.noise(3.4)+.35*x.noise(1.2))*4.5,0,1),0);x.R+=np.where(lt,.05*np.clip(x.noise(9),-1.5,1.5),0)
        r=x.is_("bt_shoer","bt_shoes");x.BL=np.where(r,np.clip(.06+.05*x.noise(8),0,.4),x.BL);o=x.is_("bt_sole");x.BL=np.where(o,np.clip(.08+.04*x.noise(6)+.35*x.ss(.012,-.006,Z/K),0,.6),x.BL)
        q=x.is_("bt_sock");an=np.arctan2(xx,-Y);rb=np.cos(an*44);x.H+=np.where(q,.55*rb,0);x.BL=np.where(q,np.clip(.25-.25*rb,0,1),x.BL)
    g=x.is_("bt_silver")
    if g.any():x.BL=np.where(g,np.clip(.16+.13*x.noise(2)+.42*np.clip(-x.N[...,2],0,1)+.75*np.clip(.80-x.AO,0,1),0,.95),x.BL);x.R+=np.where(g,.05*x.noise(2),0)
E_,A_="e6038","a0103"
TEX=[("hat",E_,"met",""),("tank",E_,"top",""),("shorts",E_,"dwn",""),("chain",E_,"dwn","_chain"),("shoes",E_,"sho",""),("neck",A_,"nek",""),("cuffs",A_,"wrs","")];ALT=[]
EXPORT=[("tank","Beat Tank"),("shorts","Beat Shorts"),("chain","Beat Chain"),("cuffs","Beat Cuffs"),("neck","Beat Necklace"),("hat","Beat Hat"),("shoes","Beat Shoes")];SHOES="shoes"
def jobs(mm,skin,heel):return {(E_,"met",""):[mm(E_,"met","","hat")],(E_,"top",""):[mm(E_,"top","","tank")]+skin("top"),(E_,"dwn","_chain"):[mm(E_,"dwn","","shorts"),mm(E_,"dwn","_chain","chain")]+skin("dwn"),(E_,"dwn","_plain"):[mm(E_,"dwn","","shorts")]+skin("dwn"),(E_,"sho",""):[mm(E_,"sho","","shoes",heel)]+skin("sho"),(A_,"nek",""):[mm(A_,"nek","","neck")],(A_,"wrs",""):[mm(A_,"wrs","","cuffs")]}
def pieces(eqdp,eqp):
    L=eqdp("Legs",6038,192)+[eqp("Legs",6038,0x61<<16)]
    return [("Shorts with chain (default)","Legs: Cropped Wool Slops or Cropped Flannel Slops. Wide yellow khaki shorts with the heavy chain on the left hip. Dye 1 = shorts. The chain stays silver.",E_,"dwn","_chain",["dwn_bt","dwn_bt_chain"],L),
     ("Shorts without chain","Legs: Cropped Wool Slops or Cropped Flannel Slops. The shorts alone. Dye 1 = shorts.",E_,"dwn","_plain",["dwn_bt"],L),
     ("Skull hat","Head: Wool Knit Cap or Flannel Knit Cap. Dye 1 = knit. The white skull keeps its colour.",E_,"met","",["met_bt"],eqdp("Head",6038,3)),
     ("White tank","Body: Wool Suspenders or Flannel Suspenders. Dye 1 = tank, dye 2 = red shirt below.",E_,"top","",["top_bt"],eqdp("Body",6038,12)+[eqp("Body",6038,0x3F01)]),
     ("High shoes","Feet: Raptorskin Shoes or Pteroskin Shoes. Dye 1 = black leather, dye 2 = red parts. The sole stays white.",E_,"sho","",["sho_bt"],eqdp("Feet",6038,768)+[eqp("Feet",6038,0x01<<32)]),
     ("Skull necklace","Neck: Empyrean Necklace. No dyes on this item.",A_,"nek","",["nek_bt"],eqdp("Neck",103,12)),
     ("Studded wristband","Wrists: Empyrean Bracelet. One wide wristband on the left arm. No dyes on this item.",A_,"wrs","",["wrs_bt"],eqdp("Wrists",103,48))]
DESC="Slouchy black knit hat with a big pale skull, loose white tank over red, wide yellow khaki shorts with a heavy chain, big red and black high shoes on thick white soles, chain necklace with a black skull and a studded wristband. Inspired by Beat. All models, textures and the skull made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2. Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nEquip the Flannel Knit Cap, Flannel Suspenders, Cropped Flannel Slops, Pteroskin Shoes (two dyes each), Empyrean Necklace and Empyrean Bracelet. The Wool versions and the Raptorskin Shoes also work, with one dye or none. Best worn as a full set, because the skin hidden under each piece was removed."
def groups(o):return [{"Name":"Shorts","Description":"With or without the chain.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":o[:2]},{"Name":"Pieces","Description":"Turn the other pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":31,"Options":o[2:]}]
