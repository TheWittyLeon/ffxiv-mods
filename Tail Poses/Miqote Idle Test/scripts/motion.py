"""Procedural idle on top of the vanilla stance. Output: work/motion.npy (frames x 106 x 10, Havok local TRS)."""
import sys; sys.path.insert(0,'scripts'); from fk import *
N=181; b,p,ref=refpose('work/skl.xml'); I={n:i for i,n in enumerate(b)}
v=np.load('work/idle.npy'); idx=np.load('work/idx.npy')
base=ref.copy(); m=v[:-1].copy(); s=np.sign((m[...,3:7]*m[:1,:,3:7]).sum(-1))[...,None]; m[...,3:7]*=s; m=m.mean(0); m[:,3:7]/=np.linalg.norm(m[:,3:7],axis=1)[:,None]; base[idx]=m
def aa(ax,deg):
    ax=np.asarray(ax,float); ax=ax/np.linalg.norm(ax); a=np.radians(deg)/2; return np.r_[ax*np.sin(a),np.cos(a)]
def mul(a,c):
    x,y,z,w=a; X,Y,Z,W=c; return np.array([w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z])
def m2q(R):
    R=R/np.linalg.norm(R,axis=0); K=np.array([[R[0,0]-R[1,1]-R[2,2],0,0,0],[R[0,1]+R[1,0],R[1,1]-R[0,0]-R[2,2],0,0],[R[0,2]+R[2,0],R[1,2]+R[2,1],R[2,2]-R[0,0]-R[1,1],0],[R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1],np.trace(R)]])
    e,V=np.linalg.eigh(K); return V[:,-1]
def qm(q): return mat(np.r_[0,0,0,q,1,1,1][None])[0,:3,:3]
R0=world(mat(ref),p)
# tail base shape: rest line softened into a hanging S with the tip lifting (degrees)
TAIL=['n_sippo_'+c for c in 'abcde']; PITCH=[-14,-16,-4,16,24]
AMP=[3,5,7,9,11]; LAG=38; VAMP=[1,1.5,2.5,3.5,4.5]
for n,pt in zip(TAIL,PITCH):
    L=R0[I[n],:3,:3].T; base[I[n],3:7]=mul(ref[I[n],3:7],aa(L@[1,0,0],pt))
# vanilla looks ~19 degrees down; raise the head to a relaxed, nearly level gaze
WT=world(mat(base),p)
for n,d in(('j_kubi',-3.),('j_kao',-10.)): base[I[n],3:7]=mul(base[I[n],3:7],aa(WT[I[n],:3,:3].T@[1.,0,0],d))
WB=world(mat(base),p)
def turn(loc,n,ax,deg):
    """rotate bone n about a model-space axis, taken in the base pose"""
    i=I[n]; loc[i,3:7]=mul(loc[i,3:7],aa(WB[i,:3,:3].T@np.asarray(ax,float),deg))
X,Y,Z=np.eye(3); out=[]
def upd(loc): return world(mat(loc),p)
def wrot(loc,W,n,R):
    i=I[n]; loc[i,3:7]=m2q(W[p[i],:3,:3].T@R@W[i,:3,:3])
for f in range(N):
    t=2*np.pi*((f%(N-1))/(N-1)); l=base.copy(); sh=np.sin(t); br=(1-np.cos(2*t))/2
    # weight shift: 1 cycle per loop. breathing: 2 cycles
    l[I['n_hara'],:3]+=[.009*sh,-.002*sh**2-.0015*(1-br),.003*np.sin(t+.8)]
    turn(l,'j_kosi',Z,-.7*sh); turn(l,'j_sebo_a',Z,.6*sh); turn(l,'j_sebo_b',Z,.4*np.sin(t-.4)); turn(l,'j_kubi',Z,-.5*np.sin(t-.7))
    turn(l,'j_sebo_a',Y,.8*np.sin(t-.3)); turn(l,'j_kao',Y,1.6*np.sin(t-1.)); turn(l,'j_kao',X,.7*np.sin(t+1.5))
    turn(l,'j_sebo_b',X,-.9*br); turn(l,'j_sebo_c',X,-.9*br); turn(l,'j_kubi',X,1.1*br); turn(l,'j_kao',X,.6*br)
    for s_,g in(('l',1),('r',-1)):
        turn(l,'j_sako_'+s_,Z,g*1.3*br); turn(l,'j_ude_a_'+s_,Z,-g*1.0*br+.5*np.sin(t-.9)); turn(l,'j_ude_b_'+s_,X,-.9*np.sin(t-1.3+.4*g)); turn(l,'j_te_'+s_,X,-1.2*np.sin(t-1.9+.4*g))
    # tail: sway travels down the chain, each bone LAG degrees later; plus a smaller, slower lift
    for k,n in enumerate(TAIL):
        i=I[n]; L=R0[i,:3,:3].T; d=np.radians(LAG)*k; swell=1+.18*np.sin(t-.6*d)
        l[i,3:7]=mul(l[i,3:7],mul(aa(L@Y,AMP[k]*swell*np.sin(2*t-d)),aa(L@X,VAMP[k]*np.sin(t-.7*d+1))))
    # feet: leg solve onto the base-pose ankles
    for s_ in 'lr':
        A,B,C,D=[I[f'j_asi_{c}_{s_}'] for c in 'abcd']; tgt=WB[D]; keep=l.copy(); W0=upd(keep)
        nr=np.cross(W0[C,:3,3]-W0[A,:3,3],W0[D,:3,3]-W0[C,:3,3]); nr/=np.linalg.norm(nr)
        def attempt(deg):
            q=keep.copy()
            for J in(B,C): q[J,3:7]=mul(q[J,3:7],aa(W0[J,:3,:3].T@nr,deg/2))
            return q,upd(q)
        want=np.linalg.norm(tgt[:3,3]-W0[A,:3,3])
        def g(x): W=attempt(x)[1]; return np.linalg.norm(W[D,:3,3]-W[A,:3,3])-want
        x0,x1=0.,1.; y0,y1=g(x0),g(x1)
        for _ in range(20):
            if abs(y1)<1e-11 or y0==y1: break
            x0,x1,y0=x1,x1-y1*(x1-x0)/(y1-y0),y1; y1=g(x1)
        l,W=attempt(x1); u=W[D,:3,3]-W[A,:3,3]; w=tgt[:3,3]-W[A,:3,3]; u/=np.linalg.norm(u); w/=np.linalg.norm(w); c=np.cross(u,w)
        if np.linalg.norm(c)>1e-12: wrot(l,W,f'j_asi_a_{s_}',qm(aa(c,np.degrees(np.arctan2(np.linalg.norm(c),u@w)))))
        W=upd(l); l[D,3:7]=m2q(W[C,:3,:3].T@tgt[:3,:3])
    out.append(l)
out=np.array(out)
for f in range(1,N):
    s=np.sign((out[f,:,3:7]*out[f-1,:,3:7]).sum(-1)); s[s==0]=1; out[f,:,3:7]*=s[:,None]
np.save('work/motion.npy',out); np.save('work/base.npy',base)
