import sys,re; sys.path.insert(0,'scripts'); import numpy as np; from skel import skels
def refpose(path):
    t=open(path,errors='replace').read(); o,c=skels(path); b,p=o[c[0]]
    s=re.search(r'<hkobject name="%s" class="hkaSkeleton".*?\n\t\t</hkobject>'%c[0],t,re.S).group(0)
    r=re.search(r'name="referencePose"[^>]*>(.*?)</hkparam>',s,re.S).group(1)
    return b,p,np.array([float(x) for x in re.findall(r'-?\d+\.\d+(?:e-?\d+)?',r)]).reshape(-1,10)
def mat(a):
    x,y,z,w=np.moveaxis(a[...,3:7]/np.linalg.norm(a[...,3:7],axis=-1,keepdims=True),-1,0); M=np.zeros(a.shape[:-1]+(4,4)); M[...,3,3]=1
    M[...,0,0]=1-2*(y*y+z*z);M[...,0,1]=2*(x*y-z*w);M[...,0,2]=2*(x*z+y*w);M[...,1,0]=2*(x*y+z*w);M[...,1,1]=1-2*(x*x+z*z);M[...,1,2]=2*(y*z-x*w);M[...,2,0]=2*(x*z-y*w);M[...,2,1]=2*(y*z+x*w);M[...,2,2]=1-2*(x*x+y*y)
    M[...,:3,:3]*=a[...,None,7:10]; M[...,:3,3]=a[...,:3]; return M
def world(loc,p):
    W=np.zeros_like(loc)
    for i,q in enumerate(p): W[...,i,:,:]=loc[...,i,:,:] if q<0 else W[...,q,:,:]@loc[...,i,:,:]
    return W
