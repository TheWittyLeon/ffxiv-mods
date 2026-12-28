"""python mktex.py <who> : painted png -> game .tex (BC7 norm/mask, BC5 id with nearest mips) and .mtrl, all read back and compared"""
import json,os,struct,subprocess,sys,numpy as np
from PIL import Image
W=os.path.dirname(os.path.abspath(__file__));who=sys.argv[1];race={"miqote":"c0701","lalafell":"c1101"}[who];I=f"{W}/tex/{who}/out";O=f"{W}/game/{who}/tex";os.makedirs(O,exist_ok=True)
sys.path.insert(0,r"E:\custom14mods\Outfit Ports\_work");import tex2png
TC=tex2png.TC;PC=[("haori","e0870","top","_haori"),("shirt","e0870","top","_shirt"),("tee","e0870","top","_tee"),("pants","e0870","dwn",""),("shoes","e0870","sho",""),("socks","e0870","sho","_sock"),("pend","a0162","nek","")]
def header(fmt,w,h,bs):
    offs=[];o=80;a,b=w,h
    while a>=4 and b>=4 and len(offs)<13:offs.append(o);o+=(a//4)*(b//4)*bs;a//=2;b//=2
    return struct.pack("<IIHHHBB",0x800000,fmt,w,h,1,len(offs),0)+struct.pack("<3I",0,1,2)+struct.pack("<13I",*(offs+[0]*(13-len(offs)))),o-80,len(offs)
def bc7(src,dst):
    n=os.path.basename(src)[:-4];subprocess.run([TC,"-nologo","-y","-f","BC7_UNORM","-m","0","-sepalpha","-o",O,src],check=True,stdout=subprocess.DEVNULL);d=open(f"{O}/{n}.dds","rb").read();os.remove(f"{O}/{n}.dds");h,w=struct.unpack_from("<II",d,12);hd,n_,_=header(0x6432,w,h,16);assert len(d)-148>=n_;open(dst,"wb").write(hd+d[148:148+n_])
def bc4(a):
    """a: h,w uint8 -> 8-byte blocks; exact for two-value blocks"""
    h,w=a.shape;B=a.reshape(h//4,4,w//4,4).transpose(0,2,1,3).reshape(-1,16).astype(int);hi=B.max(1);lo=B.min(1);T=np.stack([hi,lo]+[((7-i)*hi+i*lo)/7 for i in range(1,7)],1);ix=abs(B[:,:,None]-T[:,None,:]).argmin(2);ix[hi==lo]=0;v=np.zeros(len(B),np.uint64)
    for i in range(16):v|=ix[:,i].astype(np.uint64)<<np.uint64(3*i)
    o=np.zeros((len(B),8),np.uint8);o[:,0]=hi;o[:,1]=lo
    for i in range(6):o[:,2+i]=(v>>np.uint64(8*i)&np.uint64(255)).astype(np.uint8)
    return o
def bc5id(src,dst):
    a=np.array(Image.open(src).convert("RGB"))[:,:,:2];h,w=a.shape[:2];hd,n,m=header(0x6230,w,h,16);D=b""
    for i in range(m):
        x=a[(1<<i)//2::1<<i,(1<<i)//2::1<<i];D+=np.concatenate([bc4(x[:,:,0]),bc4(x[:,:,1])],1).tobytes()
    assert len(D)==n;open(dst,"wb").write(hd+D)
T=open(f"{W}/game/v_top_a.mtrl","rb").read()
def half(*v):return np.array(v,np.float16).tobytes()
def mtrl(dst,tex,rows):
    fs,cs,ss,sn,nt,nu,nc,ad=struct.unpack_from("<4H4B",T,4);p=16;to=[struct.unpack_from("<HH",T,p+4*i) for i in range(nt)];p+=4*nt;uo=[struct.unpack_from("<HH",T,p+4*i) for i in range(nu+nc)];p+=4*(nu+nc);S=T[p:p+ss];p+=ss;add=T[p:p+ad];p+=ad;C=bytearray(T[p:p+cs]);p+=cs;sh=bytearray(T[p:]);st=lambda o:S[o:S.index(b"\0",o)]
    N=b"";off=[]
    for t in tex:off.append(len(N));N+=t.encode()+b"\0"
    uv=[]
    for o,i in uo:uv.append((len(N),i));N+=st(o)+b"\0"
    so=len(N);N+=st(sn)+b"\0";N+=b"\0"*(-len(N)%4)
    base=np.frombuffer(bytes(C[:2048]),np.float16).reshape(32,32).copy();tab=np.tile(base[0],(32,1));dye=np.zeros(32,np.uint32)
    for i in range(16):
        r=rows[min(i,len(rows)-1)]
        for k,col in((0,r["color"]),(1,r["thread"])):
            t=tab[2*i+k];m=float(r["metal"]);t[0:3]=col;t[4:7]=[1,1,1];t[8:11]=0;t[12:15]=[.1,.2,5];t[16]=r["rough"];t[18]=m;t[25]=(r["tile"]+.5)/64;t[26]=r["strength"];t[28:32]=[r["scale"],0,0,r["scale"]]
            dy=r["dye"] if k==0 else r.get("dyeb",r["dye"])
            if dy:dye[2*i+k]=0x04B00001 if dy==1 else 0x0CB00001
    C=tab.astype(np.float16).tobytes()+dye.tobytes();assert len(C)==cs
    vl,nk,nco,nsa,fl=struct.unpack_from("<4HI",sh,0);struct.pack_into("<I",sh,8,fl&~1)          # bit 0 = hide back faces; keep the cloth insides visible
    body=struct.pack(f"<{2*nt}H",*[x for o,(_,f) in zip(off,to) for x in(o,f)])+struct.pack(f"<{2*(nu+nc)}H",*[x for q in uv for x in q])+N+add+C+bytes(sh)
    open(dst,"wb").write(T[:4]+struct.pack("<4H4B",16+len(body),cs,len(N),so,nt,nu,nc,ad)+body)
F={};R=[]
for k,it,sl,x in PC:
    kind="accessory" if it[0]=="a" else "equipment";b=f"chara/{kind}/{it}";nm=f"{race}{it}_{sl}_fx{x}";tx={t:f"{b}/texture/v01_{nm}_{t}.tex" for t in("id","norm","mask")}
    F.update({tx[t]:f"{O}/{nm}_{t}.tex" for t in tx});F[f"{b}/material/v0001/mt_{nm}.mtrl"]=f"{O}/mt_{nm}.mtrl"
    bc7(f"{I}/{k}_norm.png",f"{O}/{nm}_norm.tex");bc7(f"{I}/{k}_mask.png",f"{O}/{nm}_mask.tex");bc5id(f"{I}/{k}_id.png",f"{O}/{nm}_id.tex");J=json.load(open(f"{I}/{k}.json"));mtrl(f"{O}/mt_{nm}.mtrl",[tx["id"],tx["norm"],tx["mask"]],J["rows"])
    if k=="tee":      # under the shirt the tee takes dye 2, so the two can have different colours
        n2=nm+"2";mtrl(f"{O}/mt_{n2}.mtrl",[tx["id"],tx["norm"],tx["mask"]],[dict(r,dye=2 if r["dye"] else 0,dyeb=2 if r["dye"] else 0) for r in J["rows"]]);F[f"{b}/material/v0001/mt_{n2}.mtrl"]=f"{O}/mt_{n2}.mtrl"
    e=[]
    for t in("norm","mask","id"):
        tex2png.conv(f"{O}/{nm}_{t}.tex",O,"chk_"+k+t);A=np.array(Image.open(f"{O}/chk_{k}{t}.png").convert("RGB")).astype(int);Bq=np.array(Image.open(f"{I}/{k}_{t}.png").convert("RGB")).astype(int);n=2 if t=="id" else 3;d=abs(A-Bq)[:,:,:n];e.append(f"{t} mean {d.mean():.2f} max {d.max()}")
        if t=="id":e.append(f"wrong colour row {100*(np.round(A[:,:,0]/17)!=np.round(Bq[:,:,0]/17)).mean():.3f}%")
        os.remove(f"{O}/chk_{k}{t}.png")
    R.append(f"{who} {k} {J['size']}px: "+", ".join(e))
json.dump(F,open(f"{W}/game/{who}/files.json","w"),indent=1);print("\n".join(R))
