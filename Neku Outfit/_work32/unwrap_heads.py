# reuses the ConsoleTools /unwrap route from Outfit Ports/_work/unwrap.py ; sources are copied, never edited
import subprocess,os,shutil
CT=r"E:\custom14mods\_tools\TexTools"; W=os.path.dirname(os.path.abspath(__file__)); S=r"E:\custom14mods\Cat Ears Flux\_work"
for src,race,part in [("miqo_face/c0701f0001_fac.mdl","c0701","face"),("miqo_face/hairs/c0701h0001_hir.mdl","c0701","hair"),("c1101f0001_fac.mdl","c1101","face"),("c1101h0001_hir.mdl","c1101","hair")]:
    n=os.path.basename(src)[:-4]; d=os.path.join(W,"heads",n); os.makedirs(d,exist_ok=True); i=os.path.join(d,"i.mdl"); shutil.copy(os.path.join(S,src),i)
    o=os.path.join(d,n+".db"); gp=f"chara/human/{race}/obj/{part}/{n[5:10]}/model/{n}.mdl"
    r=subprocess.run([os.path.join(CT,"ConsoleTools.exe"),"/unwrap",i,o,gp],cwd=CT,capture_output=True,text=True,errors="replace")
    print(n,os.path.exists(o),os.listdir(d),(r.stdout+r.stderr)[-200:])
