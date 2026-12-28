"""python overlap.py <_work> : share of texels written by two different cloth parts (texture layout folded over itself)"""
import numpy as np,sys,glob,os
from PIL import Image,ImageDraw
for f in sorted(glob.glob(sys.argv[1]+"/tex/*/*.npz")):
    d=np.load(f);U,T,lv,V=d["U"],d["T"],d["lv"],d["V"];n=1024;P=U*n;e1=P[T[:,1]]-P[T[:,0]];e2=P[T[:,2]]-P[T[:,0]];s=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0];sg=(s>0).mean()
    cnt=np.zeros((n,n),np.int16);c3=V[lv[T]].mean(1);cu=P[T].mean(1);from collections import defaultdict
    ow=np.full((n,n),-1);bad=0;where=[]
    for i,t in enumerate(T):
        if abs(s[i])<1.5:continue
        x,y=cu[i].astype(int)
        if 0<=x<n and 0<=y<n:
            j=ow[y,x]
            if j>=0 and np.linalg.norm(c3[i]-c3[j])>.012:bad+=1;where.append(c3[i])
            ow[y,x]=i
    print(os.path.relpath(f,sys.argv[1]),"overlap tris",bad,"flipped share",round(min(sg,1-sg),4),"around",np.round(np.median(where,0),3).tolist() if where else "")
