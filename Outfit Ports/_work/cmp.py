import sqlite3,numpy as np,json,glob,os
def g(f):
    c=sqlite3.connect(f"file:{f}?mode=ro",uri=True)
    v=np.array(c.execute("select position_x,position_y,position_z from vertices order by mesh,part,vertex_id").fetchall())
    b=set(r[0] for r in c.execute("select distinct name from bones")); return v,b
for s in("top","dwn","sho","glv"):
    for a,b in(("flux_c1101","flux_c1201"),("flux_c1101","ivcs_c1101"),("flux_c1201","ivcs_c1201")):
        va,ba=g(f"body/{a}e0000_{s}.db");vb,bb=g(f"body/{b}e0000_{s}.db")
        d=np.array([np.sqrt(((vb-p)**2).sum(1)).min() for p in va[::3]])
        print(s,a,b,"max mm",(d.max()*1000).round(2),"mean",(d.mean()*1000).round(3),"bones only in a",ba-bb,"only b",bb-ba)
for m in("fluxhd","ivcs"):
    d="/custom14mods/_bases/"+("FluxHD2" if m=="fluxhd" else "[IVCS] FluxHD2")
    j=json.load(open("E:"+d+"/meta.json",encoding="utf-8-sig"))
    L=[("DEFAULT",j.get("DefaultData") or {})]+[(g["Name"]+"/"+o["Name"],o) for g in j["Groups"] for o in g["Options"]]
    for n,o in L:
        fs=[a for a in (o.get("Files")or{}) if "mtrl" in a or "skl" in a or "phy" in a]
        if fs: print(m,n,fs)
        if o.get("Manipulations"): print(m,n,json.dumps(o["Manipulations"])[:600])
p=os.path.expandvars(r"%APPDATA%\XIVLauncher\pluginConfigs\Penumbra\collections")
for f in glob.glob(p+"/*.json"):
    j=json.load(open(f,encoding="utf-8-sig"));print(j["Name"],len(j["Settings"]))
    for k,v in j["Settings"].items():
        if any(x in k for x in("Flux","NEVERMORE","Ball Bust","Kiryu")): print("   ",k,json.dumps(v)[:900])
