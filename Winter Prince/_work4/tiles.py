import struct,subprocess,sys,os;sys.path.insert(0,r"E:\custom14mods\Outfit Ports\_work");import tex2png
b=open(r"E:\custom14mods\Neku Outfit\_work33_smooth\game\tile_n.tex","rb").read();f,w,h=struct.unpack_from("<IHH",b,4);print(hex(f),w,h,struct.unpack_from("<13I",b,28)[:5])
from PIL import Image;import numpy as np
fc={0x6432:98,0x6230:83,0x3431:77}[f]
def dds(d):return b"DDS "+struct.pack("<7I44x",124,0x81007,h,w,len(d),0,1)+struct.pack("<2I4s5I",32,4,b"DX10",0,0,0,0,0)+struct.pack("<5I",0x1000,0,0,0,0)+struct.pack("<5I",fc,3,0,1,0)+d
n=w*h
for lay in("slice","mip"):
    r=np.array(Image.open("game/tp/tile_30.png").convert("RGB")).astype(int);o=80+30*(5488 if lay=="slice" else 4096);open("game/t.dds","wb").write(dds(b[o:o+n]));subprocess.run([tex2png.TC,"-nologo","-y","-ft","png","-f","R8G8B8A8_UNORM","-o","game","game/t.dds"],stdout=-3);a=np.array(Image.open("game/t.png").convert("RGB")).astype(int);e=abs(a[...,:2]-r[...,:2]).mean() if a.shape==r.shape else 99;print(lay,a.shape,r.shape,e)
    if e<3:
        for i in(1,11,16,31,33,36,37,41,42,46,51,53,60):
            o=80+i*(5488 if lay=="slice" else 4096);open("game/t.dds","wb").write(dds(b[o:o+n]));subprocess.run([tex2png.TC,"-nologo","-y","-ft","png","-f","R8G8B8A8_UNORM","-o","game","game/t.dds"],stdout=-3);a=np.array(Image.open("game/t.png").convert("RGB"));
            x=a[...,0]/127.5-1;y=a[...,1]/127.5-1;a[...,2]=(np.sqrt(np.clip(1-x*x-y*y,0,1))*.5+.5)*255;Image.fromarray(a).save(f"game/tp/tile_{i}.png")
        print("ok");break
