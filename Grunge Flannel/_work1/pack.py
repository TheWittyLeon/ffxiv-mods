"""python pack3.py : builds ../Fox Haori v0.2 (test).pmp and validates it by reading it back"""
import json,os,struct,sys,zipfile,re
W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,r"E:\custom14mods\_tools\scripts");from mdl_xform import Mdl
OUT=os.path.dirname(W)+"/Fox Haori v0.2 (test).pmp";RC={"miqote":("c0701","Miqote"),"lalafell":("c1101","Lalafell")}
def eqdp(slot,sid,e):return [{"Type":"Eqdp","Manipulation":{"Entry":e,"Gender":"Male","Race":r,"SetId":str(sid),"Slot":slot}} for _,r in RC.values()]
def eqp(slot,sid,e):return {"Type":"Eqp","Manipulation":{"Entry":e,"SetId":str(sid),"Slot":slot}}
TOP=eqdp("Body",870,12)+[eqp("Body",870,0x3F01)]
PIECES=[("Haori (default)","Body: Loose Fit Overshirt. Black haori with foxes and blossoms over the tee. Dye 1 = black part of the haori and the tee, dye 2 = coloured hem. The foxes and blossoms keep their own colours.","e0870","top","_haori",["top_fx_haori","top_fx_tee"],TOP),
 ("Long shirt","Body: Loose Fit Overshirt. Long open shirt with rolled sleeves over the tee. Dye 1 = shirt, dye 2 = tee.","e0870","top","_shirt",["top_fx_shirt","top_fx_tee","top_fx_tee2"],TOP),
 ("Tee only","Body: Loose Fit Overshirt. Just the black tee. Dye 1 = tee.","e0870","top","_tee",["top_fx_tee"],TOP),
 ("Trousers","Legs: Loose Fit Cargo Trousers. Dye 1 = trousers.","e0870","dwn","",["dwn_fx"],eqdp("Legs",870,192)+[eqp("Legs",870,0x61<<16)]),
 ("Shoes and socks","Feet: Loose Fit Shoes. Dye 1 = leather and socks, dye 2 = laces.","e0870","sho","",["sho_fx","sho_fx_sock"],eqdp("Feet",870,768)+[eqp("Feet",870,0x01<<32)]),
 ("Pendant","Neck: Faux Commander Necklace. The game does not allow dyes on this item.","a0162","nek","",["nek_fx"],eqdp("Neck",162,12))]
files={};opts=[]
for lab,desc,it,sl,v,mats,man in PIECES:
    F={};kind="accessory" if it[0]=="a" else "equipment"
    for who,(rc,_) in RC.items():
        F[f"chara/{kind}/{it}/model/{rc}{it}_{sl}.mdl"]=f"{W}/game/{who}/{rc}{it}_{sl}{v}.mdl"
        for g,l in json.load(open(f"{W}/game/{who}/files.json")).items():
            if v=="_shirt" and g.endswith("_fx_tee.mtrl"):continue
            if re.search("|".join(f"{it}_{m}(_norm|_mask|_id)?\\.(tex|mtrl)$" for m in mats),g):F[g]=l
    J={}
    for g,l in F.items():
        rel="files/"+(g if not v or not g.endswith(".mdl") else g[:-4]+v+".mdl");assert files.get(rel,l)==l;files[rel]=l;J[g]=rel.replace("/","\\")
    opts.append({"Name":lab,"Description":desc,"Files":J,"FileSwaps":{},"Manipulations":man})
meta={"FileVersion":3,"Name":"Fox Haori v0.2 (test)","Author":"Leon","Description":"Black haori with fox masks and cherry blossoms, or a long light shirt, over a tee, wide trousers and leather shoes. All models and textures made from scratch.\n\nFits male Miqo'te on TBSE-X and male Lalafell on FluxHD2. Other races keep the normal items, except female Lalafell, who share the male Lalafell models.\n\nEquip the Loose Fit Overshirt, Loose Fit Cargo Trousers, Loose Fit Shoes and Faux Commander Necklace. Best worn as a full set, because the skin hidden under each piece was removed. Pick the outer layer in the options.","Version":"0.2.0","Website":"","ModTags":[]}
grp=[{"Name":"Outer layer","Description":"What is worn over the tee.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":[dict(o,Priority=0) for o in opts[:3]]},
 {"Name":"Pieces","Description":"Turn the other pieces on or off.","Priority":0,"Type":"Multi","DefaultSettings":7,"Options":[dict(o,Priority=0) for o in opts[3:]]}]
if os.path.exists(OUT):os.replace(OUT,f"{W}/previous build.pmp")
with zipfile.ZipFile(OUT,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    J=lambda n,o:z.writestr(n,json.dumps(o,indent=2,ensure_ascii=False))
    J("meta.json",meta);J("default_mod.json",{"Name":"","Description":"","Files":{},"FileSwaps":{},"Manipulations":[]});J("group_001_outer layer.json",grp[0]);J("group_002_pieces.json",grp[1])
    for r,l in files.items():z.write(l,r)
# ---- read back
z=zipfile.ZipFile(OUT);assert z.testzip() is None;N=set(z.namelist());G=[json.loads(z.read(n)) for n in sorted(N) if n.startswith("group_")];used=set();err=[];tot={}
allf={}
for g in G:
    for o in g["Options"]:
        for q,l in o["Files"].items():
            k=q if not q.endswith(".mdl") else q+"|"+o["Name"];assert allf.get(k,l)==l,k;allf[k]=l
rd=lambda g:z.read(allf[g].replace("\\","/"))
OF={o["Name"]:o["Files"] for g in G for o in g["Options"]}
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
    if ".mdl|" not in g:continue
    here=OF[g.split("|")[1]]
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
        if f not in here:err.append("material "+f)
        else:
            um.add(f)
            for t_ in mt(f):
                if t_ not in here:err.append(f'{t_} not in the same option')
    tr=sum(q["ic"] for q in m.meshes[:m.lods[0][1]])//3;print(f"  {g.split('/')[-1]:24}{tr:6} tris  {len(b):2} bones  {[x.split('/')[-1] for x in ms]}")
for g in allf:
    if g.endswith(".mtrl") and g not in um:err.append("unused material "+g)
left={n for n in N if n.startswith("files/")}-used
if left:err.append(f"unused files {left}")
for g in G:
    for o in g["Options"]:print("  ",g["Name"],"|",o["Name"],"|",len(o["Files"]),"files |",[(m["Type"],m["Manipulation"].get("Race",""),m["Manipulation"]["Slot"],hex(m["Manipulation"]["Entry"])) for m in o["Manipulations"]])
print("PACK",round(os.path.getsize(OUT)/1e6,1),"MB,",len(allf),"game files,",sum(len(rd(g)) for g in allf)//1000000,"MB unpacked; PROBLEMS:",err or "none")
