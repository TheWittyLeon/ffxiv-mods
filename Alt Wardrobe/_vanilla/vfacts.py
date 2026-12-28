import subprocess,os,struct,re,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
CT=r"E:\custom14mods\_tools\TexTools";W=os.path.dirname(os.path.abspath(__file__))+"\\v\\"
def ex(g,o):
    o=W+o
    if not os.path.exists(o):subprocess.run([CT+r"\ConsoleTools.exe","/extract",g,o],cwd=CT,capture_output=True)
    return o if os.path.exists(o) else None
SL="met top glv dwn sho".split();AS="ear nek wrs rir ril".split()
def imc(it):
    k="equipment" if it[0]=="e" else "accessory";f=ex(f"chara/{k}/{it}/{it}.imc",it+".imc")
    if not f:return
    b=open(f,"rb").read();n,t=struct.unpack_from("<HH",b);print(it,"variants",n,"parts",t)
    for v in range(n+1):print("  v",v,{s:"mat%d dec%d attr%x vfx%d"%(b[4+6*(v*5+i)],b[5+6*(v*5+i)],struct.unpack_from("<H",b,6+6*(v*5+i))[0]&0x3ff,b[8+6*(v*5+i)]) for i,s in enumerate(SL if it[0]=="e" else AS)})
def eqdp(f,i):
    b=open(W+f,"rb").read();ident,bs,bc=struct.unpack_from("<HHH",b);bl=struct.unpack_from("<%dH"%bc,b,6);h=bl[i//bs]
    return 0 if h==0xffff else struct.unpack_from("<H",b,6+2*bc+2*(h+i%bs))[0]
def eqp(i):
    b=open(W+"eqp.bin","rb").read();m=struct.unpack_from("<Q",b)[0];bk=i//160
    if not m>>bk&1:return None
    r=bin(m&((1<<bk)-1)).count("1");return struct.unpack_from("<Q",b,8*(r*160+i%160))[0]
if __name__=="__main__":
    for it in sys.argv[1:]:
        imc(it);i=int(it[1:]);e=it[0]=="e";print("  eqdp",{r:hex(eqdp(f"{r}_{'equip' if e else 'acc'}.eqdp",i)) for r in("c0101","c0701","c1101")},"eqp",hex(eqp(i) or 0) if e else "")
