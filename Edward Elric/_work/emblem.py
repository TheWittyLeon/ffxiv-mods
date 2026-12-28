"""our own drawing: a crowned, winged cross with a snake winding up it. ink(w) -> w x w picture, 1 = black"""
import numpy as np,math
from PIL import Image,ImageDraw,ImageFilter
R=4096
def ink(w):
    im=Image.new("L",(R,R),0);d=ImageDraw.Draw(im);S=lambda p:[(x*R,y*R) for x,y in p]
    poly=lambda p,f=255:d.polygon(S(p),fill=f)
    mir=lambda p:[(1-x,y) for x,y in p]
    def curve(P,n=160):      # smooth line through points
        P=np.array(P,float);Q=np.vstack([2*P[0]-P[1],P,2*P[-1]-P[-2]]);o=[]
        for i in range(len(P)-1):
            a,b,c,e=Q[i:i+4]
            for t in np.linspace(0,1,n//(len(P)-1),endpoint=False):o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-e)*t*t+(3*b-a-3*c+e)*t**3))
        return np.vstack([o,P[-1]])
    def brush(C,wd,f=255,extra=0.):
        T=np.gradient(C,axis=0);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9);N=np.stack([-T[:,1],T[:,0]],1);W=(np.asarray(wd)+extra)[:,None];poly(np.vstack([C+N*W,(C-N*W)[::-1]]).tolist(),f)
        for c,r in((C[0],W[0,0]),(C[-1],W[-1,0])):d.ellipse([(c[0]-r)*R,(c[1]-r)*R,(c[0]+r)*R,(c[1]+r)*R],fill=f)
    # wings: a curved arm with overlapping rows of round tipped feathers
    def feather(b,ang,L,w,bend):
        u=np.array([math.cos(ang),math.sin(ang)]);v=np.array([-u[1],u[0]]);t=np.linspace(0,1,50);C=b+np.outer(t*L,u)+np.outer(bend*t**2,v);W=w*np.clip(t/.25,0,1)**.5*(.72+.28*np.sin(t*math.pi*.8))*np.sqrt(np.clip((1-t)/.16,0,1))
        T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);N=np.stack([-T[:,1],T[:,0]],1)
        for g,f in((.0052,0),(0,255)):
            q=np.vstack([C+N*(W+g)[:,None],(C-N*(W+g)[:,None])[::-1]]).tolist();poly(q,f);poly(mir(q),f)
    arm=curve([(.525,.385),(.575,.330),(.640,.262),(.715,.205),(.790,.180)],120)
    for k in range(9):      # long outer feathers, from the body outwards
        t=k/8;b=arm[int(18+t*(len(arm)-20))];feather(b,math.radians(78-70*t),.105+.085*t,.0165+.0015*t,.012-.03*t)
    for k in range(8):t=k/7;b=arm[int(14+t*(len(arm)-24))];feather(b,math.radians(74-62*t),.050+.032*t,.0135,.004)
    W=.0135-.004*np.linspace(0,1,len(arm))
    for m_ in(False,True):
        A=arm.copy()
        if m_:A[:,0]=1-A[:,0]
        brush(A,W,0,.005);brush(A,W)
    # cross with split ends
    d.rectangle([.462*R,.205*R,.538*R,.24*R],fill=0)
    def shaft(f=255,e=0.):poly([(.5-.0165-e,.235),(.5+.0165+e,.235),(.5+.0165+e,.915),(.5-.0165-e,.915)],f)
    shaft(0,.008);shaft();y=.470
    poly([(.31,y-.0145),(.69,y-.0145),(.69,y+.0145),(.31,y+.0145)])
    for s in(0,1):
        q=[(.315,y-.0145),(.272,y-.040),(.288,y),(.272,y+.040),(.315,y+.0145)];poly(mir(q) if s else q)
    poly([(.4835,.905),(.455,.958),(.5,.940),(.545,.958),(.5165,.905)])
    # snake: three loops, thin tail below, head on the wearer's side
    P=[(.560,.880),(.592,.838),(.545,.792),(.455,.766),(.392,.718),(.440,.668),(.540,.640),(.612,.594),(.560,.545),(.455,.528),(.402,.486),(.425,.430),(.470,.392),(.540,.362),(.566,.318),(.545,.274)];C=curve(P,480);m=len(C);s=np.linspace(0,1,m);wd=.0045+.0165*np.clip(s/.40,0,1)**.8-.0045*np.clip((s-.78)/.22,0,1);x=C[:,0];cr=[i for i in range(1,m) if (x[i]-.5)*(x[i-1]-.5)<0];brush(C,wd,0,.0085);brush(C,wd)
    for i in cr[1::2]:      # every second crossing goes behind the cross
        yy=C[i][1];h=.050;poly([(.5-.026,yy-h),(.5+.026,yy-h),(.5+.026,yy+h),(.5-.026,yy+h)],0);j=(abs(C[:,1]-yy)<h*1.4)&(abs(x-.5)>.0255)
        for sg in(-1,1):
            k=np.nonzero(j&((x-.5)*sg>0)&(abs(np.arange(m)-i)<70))[0]
            if len(k)>2:
                T=np.gradient(C,axis=0);T/=np.linalg.norm(T,axis=1,keepdims=True);N=np.stack([-T[:,1],T[:,0]],1);poly(np.vstack([C[k]+N[k]*wd[k][:,None],(C[k]-N[k]*wd[k][:,None])[::-1]]).tolist())
        poly([(.5-.0165,yy-h-.002),(.5+.0165,yy-h-.002),(.5+.0165,yy+h+.002),(.5-.0165,yy+h+.002)])
    h=C[-1];dr=C[-1]-C[-9];dr/=np.linalg.norm(dr);a=dr*.55+np.array([.85,-.15]);a/=np.linalg.norm(a);n=np.array([-a[1],a[0]]);H=lambda u,v:tuple(h+a*u+n*v)      # head, eye, tongue
    hd=[H(-.022,-.017),H(.010,-.029),H(.046,-.020),H(.074,-.004),H(.070,.008),H(.040,.017),H(.005,.021),H(-.022,.016)];d.line(S(hd[1:]+[hd[0]]),fill=0,width=int(.018*R),joint='curve');d.line(S([H(.06,.002),H(.115,.002)]),fill=0,width=int(.045*R))
    poly([H(-.022,-.017),H(.010,-.029),H(.046,-.020),H(.074,-.004),H(.070,.008),H(.040,.017),H(.005,.021),H(-.022,.016)]);e=H(.028,-.008);d.ellipse([(e[0]-.006)*R,(e[1]-.006)*R,(e[0]+.006)*R,(e[1]+.006)*R],fill=0)
    for v in(-.013,.013):d.line(S([H(.072,.002),H(.092,.002),H(.108,.002+v)]),fill=255,width=int(.0052*R),joint="curve")
    for i in range(int(m*.30),int(m*.93),13):      # belly scales
        T=C[min(i+1,m-1)]-C[i-1];T/=np.linalg.norm(T);N=np.array([-T[1],T[0]])
        if abs(C[i][0]-.5)>.030:d.line(S([C[i]+N*wd[i]*.15,C[i]+N*wd[i]*.86-T*.004]),fill=0,width=int(.0030*R))
    # crown
    c=[(.418,.196),(.398,.092),(.452,.142),(.500,.062),(.548,.142),(.602,.092),(.582,.196)];d.line(S(c+c[:2]),fill=0,width=int(.014*R),joint='curve');poly(c);poly([(.418,.170),(.582,.170),(.582,.1755),(.418,.1755)],0)
    for q in((.398,.082),(.500,.050),(.602,.082)):d.ellipse([(q[0]-.0125)*R,(q[1]-.0125)*R,(q[0]+.0125)*R,(q[1]+.0125)*R],fill=255)
    poly([(.428,.208),(.572,.208),(.560,.226),(.440,.226)])
    return np.array(im.resize((w,w),Image.LANCZOS)).astype(np.float32)/255
if __name__=="__main__":
    import sys;a=ink(1000)[...,None];Image.fromarray(np.uint8(np.array([185,28,34])*(1-a)+np.array([18,16,20])*a)).save(sys.argv[1])
