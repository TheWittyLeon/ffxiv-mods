"""python pack.py <nevermore|ballbusters|kiryu>  -> wraps out/*.db to mdl, verifies, builds the pmp"""
import json,os,sys,shutil,subprocess,struct,zipfile,sqlite3,re
sys.path.insert(0,r"E:\custom14mods\_tools\scripts")
from mdl_xform import Mdl
import tex2png
CT=r"E:\custom14mods\_tools\TexTools";W=os.path.abspath(".")
def wrap(name):
    o=f"{name}/out"
    for f in sorted(os.listdir(o)):
        if not f.endswith(".db"):continue
        v,n=f[:-3].split("_",1);item=n[5:10];db=os.path.join(W,o,f);out=db[:-3]+".mdl"
        if os.path.exists(out) and os.path.getmtime(out)>os.path.getmtime(db):continue
        r=subprocess.run([CT+r"\ConsoleTools.exe","/wrap",db,out,f"chara/equipment/{item}/model/c1101{n[5:]}.mdl","/mats"],cwd=CT,capture_output=True,text=True)
        assert "saved" in r.stdout.lower(),r.stdout[-800:]+r.stderr[-300:]
        c=sqlite3.connect(db);exp=[x[0] for x in c.execute("select name from materials order by material_id")];tot=[c.execute("select count(*) from indices where mesh=?",(i,)).fetchone()[0] for i in range(len(exp))]
        m=Mdl(out);ms=[x for x in m.strings() if x.endswith(".mtrl")];n0=m.lods[0][1]
        got=[ms[q["mat"]] for q in m.meshes[:n0]];ic=[q["ic"] for q in m.meshes[:n0]]
        assert got==exp and ic==tot,(got,exp,ic,tot)
        P=[p for q in m.positions()[:n0] for p in q];lo=[min(p[k] for p in P) for k in range(3)];hi=[max(p[k] for p in P) for k in range(3)]
        d=c.execute("select min(position_y),max(position_y),max(position_x) from vertices").fetchone()
        assert abs(lo[1]-d[0])<.002 and abs(hi[1]-d[1])<.002 and abs(hi[0]-d[2])<.002,(lo,hi,d)
        print("ok",f,"ver",hex(m.version),"attrs",[x for x in m.strings() if x.startswith("atr") or "heels" in x])
def bc7(src,dst,tmp="tmp_tex"):
    os.makedirs(tmp,exist_ok=True);tex2png.conv(src,tmp,"t")
    subprocess.run([tex2png.TC,"-nologo","-y","-f","BC7_UNORM","-m","0","-o",tmp,tmp+"/t.png"],check=True,stdout=subprocess.DEVNULL)
    dds=open(tmp+"/t.dds","rb").read();h,w=struct.unpack_from("<II",dds,12);data=dds[148:];offs=[];o=80;a,b=w,h
    while a>=4 and b>=4 and len(offs)<13:offs.append(o);o+=(a//4)*(b//4)*16;a//=2;b//=2
    hdr=struct.pack("<IIHHHBB",0x800000,0x6432,w,h,1,len(offs),0)+struct.pack("<3I",0,1,2)+struct.pack("<13I",*(offs+[0]*(13-len(offs))))
    open(dst,"wb").write(hdr+data[:o-80])
def build(name,title,meta,files,manips,items,compress=lambda g:not g.endswith("_id.tex"),swaps=None):
    """files {game: local}; items: list of (label, desc, itemcode, slot)"""
    mod=f"{name}/mod";shutil.rmtree(mod,ignore_errors=True);os.makedirs(mod);df={}
    for g,l in files.items():
        rel="files/"+g;os.makedirs(os.path.dirname(f"{mod}/{rel}"),exist_ok=True)
        if g.endswith(".tex") and compress(g):bc7(l,f"{mod}/{rel}")
        else:shutil.copyfile(l,f"{mod}/{rel}")
        df[g]=rel.replace("/","\\")
    json.dump({"FileVersion":3,"Name":title,**meta},open(f"{mod}/meta.json","w",encoding="utf-8"),indent=2,ensure_ascii=False)
    json.dump({"Name":"","Description":"","Files":df,"FileSwaps":swaps or {},"Manipulations":manips},open(f"{mod}/default_mod.json","w"),indent=2)
    opts=[]
    for v,lab,desc in(("ivcs","[IVCS] FluxHD2","For the [IVCS] FluxHD2 body and skeleton."),("flux","FluxHD2 (no IVCS)","For the plain FluxHD2 body on the normal skeleton.")):
        fs={}
        for f in sorted(os.listdir(f"{name}/out")):
            if f.startswith(v+"_") and f.endswith(".mdl"):
                n=f[len(v)+1:];g=f"chara/equipment/{n[5:10]}/model/{n}";rel=f"models/{v}/{n}";os.makedirs(f"{mod}/models/{v}",exist_ok=True);shutil.copyfile(f"{name}/out/{f}",f"{mod}/{rel}");fs[g]=rel.replace("/","\\")
        opts.append({"Name":lab,"Description":desc,"Files":fs,"FileSwaps":{},"Manipulations":[]})
    json.dump({"Name":"Body","Description":"Pick the Flux body you use.","Priority":0,"Type":"Single","DefaultSettings":0,"Options":opts},open(f"{mod}/group_001_body.json","w"),indent=2)
    out=f"../{title}.pmp"
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for r,_,fs in os.walk(mod):
            for f in fs:p=os.path.join(r,f);z.write(p,os.path.relpath(p,mod))
    # every referenced file must exist in the pack, every referenced texture must be provided or vanilla
    z=zipfile.ZipFile(out);names=set(z.namelist())
    for d in [json.load(open(f"{mod}/default_mod.json"))]+opts:
        for g,l in d["Files"].items():assert l.replace("\\","/") in names,l
    for g,l in df.items():
        if g.endswith(".mtrl"):
            for t in re.findall(rb"[\w./-]+\.tex",open(f"{mod}/"+l.replace("\\","/"),"rb").read()):
                if t.decode() not in df and t.decode() not in (swaps or {}):print("  NOT IN PACK",g[-26:],t.decode())
    print("PACK",out,round(os.path.getsize(out)/1e6,1),"MB")
def eqdp(item,slot,e):
    return [{"Type":"Eqdp","Manipulation":{"Entry":e,"Gender":g,"Race":"Lalafell","SetId":str(item),"Slot":slot}} for g in("Male","Female")]
def src_manips(name):
    j=json.load(open(f"{name}/src/meta.json",encoding="utf-8-sig"));L=list((j.get("DefaultData")or{}).get("Manipulations")or[])
    for g in j.get("Groups")or[]:
        for o in g["Options"]:L+=o.get("Manipulations")or[]
    return L
if __name__=="__main__":
    n=sys.argv[1];wrap(n)
    if n=="nevermore":
        j=json.load(open("nevermore/up/x/meta.json",encoding="utf-8-sig"))["DefaultData"]["Files"]
        build(n,"NEVERMORE Tank Top - FluxHD2 Lalafell",dict(Author="Afterglow Studios, FluxHD2 refit for Leon",Description="NEVERMORE tank top refitted to FluxHD2 for male and female Lalafell.\n\nExtreme Survival Shirt (e6025) = racerback cut. The 'for Men' item (e0130) = men's cut.\nNeeds FluxHD2 (by Miles) for the skin. Pick your body in the options.\n\nCredits: design Afterglow Studios, tank top Solona's Canvas, first Lalafell port apyr, FluxHD2 Miles. Personal refit, not for redistribution.",Version="1.0.0",Website="",ModTags=[]),
              {g:"nevermore/up/x/"+l.replace("\\","/") for g,l in j.items()},src_manips(n)+eqdp(6025,"Body",12)+eqdp(130,"Body",12),None)
    def dd(n,keep):
        F=json.load(open(f"{n}/src/meta.json",encoding="utf-8-sig"))["DefaultData"]["Files"]
        return {g:f"{n}/src/"+l.replace("\\","/") for g,l in F.items() if keep(g)}
    if n=="ballbusters":
        build(n,"Ball Busters - FluxHD2 Lalafell",dict(Author="Ivary Spice / Bizu, FluxHD2 refit for Leon",Description="Ball Busters platform boots refitted from Midlander to FluxHD2, for male and female Lalafell (item e6003).\nNeeds FluxHD2 (by Miles). Pick your body in the options.\n\nCredits: Shining Nikki port by Bizu, TBSE port by Ivary Spice, FluxHD2 by Miles. Personal refit, not for redistribution.",Version="1.0.0",Website="",ModTags=[]),
              dd(n,lambda g:not g.endswith(".mdl") and "sho_a" not in g and "v01_" not in g),[m for m in src_manips(n) if m["Type"]=="Imc"]+eqdp(6003,"Feet",768),None)
    if n=="kiryu":
        build(n,"Casual Kiryu Pants (Abyssos Culottes) - FluxHD2 Lalafell",dict(Author="@heiwa.astralis, FluxHD2 refit for Leon",Description="The Dyable Casual Kiryu pants on Abyssos Culottes of Casting (e0809), refitted from Midlander to FluxHD2 for male and female Lalafell.\nPick your body in the options.\n\nCredits: Dyable Casual Kiryu - Yakuza 6 - TBSE by @heiwa.astralis, FluxHD2 by Miles. Personal refit, not for redistribution.",Version="1.0.0",Website="",ModTags=[]),
              dd(n,lambda g:not g.endswith(".mdl") and "dwn_a.mtrl" not in g),src_manips(n)+eqdp(809,"Legs",192),None)
