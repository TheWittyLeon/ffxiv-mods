import json,os,subprocess,shutil
CT=r"E:\custom14mods\_tools\TexTools"; B=r"E:\custom14mods\_bases\The Body SE"
j=json.load(open(B+"/meta.json",encoding="utf-8-sig")); done=set()
L=[("DEFAULT",j.get("DefaultData") or {})]+[(g["Name"]+"/"+o["Name"],o) for g in j["Groups"] for o in g["Options"]]
for n,o in L:
    for a,b in (o.get("Files") or {}).items():
        if a.endswith(".mdl") and "c0101e0000" in a:
            s=a[-7:-4]; first=s not in done; print(s,"|",n,"USED" if first else "")
            if first:
                done.add(s); shutil.copy(os.path.join(B,b),"tmp_unwrap/i.mdl"); d=os.path.abspath(f"body/tbse_c0101e0000_{s}.db")
                subprocess.run([CT+r"\ConsoleTools.exe","/unwrap",os.path.abspath("tmp_unwrap/i.mdl"),d,a],cwd=CT,capture_output=True); print(os.path.exists(d))
