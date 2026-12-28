"""Make 9x9 'forward/back' x 'apart' copies of an ear model inside a TexTools .db, tagged with
atrx_epf_{m4..p4} / atrx_eps_{m4..p4} attributes (same scheme as 'Viera Ears Collection - Bunny Crown').

Offsets (dx, dy, dz per step) are measured from the guide model so ears slide along the skull.
Usage: python ear_offsets_db.py <guide.db> <in.db> <out.db>
"""
import shutil, sqlite3, sys

STEPS = ["m4", "m3", "m2", "m1", "p0", "p1", "p2", "p3", "p4"]


def measure(guide):
    c = sqlite3.connect(guide)

    def cen(attrs):
        p = c.execute("select part from parts where mesh=0 and attributes=?", (attrs,)).fetchone()[0]
        rows = c.execute("select position_x,position_y,position_z from vertices where mesh=0 and part=? and position_x>0", (p,)).fetchall()
        return [sum(r[i] for r in rows) / len(rows) for i in range(3)]
    base = cen("atrx_epf_p0,atrx_eps_p0")
    fwd = {s: [a - b for a, b in zip(cen(f"atrx_epf_{s},atrx_eps_p0"), base)] for s in STEPS}
    apart = {s: [a - b for a, b in zip(cen(f"atrx_epf_p0,atrx_eps_{s}"), base)] for s in STEPS}
    return fwd, apart  # apart dx measured on the left (+x) ear


def main(guide, src, out, material=None, uv_from=None, uv_to=None):
    """material: rename material 0; uv_from/uv_to: (u0,u1,v0,v1) linear UV remap."""
    fwd, apart = measure(guide)
    shutil.copyfile(src, out)
    c = sqlite3.connect(out)
    if material:
        c.execute("update materials set name=? where material_id=0", (material,))
    if uv_from:
        (a0, a1, b0, b1), (c0, c1, d0, d1) = uv_from, uv_to
        c.execute("update vertices set uv_1_u = ? + (uv_1_u - ?) * ?, uv_1_v = ? + (uv_1_v - ?) * ?",
                  (c0, a0, (c1 - c0) / (a1 - a0), d0, b0, (d1 - d0) / (b1 - b0)))
    cols = [r[1] for r in c.execute("pragma table_info(vertices)")]
    ix, iy, iz = cols.index("position_x"), cols.index("position_y"), cols.index("position_z")
    meshes = [m for (m,) in c.execute("select distinct mesh from parts")]
    for mesh in meshes:
        parts = c.execute("select part,name,attributes from parts where mesh=?", (mesh,)).fetchall()
        verts = {p: c.execute("select * from vertices where mesh=? and part=? order by vertex_id", (mesh, p)).fetchall() for p, _, _ in parts}
        idx = {p: c.execute("select * from indices where mesh=? and part=? order by index_id", (mesh, p)).fetchall() for p, _, _ in parts}
        c.execute("delete from parts where mesh=?", (mesh,))
        c.execute("delete from vertices where mesh=?", (mesh,))
        c.execute("delete from indices where mesh=?", (mesh,))
        new_part = 0
        for f in STEPS:
            for s in STEPS:
                for p, name, attrs in parts:
                    if not verts[p]:
                        continue
                    a = ",".join(x for x in [attrs, f"atrx_epf_{f}", f"atrx_eps_{s}"] if x)
                    c.execute("insert into parts(mesh,part,name,attributes) values(?,?,?,?)", (mesh, new_part, f"Part {new_part}", a))
                    for v in verts[p]:
                        v = list(v)
                        side = 1 if v[ix] >= 0 else -1
                        v[1] = new_part
                        v[ix] += fwd[f][0] * side + apart[s][0] * side
                        v[iy] += fwd[f][1] + apart[s][1]
                        v[iz] += fwd[f][2] + apart[s][2]
                        c.execute(f"insert into vertices values({','.join('?' * len(v))})", v)
                    for r in idx[p]:
                        r = list(r)
                        r[1] = new_part
                        c.execute(f"insert into indices values({','.join('?' * len(r))})", r)
                    new_part += 1
    c.commit()
    print("parts:", c.execute("select count(*) from parts").fetchone()[0], "verts:", c.execute("select count(*) from vertices").fetchone()[0])
    print("fwd step dz:", [round(fwd[s][2], 4) for s in STEPS])
    print("apart step dx:", [round(apart[s][0], 4) for s in STEPS])


if __name__ == "__main__":
    import json
    kw = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    main(*sys.argv[1:4], **kw)
