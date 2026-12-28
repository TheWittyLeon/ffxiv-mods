import sqlite3,glob,numpy as np
c=sqlite3.connect("file:nevermore/c1101e0130_top.db?mode=ro",uri=True)
for n,s in c.execute("select name,sql from sqlite_master where type='table'"): print(s)
def load(f):
    c=sqlite3.connect(f"file:{f}?mode=ro",uri=True); c.row_factory=sqlite3.Row
    return c
for f in sorted(glob.glob("nevermore/*.db")+glob.glob("ballbusters/*.db")+glob.glob("kiryu/*.db")+glob.glob("body/*.db")):
    c=load(f); print("==",f)
    mats={r["material_id"]:r["name"] for r in c.execute("select * from materials")}
    ms={r["mesh"]:dict(r) for r in c.execute("select * from meshes")}
    for p in c.execute("select * from parts order by mesh,part"):
        v=np.array([tuple(r) for r in c.execute("select position_x,position_y,position_z from vertices where mesh=? and part=?",(p["mesh"],p["part"]))])
        n=c.execute("select count(*) from indices where mesh=? and part=?",(p["mesh"],p["part"])).fetchone()[0]//3
        if len(v): print("  ",p["mesh"],p["part"],mats.get(ms[p["mesh"]].get("material_id")),p["attributes"],len(v),n,v.min(0).round(3),v.max(0).round(3))
    try: print("  shapes",c.execute("select shape,mesh,part,count(*) from shape_vertices group by 1,2,3").fetchall().__len__(),[r[0] for r in c.execute("select distinct shape from shape_vertices")])
    except Exception as e: print(e)
