"""own drawing: heavy cartoon skull, upper half only, white where 1. Box is 1.18 wide : 1 high, teeth at the bottom edge"""
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
ASPECT=1.18
def ink(h=1600):
    s=2;H=h*s;W=int(H*ASPECT);I=Image.new("L",(W,H),0);d=ImageDraw.Draw(I);p=lambda L:[(x*W,y*H) for x,y in L];m=lambda L:[(1-x,y) for x,y in L]
    def smooth(L):
        P=np.array(L);n=len(P);o=[]
        for i in range(n):
            a,b,c,e=P[i-1],P[i],P[(i+1)%n],P[(i+2)%n]
            for t in np.linspace(0,1,24,endpoint=False):o.append(tuple(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-e)*t*t+(3*b-a-3*c+e)*t**3)))
        return o
    L=[(.50,.02),(.69,.045),(.86,.145),(.965,.32),(.975,.50),(.930,.62),(.895,.72),(.82,.775),(.765,.80),(.750,.88)];d.polygon(p(smooth(L+m(L[:0:-1]))),fill=255);d.polygon(p([(.252,.76),(.748,.76),(.742,.93),(.258,.93)]),fill=255)
    for i,x in enumerate(np.linspace(.290,.710,7)):      # short jagged teeth
        w=.036;b=(.985,.965,.99,.97,.985,.96,.98)[i];d.polygon(p([(x-w,.89),(x+w,.89),(x+w*.72,b-.012),(x+w*.15,b),(x-w*.78,b-.020)]),fill=255)
    for x in np.linspace(.290,.710,7)[:-1]+.031:d.polygon(p([(x-.004,.835),(x+.004,.835),(x+.010,1.),(x-.010,1.)]),fill=0)
    # half closed angry eyes under heavy, flat, slanted brows
    E=[(.450,.600),(.420,.632),(.375,.650),(.320,.655),(.265,.642),(.215,.608),(.180,.555),(.162,.480),(.300,.512)]
    for e in(E,m(E)):d.polygon(p(e),fill=0)
    for f in(lambda q:q,m):d.line(p(f([(.150,.400),(.300,.430),(.420,.490),(.462,.535)])),fill=0,width=int(.013*W),joint="curve")      # brow crease
    for f in(lambda q:q,m):d.polygon(p(f([(.489,.560),(.452,.715),(.468,.745),(.489,.700)])),fill=0)      # narrow nose
    for q in([(.905,.215),(.850,.250),(.872,.275),(.815,.305),(.885,.290),(.868,.262),(.925,.240)],[(.975,.410),(.925,.405),(.910,.430),(.870,.425),(.915,.450),(.935,.425),(.98,.435)],[(.62,.02),(.606,.085),(.628,.110),(.612,.165),(.644,.105),(.626,.082),(.64,.02)],[(.060,.270),(.115,.290),(.105,.315),(.155,.330),(.100,.330),(.085,.300),(.045,.295)]):d.polygon(p(q),fill=0)
    for f in(lambda q:q,m):d.line(p(f([(.215,.735),(.262,.720),(.292,.760)])),fill=0,width=int(.012*W),joint="curve")      # cheek line
    return np.array(I.filter(ImageFilter.GaussianBlur(2)).resize((W//s,H//s),Image.LANCZOS)).astype(np.float32)/255
if __name__=="__main__":import sys;Image.fromarray(np.uint8(ink(600)*255)).save(sys.argv[1])
