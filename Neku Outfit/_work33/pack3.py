"""python pack3.py : builds ../Neku Outfit v0.4 small wrinkles (test).pmp and validates it by reading it back"""
import json,os,struct,sys,zipfile,re
W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,r"E:\custom14mods\_tools\scripts");from mdl_xform import Mdl
OUT=os.path.dirname(W)+"/Neku Outfit v0.4 small wrinkles (test).pmp";RC={"miqote":("c0701","Miqote"),"lalafell":("c1101","Lalafell")}
def eqdp(slot,sid,e):return [{"Type":"Eqdp","Manipulation":{"Entry":e,"Gender":"Male","Race":r,"SetId":str(sid),"Slot":slot}} for _,r in RC.values()]
def eqp(slot,sid,e):return {"Type":"Eqp","Manipulation":{"Entry":e,"SetId":str(sid),"Slot":slot}}
PIECES=[("Headphones","Head: Critical Hit B-1 Tour Headset. Dye 1 = blue-purple parts, dye 2 = dark parts.","e6222","met",["met_neku"],eqdp("Head",6222,3)),
 ("Shirt with tall collar","Body: Neo Citizen's Hooded Tunic. Dye 1 = navy cloth, dye 2 = blue-purple parts.","e6268","top",["top_neku"],eqdp("Body",6268,12)+[eqp("Body",6268,0x3F01)]),
 ("Shorts and belt","Legs: Neo Citizen's Shorts. Dye 1 = shorts and belt, dye 2 = blue-purple pocket patches.","e6268","dwn",["dwn_neku_a","dwn_neku_b"],eqdp("Legs",6268,192)+[eqp("Legs",6268,0x61<<16)]),
 ("Shoes","Feet: Neo Citizen's Shoes. Dye 1 = navy, dye 2 = blue-purple parts.","e6268","sho",["sho_neku"],eqdp("Feet",6268,768)+[eqp("Feet",6268,0x01<<32)]),
 ("Music player","Necklace: Eversharp Choker.","a0097","nek",["nek_neku"],eqdp("Neck",97,12)),
 ("Wristband (left wrist)","Bracelets: Eversharp Wristbands.","a0097","wrs",["wrs_neku"],eqdp("Wrists",97,48))]
files={};opts=[]
for lab,desc,it,sl,mats,man in PIECES:
    F={};kind="accessory" if it[0]=="a" else "equipment"
    for who,(rc,_) in RC.items():
        g=f"chara/{kind}/{it}/model/{rc}{it}_{sl}.mdl";F[g]=f"{W}/game/{who}/{rc}{it}_{sl}.mdl"
        for g,l in json.load(open(f"{W}/game/{who}/files.json")).items():
            if any(f"{it}_{m}" in g for m in mats) and re.search("|".join(f"{it}_{m}(_norm|_mask|_id)?\\.(tex|mtrl)$" for m in mats),g):F[g]=l
    J={}
    for g,l in F.items():rel="files/"+g;files[rel]=l;J[g]=rel.replace("/","\\")
    opts.append({"Name":lab,"Description":desc,"Files":J,"FileSwaps":{},"Manipulations":man})
meta={"FileVersion":3,"Name":"Neku Outfit v0.4 small wrinkles (test)","Author":"Leon","Description":"Neku Sakuraba's outfit from the first The World Ends With You. All models and textures made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2 (plain and IVCS). Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nTest version: best worn as a full set, because the skin hidden under each piece was removed.","Version":"0.4.0","Website":"","ModTags":[]}
grp=[{"Name":"Pieces","Description":"Turn single pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":63,"Options":[dict(o,Priority=0) for o in opts]},
 {"Name":"Lalafell: ears under headphones","Description":"Only matters while the headphones are worn.","Priority":1,"Type":"Single","DefaultSettings":0,"Options":[{"Name":"Show ears (default)","Description":"Ears stay visible.","Files":{},"FileSwaps":{},"Manipulations":[]},{"Name":"Hide ears","Description":"Hides the ears while the headphones are worn. This also hides Lalafell cat ears. The game shares this setting with Hyur, Elezen and Roegadyn wearing the same item.","Files":{},"FileSwaps":{},"Manipulations":[eqp("Head",6222,(0x33FE1&~0x400)<<40)]}]}]
with zipfile.ZipFile(OUT,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    J=lambda n,o:z.writestr(n,json.dumps(o,indent=2,ensure_ascii=False))
    J("meta.json",meta);J("default_mod.json",{"Name":"","Description":"","Files":{},"FileSwaps":{},"Manipulations":[]});J("group_001_pieces.json",grp[0]);J("group_002_lalafell ears.json",grp[1])
    for r,l in files.items():z.write(l,r)
# ---- read back
z=zipfile.ZipFile(OUT);assert z.testzip() is None;N=set(z.namelist());G=[json.loads(z.read(n)) for n in sorted(N) if n.startswith("group_")];used=set();err=[];tot={}
allf={}
for g in G:
    for o in g["Options"]:allf.update(o["Files"])
rd=lambda g:z.read(allf[g].replace("\\","/"))
for g,l in allf.items():
    p=l.replace("\\","/");used.add(p)
    if p not in N:err.append("missing "+p)
def tex(g):
    b=rd(g);_,f,w,h,d,m,_=struct.unpack_from("<IIHHHBB",b,0);o=struct.unpack_from("<13I",b,28)[:m];s=80
    for i,x in enumerate(o):
        if x!=s:err.append("mip offset "+g)
        s+=(w>>i)//4*((h>>i)//4)*16
    if s!=len(b) or f not in(0x6432,0x6230):err.append("tex size "+g)
    return f"{w}x{h}x{m}"
def mt(g):
    b=rd(g);fs,cs,ss,sn,nt,nu,nc,ad=struct.unpack_from("<4H4B",b,4)
    if fs!=len(b):err.append("mtrl size "+g)
    p=16+4*(nt+nu+nc);S=b[p:p+ss];st=lambda o:S[o:S.index(b"\0",o)].decode()
    if st(sn)!="character.shpk":err.append("shader "+g)
    T=[st(struct.unpack_from("<H",b,16+4*i)[0]) for i in range(nt)];q=p+ss+ad+cs;vl,nk,nco,nsa,fl=struct.unpack_from("<4HI",b,q);e=q+12+8*nk+8*nco+12*nsa+vl
    if e!=len(b):err.append(f"mtrl layout {g} {e} {len(b)}")
    if fl&1:err.append("backfaces hidden "+g)
    for t in T:
        if t not in allf:err.append(f"texture {t} not in pack")
        else:tex(t)
    return T
import tempfile
SK={}
for r in("c0101","c1101"):SK[r]={json.loads(l)["BoneName"] for l in open(rf"E:\custom14mods\_tools\TexTools\Skeletons\{r}b0001.skel",encoding="utf8") if l.strip()}|{"j_kao"}
um=set()
for g in sorted(allf):
    if not g.endswith(".mdl"):continue
    with tempfile.TemporaryDirectory() as t:
        open(t+"/m.mdl","wb").write(rd(g));m=Mdl(t+"/m.mdl")
    st=m.strings();race=re.search(r"/(c\d{4})[ea]\d{4}_",g).group(1);b=[s for s in st if re.match(r"(j|n|iv)_",s)];bad=[s for s in b if s not in SK["c1101" if race=="c1101" else "c0101"]]
    if bad:err.append(f"bones {g} {bad}")
    ms=[s for s in st if s.endswith(".mtrl")]
    for q in ms:
        if "b0001" in q:
            if race=="c1101" and "c1101b0001_fluxhd" not in q or race=="c0701" and "c0101b0001_b" not in q:err.append(f"skin {g} {q}")
            continue
        f=re.sub(r"model/.*",f"material/v0001{q}",g)
        if f not in allf:err.append("material "+f)
        else:um.add(f);mt(f)
    tr=sum(q["ic"] for q in m.meshes[:m.lods[0][1]])//3;print(f"  {g.split('/')[-1]:24}{tr:6} tris  {len(b):2} bones  {[x.split('/')[-1] for x in ms]}")
for g in allf:
    if g.endswith(".mtrl") and g not in um:err.append("unused material "+g)
left={n for n in N if n.startswith("files/")}-used
if left:err.append(f"unused files {left}")
for g in G:
    for o in g["Options"]:print("  ",g["Name"],"|",o["Name"],"|",len(o["Files"]),"files |",[(m["Type"],m["Manipulation"].get("Race",""),m["Manipulation"]["Slot"],hex(m["Manipulation"]["Entry"])) for m in o["Manipulations"]])
print("PACK",round(os.path.getsize(OUT)/1e6,1),"MB,",len(allf),"game files,",sum(len(rd(g)) for g in allf)//1000000,"MB unpacked; PROBLEMS:",err or "none")
