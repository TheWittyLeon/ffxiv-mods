from fetch import x
import struct,sys,os,numpy as np,subprocess
from PIL import Image,ImageDraw
x("chara/common/texture/tile_norm_array.tex","tile_n.tex");x("chara/common/texture/tile_orb_array.tex","tile_o.tex")
for f in("tile_n.tex","tile_o.tex","t_id.tex"):
    if os.path.exists(f):b=open(f,"rb").read();print(f,len(b),[hex(v) for v in struct.unpack_from("<2I",b)],struct.unpack_from("<4H",b,8),"mips",b[14],"arr",b[15],struct.unpack_from("<13I",b,28)[:4])
