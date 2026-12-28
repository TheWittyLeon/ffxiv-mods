import subprocess,os,glob,shutil
CT=r"E:\custom14mods\_tools\TexTools"; W=os.path.abspath(".")
B=r"E:\custom14mods\_bases"
jobs=[]
for f in glob.glob("nevermore/src/**/*.mdl",recursive=True): 
    n=os.path.basename(f)
    if n[:5] in("c1101","c0101"): jobs.append((f,"nevermore/"+n[:-4]+".db",f"chara/equipment/{n[5:10]}/model/{n}"))
for m in("ballbusters","kiryu"):
    for f in glob.glob(m+"/src/**/*.mdl",recursive=True):
        n=os.path.basename(f); 
        if n[:5] in("c1101","c0101"): jobs.append((f,m+"/"+n[:-4]+".db",f"chara/equipment/{n[5:10]}/model/{n}"))
for tag,d in(("flux","FluxHD2"),("ivcs","[IVCS] FluxHD2")):
    import json
    j=json.load(open(os.path.join(B,d,"meta.json"),encoding="utf-8-sig"))
    want={}
    for g in j["Groups"]:
        for o in g["Options"]:
            for a,b in (o.get("Files") or {}).items():
                n=os.path.basename(a)
                if n.endswith(".mdl") and "e0000" in n and n[:5] in("c1101","c1201"):
                    if "SmallClothes" in g["Name"] and o["Name"] not in("Vanilla","(SFW) Default"): print("other opt",tag,g["Name"],o["Name"],n); continue
                    if "[+]" in g["Name"]: continue
                    want[n]=(b,g["Name"],o["Name"])
    for n,(b,g,o) in want.items(): print(tag,n,g,o); jobs.append((os.path.join(B,d,b),f"body/{tag}_{n[:-4]}.db",f"chara/equipment/e0000/model/{n}"))
os.makedirs("body",exist_ok=True)
for s,dst,gp in jobs:
    s=os.path.abspath(s); dst=os.path.abspath(dst)
    tmp=os.path.join(W,"tmp_unwrap"); shutil.rmtree(tmp,ignore_errors=True); os.makedirs(tmp)
    shutil.copy(s,os.path.join(tmp,"i.mdl"))
    r=subprocess.run([os.path.join(CT,"ConsoleTools.exe"),"/unwrap",os.path.join(tmp,"i.mdl"),dst,gp],cwd=CT,capture_output=True,text=True,errors="replace")
    print(os.path.exists(dst),os.path.basename(dst),(r.stdout+r.stderr).strip()[-150:] if not os.path.exists(dst) else "")
