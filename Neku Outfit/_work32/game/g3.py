from fetch import x
import sys,os,struct,numpy as np
sys.path.insert(0,r"E:\custom14mods\Outfit Ports\_work")
import tex2png
from PIL import Image
T="chara/equipment/e6268/texture/"
L=[(T+"v01_c0201e6268_top_id.tex","t_id"),(T+"v01_c0101e6268_top_norm.tex","t_norm"),(T+"v01_c0201e6268_top_mask.tex","t_mask"),("chara/equipment/e6222/texture/v01_c0101e6222_met_mask.tex","h_mask")]
os.makedirs("tp",exist_ok=True);ims=[]
for g,o in L:
    x(g,o+".tex");tex2png.conv(o+".tex","tp",o);a=np.array(Image.open(f"tp/{o}.png").convert("RGBA"));h=open(o+".tex","rb").read(12)
    print(o,a.shape,hex(struct.unpack_from("<I",h,4)[0]),[(a[...,k].min(),int(np.median(a[...,k])),a[...,k].max(),round(a[...,k].mean(),1)) for k in range(4)])
    for k in range(3):ims.append(Image.fromarray(a[...,k]).resize((420,420)))
W=Image.new("L",(1260,1680));[W.paste(i,(420*(n%3),420*(n//3))) for n,i in enumerate(ims)];W.save("tp/ch.png")
b=open("v_top_a.mtrl","rb").read();fs,cs,st,sh,nt,nu,nc,ad=struct.unpack_from("<4H4B",b,4);o=16+4*(nt+nu+nc)+st;add=b[o:o+ad];o+=ad;print("strtab",st,"counts",nt,nu,nc,"add",add.hex(),"cs",cs,"fs",fs)
c=np.frombuffer(b[o:o+2048],np.float16).reshape(32,32);np.set_printoptions(precision=2,suppress=True,linewidth=220)
for r in range(32):print(r,c[r])
d=np.frombuffer(b[o+2048:o+cs],"<u4");print("dye",[hex(v) for v in d]);o+=cs
svs,nk,nco,ns,fl=struct.unpack_from("<4HI",b,o);print("shader values",svs,nk,nco,ns,hex(fl));p=o+12
for i in range(nk):print("key",[hex(v) for v in struct.unpack_from("<2I",b,p)]);p+=8
sv=p+8*nco+12*ns
for i in range(nco):
    i_,of,sz=struct.unpack_from("<I2H",b,p);p+=8;print("const",hex(i_),struct.unpack_from(f"<{sz//4}f",b,sv+of))
for i in range(ns):print("samp",[hex(v) for v in struct.unpack_from("<2I",b,p)],b[p+8]);p+=12
