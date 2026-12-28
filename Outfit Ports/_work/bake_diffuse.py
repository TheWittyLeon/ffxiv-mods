"""Bake a preview diffuse png from a Dawntrail mtrl colour table + id map (+ optional diffuse map).
bake(mtrl, id_png, out, diffuse_png=None, normal_png=None)  alpha = normal.b when a normal is given"""
import struct,numpy as np
from PIL import Image
def table(mtrl):
    d=open(mtrl,"rb").read()
    fsz,dsz,strsz,shoff=struct.unpack_from("<4H",d,4); tex,uv,cs,ex=d[12:16]
    p=16+4*(tex+uv+cs)+strsz
    flags=struct.unpack_from("<I",d,p)[0] if ex>=4 else 0
    p+=ex
    print(mtrl[-24:],"dataset",dsz,"flags",hex(flags))
    if dsz>=2048: return np.frombuffer(d,"<f2",32*32,p).reshape(32,32).astype(float)
    return np.frombuffer(d,"<f2",16*16,p).reshape(16,16).astype(float) if dsz>=512 else None
def bake(mtrl,idp,out,diff=None,norm=None,size=1024):
    T=table(mtrl); i=np.asarray(Image.open(idp).convert("RGB").resize((size,size),0)).astype(float)
    pair=np.clip(np.round(i[...,0]/17).astype(int),0,15); w=(i[...,1]/255)[...,None]
    col=T[pair*2,:3]*w+T[pair*2+1,:3]*(1-w)
    used=np.unique(np.stack([pair,(w[...,0]>.5)],-1).reshape(-1,2),axis=0)
    for a,b in used: print("  row",a,"A" if b else "B",T[a*2+(0 if b else 1),:7].round(3))
    c=np.clip(np.sqrt(np.clip(col,0,1)),0,1)*255
    if diff: c=c*np.asarray(Image.open(diff).convert("RGB").resize((size,size))).astype(float)/255
    a=np.full(c.shape[:2],255.) 
    if norm: a=np.asarray(Image.open(norm).convert("RGB").resize((size,size)))[...,2].astype(float)
    Image.fromarray(np.dstack([c,a]).astype(np.uint8),"RGBA").save(out)
