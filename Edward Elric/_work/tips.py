"""rounded glove fingertips: smooths away the body's fingernail edges. tips(object, skeleton)"""
import numpy as np
def tips(o,A):
    me=o.data;V=np.array([v.co[:] for v in me.vertices]);n=len(V);gn=[g.name for g in o.vertex_groups];key=np.round(V/2e-5).astype(np.int64);_,inv=np.unique(key,axis=0,return_inverse=True);inv=inv.ravel();m=inv.max()+1;cnt=np.bincount(inv);W=np.stack([np.bincount(inv,V[:,k])/cnt for k in range(3)],1)
    E=np.array([[inv[a],inv[b]] for e in me.edges for a,b in[e.vertices]]);E=np.unique(np.sort(E[E[:,0]!=E[:,1]],1),axis=0);deg=np.bincount(E.ravel(),minlength=m).astype(float);best=[max(((g.weight,gn[g.group]) for g in v.groups),default=(0,""))[1] for v in me.vertices];bw=[""]*m
    for i,b in enumerate(best):bw[inv[i]]=b
    k=np.zeros(m);r=0;T=W.copy();O_=np.zeros((m,3))
    for f in("oya","hito","naka","kusu","ko"):
        for s in("_l","_r"):
            b=f"j_{f}_b{s}";a=f"j_{f}_a{s}"
            if b not in A.data.bones or a not in A.data.bones:continue
            h=np.array(A.data.bones[b].head_local);d=h-np.array(A.data.bones[a].head_local);L=np.linalg.norm(d);d/=L;ix=np.array([i for i in range(m) if bw[i]==b],int)
            if not len(ix):continue
            t=(W[ix]-h)@d;tm=t.max();ln=.0155;ring=ix[abs(t-(tm-ln))<.0035];Q=W[ring]-np.outer((W[ring]-h)@d,d);u=np.cross(d,(0,0,1.));u/=np.linalg.norm(u);v=np.cross(d,u);U=(Q-h)@u;Y=(Q-h)@v;cu,cv=(U.max()+U.min())/2,(Y.max()+Y.min())/2;C2=np.stack([U-cu,Y-cv],1);w_,ev=np.linalg.eigh(C2.T@C2);e1,e2=ev[0,1]*u+ev[1,1]*v,ev[0,0]*u+ev[1,0]*v;a1,a2=abs((C2@ev[:,1])).max(),abs((C2@ev[:,0])).max()
            c=h+cu*u+cv*v+d*(tm-ln);q=W[ix]-c;x,y,z=q@e1/a1,q@e2/a2,q@d/ln;ok=z>-.05;F=(np.abs(x)**2.3+np.abs(y)**2.3+np.maximum(z,0)**2.3)**(1/2.3);b_=np.clip((z+.05)/.35,0,1)[:,None];new=c+q/np.maximum(F,.05)[:,None];T[ix[ok]]=(W[ix]*(1-b_)+new*b_)[ok];k[ix[ok]]=1;O_[ix[ok]]=(W[ix]-(c-d*ln*.6))[ok];r+=1
    def lap(P):S_=np.zeros_like(P);np.add.at(S_,E[:,0],P[E[:,1]]);np.add.at(S_,E[:,1],P[E[:,0]]);return S_/np.maximum(deg,1)[:,None]-P
    P=T.copy()
    V2=P[inv];me.vertices.foreach_set("co",V2.ravel());me.update();print("TIPS",r,"fingers",int((k>0).sum()),"points, moved up to mm",round(1000*np.linalg.norm(V2-V,axis=1).max(),1))
    import bmesh;b=bmesh.new();b.from_mesh(me);b.faces.ensure_lookup_table();bad=[]
    for f in b.faces:      # the fold under each nail now lies flat with its faces turned inwards
        i_=[inv[v.index] for v in f.verts]
        if min(k[i_])>0:
            f.normal_update();o_=O_[i_].mean(0);A_=f.calc_area()
            if A_<1e-10 or np.array(f.normal)@(o_/np.linalg.norm(o_))<.12:bad.append(f)
    bmesh.ops.delete(b,geom=bad,context="FACES");b.to_mesh(me);b.free();me.update();print("TIPS removed",len(bad),"folded faces")
