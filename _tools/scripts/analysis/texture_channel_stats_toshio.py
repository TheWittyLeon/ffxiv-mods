import re
from PIL import Image
import numpy as np
A='E:/custom14mods/Cat Ears Flux/_work/toshio/an/'
for f in ['vanilla_c1101e5035_met.mdl','vanilla_skl_c1101m5035.sklb']:
    b=open(A+f,'rb').read(); print(f, sorted(set(x.decode() for x in re.findall(rb'[jn]_[a-z_0-9]{2,}', b))))
def st(p):
    a=np.asarray(Image.open(p).convert('RGBA')).astype(int)
    return [(int(a[...,i].min()), int(a[...,i].max()), round(float(a[...,i].mean()),1)) for i in range(4)], a
base=None
for n in ['tail_n_solid','tail_n_default','tail_n_tiger','tail_n_leopard','tail_s']:
    s,a=st(A+n+'.png'); print(n, s)
    if n=='tail_n_solid': base=a
    elif n.startswith('tail_n'):
        d=np.abs(a-base); print('   diff vs solid per channel (mean):', [round(float(d[...,i].mean()),2) for i in range(4)])
for n in ['toshio_norm','toshio_mask']:
    s,a=st('E:/custom14mods/_downloads/fbx/'+n+'.png'); print(n,s)
