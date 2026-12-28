"""Add ear physics to a base .phyb: copies the Tamamo-headband ear simulator and retargets it to j_mimi_l / j_mimi_r.

Layout (from VFXEditor's PhybFormat): header ver(4) type(4) collisionOffset(4) simOffset(4); sim section = count(4),
then 72-byte simulator headers (8 count bytes, 32 bytes params, 8 offsets), offsets relative to simStart+4.
Chain = 48 bytes (u16 nColl, u16 nNodes, 5 floats, vec3 lastBoneOffset, u32 type, collOffset, nodeOffset). Node = 84 bytes.
"""
import struct
import numpy as np

SIM, CHAIN, NODE = 72, 48, 84


def parse(d):
    ver, typ, coll, sim = struct.unpack_from("<4I", d, 0)
    n = struct.unpack_from("<I", d, sim)[0] if sim < len(d) else 0
    sims = []
    for i in range(n):
        p = sim + 4 + i * SIM
        counts = list(d[p:p + 8]); params = d[p + 8:p + 40]; offs = list(struct.unpack_from("<8I", d, p + 40))
        chains = []
        for c in range(counts[2]):
            q = sim + 4 + offs[2] + c * CHAIN
            ncoll, nnode = struct.unpack_from("<HH", d, q)
            body = d[q + 4:q + 40]; co, no = struct.unpack_from("<II", d, q + 40)
            nodes = [d[sim + 4 + no + k * NODE: sim + 4 + no + (k + 1) * NODE] for k in range(nnode)]
            chains.append(dict(pos=q, ncoll=ncoll, body=body, co=co, no=no, nodes=nodes))
        sims.append(dict(pos=p, counts=counts, params=params, offs=offs, chains=chains))
    return dict(sim=sim, n=n, sims=sims)


def node_name(nd):
    return nd[:32].split(b"\0")[0].decode("ascii", "replace")


def rot(v, R):
    return struct.pack("<3f", *(R @ np.array(struct.unpack("<3f", v))))


def add_ears(base, donor, bone_map, rots):
    """base/donor: bytes. bone_map: {'j_ex_met_a': 'j_mimi_l', ...}. rots: {'j_ex_met_a': 3x3 donor-bone-local -> ear-bone-local}"""
    assert b"EPHB" not in base, "extended physics block present: not handled"
    assert b"j_mimi" not in base, "already has ear physics"
    b = parse(base); dn = parse(donor)
    assert dn["n"] == 1 and b["n"] >= 1
    ds = dn["sims"][0]
    assert ds["counts"] == [0, 0, 2, 0, 0, 0, 0, 0], ds["counts"]
    out = bytearray(base)
    ins = b["sim"] + 4 + b["n"] * SIM          # new header goes right after the existing ones
    # shift every stored offset that points past the insertion point
    for s in b["sims"]:
        for k, o in enumerate(s["offs"]):
            if o not in (0, 0xCCCCCCCC):
                struct.pack_into("<I", out, s["pos"] + 40 + k * 4, o + SIM)
        for ch in s["chains"]:
            for k, o in enumerate((ch["co"], ch["no"])):
                if o:
                    struct.pack_into("<I", out, ch["pos"] + 40 + k * 4, o + SIM)
    # new data appended at the end: chains then nodes
    end = len(base) + SIM
    rel = lambda absolute: absolute - b["sim"] - 4
    chain_pos = end
    node_pos = chain_pos + CHAIN * len(ds["chains"])
    chains = b""; nodes = b""
    for ch in ds["chains"]:
        src = node_name(ch["nodes"][0]); R = rots[src]
        body = bytearray(ch["body"]); body[20:32] = rot(bytes(body[20:32]), R)       # last bone offset
        chains += struct.pack("<HH", 0, len(ch["nodes"])) + bytes(body) + struct.pack("<II", 0, rel(node_pos + len(nodes)))
        for nd in ch["nodes"]:
            nd = bytearray(nd); nm = node_name(nd)
            if nm:
                new = bone_map[nm].encode()
                nd[:32] = new + b"\0" + b"\xfe" * (31 - len(new))
            nd[52:64] = rot(bytes(nd[52:64]), R)                                         # cone axis offset
            nd[64:76] = rot(bytes(nd[64:76]), R)                                         # constraint plane normal
            nodes += bytes(nd)
    hdr = bytes(ds["counts"]) + ds["params"] + struct.pack("<8I", 0, 0, rel(chain_pos), 0, 0, 0, 0, 0xCCCCCCCC)
    assert len(hdr) == SIM
    out[ins:ins] = hdr
    out += chains + nodes
    struct.pack_into("<I", out, b["sim"], b["n"] + 1)
    return bytes(out)


def describe(d):
    p = parse(d); res = []
    for s in p["sims"]:
        res.append([[node_name(n) for n in ch["nodes"]] for ch in s["chains"]])
    return res


if __name__ == "__main__":
    import sys
    d = open(sys.argv[1], "rb").read(); p = parse(d)
    for s in p["sims"]:
        print("sim counts", s["counts"], "offs", [hex(o) for o in s["offs"]], "gravity/wind", struct.unpack("<6f", s["params"][:24]), s["params"][24:].hex())
        for ch in s["chains"]:
            print("  chain coll", ch["ncoll"], "damp,maxspeed,fric,colldamp,repuls", np.round(struct.unpack("<5f", ch["body"][:20]), 3), "last", np.round(struct.unpack("<3f", ch["body"][20:32]), 4), "type", struct.unpack("<I", ch["body"][32:36])[0])
            for nd in ch["nodes"]:
                print("     ", repr(node_name(nd)), np.round(struct.unpack("<11f", nd[32:76]), 3), struct.unpack("<II", nd[76:84]))
