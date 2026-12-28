"""Read / rewrite texture paths in an FFXIV .mtrl (rebuilds the string table).

Usage: python mtrl_paths.py <in.mtrl>                       -> list strings
       python mtrl_paths.py <in.mtrl> <out.mtrl> old=new ... -> replace texture paths
"""
import struct, sys


def parse(d):
    sig, fsize, dsize, ssize, shp_off, ntex, nuv, ncs, addl = struct.unpack_from("<IHHHHBBBB", d, 0)
    p = 16
    tex = [struct.unpack_from("<HH", d, p + i * 4) for i in range(ntex)]; p += ntex * 4
    uv = [struct.unpack_from("<HH", d, p + i * 4) for i in range(nuv)]; p += nuv * 4
    cs = [struct.unpack_from("<HH", d, p + i * 4) for i in range(ncs)]; p += ncs * 4
    sb = d[p:p + ssize]

    def s(o):
        return sb[o:sb.index(b"\0", o)].decode()
    return dict(sig=sig, dsize=dsize, tex=tex, uv=uv, cs=cs, shp=s(shp_off), table_end=p, rest=d[p + ssize:],
                tex_s=[s(o) for o, _ in tex], uv_s=[s(o) for o, _ in uv], cs_s=[s(o) for o, _ in cs], addl=addl)


def build(m, tex_s):
    strings = bytearray()

    def add(x):
        o = len(strings)
        strings.extend(x.encode() + b"\0")
        return o
    tex_o = [add(x) for x in tex_s]
    uv_o = [add(x) for x in m["uv_s"]]
    cs_o = [add(x) for x in m["cs_s"]]
    shp_o = add(m["shp"])
    while len(strings) % 4:
        strings.append(0)
    body = bytearray()
    for (o, (_, fl)) in zip(tex_o, m["tex"]):
        body += struct.pack("<HH", o, fl)
    for (o, (_, fl)) in zip(uv_o, m["uv"]):
        body += struct.pack("<HH", o, fl)
    for (o, (_, fl)) in zip(cs_o, m["cs"]):
        body += struct.pack("<HH", o, fl)
    total = 16 + len(body) + len(strings) + len(m["rest"])
    hdr = struct.pack("<IHHHHBBBB", m["sig"], total & 0xFFFF, m["dsize"], len(strings), shp_o,
                      len(tex_s), len(m["uv"]), len(m["cs"]), m["addl"])
    return bytes(hdr + body + strings + m["rest"])


if __name__ == "__main__":
    d = open(sys.argv[1], "rb").read()
    m = parse(d)
    if len(sys.argv) == 2:
        print("shader:", m["shp"]); print("tex:", m["tex_s"]); print("uv:", m["uv_s"]); print("cs:", m["cs_s"])
        assert build(m, m["tex_s"]) == d, "round-trip mismatch"
        print("round-trip OK")
    else:
        repl = dict(a.split("=", 1) for a in sys.argv[3:])
        new = [repl.get(t, t) for t in m["tex_s"]]
        open(sys.argv[2], "wb").write(build(m, new))
        print(new)
