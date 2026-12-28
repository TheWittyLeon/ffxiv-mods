"""write new positions/normals/weights into a TexTools db, and assemble meshes from several dbs"""
import sqlite3,shutil
VT=None
def norm8(d,n=8):
    x=sorted(d.items(),key=lambda t:-t[1])[:n];s=sum(w for _,w in x);return [(b,w/s) for b,w in x]
def assemble(template,out,meshes):
    """meshes: list of dict(src db, src mesh, parts(None or list), material '/mt_x.mtrl', attrs {part:str}|None, P,N,W arrays keyed by geo key dict or None)
    output has these meshes in order, one material row each"""
    shutil.copyfile(template,out);c=sqlite3.connect(out)
    for t in("vertices","indices","shape_vertices","parts","meshes","bones","materials"):c.execute(f"delete from {t}")
    cols=[r[1] for r in c.execute("pragma table_info(vertices)")]
    model=c.execute("select model from models").fetchone()
    skn={r[0] for r in c.execute("select name from skeleton")}
    for mi,m in enumerate(meshes):
        s=sqlite3.connect(f"file:{m['src']}?mode=ro",uri=True);sm=m["mesh"]
        c.execute("insert into meshes values(?,?,?,?,?)",(mi,model[0] if model else 0,mi,f"Group {mi}","Standard"))
        c.execute("insert into materials(material_id,name) values(?,?)",(mi,m["material"]))
        names=dict(s.execute("select bone_id,name from bones where mesh=?",(sm,)).fetchall());idx={}
        def bid(n):
            if n not in idx:idx[n]=len(idx)
            return idx[n]
        pn=0
        for part,attr in s.execute("select part,attributes from parts where mesh=? order by part",(sm,)).fetchall():
            if m.get("parts") is not None and part not in m["parts"]:continue
            rows=s.execute("select %s from vertices where mesh=? and part=? order by vertex_id"%",".join(cols),(sm,part)).fetchall()
            tri=[r[0] for r in s.execute("select vertex_id from indices where mesh=? and part=? order by index_id",(sm,part))]
            if m.get("drop"):   # drop(part, vid) -> True removes any triangle fully made of dropped verts
                tri=[v for i in range(0,len(tri),3) if not all(m["drop"].get((sm,part,x),False) for x in tri[i:i+3]) for v in tri[i:i+3]]
            use=sorted(set(tri));re={v:i for i,v in enumerate(use)}
            if not use:continue
            at=(m["attrs"].get(part,"") if m.get("attrs") is not None else attr) or ""
            c.execute("insert into parts values(?,?,?,?)",(mi,pn,f"Part {pn}",at))
            for r in rows:
                d=dict(zip(cols,r));k=(sm,part,d["vertex_id"])
                if d["vertex_id"] not in re:continue
                d["mesh"]=mi;d["part"]=pn;d["vertex_id"]=re[d["vertex_id"]]
                if m.get("P") is not None:d["position_x"],d["position_y"],d["position_z"]=map(float,m["P"][k])
                if m.get("N") is not None:
                    d["normal_x"],d["normal_y"],d["normal_z"]=map(float,m["N"][k])
                w=norm8(m["W"][k]) if m.get("W") is not None else norm8({names[d[f"bone_{i}_id"]]:d[f"bone_{i}_weight"] for i in range(1,9) if d[f"bone_{i}_weight"]})
                for i in range(1,9):
                    b,x=w[i-1] if i<=len(w) else (None,0)
                    d[f"bone_{i}_id"]=bid(b) if b else None;d[f"bone_{i}_weight"]=x if b else None
                c.execute("insert into vertices values(%s)"%",".join("?"*len(cols)),[d[x] for x in cols])
            c.executemany("insert into indices values(?,?,?,?)",[(mi,pn,i,re[v]) for i,v in enumerate(tri)])
            if m.get("shapes",False):
                for sh,v,x,y,z in s.execute("select shape,vertex_id,position_x,position_y,position_z from shape_vertices where mesh=? and part=?",(sm,part)).fetchall():
                    if v in re:c.execute("insert into shape_vertices values(?,?,?,?,?,?,?)",(sh,mi,pn,re[v],x,y,z))
            pn+=1
        c.executemany("insert into bones values(?,?,?)",[(mi,i,n) for n,i in idx.items()])
        for k in m.get("sk_from",[]) :pass
        for r in s.execute("select * from skeleton").fetchall():
            if r[0] not in skn:c.execute("insert into skeleton values(%s)"%",".join("?"*len(r)),r);skn.add(r[0])
    c.commit();c.close()
