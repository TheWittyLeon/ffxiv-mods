import zipfile,json,os,subprocess
P="E:/custom14mods/Cat Ears Flux/Kitty Ears - real ears (Miqote + Lalafell).pmp";W="E:/custom14mods/Neku Outfit/_work/ears";CT=r"E:\custom14mods\_tools\TexTools"
z=zipfile.ZipFile(P);low={n.lower().replace("\\","/"):n for n in z.namelist()}
g={i:json.loads(z.read(n)) for i,n in((int(n.split("_")[1]),n) for n in z.namelist() if n.startswith("group_"))}
def grab(gr,opt,game,name):
    rel=g[gr]["Options"][opt]["Files"][game];d=f"{W}/{name}";os.makedirs(d,exist_ok=True);open(d+"/i.mdl","wb").write(z.read(low[rel.lower().replace("\\","/")]))
    r=subprocess.run([CT+r"\ConsoleTools.exe","/unwrap",(d+"/i.mdl").replace("/","\\"),(d+"/o.db").replace("/","\\"),game],cwd=CT,capture_output=True,text=True,errors="replace");print(name,rel,os.path.exists(d+"/o.db"),len(os.listdir(d)))
for race,gr,hg in(("c0701",1,3),("c1101",2,4)):
    F=f"chara/human/{race}/obj/face/f0001/model/{race}f0001_fac.mdl";grab(gr,0,F,race+"_face");grab(gr,2,F,race+"_face_xl")
    for h in("0154","0107"):grab(hg,0,f"chara/human/{race}/obj/hair/h{h}/model/{race}h{h}_hir.mdl",f"{race}_h{h}")
for k in("kittyears_n.tex","kittyears_m.tex"):
    n=next(v for q,v in low.items() if q.startswith("base/") and q.endswith(k));open(f"{W}/{k}","wb").write(z.read(n))
