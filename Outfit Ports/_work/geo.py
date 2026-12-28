import sqlite3,numpy as np
VC="position_x,position_y,position_z,normal_x,normal_y,normal_z,uv_1_u,uv_1_v"
WC=",".join(f"bone_{i}_id,bone_{i}_weight" for i in range(1,9))
def load(db,meshes=None,parts=None):
    """returns dict P,N,UV,F(global idx),W(list of dict bone->w),key[(mesh,part,vid)]"""
    c=sqlite3.connect(f"file:{db}?mode=ro",uri=True);P=[];F=[];W=[];K=[]
    for mesh,part in c.execute("select mesh,part from parts order by 1,2").fetchall():
        if meshes is not None and mesh not in meshes: continue
        if parts is not None and part not in parts: continue
        bn=dict(c.execute("select bone_id,name from bones where mesh=?",(mesh,)).fetchall())
        r=c.execute(f"select vertex_id,{VC},{WC} from vertices where mesh=? and part=? order by vertex_id",(mesh,part)).fetchall()
        if not r: continue
        b=len(P);ix={x[0]:b+i for i,x in enumerate(r)}
        for x in r:
            P.append(x[1:9]);K.append((mesh,part,x[0]));d={}
            for i in range(9,25,2):
                if x[i+1]: d[bn[x[i]]]=d.get(bn[x[i]],0)+x[i+1]
            W.append(d)
        f=[ix[x[0]] for x in c.execute("select vertex_id from indices where mesh=? and part=? order by index_id",(mesh,part))]
        F.append(np.array(f).reshape(-1,3))
    A=np.array(P,float);return dict(P=A[:,:3],N=A[:,3:6],UV=A[:,6:8],F=np.concatenate(F),W=W,K=K)
def skel(db):
    c=sqlite3.connect(f"file:{db}?mode=ro",uri=True)
    return {r[0]:(r[1],np.array(r[2:],float).reshape(4,4)) for r in c.execute("select * from skeleton")}
def join(*G):
    o=0;F=[]
    for g in G: F.append(g["F"]+o);o+=len(g["P"])
    return dict(P=np.concatenate([g["P"] for g in G]),N=np.concatenate([g["N"] for g in G]),UV=np.concatenate([g["UV"] for g in G]),F=np.concatenate(F),W=sum([g["W"] for g in G],[]),K=sum([g["K"] for g in G],[]))
def closest(Q,P,F,chunk=400,FN=None,QN=None,cosmin=None):
    """closest point on triangles; returns point, tri idx, bary, dist. optional normal agreement."""
    T=P[F];a,b,c=T[:,0],T[:,1],T[:,2];ab=b-a;ac=c-a;d00=(ab*ab).sum(1);d01=(ab*ac).sum(1);d11=(ac*ac).sum(1);den=d00*d11-d01**2;den=np.where(den<1e-18,1e-18,den)
    cen=T.mean(1);rad=np.sqrt(((T-cen[:,None])**2).sum(2)).max(1)
    outP=np.empty_like(Q);outT=np.empty(len(Q),int);outB=np.empty((len(Q),3))
    for s in range(0,len(Q),chunk):
        q=Q[s:s+chunk][:,None];ap=q-a[None];d20=(ap*ab).sum(2);d21=(ap*ac).sum(2)
        v=(d11*d20-d01*d21)/den;w=(d00*d21-d01*d20)/den;ins=(v>=0)&(w>=0)&(v+w<=1)
        # edges
        t1=np.clip(d20/np.where(d00<1e-18,1,d00),0,1);t2=np.clip(d21/np.where(d11<1e-18,1,d11),0,1)
        bc=c-b;d22=(bc*bc).sum(1);t3=np.clip(((q-b[None])*bc).sum(2)/np.where(d22<1e-18,1,d22),0,1)
        cand=[(np.where(ins,v,0),np.where(ins,w,0),ins),(t1,0*t1,None),(0*t2,t2,None),(1-t3,t3,None)]
        best=None
        for V,Wt,m in cand:
            pt=ab*V[...,None]+ac*Wt[...,None];d=((ap-pt)**2).sum(2)
            if m is not None:d=np.where(m,d,1e9)
            if best is None:best=[d,V,Wt]
            else:
                k=d<best[0];best=[np.where(k,d,best[0]),np.where(k,V,best[1]),np.where(k,Wt,best[2])]
        D=best[0]
        if FN is not None: D=np.where((QN[s:s+chunk]@FN.T)<cosmin,D+1e3,D)
        i=D.argmin(1);r=np.arange(len(i));V=best[1][r,i];Wt=best[2][r,i]
        outT[s:s+chunk]=i;outB[s:s+chunk]=np.stack([1-V-Wt,V,Wt],1);outP[s:s+chunk]=a[i]+ab[i]*V[:,None]+ac[i]*Wt[:,None]
    return outP,outT,outB,np.sqrt(((Q-outP)**2).sum(1))
def fnorm(P,F):
    n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]);return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
