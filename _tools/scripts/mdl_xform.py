"""Minimal FFXIV .mdl editor: apply an affine transform to vertex positions and rename material strings.

Handles MDL v5/v6 (Dawntrail). Only positions are moved; with a uniform scale and tiny rotation the
normals/tangents stay valid enough, but the rotation matrix is also applied to normals if present as float.

Usage (as module):
    m = Mdl(path); m.positions() -> list of (mesh_index, [(x,y,z), ...])
    m.transform(M4x4 game-space); m.replace_string(old, new); m.save(path)
"""
import struct

USAGE_POSITION, USAGE_NORMAL = 0, 3
TYPE_FLOAT3, TYPE_FLOAT4, TYPE_HALF4 = 2, 3, 14


def half_to_float(h):
    return struct.unpack("<e", struct.pack("<H", h))[0]


class Mdl:
    def __init__(self, path):
        self.data = bytearray(open(path, "rb").read())
        d = self.data
        (self.version, self.stack_size, self.runtime_size, self.decl_count, self.mat_count) = struct.unpack_from("<IIIHH", d, 0)
        self.vertex_offset = struct.unpack_from("<3I", d, 0x10)
        self.index_offset = struct.unpack_from("<3I", d, 0x1C)
        self.lod_count = d[0x40]
        base = 0x44
        self.decls = []
        for i in range(self.decl_count):
            elems = []
            for e in range(17):
                stream, off, typ, usage, uidx = struct.unpack_from("<5B", d, base + i * 136 + e * 8)
                if stream == 255:
                    break
                elems.append((stream, off, typ, usage, uidx))
            self.decls.append(elems)
        p = base + self.decl_count * 136
        self.string_count, self.string_size = struct.unpack_from("<HxxI", d, p)
        self.string_block = (p + 8, p + 8 + self.string_size)
        p = p + 8 + self.string_size
        hdr = struct.unpack_from("<f9HBBHBBff", d, p)
        (self.radius, self.mesh_count, self.attr_count, self.submesh_count, self.mat_count2,
         self.bone_count, self.bone_table_count, self.shape_count, self.shape_mesh_count,
         self.shape_value_count, self.lod_count2, self.flags1, self.element_id_count,
         self.terrain_shadow_mesh_count, self.flags2, _, _) = hdr
        p += 56
        p += self.element_id_count * 32
        self.lods = []
        for i in range(3):
            self.lods.append(struct.unpack_from("<HHHHHHHHHHff12I", d, p + i * 60))
        p += 3 * 60
        if self.flags2 & 0x10:  # extra LODs
            p += 3 * 40
        self.mesh_offset = p
        self.meshes = []
        for i in range(self.mesh_count):
            vc, _pad, ic, mat, sm, smc, bt, start = struct.unpack_from("<HHIHHHHI", d, p + i * 36)
            vbo = struct.unpack_from("<3I", d, p + i * 36 + 20)
            stride = struct.unpack_from("<3B", d, p + i * 36 + 32)
            streams = d[p + i * 36 + 35]
            self.meshes.append(dict(vc=vc, ic=ic, mat=mat, vbo=vbo, stride=stride, streams=streams))
        # which LOD each mesh belongs to, for vertex buffer base offset
        self.mesh_lod = []
        for mi in range(self.mesh_count):
            lod = 0
            for li in range(3):
                mesh_index, mesh_cnt = self.lods[li][0], self.lods[li][1]
                if mesh_index <= mi < mesh_index + mesh_cnt:
                    lod = li
            self.mesh_lod.append(lod)

    def _elem(self, mi, usage):
        for e in self.decls[mi]:
            if e[3] == usage and e[4] == 0:
                return e
        return None

    def _vaddr(self, mi, stream, vi):
        m = self.meshes[mi]
        return self.vertex_offset[self.mesh_lod[mi]] + m["vbo"][stream] + vi * m["stride"][stream]

    def _read3(self, typ, a):
        if typ in (TYPE_FLOAT3, TYPE_FLOAT4):
            return list(struct.unpack_from("<3f", self.data, a))
        if typ == TYPE_HALF4:
            return [half_to_float(h) for h in struct.unpack_from("<3H", self.data, a)]
        raise ValueError(f"unsupported vertex type {typ}")

    def _write3(self, typ, a, v):
        if typ in (TYPE_FLOAT3, TYPE_FLOAT4):
            struct.pack_into("<3f", self.data, a, *v)
        elif typ == TYPE_HALF4:
            struct.pack_into("<3e", self.data, a, *v)

    def positions(self):
        out = []
        for mi, m in enumerate(self.meshes):
            e = self._elem(mi, USAGE_POSITION)
            out.append([self._read3(e[2], self._vaddr(mi, e[0], vi) + e[1]) for vi in range(m["vc"])])
        return out

    def transform(self, M, R=None):
        """M: 4x4 row-major nested list (game space). R: optional 3x3 rotation for normals."""
        for mi, m in enumerate(self.meshes):
            e = self._elem(mi, USAGE_POSITION)
            n = self._elem(mi, USAGE_NORMAL)
            for vi in range(m["vc"]):
                a = self._vaddr(mi, e[0], vi) + e[1]
                x, y, z = self._read3(e[2], a)
                v = [M[r][0] * x + M[r][1] * y + M[r][2] * z + M[r][3] for r in range(3)]
                self._write3(e[2], a, v)
                if R is not None and n is not None and n[2] in (TYPE_FLOAT3, TYPE_FLOAT4, TYPE_HALF4):
                    a2 = self._vaddr(mi, n[0], vi) + n[1]
                    x, y, z = self._read3(n[2], a2)
                    self._write3(n[2], a2, [R[r][0] * x + R[r][1] * y + R[r][2] * z for r in range(3)])

    def rigid(self, table_slot=0):
        """Bind every vertex 100% to one bone-table slot (slot 0 = first bone, usually j_kosi)."""
        for mi, m in enumerate(self.meshes):
            wi = self._elem(mi, 1)  # blend weights
            ix = self._elem(mi, 2)  # blend indices
            for vi in range(m["vc"]):
                aw = self._vaddr(mi, wi[0], vi) + wi[1]
                ai = self._vaddr(mi, ix[0], vi) + ix[1]
                self.data[aw:aw + 4] = bytes([255, 0, 0, 0])
                self.data[ai:ai + 4] = bytes([table_slot, 0, 0, 0])

    def replace_string(self, old, new):
        assert len(old) == len(new), "same-length replacement only"
        s, e = self.string_block
        blk = bytes(self.data[s:e])
        i = blk.find(old.encode() + b"\0")
        if i < 0:
            raise KeyError(old)
        self.data[s + i:s + i + len(old)] = new.encode()

    def strings(self):
        s, e = self.string_block
        return [x.decode() for x in bytes(self.data[s:e]).split(b"\0") if x]

    def save(self, path):
        open(path, "wb").write(self.data)
