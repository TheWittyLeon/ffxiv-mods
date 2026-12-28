import json,sys
for m in("nevermore","ballbusters","kiryu"):
    j=json.load(open(m+"/src/meta.json",encoding="utf-8-sig"));print("=====",m,j["Name"])
    d=j.get("DefaultData") or {}
    L=[("DEFAULT",d)]+[(g["Name"]+"/"+o["Name"],o) for g in j.get("Groups") or [] for o in g["Options"]]
    for n,o in L:
        print(" O",n,"swaps",o.get("FileSwaps"),"manip",json.dumps(o.get("Manipulations"))[:400])
        for a,b in (o.get("Files") or {}).items():
            if "c1101" in a or "mtrl" in a or m!="nevermore": print("    ",a)
