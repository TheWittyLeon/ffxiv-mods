from PIL import Image
import numpy as np
W='E:/custom14mods/Cat Ears Flux/_work/furrine/'
base={}
for n in ['v01_c0701t0001_etc_b_n','v01_c0701t0001_etc_b_s','v01_c0701t0001_etc_c_n','v01_c0701t0001_etc_c_s','tiger_c_n','hair_b_n']:
    a=np.asarray(Image.open(W+n+'.png').convert('RGBA')).astype(int)
    print(n,a.shape[:2],[(int(a[...,i].min()),int(a[...,i].max()),round(float(a[...,i].mean()),1)) for i in range(4)])
    base[n]=a
d=np.abs(base['tiger_c_n']-base['v01_c0701t0001_etc_c_n']); print('tiger vs default c_n diff',[round(float(d[...,i].mean()),2) for i in range(4)])
d=np.abs(base['hair_b_n']-base['v01_c0701t0001_etc_b_n']); print('hair vs default b_n diff',[round(float(d[...,i].mean()),2) for i in range(4)])
for n in ['v01_c0701t0001_etc_c_n','tiger_c_n','v01_c0701t0001_etc_b_n']:
    a=Image.open(W+n+'.png').convert('RGBA')
    for i,c in enumerate('RGBA'):
        a.getchannel(i).resize((512,512)).save(W+f'ch_{n}_{c}.png')
