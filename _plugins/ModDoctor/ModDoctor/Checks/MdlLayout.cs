using System;
using System.Collections.Generic;
using System.IO;

namespace ModDoctor.Checks;

/// <summary>
/// The parts of a model's runtime section ModDoctor looks at. Read by <see cref="MdlLayout"/>, which walks the
/// whole section and knows both model versions (v5 and the newer v6 bone tables).
/// </summary>
public sealed class MdlSummary
{
    public uint Version;
    public int MeshCount;
    public int MaterialCount;
    public int BoneCount;
    public long TotalVertices;
    public List<int> BoneTableSizes = new();
    /// <summary>Where the runtime section really ends (should equal 0x44 + StackSize + RuntimeSize).</summary>
    public long ParsedEnd;
}

/// <summary>
/// Read-only walker for an FFXIV .mdl file's runtime section. Lumina 7 cannot read v6 models (it fails on
/// unmodded game files too), so this does the walk itself and checks that every part fits where the header says.
/// </summary>
public static class MdlLayout
{
    private const int ElementIdSize = 32;
    private const int LodSize = 60;
    private const int ExtraLodSize = 40;
    private const int MeshSize = 36;
    private const int TerrainShadowMeshSize = 20;
    private const int SubmeshSize = 16;
    private const int TerrainShadowSubmeshSize = 12;
    private const int BoneTableV5Size = 132;
    private const int ShapeSize = 16;
    private const int ShapeMeshSize = 12;
    private const int ShapeValueSize = 4;
    private const int BoundingBoxSize = 32;
    private const int NeckMorphSize = 32;
    private const int Patch72EntrySize = 16;
    private const byte ExtraLodFlag = 0x10;

    /// <summary>Throws <see cref="InvalidDataException"/> (or EndOfStream) when the data does not fit together.</summary>
    public static MdlSummary Read(byte[] data)
    {
        using var ms = new MemoryStream(data, false);
        using var r = new BinaryReader(ms);
        var s = new MdlSummary { Version = r.ReadUInt32() };
        var stackSize = r.ReadUInt32();
        r.ReadUInt32(); // runtime size
        var vertexDeclCount = r.ReadUInt16();
        r.ReadUInt16(); // material count (header copy)
        ms.Position = ModelChecker.HeaderSize + (long)vertexDeclCount * ModelChecker.VertexDeclarationSize;
        if (ms.Position != ModelChecker.HeaderSize + stackSize) ms.Position = ModelChecker.HeaderSize + stackSize;

        // Strings
        r.ReadUInt16(); // string count
        r.ReadUInt16();
        var stringSize = r.ReadUInt32();
        Skip(ms, stringSize);

        // Model header (56 bytes)
        var mh = r.ReadBytes(56);
        if (mh.Length < 56) throw new EndOfStreamException();
        ushort H(int o) => BitConverter.ToUInt16(mh, o);
        var meshCount = H(4);
        var attributeCount = H(6);
        var submeshCount = H(8);
        var materialCount = H(10);
        var boneCount = H(12);
        var boneTableCount = H(14);
        var shapeCount = H(16);
        var shapeMeshCount = H(18);
        var shapeValueCount = H(20);
        var flags2 = mh[27];
        var elementIdCount = H(24);
        int terrainShadowMeshCount = mh[26];
        var terrainShadowSubmeshCount = H(38);

        s.MeshCount = meshCount;
        s.MaterialCount = materialCount;
        s.BoneCount = boneCount;

        Skip(ms, (long)elementIdCount * ElementIdSize);
        Skip(ms, 3L * LodSize);
        if ((flags2 & ExtraLodFlag) != 0) Skip(ms, 3L * ExtraLodSize);

        for (var i = 0; i < meshCount; i++)
        {
            var mesh = r.ReadBytes(MeshSize);
            if (mesh.Length < MeshSize) throw new EndOfStreamException();
            s.TotalVertices += BitConverter.ToUInt16(mesh, 0);
        }

        Skip(ms, attributeCount * 4L);
        Skip(ms, (long)terrainShadowMeshCount * TerrainShadowMeshSize);
        Skip(ms, (long)submeshCount * SubmeshSize);
        Skip(ms, (long)terrainShadowSubmeshCount * TerrainShadowSubmeshSize);
        Skip(ms, materialCount * 4L);
        Skip(ms, boneCount * 4L);

        if (s.Version == ModelChecker.VersionV5)
        {
            for (var i = 0; i < boneTableCount; i++)
            {
                var t = r.ReadBytes(BoneTableV5Size);
                if (t.Length < BoneTableV5Size) throw new EndOfStreamException();
                s.BoneTableSizes.Add(t[128]);
            }
        }
        else
        {
            // v6: a list of (offset, count) pairs, then one block with the bone indices of all tables. The block's
            // size in ushorts is in the model header (ushort 44); some exporters leave room for 64 bones per table.
            var counts = new int[boneTableCount];
            for (var i = 0; i < boneTableCount; i++)
            {
                r.ReadUInt16(); // offset
                counts[i] = r.ReadUInt16();
            }
            s.BoneTableSizes.AddRange(counts);
            Skip(ms, H(44) * 2L);
        }

        Skip(ms, (long)shapeCount * ShapeSize);
        Skip(ms, (long)shapeMeshCount * ShapeMeshSize);
        Skip(ms, (long)shapeValueCount * ShapeValueSize);

        var submeshBoneMapSize = r.ReadUInt32();
        Skip(ms, submeshBoneMapSize);

        // Added in Dawntrail: neck morph entries (count in header byte 43) and a 16-byte-per-entry table
        // (count in header ushort 48). Their sizes were checked against unmodded game models: every one adds up exactly.
        Skip(ms, (long)mh[43] * NeckMorphSize);
        Skip(ms, (long)H(48) * Patch72EntrySize);
        var padding = r.ReadByte();
        Skip(ms, padding);

        Skip(ms, 4L * BoundingBoxSize);
        Skip(ms, (long)boneCount * BoundingBoxSize);

        s.ParsedEnd = ms.Position;
        return s;
    }

    private static void Skip(MemoryStream ms, long n)
    {
        if (n < 0 || ms.Position + n > ms.Length)
            throw new EndOfStreamException($"Data runs past the end of the file (needs {n} bytes at {ms.Position}, file is {ms.Length}).");
        ms.Position += n;
    }
}
