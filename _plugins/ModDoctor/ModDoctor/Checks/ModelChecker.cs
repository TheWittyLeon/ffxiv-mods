using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Lumina.Data.Files;

namespace ModDoctor.Checks;

public enum Severity
{
    Ok = 0,
    /// <summary>Odd but probably fine (e.g. an unusual file version).</summary>
    Note = 1,
    /// <summary>Loads, but has numbers far outside what the game normally uses.</summary>
    Suspicious = 2,
    /// <summary>Damaged: can crash the game when it loads.</summary>
    Broken = 3,
}

public sealed class CheckResult
{
    public Severity Severity { get; set; }
    public List<string> Reasons { get; set; } = new();

    public void Add(Severity s, string reason)
    {
        if (s > Severity) Severity = s;
        Reasons.Add(reason);
    }
}

/// <summary>Read-only checks of one FFXIV .mdl file. No Dalamud services in here, so it can be tested offline.</summary>
public static class ModelChecker
{
    public const int HeaderSize = 0x44;
    public const int VertexDeclarationSize = 0x88;
    public const uint VersionV5 = 0x01000005;
    public const uint VersionV6 = 0x01000006;

    public const int MaxBonesPerTableV5 = 64;
    public const int MaxBonesPerTableV6 = 128;
    public const long MaxTotalVertices = 1_000_000;
    public const int MaxMeshes = 1000;
    public const int MaxBoneNames = 255;
    /// <summary>Files bigger than this are not read whole (no game model is anywhere near it).</summary>
    public const long MaxFileSize = 512L * 1024 * 1024;

    /// <summary>
    /// Checks the file. <paramref name="luminaParse"/> loads it with Lumina (throws when it can't be read); it is only
    /// used for v5 models, because Lumina 7 can't read v6 models at all (not even unmodded game files).
    /// </summary>
    public static CheckResult Check(string path, Func<string, MdlFile>? luminaParse)
    {
        var r = new CheckResult();
        byte[] data;
        try
        {
            var len = new FileInfo(path).Length;
            if (len > MaxFileSize)
            {
                r.Add(Severity.Suspicious, $"Huge file ({len / (1024 * 1024)} MB), not checked further.");
                return r;
            }
            data = File.ReadAllBytes(path);
        }
        catch (Exception e)
        {
            r.Add(Severity.Broken, $"Could not read the file: {e.Message}");
            return r;
        }

        if (!CheckHeader(data, r, out var version, out var declaredEnd)) return r;

        MdlSummary s;
        try
        {
            s = MdlLayout.Read(data);
        }
        catch (Exception e)
        {
            r.Add(Severity.Broken, $"The model's data does not fit in the file: {e.Message}");
            return r;
        }

        if (s.ParsedEnd > declaredEnd)
            r.Add(Severity.Broken, $"The model's data is {s.ParsedEnd - declaredEnd} bytes longer than its header says, so the game reads past it.");
        else if (s.ParsedEnd < declaredEnd)
            r.Add(Severity.Note, $"{declaredEnd - s.ParsedEnd} unused bytes after the model data (usually harmless).");

        if (version == VersionV5 && luminaParse != null)
        {
            try
            {
                luminaParse(path);
            }
            catch (Exception e)
            {
                r.Add(Severity.Broken, $"The model could not be read ({e.GetType().Name}: {e.Message})");
            }
        }

        CheckNumbers(s, version, r);
        return r;
    }

    /// <summary>Raw header check. Returns false when the file is broken (no point reading it further).</summary>
    private static bool CheckHeader(byte[] h, CheckResult r, out uint version, out long declaredEnd)
    {
        version = 0;
        declaredEnd = 0;
        long length = h.Length;
        if (length < HeaderSize)
        {
            r.Add(Severity.Broken, $"File is only {length} bytes, shorter than a model header ({HeaderSize} bytes).");
            return false;
        }

        uint U32(int o) => BitConverter.ToUInt32(h, o);
        ushort U16(int o) => BitConverter.ToUInt16(h, o);

        version = U32(0x00);
        var stackSize = U32(0x04);
        var runtimeSize = U32(0x08);
        var vertexDeclCount = U16(0x0C);
        var lodCount = h[0x40];
        declaredEnd = (long)HeaderSize + stackSize + runtimeSize;

        var ok = true;
        if (version != VersionV5 && version != VersionV6)
            r.Add(Severity.Note, $"Unusual model version 0x{version:X8} (expected 0x{VersionV5:X8} or 0x{VersionV6:X8}).");

        if (declaredEnd > length)
        {
            r.Add(Severity.Broken, $"Header says the model data is {declaredEnd} bytes, but the file is only {length} bytes.");
            ok = false;
        }

        if (stackSize != (long)vertexDeclCount * VertexDeclarationSize)
        {
            r.Add(Severity.Broken, $"Vertex layout size ({stackSize}) does not match {vertexDeclCount} mesh layouts (expected {vertexDeclCount * VertexDeclarationSize}).");
            ok = false;
        }

        if (lodCount is 0 or > 3)
        {
            r.Add(Severity.Broken, $"Level-of-detail count is {lodCount} (must be 1 to 3).");
            return false;
        }

        for (var lod = 0; lod < lodCount; lod++)
        {
            var vOff = U32(0x10 + lod * 4);
            var iOff = U32(0x1C + lod * 4);
            var vSize = U32(0x28 + lod * 4);
            var iSize = U32(0x34 + lod * 4);
            if (vSize > 0 && (long)vOff + vSize > length)
            {
                r.Add(Severity.Broken, $"LOD {lod}: vertex data runs past the end of the file (ends at {(long)vOff + vSize}, file is {length} bytes).");
                ok = false;
            }
            if (iSize > 0 && (long)iOff + iSize > length)
            {
                r.Add(Severity.Broken, $"LOD {lod}: index data runs past the end of the file (ends at {(long)iOff + iSize}, file is {length} bytes).");
                ok = false;
            }
        }
        return ok;
    }

    private static void CheckNumbers(MdlSummary s, uint version, CheckResult r)
    {
        var maxPerTable = version == VersionV6 ? MaxBonesPerTableV6 : MaxBonesPerTableV5;
        var worst = s.BoneTableSizes.Count > 0 ? s.BoneTableSizes.Max() : 0;
        if (worst > maxPerTable)
            r.Add(Severity.Suspicious, $"A bone table uses {worst} bones (the game allows {maxPerTable} for this model version).");

        if (s.MaterialCount == 0)
            r.Add(Severity.Suspicious, "The model has no materials.");

        if (s.TotalVertices > MaxTotalVertices)
            r.Add(Severity.Suspicious, $"Very heavy model: {s.TotalVertices:N0} vertices in total.");

        if (s.MeshCount > MaxMeshes)
            r.Add(Severity.Suspicious, $"Very many meshes: {s.MeshCount:N0}.");

        if (s.BoneCount > MaxBoneNames)
            r.Add(Severity.Suspicious, $"Uses {s.BoneCount} bones in total (more than {MaxBoneNames}).");
    }
}
