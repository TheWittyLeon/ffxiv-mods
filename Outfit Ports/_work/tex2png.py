"""tex -> png through a DX10 dds header (python tex2png.py out_dir files...)"""
import struct,sys,os,subprocess
F={0x3420:71,0x3430:74,0x3431:77,0x6230:83,0x6432:98,0x1450:87,0x1451:88,0x6120:80,0x1130:61}
TC=r"E:\custom14mods\_tools\TexTools\converters\texconv.exe"
def conv(f,out,name=None):
    d=open(f,"rb").read(); fmt,w,h,dep,mip=struct.unpack_from("<I4H",d,4)
    name=name or os.path.basename(f)[:-4]
    off=struct.unpack_from("<I",d,0x1c)[0]; dx=F[fmt]
    bpp=4 if fmt in(0x1450,0x1451) else None
    hdr=struct.pack("<4s7I44x",b"DDS ",124,0x1007,h,w,0,0,1)+struct.pack("<2I4s5I",32,4,b"DX10",0,0,0,0,0)+struct.pack("<5I",0x1000,0,0,0,0)+struct.pack("<5I",dx,3,0,1,0)
    p=os.path.join(out,name+".dds"); open(p,"wb").write(hdr+d[off:])
    subprocess.run([TC,"-y","-ft","png","-f","R8G8B8A8_UNORM","-m","1","-o",out,p],capture_output=True); os.remove(p)
    print(name,hex(fmt),w,h,os.path.exists(os.path.join(out,name+".png")))
if __name__=="__main__":
    o=sys.argv[1]; os.makedirs(o,exist_ok=True)
    for f in sys.argv[2:]: conv(f,o)
