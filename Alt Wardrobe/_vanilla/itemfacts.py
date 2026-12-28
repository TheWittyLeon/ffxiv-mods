"""itemfacts.py <e0365 ...>: every item that uses a model, with level, restriction columns and dye count (reads game data copies only)"""
import struct,glob,os,subprocess,sys
W=os.path.dirname(os.path.abspath(__file__))+"\\v\\";CT=r"E:\custom14mods\_tools\TexTools";G="E:/custom14mods/Neku Outfit/_work/game/";o=W+"item.exh"
if not os.path.exists(o):subprocess.run([CT+r"\ConsoleTools.exe","/extract","exd/item.exh",o],cwd=CT,capture_output=True)
b=open(o,"rb").read();ds,nc=struct.unpack_from(">HH",b,6);C=[struct.unpack_from(">HH",b,32+4*i) for i in range(nc)];R={}
for f in glob.glob(G+"item_*.exd"):
    d=open(f,"rb").read();n=struct.unpack_from(">I",d,8)[0]
    for i in range(n//8):k,off=struct.unpack_from(">II",d,32+8*i);R[k]=(d,off+6)
def txt(k,c):d,q=R[k];s=q+ds+struct.unpack_from(">I",d,q+C[c][1])[0];return d[s:d.index(0,s)].decode("utf8","replace")
def val(k,c):
    d,q=R[k];t,p=C[c];F={2:"b",3:"B",4:">h",5:">H",6:">i",7:">I",9:">f",11:">Q"}
    return d[q+p]>>(t-25)&1 if t>=25 else struct.unpack_from(F[t],d,q+p)[0] if t in F else None
q=[c for c,(t,_) in enumerate(C) if t==11];print("u64 cols",q,"cols",nc,"rows",len(R));SL="? 1 2 met top glv waist dwn sho ear nek wrs rng 13 top+ top+ 16 17 dwn+ 19 20 21 22 ring".split()
if __name__=="__main__":
    for a in sys.argv[1:]:
        for k in R:
            m=val(k,q[0])
            if m and (m&0xffff)==int(a[1:]) and (m>>32)==0 and txt(k,9):print(a,"var",m>>16&0xffff,k,txt(k,9),"|",{c:val(k,c) for c in list(range(10,18))+list(range(36,60)) if C[c][0]<25})
