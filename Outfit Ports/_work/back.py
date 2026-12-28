"""unwrap finished mdl again and compare with the db that made it: positions, weights, normals"""
import sys,subprocess,os,glob,numpy as np
from geo import load
CT=r"E:\custom14mods\_tools\TexTools";n=sys.argv[1]
for f in sorted(glob.glob(n+"/out/*.mdl")):
    nm=os.path.basename(f)[:-4].split("_",1)[1];t=os.path.abspath("tmp_unwrap/b_"+os.path.basename(f)+".db")
    if os.path.exists(t):os.remove(t)
    subprocess.run([CT+r"\ConsoleTools.exe","/unwrap",os.path.abspath(f),t,f"chara/equipment/{nm[5:10]}/model/c1101{nm[5:]}.mdl"],cwd=CT,capture_output=True)
    a=load(f[:-4]+".db");b=load(t);same=len(a["P"])==len(b["P"])
    print(os.path.basename(f),len(a["P"]),len(b["P"]),"pos mm %.3f"%(np.abs(a["P"]-b["P"]).max()*1000) if same else "", "wt diff %.3f"%max(abs(x.get(k,0)-y.get(k,0)) for x,y in zip(a["W"],b["W"]) for k in {*x,*y}) if same else "","maxbones",max(len(x) for x in b["W"]),"iv" ,sum(any(k.startswith("iv_") for k in x) for x in b["W"]),"N dot min %.2f"%((a["N"]*b["N"]).sum(1).min()) if same else "")
