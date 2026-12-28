"""pose(db_in, db_out, skeleton dict, {bone:(axis 'x','y','z' in model space, degrees)})"""
import shutil,sqlite3,numpy as np
from geo import *
def globs(sk):
    G={}
    def g(b):
        if b in G:return G[b]
        p,m=sk[b];G[b]=(g(p)@m if p in sk else m);return G[b]
    for b in sk:g(b)
    return G
def rot(ax,deg):
    a=np.radians(deg);c,s=np.cos(a),np.sin(a);R=np.eye(4);i={"x":(1,2),"y":(2,0),"z":(0,1)}[ax];R[i[0],i[0]]=c;R[i[1],i[1]]=c;R[i[0],i[1]]=-s;R[i[1],i[0]]=s;return R
def pose(src,dst,sk,rots):
    G=globs(sk);D={}
    def d(b):
        if b not in sk:return np.eye(4)
        if b in D:return D[b]
        p=d(sk[b][0]);T=np.eye(4)
        for ax,deg in rots.get(b,[]):
            c=G[b][:3,3];A=np.eye(4);A[:3,3]=c;B=np.eye(4);B[:3,3]=-c;T=T@A@rot(ax,deg)@B
        D[b]=p@T;return D[b]
    for b in sk:d(b)
    g=load(src);shutil.copyfile(src,dst);c=sqlite3.connect(dst);miss=set()
    for i,k in enumerate(g["K"]):
        T=sum(w*(D[b] if b in D else miss.add(b) or np.eye(4)) for b,w in g["W"][i].items());p=T@np.r_[g["P"][i],1];n=T[:3,:3]@g["N"][i];n/=np.linalg.norm(n)+1e-9
        c.execute("update vertices set position_x=?,position_y=?,position_z=?,normal_x=?,normal_y=?,normal_z=? where mesh=? and part=? and vertex_id=?",(*p[:3],*n,*k))
    c.commit();c.close()
    if miss:print("no pose for",miss)
